from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.api.auth import Db, check_origin
from app.api.chat import ChatUser, ChatWriter, require_chat_writer
from app.core.encryption import seal_message
from app.models.account import User
from app.models.chat import ConversationMember
from app.services.avatars import PERSON_AVATAR, prepare_avatar, protected_avatar

router = APIRouter(prefix='/profiles', tags=['profiles'])


class ProfileEdit(BaseModel):
    model_config = ConfigDict(extra='forbid')
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    bio: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ''


def serialize(user):
    return {'display_name': user.display_name, 'bio': user.bio or '', 'avatar_url': user.avatar_url}


def save_profile(request, tasks, db, user):
    conversations = db.scalars(select(ConversationMember.conversation_id).where(
        ConversationMember.user_id == user.id, ConversationMember.left_at.is_(None),
    )).all()
    payload = {'id': str(user.id), 'display_name': user.display_name, 'avatar_url': user.avatar_url}
    result = serialize(user)
    db.commit()
    hub = request.app.state.chat_hub
    for conversation_id in conversations:
        tasks.add_task(hub.publish, conversation_id, 'profile.updated', profile=payload)
    return result


@router.get('/me')
def my_profile(actor: ChatUser):
    return serialize(actor)


@router.patch('/me')
def update_profile(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, fields: ProfileEdit):
    actor.display_name = fields.display_name
    actor.bio = fields.bio or None
    return save_profile(request, tasks, db, actor)


@router.get('/{user_id}/avatar')
def get_avatar(db: Db, _actor: ChatUser, user_id: UUID):
    profile = db.get(User, user_id)
    if profile is None or not profile.is_active:
        raise HTTPException(404, 'Avatar not found')
    return protected_avatar(db, user_id, PERSON_AVATAR, profile.avatar_ciphertext)


@router.post('/me/avatar')
async def upload_avatar(request: Request, tasks: BackgroundTasks, db: Db, _actor: ChatUser):
    check_origin(request)
    data = await request.body()

    def save():
        prepared = prepare_avatar(data, request.app.state.attachment_scanner)
        actor = require_chat_writer(request, db)
        actor.avatar_ciphertext = seal_message(db.info['data_keys'], actor.id, PERSON_AVATAR, prepared)
        actor.avatar_version = uuid4()
        return save_profile(request, tasks, db, actor)

    return await run_in_threadpool(save)


@router.delete('/me/avatar')
def delete_avatar(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter):
    actor.avatar_ciphertext = None
    actor.avatar_version = None
    return save_profile(request, tasks, db, actor)
