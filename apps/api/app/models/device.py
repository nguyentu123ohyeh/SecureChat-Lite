from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, LargeBinary, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class EncryptionDevice(Base):
    __tablename__ = 'encryption_devices'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey('users.id'), index=True)
    signing_key: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)


class EncryptedEvent(Base):
    __tablename__ = 'encrypted_events'
    __table_args__ = (
        Index('ix_encrypted_events_conversation_sequence', 'conversation_id', 'sequence'),
        UniqueConstraint('conversation_id', 'device_id', 'client_id', name='uq_encrypted_events_device_client'),
        UniqueConstraint('conversation_id', 'ciphertext_sha256', name='uq_encrypted_events_ciphertext'),
        {'sqlite_autoincrement': True},
    )

    sequence: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(ForeignKey('conversations.id'))
    device_id: Mapped[UUID] = mapped_column(ForeignKey('encryption_devices.id'))
    client_id: Mapped[UUID] = mapped_column(Uuid)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    ciphertext_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
