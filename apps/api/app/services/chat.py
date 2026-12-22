from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import case, func, or_, select, tuple_
from sqlalchemy.orm import Session, aliased

from app.core.encryption import open_message, seal_message
from app.db.base import utc_now
from app.models.account import User
from app.models.messaging import GroupActivity, Mention
from app.services import messaging
from app.models.chat import Conversation, ConversationMember, GroupInfo, HiddenMessage, Message
from app.schemas.attachments import AttachmentResponse
from app.schemas.chat import (
    ConversationResponse, DirectConversationResponse, GroupConversationResponse, GroupSummary,
    MessagePage, MessageResponse, NewMessage, Person, ReplyPreview,
)

SEARCH_LIMIT = 20
SEND_LIMIT = 20
SEND_WINDOW = timedelta(seconds=10)


def search_people(db: Session, actor_id: UUID, term: str) -> list[User]:
    if not term:
        return []
    sqlite = db.get_bind().dialect.name == "sqlite"
    lower = func.search_fold if sqlite else func.lower
    needle = messaging.fold(term) if sqlite else term.lower()
    return list(db.scalars(
        select(User)
        .where(
            User.id != actor_id,
            User.is_active.is_(True),
            or_(lower(User.username).contains(needle, autoescape=True),
                lower(User.display_name).contains(needle, autoescape=True)),
        )
        .order_by(User.username)
        .limit(SEARCH_LIMIT)
    ))


def open_direct(db: Session, actor_id: UUID, peer_id: UUID) -> tuple[Conversation, bool]:
    if actor_id == peer_id:
        raise HTTPException(status_code=422, detail="Choose another account")
    peer = db.get(User, peer_id)
    if peer is None or not peer.is_active:
        raise HTTPException(status_code=404, detail="Account not found")
    first, second = sorted((actor_id, peer_id))
    existing = db.scalar(select(Conversation).where(
        Conversation.first_user_id == first, Conversation.second_user_id == second,
    ))
    if existing:
        return existing, False
    conversation = Conversation(first_user_id=first, second_user_id=second)
    db.add(conversation)
    db.flush()
    db.add_all([
        ConversationMember(conversation_id=conversation.id, user_id=first),
        ConversationMember(conversation_id=conversation.id, user_id=second),
    ])
    db.flush()
    return conversation, True


def membership(db: Session, conversation_id: UUID, user_id: UUID) -> ConversationMember | None:
    return db.scalar(select(ConversationMember).where(
        ConversationMember.conversation_id == conversation_id, ConversationMember.user_id == user_id,
        ConversationMember.left_at.is_(None),
    ))


