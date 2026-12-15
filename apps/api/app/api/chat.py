from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request

from app.api.auth import Db, check_origin
from app.core.encryption import seal_message
from app.core.security import COOKIE_NAME
from app.db.account_lock import lock_account_writes
from app.db.base import utc_now
from app.models.account import User
from app.models.messaging import PinnedMessage, ConversationPreference
from app.schemas.chat import (
    ConversationResponse, EditMessage, MessagePage, MessageResponse, MessageSearch, NewDirect, NewMessage, Person,
    ReadMessage,
)
from app.services import chat
from app.services import messaging
from app.services.auth import session_user

router = APIRouter(tags=["chat"])


def require_user(request: Request, db: Db) -> User:
    user = session_user(db, request.cookies.get(COOKIE_NAME))
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def require_chat_writer(request: Request, db: Db) -> User:
    check_origin(request)
    require_user(request, db)
    db.rollback()
    lock_account_writes(db)
    return require_user(request, db)


ChatUser = Annotated[User, Depends(require_user)]
ChatWriter = Annotated[User, Depends(require_chat_writer)]


@router.get("/users/search", response_model=list[Person])
def search_users(db: Db, actor: ChatUser, q: Annotated[str, Query(max_length=100)] = ""):
    return chat.search_people(db, actor.id, q.strip())


@router.get("/conversations", response_model=list[ConversationResponse])
def list_conversations(db: Db, actor: ChatUser):
    return chat.conversations(db, actor)


@router.post("/conversations/direct", response_model=ConversationResponse)
def create_direct(
    request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, fields: NewDirect,
):
    conversation, created = chat.open_direct(db, actor.id, fields.user_id)
    result, = chat.conversations(db, actor, only=conversation.id)
    db.commit()
    if created:
        tasks.add_task(request.app.state.chat_hub.publish, conversation.id, "conversation.updated")
    return result


@router.get("/conversations/{conversation_id}/messages", response_model=MessagePage)
def read_history(
    db: Db, actor: ChatUser, conversation_id: UUID,
    before: UUID | None = None, limit: Annotated[int, Query(ge=1, le=100)] = 40, include_recalled: bool = False,
    include_events: bool = False,
):
    return chat.history(db, chat.require_member(db, conversation_id, actor.id), before, limit,
                        include_recalled=include_recalled, include_events=include_events)


@router.post("/conversations/{conversation_id}/messages/search", response_model=MessagePage)
def search_messages(request: Request, db: Db, actor: ChatUser, conversation_id: UUID, fields: MessageSearch):
    check_origin(request)
    return chat.search_messages(db, actor.id, fields, chat.require_member(db, conversation_id, actor.id))


@router.post("/conversations/{conversation_id}/messages", response_model=MessageResponse, status_code=201)
def create_message(
    request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter,
    conversation_id: UUID, fields: NewMessage,
):
    message, created = chat.send_message(db, conversation_id, actor, fields)
    db.commit()
    if created:
        tasks.add_task(
            request.app.state.chat_hub.publish_message, conversation_id, message.created_at,
            message.model_dump(mode="json") | {"reply": None},
        )
    return message


@router.get("/conversations/{conversation_id}/messages/{message_id}", response_model=MessageResponse)
def read_message(db: Db, actor: ChatUser, conversation_id: UUID, message_id: UUID, include_recalled: bool = False):
    item = chat.require_visible(db, chat.require_member(db, conversation_id, actor.id), message_id,
                                include_recalled=include_recalled)
    return chat.message_response(db, item, db.get(User, item.sender_id), actor.id)


@router.patch("/conversations/{conversation_id}/messages/{message_id}", response_model=MessageResponse)
def edit_message(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter,
                 conversation_id: UUID, message_id: UUID, fields: EditMessage):
    item = chat.ordinary_message(db, chat.require_visible(db, chat.require_member(db, conversation_id, actor.id), message_id))
    chat.require_author(item, actor)
    if not fields.content and not any(file.deleted_at is None for file in item.attachments):
        raise HTTPException(status_code=422, detail="Invalid message content")
    item.content = seal_message(db.info['data_keys'], item.id, conversation_id, fields.content)
    messaging.mentions(db, item, fields.content, edit=True)
    item.edited_at = utc_now()
    result = chat.message_response(db, item, actor)
    hub = request.app.state.chat_hub
    hub.commit_access_change(db)
    tasks.add_task(hub.publish, conversation_id, "message.changed", message_id=str(message_id))
    return result


@router.delete("/conversations/{conversation_id}/messages/{message_id}", status_code=204)
def remove_message(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter,
                   conversation_id: UUID, message_id: UUID, recall: bool = False) -> None:
    membership = chat.require_member(db, conversation_id, actor.id)
    if recall:
        item = chat.ordinary_message(db, chat.require_visible(db, membership, message_id))
        chat.require_author(item, actor)
        item.deleted_at = utc_now()
        if pinned := db.get(PinnedMessage, item.id):
            db.delete(pinned)
    elif not chat.hide_message(db, membership, message_id):
        return
    hub = request.app.state.chat_hub
    hub.commit_access_change(db)
    tasks.add_task(hub.publish, conversation_id, "message.changed", message_id=str(message_id),
                   only=None if recall else actor.id)


@router.post("/conversations/{conversation_id}/read", status_code=204)
def mark_read(
    request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter,
    conversation_id: UUID, fields: ReadMessage,
) -> None:
    changed = chat.mark_read(db, chat.require_member(db, conversation_id, actor.id), fields.message_id)
    preference = db.get(ConversationPreference, (actor.id, conversation_id))
    if preference and preference.unread:
        preference.unread = False
        changed = True
        tasks.add_task(request.app.state.chat_hub.publish, conversation_id, "preferences.changed", only=actor.id)
    db.commit()
    if changed:
        tasks.add_task(request.app.state.chat_hub.publish, conversation_id, "conversation.updated", only=actor.id)
        tasks.add_task(request.app.state.chat_hub.publish, conversation_id, "receipts.changed", exclude=actor.id)
