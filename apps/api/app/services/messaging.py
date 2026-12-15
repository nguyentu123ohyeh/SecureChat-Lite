import re
from datetime import timedelta
from unicodedata import category, normalize
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, func, select

from app.core.encryption import open_message, seal_message
from app.db.base import utc_now
from app.models.account import User
from app.models.chat import Conversation, ConversationMember, Message
from app.models.messaging import GroupActivity, Mention

MENTION = re.compile(r'(?<![\w@.+-])@([a-zA-Z0-9_.-]{1,64})(?![\w@-])')
LINK = re.compile(r'https?://[^\s<>]+', re.I)


def fold(value: str) -> str:
    return ''.join(char for char in normalize('NFKD', value.casefold().replace('đ', 'd')) if category(char) != 'Mn')


def mentions(db, message: Message, text: str, *, edit: bool = False) -> None:
    from app.services.chat import membership

    conversation = db.get(Conversation, message.conversation_id)
    if conversation.type != 'group':
        return
    tokens = {match.group(1).rstrip('.').lower() for match in MENTION.finditer(text)}
    if len(tokens) > 10:
        raise HTTPException(422, 'At most ten mentions are allowed')
    if 'all' in tokens:
        member = membership(db, message.conversation_id, message.sender_id)
        if member.role not in ('owner', 'admin'):
            raise HTTPException(403, 'Group administrator required for @all')
        if not edit and db.scalar(
            select(Mention.message_id).join(Message, Message.id == Mention.message_id).where(
                Message.conversation_id == message.conversation_id, Message.created_at > utc_now() - timedelta(minutes=2),
                Mention.label == 'all', Mention.message_id != message.id,
            ).limit(1)
        ) is not None:
            raise HTTPException(429, '@all may be used once every two minutes')
    if edit:
        # Keep the account association for retained labels, including accounts renamed after sending.
        db.execute(delete(Mention).where(Mention.message_id == message.id, Mention.label.not_in(tokens)))
        return
    if not tokens:
        return
    if 'all' not in tokens and db.scalar(
        select(func.count(func.distinct(Mention.message_id))).join(Message, Message.id == Mention.message_id).where(
            Message.sender_id == message.sender_id, Message.created_at > utc_now() - timedelta(minutes=1),
            Mention.message_id != message.id,
        )
    ) >= 12:
        raise HTTPException(429, 'Mention rate limit reached')
    audience = select(User).join(ConversationMember, ConversationMember.user_id == User.id).where(
        ConversationMember.conversation_id == message.conversation_id, ConversationMember.left_at.is_(None),
        User.is_active.is_(True), User.id != message.sender_id,
    )
    if 'all' not in tokens:
        audience = audience.where(User.username.in_(tokens))
    db.add_all(Mention(message_id=message.id, user_id=person.id,
                       label='all' if 'all' in tokens else person.username) for person in db.scalars(audience))
    db.flush()


def activity(db, conversation_id, actor_id, kind: str, body: str) -> Message:
    from app.services.chat import advance_conversation

    identifier = uuid4()
    now = advance_conversation(db.get(Conversation, conversation_id), utc_now())
    item = Message(id=identifier, conversation_id=conversation_id, sender_id=actor_id, created_at=now,
                   content=seal_message(db.info['data_keys'], identifier, conversation_id, body))
    db.add(item)
    db.flush()
    db.add(GroupActivity(message_id=identifier, kind=kind))
    return item


def matches(db, message: Message, viewer, filters) -> bool:
    if filters.mentioned and db.get(Mention, (message.id, viewer)) is None:
        return False
    content = open_message(db.info['data_keys'], message.id, message.conversation_id, message.content)
    files = [file for file in message.attachments if file.deleted_at is None]
    kinds = {'text'} if content else set()
    kinds.update('image' if file.mime_type.startswith('image/') else 'video' if file.mime_type.startswith('video/')
                 else 'document' for file in files)
    if LINK.search(content):
        kinds.add('link')
    if filters.kind and filters.kind not in kinds:
        return False
    term = fold(filters.query.strip())
    return not term or (
        (not filters.filename_only and term in fold(content))
        or any(term in fold(file.original_filename) for file in files)
    )
