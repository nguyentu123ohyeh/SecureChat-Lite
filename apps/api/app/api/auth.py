from datetime import timedelta
from hmac import digest
import secrets
from threading import BoundedSemaphore
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pyotp import random_base32
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import COOKIE_NAME, COOKIE_PATH, hash_password, hash_session_token, verify_password
from app.core.encryption import seal_message
from app.db.account_lock import lock_account_writes
from app.db.base import utc_now
from app.db.session import get_db
from app.models.account import LoginChallenge, LoginPolicy, RecoveryCode, Session as LoginSession, User
from app.models.push import PushSubscription
from app.schemas.auth import ChangePassword, LoginRequest, UserResponse
from app.services.auth import create_session, revoke_session, revoke_user_sessions, session_user, start_session
from app.services.login_throttle import refund_success, reserve_login, throttled
from app.services import mfa

router = APIRouter(prefix="/auth", tags=["auth"])
Db = Annotated[Session, Depends(get_db)]
LOGIN_VERIFICATIONS = BoundedSemaphore(4)
IDLE_WINDOW = timedelta(minutes=20)


@router.get('/draft-key')
def draft_key(request: Request, response: Response, db: Db):
    token = request.cookies.get(COOKIE_NAME)
    if token is None or session_user(db, token) is None:
        raise HTTPException(401, 'Authentication required')
    response.headers['Cache-Control'] = 'no-store'
    return {'key': digest(token.encode('ascii'), b'securechat-lite:draft:v1', 'sha256').hex()}


@router.get('/draft-scope')
def draft_scope(request: Request, response: Response, db: Db):
    token = request.cookies.get(COOKIE_NAME)
    if token is None or session_user(db, token) is None:
        raise HTTPException(401, 'Authentication required')
    response.headers['Cache-Control'] = 'no-store'
    return {'scope': digest(token.encode('ascii'), b'securechat-lite:draft:scope:v2', 'sha256').hex()}


def check_origin(request: Request) -> None:
    origins = request.headers.getlist("origin")
    allowed = request.app.state.settings.web_origins
    if origins:
        if len(origins) == 1 and origins[0] in allowed:
            return
    else:
        site = request.headers.get("sec-fetch-site")
        references = request.headers.getlist("referer")
        if site in (None, "same-origin"):
            if not references:
                return
            if len(references) == 1:
                try:
                    reference = urlsplit(references[0])
                    if f"{reference.scheme}://{reference.netloc}" in allowed:
                        return
                except ValueError:
                    pass
    raise HTTPException(status_code=403, detail="Origin not allowed")


@router.post("/login", response_model=UserResponse, dependencies=[Depends(check_origin)])
def login(credentials: LoginRequest, request: Request, response: Response, db: Db, tasks: BackgroundTasks):
    settings = request.app.state.settings
    telemetry = request.app.state.auth_telemetry
    lifetime = timedelta(hours=settings.session_hours)
    if settings.secure_cookie:
        lifetime = min(lifetime, IDLE_WINDOW)
    if not LOGIN_VERIFICATIONS.acquire(blocking=False):
        telemetry.record("throttled")
        raise throttled(1)
    try:
        source = request.client.host if request.client else "unknown"
        attempt = reserve_login(db, settings, credentials.username, source)
        result = start_session(
            db, credentials, lifetime, request.cookies.get(COOKIE_NAME), attempt,
            request.app.state.chat_hub.commit_access_change,
            request.headers.get('user-agent', ''),
            settings.device_challenge_seconds,
        )
    except HTTPException as error:
        if error.status_code == 429:
            telemetry.record("throttled")
        raise
    finally:
        LOGIN_VERIFICATIONS.release()
    if result is None:
        telemetry.record("denied")
        raise HTTPException(status_code=401, detail="Invalid username or password")
    if isinstance(result, mfa.ChallengeIssued):
        tasks.add_task(request.app.state.chat_hub.notify_login_request, result.user_id)
        challenge = JSONResponse({'challenge': True, 'expires_in': result.seconds}, status_code=202, background=tasks)
        challenge.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, httponly=True, secure=settings.secure_cookie, samesite='lax')
        challenge.set_cookie(mfa.CHALLENGE_COOKIE, result.token, path=mfa.CHALLENGE_PATH, max_age=result.seconds,
                             httponly=True, secure=settings.secure_cookie, samesite='strict')
        return challenge
    telemetry.record("accepted")
    user, token = result
    session_cookie(response, settings, token, credentials.remember_session)
    return user


