from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, or_, select

from app.api.auth import Db, check_origin
from app.api.chat import ChatUser, ChatWriter
from app.db.base import utc_now
from app.models.account import User
from app.models.chat import Conversation, ConversationMember, GroupInfo, Message
from app.models.messaging import ConversationPreference, PinnedMessage, SavedConversation
from app.schemas.chat import MessagePage, MessageResponse, MessageSearch, Person
from app.services import chat, groups, messaging

router = APIRouter(prefix='/conversations', tags=['messaging'])


class PinRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    notify: bool = True


class Preferences(BaseModel):
    model_config = ConfigDict(extra='forbid')
    pinned: bool | None = None
    muted: bool | None = None
    mute_hours: Literal[1, 8, 24] | None = None
    archived: bool | None = None
    unread: bool | None = None
    share_presence: bool | None = None


def preference_data(item):
    return {'pinned_at': item.pinned_at, 'muted': item.notifications_muted,
            'muted_until': item.muted_until.isoformat() + 'Z' if item.muted_until else None,
            'archived': item.archived, 'unread': item.unread,
            'share_presence': item.share_presence}


@router.get('/preferences')
def preferences(db: Db, actor: ChatUser):
    rows = db.scalars(select(ConversationPreference).join(
        ConversationMember, (ConversationMember.conversation_id == ConversationPreference.conversation_id)
        & (ConversationMember.user_id == ConversationPreference.user_id),
    ).where(ConversationPreference.user_id == actor.id, ConversationMember.left_at.is_(None)))
    return {str(item.conversation_id): preference_data(item) for item in rows}


@router.patch('/{conversation_id}/preferences')
def change_preferences(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter,
                       conversation_id: UUID, fields: Preferences):
    chat.require_member(db, conversation_id, actor.id)
    item = db.get(ConversationPreference, (actor.id, conversation_id))
    if item is None:
        item = ConversationPreference(user_id=actor.id, conversation_id=conversation_id)
        db.add(item)
    if fields.pinned is not None:
        item.pinned_at = (item.pinned_at or utc_now()) if fields.pinned else None
    if fields.mute_hours is not None and fields.muted is False:
        raise HTTPException(422, 'Invalid mute settings')
    if fields.mute_hours is not None or fields.muted is not None:
        item.muted = fields.mute_hours is not None or fields.muted is True
        item.muted_until = utc_now() + timedelta(hours=fields.mute_hours) if fields.mute_hours else None
    for key in ('archived', 'unread', 'share_presence'):
        if (value := getattr(fields, key)) is not None:
            setattr(item, key, value)
    hub = request.app.state.chat_hub
    hub.commit_access_change(db)
    tasks.add_task(hub.publish, conversation_id, 'preferences.changed', only=actor.id)
    if fields.share_presence is not None:
        tasks.add_task(hub.publish, conversation_id, 'presence.changed', exclude=actor.id)
    return preference_data(item)


@router.post('/saved')
def open_saved(db: Db, actor: ChatWriter):
    saved = db.get(SavedConversation, actor.id)
    if saved is None:
        conversation = Conversation(type='group')
        db.add(conversation)
        db.flush()
        db.add(GroupInfo(conversation_id=conversation.id, name='Tin nhắn đã lưu', created_by=actor.id))
        db.add(ConversationMember(conversation_id=conversation.id, user_id=actor.id, role='owner'))
        saved = SavedConversation(user_id=actor.id, conversation_id=conversation.id)
        db.add(saved)
        db.commit()
    membership = chat.require_member(db, saved.conversation_id, actor.id)
    return {'id': saved.conversation_id, 'membership_id': membership.id}


@router.get('/saved')
def saved_id(db: Db, actor: ChatUser):
    saved = db.get(SavedConversation, actor.id)
    return {'id': saved.conversation_id if saved else None}


@router.get('/{conversation_id}/presence')
def presence(request: Request, db: Db, actor: ChatUser, conversation_id: UUID):
    chat.require_member(db, conversation_id, actor.id)
    conversation = db.get(Conversation, conversation_id)
    if conversation.type != 'direct':
        raise HTTPException(404, 'Direct conversation required')
    peer = conversation.second_user_id if conversation.first_user_id == actor.id else conversation.first_user_id
    preference = db.get(ConversationPreference, (peer, conversation_id))
    if not preference or not preference.share_presence or not db.get(User, peer).is_active:
        return {'presence': None}
    return {'presence': 'online' if request.app.state.chat_hub.clients.get(peer) else 'offline'}


@router.post('/search', response_model=MessagePage)
def global_search(request: Request, db: Db, actor: ChatUser, fields: MessageSearch):
    check_origin(request)
    if not fields.query.strip():
        return MessagePage(items=[], next_before=None)
    return chat.search_messages(db, actor.id, fields)


def pin_rows(db, member):
    return db.scalars(select(PinnedMessage).where(PinnedMessage.conversation_id == member.conversation_id)
                      .order_by(PinnedMessage.pinned_at.desc(), PinnedMessage.message_id.desc()))


