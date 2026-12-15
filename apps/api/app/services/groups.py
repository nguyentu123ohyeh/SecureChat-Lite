from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.db.base import utc_now
from app.models.account import User
from app.models.chat import Conversation, ConversationMember, GroupInfo
from app.models.messaging import SavedConversation
from app.schemas.chat import GroupSummary, Person
from app.schemas.groups import GroupMemberResponse, GroupResponse, GroupRole, NewGroup, UpdateGroup
from app.services import chat


def list_groups(db: Session, actor_id: UUID) -> list[GroupSummary]:
    query = (
        select(GroupInfo, chat.active_member_count(GroupInfo.conversation_id))
        .join(ConversationMember, ConversationMember.conversation_id == GroupInfo.conversation_id)
        .join(Conversation, Conversation.id == GroupInfo.conversation_id)
        .where(ConversationMember.user_id == actor_id, ConversationMember.left_at.is_(None))
        .where(~select(SavedConversation.user_id).where(SavedConversation.conversation_id == GroupInfo.conversation_id).exists())
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    )
    return [chat.group_summary(info, count) for info, count in db.execute(query)]


def get_group(db: Session, group_id: UUID, actor_id: UUID) -> GroupResponse:
    group_access(db, group_id, actor_id)
    viewer = aliased(ConversationMember)
    creator = aliased(User)
    rows = db.execute(
        select(GroupInfo, viewer.role, viewer.id, creator, ConversationMember, User)
        .join(viewer, viewer.conversation_id == GroupInfo.conversation_id)
        .join(creator, creator.id == GroupInfo.created_by)
        .join(ConversationMember, ConversationMember.conversation_id == GroupInfo.conversation_id)
        .join(User, User.id == ConversationMember.user_id)
        .where(
            GroupInfo.conversation_id == group_id, viewer.user_id == actor_id,
            viewer.left_at.is_(None), ConversationMember.left_at.is_(None),
        )
        .order_by(ConversationMember.joined_at, User.username)
    ).all()
    if not rows:
        raise HTTPException(status_code=404, detail="Group not found")
    info, role, membership_id, author, _, _ = rows[0]
    return GroupResponse(
        **chat.group_summary(info, len(rows)).model_dump(),
        description=info.description, created_by=info.created_by, creator=Person.model_validate(author),
        created_at=info.created_at, updated_at=info.updated_at, my_role=role, membership_id=membership_id,
        members=[
            GroupMemberResponse(user=Person.model_validate(user), role=member.role, joined_at=member.joined_at)
            for _, _, _, _, member, user in rows
        ],
    )


def create_group(db: Session, actor_id: UUID, fields: NewGroup) -> UUID:
    invited = set(fields.member_ids) - {actor_id}
    if invited:
        active = set(db.scalars(select(User.id).where(User.id.in_(invited), User.is_active.is_(True))))
        if active != invited:
            raise HTTPException(status_code=404, detail="Account not found")
    now = utc_now()
    conversation = Conversation(type="group", created_at=now, updated_at=now)
    db.add(conversation)
    db.flush()
    group_id = conversation.id
    db.add(GroupInfo(
        conversation_id=group_id, name=fields.name, description=fields.description,
        avatar_url=str(fields.avatar_url) if fields.avatar_url else None,
        created_by=actor_id, created_at=now, updated_at=now,
    ))
    db.add(ConversationMember(conversation_id=group_id, user_id=actor_id, role="owner", joined_at=now))
    db.add_all(
        ConversationMember(conversation_id=group_id, user_id=user_id, joined_at=now) for user_id in invited
    )
    return group_id


def group_access(db: Session, group_id: UUID, actor_id: UUID) -> tuple[GroupInfo, ConversationMember]:
    private = db.scalar(select(SavedConversation.user_id).where(SavedConversation.conversation_id == group_id))
    info = db.get(GroupInfo, group_id) if private is None else None
    member = chat.membership(db, group_id, actor_id) if info else None
    if member is None:
        raise HTTPException(status_code=404, detail="Group not found")
    return info, member


def require_role(member: ConversationMember, *roles: GroupRole) -> None:
    if member.role not in roles:
        raise HTTPException(status_code=403, detail="Group permission required")


def update_group(db: Session, info: GroupInfo, fields: UpdateGroup) -> bool:
    changes = fields.model_dump(mode="json", exclude_unset=True)
    if all(getattr(info, key) == value for key, value in changes.items()) and not (
        'avatar_url' in changes and info.avatar_ciphertext
    ):
        return False
    for key, value in changes.items():
        setattr(info, key, value)
    if 'avatar_url' in changes:
        info.avatar_ciphertext = None
    info.updated_at = chat.advance_conversation(db.get(Conversation, info.conversation_id), utc_now())
    return True


def add_member(db: Session, group_id: UUID, user_id: UUID) -> bool:
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=404, detail="Account not found")
    if chat.membership(db, group_id, user_id):
        return False
    joined = chat.advance_conversation(db.get(Conversation, group_id), utc_now())
    last_read = db.scalar(select(func.max(ConversationMember.last_read_at)).where(
        ConversationMember.conversation_id == group_id, ConversationMember.user_id == user_id,
    ))
    db.add(ConversationMember(conversation_id=group_id, user_id=user_id, joined_at=joined, last_read_at=last_read))
    return True


def target_member(db: Session, group_id: UUID, user_id: UUID) -> ConversationMember:
    member = chat.membership(db, group_id, user_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Group member not found")
    return member


def end_membership(db: Session, target: ConversationMember) -> None:
    if target.role == "owner":
        raise HTTPException(status_code=409, detail="Transfer ownership first")
    target.left_at = chat.advance_conversation(db.get(Conversation, target.conversation_id), utc_now())


def change_role(db: Session, owner: ConversationMember, target: ConversationMember, role: GroupRole) -> bool:
    if target.role == role:
        return False
    if target.role == "owner":
        raise HTTPException(status_code=409, detail="Transfer ownership first")
    if role == "owner":
        user = db.get(User, target.user_id)
        if not user.is_active:
            raise HTTPException(status_code=404, detail="Account not found")
        owner.role = "admin"
        # Free the single-owner index before assigning its replacement, in the same transaction.
        db.flush()
    target.role = role
    return True
