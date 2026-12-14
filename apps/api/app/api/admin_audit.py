import logging
from threading import Lock
from time import monotonic
from uuid import UUID

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from app.core.security import COOKIE_NAME
from app.models.audit import AdminAuditEvent
from app.services.auth import session_user

logger = logging.getLogger(__name__)


class AnonymousAuditBudget:
    def __init__(self):
        self._lock = Lock()
        self._next_sample: dict[str, float] = {}

    def allow(self, action: str) -> bool:
        with self._lock:
            now = monotonic()
            if now < self._next_sample.get(action, 0):
                return False
            self._next_sample[action] = now + 60
            return True


def save_audit(db: Session, request: Request, status_code: int, *, changes_access: bool = False) -> None:
    db.add(AdminAuditEvent(
        actor_id=getattr(request.state, "audit_actor_id", None),
        action=request.state.audit_action,
        target_user_id=request.state.audit_target,
        succeeded=200 <= status_code < 300,
        status_code=status_code,
    ))
    if changes_access:
        request.app.state.chat_hub.commit_access_change(db)
    else:
        db.commit()


def audit_failure(request: Request, status_code: int) -> None:
    try:
        # The request dependency can still own a write lock when the route raises.
        transaction = getattr(request.state, "audit_transaction", None)
        if transaction is not None:
            transaction.rollback()
        with request.app.state.session_factory() as db:
            if not hasattr(request.state, "audit_actor_id"):
                actor = session_user(db, request.cookies.get(COOKIE_NAME))
                request.state.audit_actor_id = actor.id if actor else None
            if request.state.audit_actor_id is None and not request.app.state.anonymous_audit.allow(request.state.audit_action):
                return
            save_audit(db, request, status_code)
    except SQLAlchemyError:
        logger.error(
            "Admin audit unavailable action=%s actor_id=%s target_id=%s status=%s",
            request.state.audit_action,
            getattr(request.state, "audit_actor_id", None),
            request.state.audit_target,
            status_code,
        )


class AuditedAdminRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def audited(request: Request):
            request.state.audit_action = self.name
            try:
                request.state.audit_target = UUID(request.path_params.get("user_id", ""))
            except ValueError:
                request.state.audit_target = None
            try:
                return await handle(request)
            except (HTTPException, RequestValidationError) as error:
                status_code = error.status_code if isinstance(error, HTTPException) else 422
                await run_in_threadpool(audit_failure, request, status_code)
                raise
            except SQLAlchemyError:
                await run_in_threadpool(audit_failure, request, 503)
                raise HTTPException(status_code=503, detail="Database unavailable") from None
            except Exception:
                await run_in_threadpool(audit_failure, request, 500)
                raise

        return audited
