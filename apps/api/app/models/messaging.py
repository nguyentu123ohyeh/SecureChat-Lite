from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class GroupActivity(Base):
    __tablename__ = 'group_activity'

    message_id: Mapped[UUID] = mapped_column(ForeignKey('messages.id'), primary_key=True)
    kind: Mapped[str] = mapped_column(String(24))


class Mention(Base):
    __tablename__ = 'message_mentions'
    __table_args__ = (Index('ix_message_mentions_user_message', 'user_id', 'message_id'),)

    message_id: Mapped[UUID] = mapped_column(ForeignKey('messages.id'), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey('users.id'), primary_key=True)
    label: Mapped[str] = mapped_column(String(64))


class PinnedMessage(Base):
    __tablename__ = 'pinned_messages'

    message_id: Mapped[UUID] = mapped_column(ForeignKey('messages.id'), primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey('conversations.id'), index=True)
    pinned_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class ConversationPreference(Base):
    __tablename__ = 'conversation_preferences'

    user_id: Mapped[UUID] = mapped_column(ForeignKey('users.id'), primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey('conversations.id'), primary_key=True)
    pinned_at: Mapped[datetime | None] = mapped_column(DateTime)
    archived: Mapped[bool] = mapped_column(default=False)
    muted: Mapped[bool] = mapped_column(default=False)
    muted_until: Mapped[datetime | None] = mapped_column(DateTime)
    unread: Mapped[bool] = mapped_column(default=False)
    share_presence: Mapped[bool] = mapped_column(default=False)

    @property
    def notifications_muted(self) -> bool:
        return self.muted and (self.muted_until is None or self.muted_until > utc_now())


class SavedConversation(Base):
    __tablename__ = 'saved_conversations'

    user_id: Mapped[UUID] = mapped_column(ForeignKey('users.id'), primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey('conversations.id'), unique=True)


class NotificationPreference(Base):
    __tablename__ = 'notification_preferences'

    user_id: Mapped[UUID] = mapped_column(ForeignKey('users.id'), primary_key=True)
    preview: Mapped[str] = mapped_column(String(12))
