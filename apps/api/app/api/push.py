from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import delete, select

from app.api.auth import Db
from app.api.chat import ChatUser, ChatWriter
from app.core.security import COOKIE_NAME, hash_session_token
from app.db.base import utc_now
from app.models.account import Session
from app.models.push import PushSubscription
from app.services.push import SubscriptionData, subscribe

router = APIRouter(prefix='/push', tags=['push'])


def current_session(request: Request, db: Db, user_id):
    return db.scalar(select(Session).where(
        Session.token_hash == hash_session_token(request.cookies[COOKIE_NAME]),
        Session.user_id == user_id, Session.revoked_at.is_(None), Session.expires_at > utc_now(),
    ))


@router.get('/settings')
def settings(request: Request, db: Db, actor: ChatUser):
    service = request.app.state.web_push
    if service is None:
        return {'public_key': None, 'enabled': False}
    session = current_session(request, db, actor.id)
    enabled = session is not None and db.scalar(select(PushSubscription.id).where(
        PushSubscription.session_id == session.id,
    ).limit(1)) is not None
    return {'public_key': service.public_key, 'enabled': enabled}


@router.post('/subscription', status_code=204)
def register(request: Request, db: Db, actor: ChatWriter, subscription: SubscriptionData) -> None:
    if request.app.state.web_push is None:
        raise HTTPException(503, 'Push unavailable')
    session = current_session(request, db, actor.id)
    if session is None:
        raise HTTPException(401, 'Authentication required')
    subscribe(db, session, subscription)


@router.delete('/subscription', status_code=204)
def unregister(request: Request, db: Db, actor: ChatWriter) -> None:
    session = current_session(request, db, actor.id)
    if session is not None:
        db.execute(delete(PushSubscription).where(PushSubscription.session_id == session.id))
        db.commit()