@router.post('/activity', status_code=204, dependencies=[Depends(check_origin)])
def record_activity(request: Request, db: Db) -> None:
    token = request.cookies.get(COOKIE_NAME)
    if session_user(db, token) is None:
        raise HTTPException(401, 'Authentication required')
    settings = request.app.state.settings
    if not settings.secure_cookie:
        return
    db.rollback()
    lock_account_writes(db)
    session = db.scalar(select(LoginSession).where(LoginSession.token_hash == hash_session_token(token)))
    now = utc_now()
    if session is None or session.revoked_at is not None or session.expires_at <= now or session_user(db, token) is None:
        raise HTTPException(401, 'Authentication required')
    deadline = min(now + IDLE_WINDOW, session.created_at + timedelta(hours=settings.session_hours))
    activity_changed = session.device_mode is not None and (
        session.last_activity_at is None or now - session.last_activity_at >= timedelta(seconds=30))
    if activity_changed:
        session.last_activity_at = now
    deadline_changed = deadline - session.expires_at >= timedelta(seconds=30)
    if deadline_changed:
        session.expires_at = deadline
    if activity_changed or deadline_changed:
        db.commit()


class SessionName(BaseModel):
    model_config = ConfigDict(extra='forbid')
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class ConfirmPassword(BaseModel):
    model_config = ConfigDict(extra='forbid')
    password: Annotated[SecretStr, Field(min_length=1, max_length=1024)]


@router.post('/confirm-password', status_code=204, dependencies=[Depends(check_origin)])
def confirm_password(request: Request, db: Db, fields: ConfirmPassword) -> None:
    confirm_current_password(request, db, fields.password.get_secret_value())
    db.commit()


def confirm_current_password(request, db, password):
    state = request.app.state
    token = request.cookies.get(COOKIE_NAME)
    user = session_user(db, token)
    if user is None:
        raise HTTPException(401, 'Authentication required')
    user_id, username, password_hash = user.id, user.username, user.password_hash
    db.rollback()
    if not LOGIN_VERIFICATIONS.acquire(blocking=False):
        raise throttled(1)
    try:
        attempt = reserve_login(db, state.settings, username, request.client.host if request.client else 'unknown')
        if not verify_password(password, password_hash):
            raise HTTPException(403, 'Current password is invalid')
    finally:
        LOGIN_VERIFICATIONS.release()
    lock_account_writes(db)
    user = session_user(db, token)
    if user is None or user.id != user_id or user.password_hash != password_hash:
        raise HTTPException(401, 'Authentication required')
    refund_success(db, attempt)
    return user


def session_cookie(response, settings, token, remember):
    response.set_cookie(COOKIE_NAME, token, path=COOKIE_PATH, httponly=True, secure=settings.secure_cookie,
                        samesite='lax', max_age=settings.session_hours * 3600 if remember else None)


class FactorInput(BaseModel):
    model_config = ConfigDict(extra='forbid')
    code: Annotated[SecretStr, Field(max_length=64)] = SecretStr('')


class DisableFactor(ConfirmPassword):
    code: Annotated[SecretStr, Field(min_length=1, max_length=64)]


@router.get('/verification')
def verification_state(request: Request, db: Db):
    current = own_session(request, db)
    policy = db.get(LoginPolicy, current.user_id)
    return {'enabled': bool(policy and policy.enabled_at), 'trusted': current.trusted_at is not None}