def require_member(db: Session, conversation_id: UUID, actor_id: UUID) -> ConversationMember:
    member = membership(db, conversation_id, actor_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return member


def in_membership_period(conversation_id, user_id, created_at):
    period = aliased(ConversationMember)
    return select(period.id).where(
        period.conversation_id == conversation_id, period.user_id == user_id,
        period.joined_at <= created_at, or_(period.left_at.is_(None), created_at < period.left_at),
    ).exists()


def not_hidden(message_id, user_id):
    return ~select(HiddenMessage.message_id).where(
        HiddenMessage.message_id == message_id, HiddenMessage.user_id == user_id,
    ).exists()


def visible_message_query(query, member: ConversationMember, *, include_recalled: bool = False):
    return query.join(Conversation, Conversation.id == Message.conversation_id).where(
        Message.conversation_id == member.conversation_id,
        include_recalled or Message.deleted_at.is_(None),
        not_hidden(Message.id, member.user_id),
        or_(Conversation.type == "direct", in_membership_period(Message.conversation_id, member.user_id, Message.created_at)),
    )


def visible_message(db: Session, member: ConversationMember, message_id: UUID,
                    *, include_recalled: bool = False) -> Message | None:
    query = select(Message).where(Message.id == message_id)
    return db.scalar(visible_message_query(query, member, include_recalled=include_recalled))

def require_visible(db: Session, member: ConversationMember, message_id: UUID,
                    *, include_recalled: bool = False) -> Message:
    message = visible_message(db, member, message_id, include_recalled=include_recalled)
    if message is None:
        raise HTTPException(status_code=404, detail="Message not found")
    return message


def ordinary_message(db: Session, message: Message) -> Message:
    if db.get(GroupActivity, message.id):
        raise HTTPException(403, 'System activity cannot be changed or forwarded')
    return message


def message_metadata(db: Session, ids, viewer_id: UUID | None):
    systems = set(db.scalars(select(GroupActivity.message_id).where(GroupActivity.message_id.in_(ids))))
    mentions = {}
    for item in db.scalars(select(Mention).where(Mention.message_id.in_(ids))):
        labels, recipients = mentions.setdefault(item.message_id, (set(), set()))
        labels.add(item.label)
        if item.user_id == viewer_id:
            recipients.add(viewer_id)
    return {identifier: (identifier in systems, sorted(mentions.get(identifier, ((), ()))[0]),
                         bool(mentions.get(identifier, ((), ()))[1])) for identifier in ids}


def message_response(db: Session, message: Message, sender: User, viewer_id: UUID | None = None,
                     *, metadata=None, member=None, reply_previews=None) -> MessageResponse:
    if message.deleted_at is not None:
        return MessageResponse(
            id=message.id, conversation_id=message.conversation_id, sender=Person.model_validate(sender),
            content="", created_at=message.created_at, edited_at=None, recalled=True,
        )
    reply = None
    if reply_previews is not None:
        reply = reply_previews.get(message.reply_to_id)
    elif message.reply_to_id:
        member = member or membership(db, message.conversation_id, viewer_id or sender.id)
        original = visible_message(db, member, message.reply_to_id) if member else None
        if original:
            content = open_message(db.info['data_keys'], original.id, original.conversation_id, original.content)
            reply = ReplyPreview(
                id=original.id, sender=Person.model_validate(db.get(User, original.sender_id)),
                content=content[:240],
            )
    system, labels, mentioned = (metadata if metadata is not None else message_metadata(db, [message.id], viewer_id)[message.id])
    return MessageResponse(
        id=message.id, conversation_id=message.conversation_id, sender=Person.model_validate(sender),
        content=open_message(db.info['data_keys'], message.id, message.conversation_id, message.content),
        created_at=message.created_at, edited_at=message.edited_at,
        attachments=[AttachmentResponse.model_validate(file) for file in message.attachments],
        reply=reply, has_reply=message.reply_to_id is not None, forwarded=message.forwarded_at is not None,
        system=system, mention_labels=labels, mentioned=mentioned,
    )


def conversations(db: Session, actor: User, only: UUID | None = None) -> list[ConversationResponse]:
    mine = aliased(ConversationMember)
    peer = aliased(User)
    sender = aliased(User)
    recent = aliased(Message)
    unseen = aliased(Message)
    mentioned = aliased(Message)
    last_id = (
        select(recent.id)
        .where(
            recent.conversation_id == Conversation.id, recent.deleted_at.is_(None),
            ~select(GroupActivity.message_id).where(GroupActivity.message_id == recent.id).exists(),
            not_hidden(recent.id, actor.id),
            or_(Conversation.type == "direct", in_membership_period(recent.conversation_id, actor.id, recent.created_at)),
        )
        .order_by(recent.created_at.desc(), recent.id.desc())
        .limit(1)
        .correlate(Conversation, mine)
        .scalar_subquery()
    )
    unread = (
        select(func.count())
        .select_from(unseen)
        .where(
            unseen.conversation_id == Conversation.id,
            unseen.sender_id != actor.id, unseen.deleted_at.is_(None),
            ~select(GroupActivity.message_id).where(GroupActivity.message_id == unseen.id).exists(),
            not_hidden(unseen.id, actor.id),
            or_(Conversation.type == "direct", in_membership_period(unseen.conversation_id, actor.id, unseen.created_at)),
            or_(mine.last_read_at.is_(None), unseen.created_at > mine.last_read_at),
        )
        .correlate(Conversation, mine)
        .scalar_subquery()
    )
    unread_mention = (
        select(mentioned.id)
        .join(Mention, Mention.message_id == mentioned.id)
        .where(
            Conversation.type == 'group', Mention.user_id == actor.id,
            mentioned.conversation_id == Conversation.id, mentioned.deleted_at.is_(None),
            not_hidden(mentioned.id, actor.id), in_membership_period(mentioned.conversation_id, actor.id, mentioned.created_at),
            or_(mine.last_read_at.is_(None), mentioned.created_at > mine.last_read_at),
        )
        .order_by(mentioned.created_at.desc(), mentioned.id.desc())
        .limit(1)
        .correlate(Conversation, mine)
        .scalar_subquery()
    )
    peer_id = case((Conversation.first_user_id == actor.id, Conversation.second_user_id), else_=Conversation.first_user_id)
    member_count = active_member_count(Conversation.id)
    query = (
        select(Conversation, mine.id, peer, GroupInfo, Message, sender, unread, member_count, mine.last_read_at, unread_mention)
        .join(mine, (mine.conversation_id == Conversation.id) & (mine.user_id == actor.id))
        .where(mine.left_at.is_(None))
        .outerjoin(peer, peer.id == peer_id)
        .outerjoin(GroupInfo, GroupInfo.conversation_id == Conversation.id)
        .outerjoin(Message, Message.id == last_id)
        .outerjoin(sender, sender.id == Message.sender_id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    )
    if only is not None:
        query = query.where(Conversation.id == only)
    results: list[ConversationResponse] = []
    rows = db.execute(query).all()
    info = message_metadata(db, [row[4].id for row in rows if row[4]], actor.id)
    for conversation, membership_id, partner, group, last, author, unread_count, size, last_read, mention_id in rows:
        last_message = message_response(db, last, author, actor.id, metadata=info[last.id]) if last else None
        if group:
            results.append(GroupConversationResponse(
                id=conversation.id, group=group_summary(group, size), membership_id=membership_id,
                unread_count=unread_count, last_message=last_message,
                last_read_at=last_read.replace(tzinfo=UTC) if last_read else None,
                unread_mention_id=mention_id,
            ))
        else:
            results.append(DirectConversationResponse(
                id=conversation.id, peer=Person.model_validate(partner),
                unread_count=unread_count, last_message=last_message,
                last_read_at=last_read.replace(tzinfo=UTC) if last_read else None,
            ))
    return results


def active_member_count(conversation_id):
    return (
        select(func.count()).select_from(ConversationMember)
        .where(ConversationMember.conversation_id == conversation_id, ConversationMember.left_at.is_(None))
        .correlate_except(ConversationMember).scalar_subquery()
    )


def group_summary(group: GroupInfo, count: int) -> GroupSummary:
    avatar = group.avatar_url
    if group.avatar_ciphertext:
        avatar = f"/api/groups/{group.conversation_id}/avatar?v={group.updated_at.isoformat()}"
    return GroupSummary(id=group.conversation_id, name=group.name, avatar_url=avatar, member_count=count)


def history_rows(db: Session, member: ConversationMember, before: UUID | None, limit: int,
                 *, include_recalled: bool = False, include_events: bool = False, filters=None):
    group = db.get(Conversation, member.conversation_id).type == "group"
    query = (
        select(Message, User).join(User, User.id == Message.sender_id)
        .join(ConversationMember, ConversationMember.conversation_id == Message.conversation_id)
        .where(
            Message.conversation_id == member.conversation_id,
            ConversationMember.id == member.id, ConversationMember.left_at.is_(None),
            include_recalled or Message.deleted_at.is_(None), not_hidden(Message.id, member.user_id),
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit + 1)
    )
    if group:
        query = query.where(in_membership_period(Message.conversation_id, member.user_id, Message.created_at))
    if not include_events:
        query = query.where(~select(GroupActivity.message_id).where(GroupActivity.message_id == Message.id).exists())
    if filters:
        query = search_filters(query, filters)
    if before is not None:
        # A previously returned cursor stays valid when the anchor is subsequently recalled or hidden.
        anchor_query = select(Message).where(Message.id == before, Message.conversation_id == member.conversation_id)
        if group:
            anchor_query = anchor_query.where(in_membership_period(Message.conversation_id, member.user_id, Message.created_at))
        anchor = db.scalar(anchor_query)
        if anchor is None:
            raise HTTPException(status_code=404, detail="Message not found")
        query = query.where(tuple_(Message.created_at, Message.id) < (anchor.created_at, anchor.id))
    return db.execute(query).all()


def history_reply_previews(db: Session, member: ConversationMember, rows) -> dict[UUID, ReplyPreview]:
    targets = {message.reply_to_id for message, _ in rows if message.reply_to_id and message.deleted_at is None}
    if not targets:
        return {}
    query = (
        select(Message.id, Message.conversation_id, Message.content, User)
        .join(User, User.id == Message.sender_id)
        .where(Message.id.in_(targets))
    )
    authorized = db.execute(visible_message_query(query, member))
    keys = db.info['data_keys']
    return {
        identifier: ReplyPreview(id=identifier, sender=Person.model_validate(sender),
                                 content=open_message(keys, identifier, conversation, content)[:240])
        for identifier, conversation, content, sender in authorized
    }


def history(db: Session, member: ConversationMember, before: UUID | None, limit: int,
            *, include_recalled: bool = False, include_events: bool = False) -> MessagePage:
    rows = history_rows(db, member, before, limit, include_recalled=include_recalled, include_events=include_events)
    page = rows[:limit]
    info = message_metadata(db, [message.id for message, _ in page], member.user_id)
    reply_previews = history_reply_previews(db, member, page)
    return MessagePage(
        items=[message_response(db, message, user, member.user_id, metadata=info[message.id], reply_previews=reply_previews)
               for message, user in reversed(page)],
        next_before=rows[limit - 1][0].id if len(rows) > limit else None,
    )


def search_filters(query, fields):
    def utc(value):
        return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value

    if fields.sender:
        query = query.where(Message.sender_id == fields.sender)
    if fields.since:
        query = query.where(Message.created_at >= utc(fields.since))
    if fields.until:
        query = query.where(Message.created_at < utc(fields.until))
    return query


def search_messages(db: Session, viewer: UUID, fields, member=None) -> MessagePage:
    limit = 60
    if member is not None:
        rows = history_rows(db, member, fields.before, limit, filters=fields)
    else:
        query = select(Message, User).join(User, User.id == Message.sender_id).join(
            Conversation, Conversation.id == Message.conversation_id,
        ).join(ConversationMember, ConversationMember.conversation_id == Conversation.id).where(
            ConversationMember.user_id == viewer, ConversationMember.left_at.is_(None), Message.deleted_at.is_(None),
            not_hidden(Message.id, viewer), ~select(GroupActivity.message_id).where(GroupActivity.message_id == Message.id).exists(),
            or_(Conversation.type == 'direct', in_membership_period(Message.conversation_id, viewer, Message.created_at)),
        )
        if fields.before:
            anchor = db.get(Message, fields.before)
            if anchor is None:
                raise HTTPException(404, 'Message not found')
            current = require_member(db, anchor.conversation_id, viewer)
            if not visible_message(db, current, anchor.id, include_recalled=True):
                raise HTTPException(404, 'Message not found')
            query = query.where(or_(Message.created_at < anchor.created_at,
                                    (Message.created_at == anchor.created_at) & (Message.id < anchor.id)))
        rows = db.execute(search_filters(query, fields).order_by(Message.created_at.desc(), Message.id.desc())
                          .limit(limit + 1)).all()
    matched = [(message, user) for message, user in rows[:limit] if messaging.matches(db, message, viewer, fields)]
    info = message_metadata(db, [message.id for message, _ in matched], viewer)
    return MessagePage(
        items=[message_response(db, message, user, viewer, metadata=info[message.id], member=member)
               for message, user in matched],
        next_before=rows[limit - 1][0].id if len(rows) > limit else None,
    )


def advance_conversation(conversation: Conversation, now: datetime) -> datetime:
    # Keep messages and membership changes ordered when the wall clock moves backwards.
    updated = max(now, conversation.updated_at + timedelta(microseconds=1))
    conversation.updated_at = updated
    return updated


def send_message(
    db: Session, conversation_id: UUID, actor: User, fields: NewMessage,
) -> tuple[MessageResponse, bool]:
    message, created = write_message(db, conversation_id, actor.id, fields.content, fields.client_id, reply_to_id=fields.reply_to_id)
    return message_response(db, message, actor), created


def write_message(
    db: Session, conversation_id: UUID, actor_id: UUID, content: str,
    client_id: UUID | None, *, with_files: bool = False, reply_to_id: UUID | None = None,
    forwarded: bool = False,
) -> tuple[Message, bool]:
    existing = previous_message(db, conversation_id, actor_id, content, client_id, with_files=with_files,
                                reply_to_id=reply_to_id, forwarded=forwarded)
    if existing is not None:
        return existing, False
    conversation = db.get(Conversation, conversation_id)
    if reply_to_id is not None:
        ordinary_message(db, require_visible(db, require_member(db, conversation_id, actor_id), reply_to_id))
    now = utc_now()
    recent = db.scalar(select(func.count()).select_from(Message).where(
        Message.sender_id == actor_id, Message.created_at > now - SEND_WINDOW,
        ~select(GroupActivity.message_id).where(GroupActivity.message_id == Message.id).exists(),
    ))
    if recent >= SEND_LIMIT:
        raise HTTPException(status_code=429, detail="Too many messages", headers={"Retry-After": "10"})
    identifier = uuid4()
    message = Message(
        id=identifier, conversation_id=conversation_id, sender_id=actor_id, client_id=client_id,
        content=seal_message(db.info['data_keys'], identifier, conversation_id, content),
        created_at=advance_conversation(conversation, now),
        reply_to_id=reply_to_id, forwarded_at=now if forwarded else None,
    )
    db.add(message)
    db.flush()
    if not forwarded:
        messaging.mentions(db, message, content)
    return message, True


def previous_message(
    db: Session, conversation_id: UUID, actor_id: UUID, content: str,
    client_id: UUID | None, *, with_files: bool, reply_to_id: UUID | None = None, forwarded: bool = False,
) -> Message | None:
    member = require_member(db, conversation_id, actor_id)
    if client_id is None:
        return None
    existing = db.scalar(select(Message).where(Message.sender_id == actor_id, Message.client_id == client_id))
    if existing is not None:
        if (
            existing.conversation_id != conversation_id or existing.deleted_at is not None
            or visible_message(db, member, existing.id) is None
            or existing.reply_to_id != reply_to_id or bool(existing.forwarded_at) != forwarded
            or open_message(db.info['data_keys'], existing.id, conversation_id, existing.content) != content
            or bool(existing.attachments) != with_files
        ):
            raise HTTPException(status_code=409, detail="Message key already used")
    return existing


def mark_read(db: Session, member: ConversationMember, message_id: UUID) -> bool:
    message = require_visible(db, member, message_id)
    if member.last_read_at is not None and member.last_read_at >= message.created_at:
        return False
    member.last_read_at = message.created_at
    return True


def require_author(message: Message, actor: User) -> None:
    # System activity has an actor for attribution, without granting message author actions.
    if message.sender_id != actor.id:
        raise HTTPException(status_code=403, detail="Only the sender may change this message")


def hide_message(db: Session, member: ConversationMember, message_id: UUID) -> bool:
    if db.get(HiddenMessage, (member.user_id, message_id)) is not None:
        return False
    ordinary_message(db, require_visible(db, member, message_id))
    db.add(HiddenMessage(user_id=member.user_id, message_id=message_id))
    return True
