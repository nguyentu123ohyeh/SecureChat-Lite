import re
import secrets
from dataclasses import dataclass, field
from datetime import UTC, timedelta
from uuid import UUID

from fastapi import HTTPException
from pyotp import TOTP
from sqlalchemy import select

from app.core.encryption import open_message
from app.core.security import hash_session_token
from app.db.base import utc_now
from app.models.account import LoginChallenge, LoginPolicy, RecoveryCode, Session

TOTP_CONTEXT = UUID(int=3)
CHALLENGE_COOKIE = 'securechat_challenge'
CHALLENGE_PATH = '/api/auth/challenge'
MAX_ATTEMPTS = 5


@dataclass
class ChallengeIssued:
    token: str = field(repr=False)
    user_id: UUID
    seconds: int


def current_trusted(db, user, cookie):
    if not cookie:
        return False
    return db.scalar(select(Session.id).where(Session.user_id == user.id, Session.token_hash == hash_session_token(cookie),
        Session.trusted_at.is_not(None), Session.revoked_at.is_(None), Session.expires_at > utc_now())) is not None


def issue(db, user, credentials, seconds, old_cookie):
    policy = db.get(LoginPolicy, user.id)
    if policy is None or policy.enabled_at is None or current_trusted(db, user, old_cookie):
        return None, bool(policy and policy.enabled_at)
    now = utc_now()
    existing = db.scalar(select(LoginChallenge).where(LoginChallenge.user_id == user.id))
    if existing is not None:
        if now - existing.issued_at < timedelta(seconds=30):
            raise HTTPException(429, 'Please wait before creating a new challenge', headers={'Retry-After': '30'})
        db.delete(existing)
        db.flush()
    token = secrets.token_urlsafe(32)
    db.add(LoginChallenge(user_id=user.id, token_hash=hash_session_token(token), issued_at=now,
                          expires_at=now + timedelta(seconds=seconds), credential_at=user.updated_at,
                          remember=credentials.remember_session, mode=credentials.device_mode, attempts=0, decision='pending'))
    return ChallengeIssued(token, user.id, seconds), False


def verify_totp(db, policy, raw):
    if not re.fullmatch(r'[0-9]{6}', raw):
        return False
    secret = open_message(db.info['data_keys'], policy.user_id, TOTP_CONTEXT, policy.secret_ciphertext)
    now = utc_now().replace(tzinfo=UTC)
    step = int(now.timestamp()) // 30
    if policy.last_step is not None and step <= policy.last_step:
        return False
    if not TOTP(secret).verify(raw, for_time=now):
        return False
    policy.last_step = step
    return True


def consume_recovery(db, policy, raw):
    if not re.fullmatch(r'[A-Za-z0-9_-]{24}', raw):
        return False
    code = db.get(RecoveryCode, hash_session_token(raw))
    if not code or code.user_id != policy.user_id:
        return False
    db.delete(code)
    return True