@router.post('/verification/setup', dependencies=[Depends(check_origin)])
def start_verification(request: Request, db: Db, fields: ConfirmPassword):
    user = confirm_current_password(request, db, fields.password.get_secret_value())
    policy = db.get(LoginPolicy, user.id)
    if policy and policy.enabled_at:
        raise HTTPException(409, 'Verification already enabled')
    secret = random_base32()
    encrypted = seal_message(db.info['data_keys'], user.id, mfa.TOTP_CONTEXT, secret)
    if policy:
        policy.secret_ciphertext, policy.issued_at, policy.attempts = encrypted, utc_now(), 0
    else:
        db.add(LoginPolicy(user_id=user.id, secret_ciphertext=encrypted, issued_at=utc_now(), attempts=0))
    db.commit()
    return {'secret': secret}


@router.post('/verification/enable', dependencies=[Depends(check_origin)])
def enable_verification(request: Request, db: Db, fields: FactorInput):
    current = own_session(request, db, writing=True)
    policy = db.get(LoginPolicy, current.user_id)
    if not policy or policy.enabled_at or utc_now() - policy.issued_at > timedelta(minutes=10):
        raise HTTPException(409, 'Setup is no longer available')
    if policy.attempts >= mfa.MAX_ATTEMPTS:
        raise HTTPException(429, 'Start a new setup')
    if not mfa.verify_totp(db, policy, fields.code.get_secret_value()):
        policy.attempts += 1
        db.commit()
        raise HTTPException(403, 'Invalid verification code')
    now = utc_now()
    policy.enabled_at = current.trusted_at = now
    policy.attempts = 0
    codes = [secrets.token_urlsafe(18) for _ in range(8)]
    db.add_all(RecoveryCode(code_hash=hash_session_token(code), user_id=current.user_id) for code in codes)
    db.commit()
    return {'recovery_codes': codes}


@router.post('/verification/disable', status_code=204, dependencies=[Depends(check_origin)])
def disable_verification(request: Request, db: Db, fields: DisableFactor) -> None:
    user = confirm_current_password(request, db, fields.password.get_secret_value())
    policy = db.get(LoginPolicy, user.id)
    if not policy or policy.enabled_at is None:
        return
    if policy.attempts >= mfa.MAX_ATTEMPTS and utc_now() - policy.issued_at < timedelta(minutes=5):
        raise HTTPException(429, 'Please wait before retrying')
    if utc_now() - policy.issued_at >= timedelta(minutes=5):
        policy.attempts = 0
    if not (mfa.verify_totp(db, policy, fields.code.get_secret_value())
            or mfa.consume_recovery(db, policy, fields.code.get_secret_value())):
        policy.attempts += 1
        if policy.attempts == 1:
            policy.issued_at = utc_now()
        db.commit()
        raise HTTPException(403, 'Invalid verification code')
    db.delete(policy)
    for current in db.scalars(select(LoginSession).where(LoginSession.user_id == user.id, LoginSession.trusted_at.is_not(None))):
        current.trusted_at = None
    db.commit()


@router.get('/verification/requests')
def pending_verifications(request: Request, db: Db):
    current = own_session(request, db)
    if current.trusted_at is None:
        return []
    pending = db.scalar(select(LoginChallenge).where(LoginChallenge.user_id == current.user_id,
        LoginChallenge.expires_at > utc_now(), LoginChallenge.decision == 'pending'))
    return [{'id': pending.id, 'mode': pending.mode, 'expires_at': pending.expires_at.isoformat() + 'Z'}] if pending else []


class LoginDecision(BaseModel):
    model_config = ConfigDict(extra='forbid')
    approve: bool


