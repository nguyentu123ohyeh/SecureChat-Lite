from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, utc_now


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin', 'member')", name="role"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(16), default="member")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)
    bio: Mapped[str | None] = mapped_column(String(500))
    avatar_ciphertext: Mapped[str | None] = mapped_column(deferred=True)
    avatar_version: Mapped[UUID | None] = mapped_column(Uuid)

    @property
    def avatar_url(self) -> str | None:
        if self.avatar_version:
            return f'/api/profiles/{self.id}/avatar?v={self.avatar_version.hex}'
        return None


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    device_label: Mapped[str | None] = mapped_column(String(80))
    device_platform: Mapped[str | None] = mapped_column(String(30))
    device_browser: Mapped[str | None] = mapped_column(String(30))
    device_mode: Mapped[str | None] = mapped_column(String(12))
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime)
    trusted_at: Mapped[datetime | None] = mapped_column(DateTime)


class LoginPolicy(Base):
    __tablename__ = 'login_policies'

    user_id: Mapped[UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    secret_ciphertext: Mapped[str]
    issued_at: Mapped[datetime] = mapped_column(DateTime)
    enabled_at: Mapped[datetime | None] = mapped_column(DateTime)
    attempts: Mapped[int]
    last_step: Mapped[int | None]


class RecoveryCode(Base):
    __tablename__ = 'recovery_codes'

    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey('login_policies.user_id', ondelete='CASCADE'), index=True)


class LoginChallenge(Base):
    __tablename__ = 'login_challenges'

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey('login_policies.user_id', ondelete='CASCADE'), unique=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    credential_at: Mapped[datetime] = mapped_column(DateTime)
    remember: Mapped[bool]
    mode: Mapped[str | None] = mapped_column(String(12))
    attempts: Mapped[int]
    decision: Mapped[str] = mapped_column(String(12))


class AdminBootstrapLock(Base):
    __tablename__ = "admin_bootstrap_lock"
    __table_args__ = (CheckConstraint("id = 1", name="singleton"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)


class LoginWindow(Base):
    __tablename__ = "login_windows"
    __table_args__ = (CheckConstraint("attempts >= 0", name="nonnegative_attempts"),)

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    attempts: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
