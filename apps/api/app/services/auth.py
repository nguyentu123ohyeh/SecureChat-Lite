import logging
import secrets
from collections import Counter
from collections.abc import Callable
from datetime import timedelta
from threading import Lock
from time import monotonic
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session as DatabaseSession

from app.core.security import hash_session_token, verify_password
from app.db.account_lock import lock_account_writes
from app.db.base import utc_now
from app.models.account import Session, User
from app.schemas.auth import LoginRequest, normalize_username
from app.services.login_throttle import LoginAttempt, refund_success
from app.services import mfa


class AuthTelemetry:
    """Log outcome counts without request, account or session data."""

    def __init__(self):
        self._counts: Counter[str] = Counter()
        self._lock = Lock()
        self._next_log = monotonic() + 60

    def record(self, outcome: str) -> None:
        with self._lock:
            self._counts[outcome] += 1
            if monotonic() >= self._next_log:
                self._emit()

    def flush(self) -> None:
        with self._lock:
            self._emit()

    def _emit(self) -> None:
        if self._counts:
            logging.getLogger("uvicorn.error").info("SecureChat authentication outcomes %s", dict(sorted(self._counts.items())))
            self._counts.clear()
        self._next_log = monotonic() + 60


def authenticate(db: DatabaseSession, credentials: LoginRequest) -> User | None:
    username = normalize_username(credentials.username)
    user = db.scalar(select(User).where(User.username == username))
    if not verify_password(credentials.password.get_secret_value(), user.password_hash if user else None):
        return None
    return user if user and user.is_active else None


def create_session(db: DatabaseSession, user: User, lifetime: timedelta, *, browser: str = '',
                   mode: str | None = None, trusted: bool = False) -> str:
    token = secrets.token_urlsafe(32)
    session = Session(user_id=user.id, token_hash=hash_session_token(token), expires_at=utc_now() + lifetime)
    if trusted:
        session.trusted_at = utc_now()
    if mode:
        session.device_mode = mode
        session.device_platform = next((name for signature, name in (
            ('iPhone', 'iOS'), ('iPad', 'iPadOS'), ('Android', 'Android'), ('Windows', 'Windows'),
            ('Macintosh', 'macOS'), ('Linux', 'Linux')) if signature in browser), None)
        session.device_browser = next((name for signature, name in (
            ('Edg', 'Edge'), ('Firefox', 'Firefox'), ('FxiOS', 'Firefox'), ('CriOS', 'Chrome'), ('Chrome', 'Chrome'),
            ('Safari', 'Safari')) if signature in browser), None)
    db.add(session)
    return token


def start_session(
    db: DatabaseSession, credentials: LoginRequest, lifetime: timedelta, old_token: str | None, attempt: LoginAttempt,
    commit_access_change: Callable[[DatabaseSession], None],
    browser: str = '',
    challenge_seconds: int = 180,
) -> tuple[User, str] | mfa.ChallengeIssued | None:
    user = authenticate(db, credentials)
    if user is None:
        return None

    user_id, password_hash = user.id, user.password_hash
    db.rollback()
    lock_account_writes(db)
    user = db.get(User, user_id)
    if (
        user is None
        or not user.is_active
        or user.password_hash != password_hash
        or user.username != normalize_username(credentials.username)
    ):
        return None

    challenge, trusted = mfa.issue(db, user, credentials, challenge_seconds, old_token)
    revoke_session(db, old_token)
    token = None if challenge else create_session(db, user, lifetime, browser=browser, mode=credentials.device_mode, trusted=trusted)
    refund_success(db, attempt)
    if old_token:
        commit_access_change(db)
    else:
        db.commit()
    return challenge if challenge else (user, token)


def session_user(db: DatabaseSession, token: str | None) -> User | None:
    if not token:
        return None
    return db.scalar(
        select(User)
        .join(Session)
        .where(
            Session.token_hash == hash_session_token(token),
            Session.revoked_at.is_(None),
            Session.expires_at > utc_now(),
            User.is_active.is_(True),
        )
    )


def revoke_session(db: DatabaseSession, token: str | None) -> None:
    if token:
        db.execute(
            update(Session)
            .where(Session.token_hash == hash_session_token(token), Session.revoked_at.is_(None))
            .values(revoked_at=utc_now())
        )


def revoke_user_sessions(db: DatabaseSession, user_id: UUID) -> None:
    db.execute(
        update(Session)
        .where(Session.user_id == user_id, Session.revoked_at.is_(None))
        .values(revoked_at=utc_now())
    )