@router.post('/verification/requests/{challenge_id}', status_code=204, dependencies=[Depends(check_origin)])
def decide_login(request: Request, db: Db, challenge_id: UUID, fields: LoginDecision) -> None:
    current = own_session(request, db, writing=True)
    item = db.get(LoginChallenge, challenge_id)
    if (current.trusted_at is None or not item or item.user_id != current.user_id
            or item.expires_at <= utc_now() or item.decision != 'pending' or item.attempts >= mfa.MAX_ATTEMPTS):
        raise HTTPException(404, 'Login request unavailable')
    item.decision = 'approved' if fields.approve else 'denied'
    db.commit()


@router.post('/challenge', response_model=UserResponse, dependencies=[Depends(check_origin)])
def complete_challenge(request: Request, response: Response, db: Db, fields: FactorInput):
    verifier = request.cookies.get(mfa.CHALLENGE_COOKIE)
    if not verifier:
        raise HTTPException(401, 'Login request unavailable')
    lock_account_writes(db)
    item = db.scalar(select(LoginChallenge).where(LoginChallenge.token_hash == hash_session_token(verifier)))
    if not item or item.expires_at <= utc_now() or item.decision == 'denied':
        raise HTTPException(410, 'Login request unavailable')
    if item.attempts >= mfa.MAX_ATTEMPTS:
        raise HTTPException(429, 'Verification attempts exceeded')
    user = db.get(User, item.user_id)
    policy = db.get(LoginPolicy, item.user_id)
    if not user or not user.is_active or user.updated_at != item.credential_at or not policy or not policy.enabled_at:
        raise HTTPException(410, 'Login request unavailable')
    code = fields.code.get_secret_value()
    if item.decision != 'approved':
        if not code:
            raise HTTPException(409, 'Waiting for approval')
        if not (mfa.verify_totp(db, policy, code) or mfa.consume_recovery(db, policy, code)):
            item.attempts += 1
            db.commit()
            raise HTTPException(403, 'Invalid verification code')
    settings = request.app.state.settings
    duration = timedelta(hours=settings.session_hours)
    if settings.secure_cookie:
        duration = min(duration, IDLE_WINDOW)
    token = create_session(db, user, duration, browser=request.headers.get('user-agent', ''),
                           mode=item.mode, trusted=True)
    remember = item.remember
    db.delete(item)
    db.commit()
    session_cookie(response, settings, token, remember)
    response.delete_cookie(mfa.CHALLENGE_COOKIE, path=mfa.CHALLENGE_PATH, httponly=True,
                           secure=settings.secure_cookie, samesite='strict')
    return user


def own_session(request: Request, db: Db, writing: bool = False) -> LoginSession:
    if writing:
        lock_account_writes(db)
    token = request.cookies.get(COOKIE_NAME)
    user = session_user(db, token)
    if user is None or token is None:
        raise HTTPException(401, 'Authentication required')
    current = db.scalar(select(LoginSession).where(LoginSession.token_hash == hash_session_token(token)))
    if current is None:
        raise HTTPException(401, 'Authentication required')
    return current


@router.get('/devices')
def list_devices(request: Request, db: Db):
    current = own_session(request, db)
    devices = db.scalars(select(LoginSession).where(
        LoginSession.user_id == current.user_id, LoginSession.revoked_at.is_(None),
        LoginSession.expires_at > utc_now(),
    ).order_by(LoginSession.created_at.desc())).all()
    return [{'id': item.id, 'current': item.id == current.id, 'label': item.device_label,
             'platform': item.device_platform, 'browser': item.device_browser, 'mode': item.device_mode,
             'started_at': item.created_at.isoformat() + 'Z',
             'active_at': (item.last_activity_at or item.created_at).isoformat() + 'Z',
             'trusted': item.trusted_at is not None} for item in devices]


def active_devices(db, current):
    return select(LoginSession).where(LoginSession.user_id == current.user_id,
                                      LoginSession.revoked_at.is_(None), LoginSession.expires_at > utc_now())


