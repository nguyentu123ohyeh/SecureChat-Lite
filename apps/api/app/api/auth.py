from datetime import timedelta
from hmac import digest
from threading import BoundedSemaphore
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import COOKIE_NAME, COOKIE_PATH, hash_password, hash_session_token, verify_password
from app.db.account_lock import lock_account_writes
from app.db.base import utc_now
from app.db.session import get_db
from app.models.account import Session as LoginSession
from app.schemas.auth import ChangePassword, LoginRequest, UserResponse
from app.services.auth import revoke_session, revoke_user_sessions, session_user, start_session
from app.services.login_throttle import refund_success, reserve_login, throttled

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
def login(credentials: LoginRequest, request: Request, response: Response, db: Db):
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
    telemetry.record("accepted")
    user, token = result
    response.set_cookie(
        COOKIE_NAME, token, path=COOKIE_PATH,
        httponly=True, secure=settings.secure_cookie, samesite="lax",
    )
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
    if deadline - session.expires_at >= timedelta(seconds=30):
        session.expires_at = deadline
        db.commit()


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
