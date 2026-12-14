from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from math import ceil

from fastapi import HTTPException
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.account_lock import lock_account_writes
from app.db.base import utc_now
from app.models.account import LoginWindow
from app.schemas.auth import normalize_username


@dataclass(frozen=True)
class LoginAttempt:
    account_key: str
    expires_at: datetime


def throttled(seconds: int) -> HTTPException:
    return HTTPException(
        status_code=429, detail="Too many login attempts", headers={"Retry-After": str(max(1, seconds))},
    )


def reserve_login(db: Session, settings: Settings, username: str, source: str) -> LoginAttempt:
    """Reserve both counters before starting password verification, including across workers."""
    lock_account_writes(db)
    now = utc_now()
    db.execute(delete(LoginWindow).where(LoginWindow.expires_at <= now))
    keys = [
        (sha256(f"account:{normalize_username(username)}".encode()).hexdigest(), settings.login_account_attempts),
        (sha256(f"source:{source}".encode()).hexdigest(), settings.login_source_attempts),
    ]
    counters = []
    waits = []
    for key, limit in keys:
        counter = db.get(LoginWindow, key)
        if counter is None:
            counter = LoginWindow(key=key, attempts=0, expires_at=now + timedelta(seconds=settings.login_window_seconds))
        if counter.attempts >= limit:
            waits.append(ceil((counter.expires_at - now).total_seconds()))
        counters.append(counter)
    if waits:
        db.rollback()
        raise throttled(max(waits))
    for counter in counters:
        counter.attempts += 1
        db.add(counter)
    account = counters[0]
    attempt = LoginAttempt(account.key, account.expires_at)
    db.commit()
    return attempt


def refund_success(db: Session, attempt: LoginAttempt) -> None:
    # Release only this attempt in the original window, leaving concurrent failures counted.
    db.execute(update(LoginWindow).where(
        LoginWindow.key == attempt.account_key, LoginWindow.expires_at == attempt.expires_at, LoginWindow.attempts > 0,
    ).values(attempts=LoginWindow.attempts - 1))