@router.get('/{conversation_id}/pins', response_model=list[MessageResponse])
def list_pins(db: Db, actor: ChatUser, conversation_id: UUID):
    member = chat.require_member(db, conversation_id, actor.id)
    query = select(Message, User).join(PinnedMessage, PinnedMessage.message_id == Message.id).join(
        Conversation, Conversation.id == Message.conversation_id,
    ).join(User, User.id == Message.sender_id).where(
        PinnedMessage.conversation_id == conversation_id, Message.conversation_id == conversation_id,
        Message.deleted_at.is_(None), chat.not_hidden(Message.id, actor.id),
        or_(Conversation.type == 'direct', chat.in_membership_period(conversation_id, actor.id, Message.created_at)),
    ).order_by(PinnedMessage.pinned_at.desc(), PinnedMessage.message_id.desc())
    rows = db.execute(query).all()
    metadata = chat.message_metadata(db, [message.id for message, _ in rows], actor.id)
    return [chat.message_response(db, message, user, actor.id, metadata=metadata[message.id], member=member)
            for message, user in rows]


def pin_access(db, actor, conversation_id):
    member = chat.require_member(db, conversation_id, actor.id)
    if db.get(GroupInfo, conversation_id):
        groups.require_role(member, 'owner', 'admin')
    return member


def pin_changed(request, tasks, db, conversation_id, actor, *, pinned, identifier=None, notify=False):
    if db.get(GroupInfo, conversation_id) and not db.scalar(select(SavedConversation.user_id).where(
        SavedConversation.conversation_id == conversation_id,
    )):
        text = f'{actor.display_name} đã ghim một tin nhắn.' if pinned else f'{actor.display_name} đã bỏ ghim tin nhắn.'
        messaging.activity(db, conversation_id, actor.id, 'pinned' if pinned else 'unpinned', text)
    db.commit()
    hub = request.app.state.chat_hub
    tasks.add_task(hub.publish, conversation_id, 'pins.changed')
    if notify:
        tasks.add_task(hub.publish, conversation_id, 'pin.notification', exclude=actor.id, message_id=str(identifier))
        tasks.add_task(hub.push_activity, conversation_id, identifier, 'pin', None, actor.id)


@router.post('/{conversation_id}/pins/{message_id}', status_code=204)
def pin(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter,
        conversation_id: UUID, message_id: UUID, fields: PinRequest):
    member = pin_access(db, actor, conversation_id)
    chat.ordinary_message(db, chat.require_visible(db, member, message_id))
    if db.get(PinnedMessage, message_id):
        return
    if db.scalar(select(func.count()).select_from(PinnedMessage).where(
        PinnedMessage.conversation_id == conversation_id,
    )) >= 50:
        raise HTTPException(409, 'Pinned message limit reached')
    db.add(PinnedMessage(message_id=message_id, conversation_id=conversation_id))
    pin_changed(request, tasks, db, conversation_id, actor, pinned=True, identifier=message_id, notify=fields.notify)


@router.delete('/{conversation_id}/pins/{message_id}', status_code=204)
def unpin(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, conversation_id: UUID, message_id: UUID):
    member = pin_access(db, actor, conversation_id)
    chat.require_visible(db, member, message_id)
    if item := db.get(PinnedMessage, message_id):
        db.delete(item)
        pin_changed(request, tasks, db, conversation_id, actor, pinned=False)


@router.delete('/{conversation_id}/pins', status_code=204)
def unpin_all(request: Request, tasks: BackgroundTasks, db: Db, actor: ChatWriter, conversation_id: UUID):
    member = pin_access(db, actor, conversation_id)
    items = [item for item in pin_rows(db, member) if chat.visible_message(db, member, item.message_id)]
    for item in items:
        db.delete(item)
    if items:
        pin_changed(request, tasks, db, conversation_id, actor, pinned=False)


@router.get('/{conversation_id}/messages/{message_id}/readers', response_model=list[Person])
def readers(db: Db, actor: ChatUser, conversation_id: UUID, message_id: UUID):
    member = chat.require_member(db, conversation_id, actor.id)
    message = chat.ordinary_message(db, chat.require_visible(db, member, message_id))
    if message.sender_id != actor.id:
        raise HTTPException(403, 'Only the sender may view read receipts')
    grouped = db.get(GroupInfo, conversation_id) is not None
    return list(db.scalars(select(User).join(ConversationMember, ConversationMember.user_id == User.id).where(
        ConversationMember.conversation_id == conversation_id, ConversationMember.left_at.is_(None),
        ConversationMember.last_read_at >= message.created_at, User.id != actor.id, User.is_active.is_(True),
        chat.not_hidden(message_id, User.id),
        chat.in_membership_period(conversation_id, User.id, message.created_at) if grouped else True,
    ).order_by(User.username)))