@router.patch('/devices/{device_id}', status_code=204, dependencies=[Depends(check_origin)])
def rename_device(request: Request, db: Db, device_id: UUID, fields: SessionName) -> None:
    current = own_session(request, db, writing=True)
    item = db.scalar(active_devices(db, current).where(LoginSession.id == device_id))
    if item is None:
        raise HTTPException(404, 'Device not found')
    item.device_label = fields.label
    db.commit()


@router.delete('/devices/{device_id}/trust', status_code=204, dependencies=[Depends(check_origin)])
def revoke_trust(request: Request, db: Db, device_id: UUID) -> None:
    current = own_session(request, db, writing=True)
    item = db.scalar(active_devices(db, current).where(LoginSession.id == device_id))
    if item is None:
        raise HTTPException(404, 'Device not found')
    item.trusted_at = None
    db.commit()


def revoke_devices(request: Request, db, devices):
    for item in devices:
        item.revoked_at = utc_now()
    db.execute(delete(PushSubscription).where(PushSubscription.session_id.in_([item.id for item in devices])))
    request.app.state.chat_hub.commit_access_change(db)


@router.delete('/devices/others', status_code=204, dependencies=[Depends(check_origin)])
def revoke_other_devices(request: Request, db: Db) -> None:
    current = own_session(request, db, writing=True)
    items = db.scalars(active_devices(db, current).where(LoginSession.id != current.id)).all()
    revoke_devices(request, db, items)


@router.delete('/devices/{device_id}', status_code=204, dependencies=[Depends(check_origin)])
def revoke_device(request: Request, db: Db, device_id: UUID) -> None:
    current = own_session(request, db, writing=True)
    if device_id == current.id:
        raise HTTPException(409, 'Use logout for the current device')
    item = db.scalar(active_devices(db, current).where(LoginSession.id == device_id))
    if item is None:
        raise HTTPException(404, 'Device not found')
    revoke_devices(request, db, [item])


@router.post("/logout", status_code=204, dependencies=[Depends(check_origin)])
def logout(request: Request, response: Response, db: Db) -> None:
    revoke_session(db, request.cookies.get(COOKIE_NAME))
    request.app.state.chat_hub.commit_access_change(db)
    request.app.state.auth_telemetry.record("logout")
    response.delete_cookie(
        COOKIE_NAME, path=COOKIE_PATH, httponly=True,
        secure=request.app.state.settings.secure_cookie, samesite="lax",
    )


@router.post('/password', status_code=204, dependencies=[Depends(check_origin)])
def change_password(fields: ChangePassword, request: Request, response: Response, db: Db) -> None:
    state = request.app.state
    token = request.cookies.get(COOKIE_NAME)
    user = session_user(db, token)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    new = fields.new_password.get_secret_value()
    current = fields.current_password.get_secret_value()
    if not new.strip() or new == current:
        raise HTTPException(status_code=422, detail="A different password is required")
    user_id, username, password_hash = user.id, user.username, user.password_hash
    db.rollback()
    if not LOGIN_VERIFICATIONS.acquire(blocking=False):
        raise throttled(1)
    try:
        attempt = reserve_login(db, state.settings, username, request.client.host if request.client else "unknown")
        if not verify_password(current, password_hash):
            raise HTTPException(status_code=403, detail="Current password is invalid")
        replacement = hash_password(new)
    finally:
        LOGIN_VERIFICATIONS.release()
    lock_account_writes(db)
    user = session_user(db, token)
    if user is None or user.id != user_id or user.password_hash != password_hash:
        raise HTTPException(status_code=401, detail="Authentication required")
    user.password_hash = replacement
    user.updated_at = utc_now()
    revoke_user_sessions(db, user_id)
    refund_success(db, attempt)
    state.chat_hub.commit_access_change(db)
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH, httponly=True, secure=state.settings.secure_cookie, samesite='lax')


@router.get("/me", response_model=UserResponse)
def me(request: Request, db: Db):
    user = session_user(db, request.cookies.get(COOKIE_NAME))
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user
