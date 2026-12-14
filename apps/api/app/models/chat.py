from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, utc_now
from app.models.attachment import Attachment


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint(
            "(type = 'direct' AND first_user_id IS NOT NULL AND second_user_id IS NOT NULL "
            "AND first_user_id < second_user_id) OR "
            "(type = 'group' AND first_user_id IS NULL AND second_user_id IS NULL)",
            name="type_pair",
        ),
        UniqueConstraint("first_user_id", "second_user_id", name="uq_conversations_direct_pair"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    type: Mapped[str] = mapped_column(String(16), default="direct")
    first_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    second_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class GroupInfo(Base):
    __tablename__ = "group_info"

    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("conversations.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    avatar_url: Mapped[str | None] = mapped_column(String(2048))
    avatar_ciphertext: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class ConversationMember(Base):
    __tablename__ = "conversation_members"
    __table_args__ = (
        CheckConstraint("role IN ('owner', 'admin', 'member')", name="role"),
        CheckConstraint("left_at IS NULL OR left_at > joined_at", name="period"),
        Index("ix_conversation_members_visibility", "user_id", "conversation_id", "joined_at"),
        Index(
            "uq_conversation_members_active_pair", "conversation_id", "user_id", unique=True,
            sqlite_where=text("left_at IS NULL"), postgresql_where=text("left_at IS NULL"),
        ),
        Index(
            "uq_conversation_members_active_owner", "conversation_id", unique=True,
            sqlite_where=text("left_at IS NULL AND role = 'owner'"),
            postgresql_where=text("left_at IS NULL AND role = 'owner'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("conversations.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(16), default="member", server_default="member")
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    left_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_read_at: Mapped[datetime | None] = mapped_column(DateTime)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        Index("ix_messages_history", "conversation_id", "created_at", "id"),
        Index("ix_messages_sender_time", "sender_id", "created_at"),
        UniqueConstraint("sender_id", "client_id", name="uq_messages_sender_client_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey("conversations.id"))
    sender_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    client_id: Mapped[UUID | None] = mapped_column(Uuid)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    edited_at: Mapped[datetime | None] = mapped_column(DateTime)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    reply_to_id: Mapped[UUID | None] = mapped_column(ForeignKey("messages.id"))
    forwarded_at: Mapped[datetime | None] = mapped_column(DateTime)
    attachments: Mapped[list[Attachment]] = relationship(
        lazy="selectin", order_by=Attachment.position, cascade="save-update, merge",
    )


class HiddenMessage(Base):
    __tablename__ = "hidden_messages"

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    message_id: Mapped[UUID] = mapped_column(ForeignKey("messages.id"), primary_key=True)
