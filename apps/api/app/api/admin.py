from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.admin_audit import AuditedAdminRoute, save_audit
from app.api.auth import Db, check_origin
from app.core.security import COOKIE_NAME
from app.db.account_lock import lock_account_writes
from app.models.account import User
from app.schemas.admin import AdminUser, CreateUser, PasswordInput, UpdateUser, UserList
from app.services import admin
from app.services.auth import revoke_user_sessions, session_user

router = APIRouter(prefix="/admin/users", tags=["admin"], route_class=AuditedAdminRoute)


def require_admin(request: Request, db: Db) -> User:
    request.state.audit_transaction = db
    actor = session_user(db, request.cookies.get(COOKIE_NAME))
    if actor is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    request.state.audit_actor_id = actor.id
    if actor.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return actor


def require_admin_write(request: Request, db: Db) -> None:
    require_admin(request, db)
    check_origin(request)
    db.rollback()
    lock_account_writes(db)
    require_admin(request, db)


admin_read = [Depends(require_admin)]
admin_write = [Depends(require_admin_write)]


@router.get("", response_model=UserList, dependencies=admin_read)
def list_users(
    request: Request,
    db: Db,
    search: Annotated[str, Query(max_length=100)] = "",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
):
    users, has_more = admin.list_users(db, search.strip(), offset, limit)
    save_audit(db, request, 200)
    return {"items": users, "has_more": has_more}


@router.post("", response_model=AdminUser, status_code=201, dependencies=admin_write)
def create_user(request: Request, db: Db, fields: CreateUser):
    existing_id = admin.find_username(db, fields.username)
    if existing_id is not None:
        request.state.audit_target = existing_id
        raise HTTPException(status_code=409, detail="Username already exists")
    user = admin.create_user(db, fields)
    request.state.audit_target = user.id
    save_audit(db, request, 201)
    return user


@router.get("/{user_id}", response_model=AdminUser, dependencies=admin_read)
def get_user(request: Request, db: Db, user_id: UUID):
    user = admin.get_user(db, user_id)
    save_audit(db, request, 200)
    return user


@router.patch("/{user_id}", response_model=AdminUser, dependencies=admin_write)
def update_user(request: Request, db: Db, user_id: UUID, fields: UpdateUser):
    user = admin.get_user(db, user_id)
    admin.update_user(db, user, fields)
    save_audit(db, request, 200, changes_access=True)
    return user


@router.post("/{user_id}/lock", response_model=AdminUser, dependencies=admin_write)
def lock_user(request: Request, db: Db, user_id: UUID):
    user = admin.get_user(db, user_id)
    admin.lock_user(db, user)
    save_audit(db, request, 200, changes_access=True)
    return user


@router.post("/{user_id}/unlock", response_model=AdminUser, dependencies=admin_write)
def unlock_user(request: Request, db: Db, user_id: UUID):
    user = admin.get_user(db, user_id)
    user.is_active = True
    save_audit(db, request, 200)
    return user


@router.post("/{user_id}/revoke-sessions", status_code=204, dependencies=admin_write)
def revoke_sessions(request: Request, db: Db, user_id: UUID) -> None:
    user = admin.get_user(db, user_id)
    revoke_user_sessions(db, user.id)
    save_audit(db, request, 204, changes_access=True)


@router.post("/{user_id}/reset-password", status_code=204, dependencies=admin_write)
def reset_password(request: Request, db: Db, user_id: UUID, fields: PasswordInput) -> None:
    user = admin.get_user(db, user_id)
    admin.reset_password(db, user, fields.password.get_secret_value())
    save_audit(db, request, 204, changes_access=True)
