from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select

from app.api.auth import Db
from app.api.chat import ChatUser, ChatWriter
from app.core.security import COOKIE_NAME, hash_session_token
from app.db.base import utc_now
from app.models.account import Session, User
from app.models.messaging import ConversationPreference, NotificationPreference, PinnedMessage
from app.models.push import PushSubscription
from app.services import chat
from app.services.push import SubscriptionData, subscribe, unread_total

router = APIRouter(prefix='/push', tags=['push'])


class PreviewPreference(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: Literal['generic', 'sender', 'content']


@router.get('/preview')
def preview_preference(db: Db, actor: ChatUser):
    return {'mode': preview_mode(db, actor.id)}


def preview_mode(db, user_id):
    preference = db.get(NotificationPreference, user_id)
    return preference.preview if preference else 'generic'


@router.patch('/preview')
def set_preview(fields: PreviewPreference, db: Db, actor: ChatWriter):
    item = db.get(NotificationPreference, actor.id)
    if item is None:
        item = NotificationPreference(user_id=actor.id, preview=fields.mode)
        db.add(item)
    else:
        item.preview = fields.mode
    db.commit()
    return fields


@router.get('/badge')
def badge(db: Db, actor: ChatUser):
    return {'count': unread_total(db, actor.id)}


@router.get('/display/{conversation_id}/{message_id}')
def notification_display(db: Db, actor: ChatUser, conversation_id: UUID, message_id: UUID,
                         kind: Literal['message', 'mention', 'invite', 'pin'] = 'message'):
    member = chat.require_member(db, conversation_id, actor.id)
    item = chat.require_visible(db, member, message_id)
    preference = db.get(ConversationPreference, (actor.id, conversation_id))
    if (preference and preference.notifications_muted) or (kind == 'pin' and not db.get(PinnedMessage, item.id)):
        raise HTTPException(404, 'Notification unavailable')
    result = {'count': unread_total(db, actor.id), 'sender': None, 'content': None}
    mode = preview_mode(db, actor.id)
    if kind in ('message', 'mention') and mode in ('sender', 'content'):
        chat.ordinary_message(db, item)
        author = db.get(User, item.sender_id)
        result['sender'] = author.display_name
        if mode == 'content':
            result['content'] = chat.message_response(db, item, author, actor.id, member=member).content[:140]
    return result


def current_session(request: Request, db: Db, user_id):
    return db.scalar(select(Session).where(
        Session.token_hash == hash_session_token(request.cookies[COOKIE_NAME]),
        Session.user_id == user_id, Session.revoked_at.is_(None), Session.expires_at > utc_now(),
    ))


@router.get('/settings')
def settings(request: Request, db: Db, actor: ChatUser):
    service = request.app.state.web_push
    if service is None:
        return {'public_key': None, 'enabled': False}
    session = current_session(request, db, actor.id)
    enabled = session is not None and db.scalar(select(PushSubscription.id).where(
        PushSubscription.session_id == session.id,
    ).limit(1)) is not None
    return {'public_key': service.public_key, 'enabled': enabled}


@router.post('/subscription', status_code=204)
def register(request: Request, db: Db, actor: ChatWriter, subscription: SubscriptionData) -> None:
    if request.app.state.web_push is None:
        raise HTTPException(503, 'Push unavailable')
    session = current_session(request, db, actor.id)
    if session is None:
        raise HTTPException(401, 'Authentication required')
    subscribe(db, session, subscription)


@router.delete('/subscription', status_code=204)
def unregister(request: Request, db: Db, actor: ChatWriter) -> None:
    session = current_session(request, db, actor.id)
    if session is not None:
        db.execute(delete(PushSubscription).where(PushSubscription.session_id == session.id))
        db.commit()
