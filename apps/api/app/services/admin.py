from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.base import utc_now
from app.models.account import User
from app.schemas.admin import CreateUser, UpdateUser
from app.services.auth import revoke_user_sessions


def list_users(db: Session, search: str, offset: int, limit: int) -> tuple[list[User], bool]:
    query = select(User).order_by(User.username).offset(offset).limit(limit + 1)
    if search:
        sqlite = db.get_bind().dialect.name == "sqlite"
        normalize = func.casefold if sqlite else func.lower
        needle = search.casefold() if sqlite else search.lower()
        query = query.where(or_(
            normalize(User.username).contains(needle, autoescape=True),
            normalize(User.display_name).contains(needle, autoescape=True),
        ))
    users = list(db.scalars(query))
    return users[:limit], len(users) > limit


def get_user(db: Session, user_id: UUID) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def find_username(db: Session, username: str) -> UUID | None:
    return db.scalar(select(User.id).where(User.username == username))


def create_user(db: Session, fields: CreateUser) -> User:
    user = User(
        username=fields.username,
        display_name=fields.display_name,
        role=fields.role,
        password_hash=hash_password(fields.password.get_secret_value()),
    )
    db.add(user)
    db.flush()
    return user


def protect_last_admin(db: Session, user: User) -> None:
    if user.role != "admin" or not user.is_active:
        return
    other_admin = db.scalar(
        select(User.id)
        .where(User.role == "admin", User.is_active.is_(True), User.id != user.id)
        .limit(1)
    )
    if other_admin is None:
        raise HTTPException(status_code=409, detail="Last active admin")


def update_user(db: Session, user: User, fields: UpdateUser) -> None:
    if fields.username is not None and fields.username != user.username:
        if find_username(db, fields.username) is not None:
            raise HTTPException(status_code=409, detail="Username already exists")
        user.username = fields.username
    if fields.display_name is not None:
        user.display_name = fields.display_name
    if fields.role is not None and fields.role != user.role:
        protect_last_admin(db, user)
        user.role = fields.role
        revoke_user_sessions(db, user.id)


def lock_user(db: Session, user: User) -> None:
    protect_last_admin(db, user)
    user.is_active = False
    revoke_user_sessions(db, user.id)


def reset_password(db: Session, user: User, password: str) -> None:
    user.password_hash = hash_password(password)
    user.updated_at = utc_now()
    revoke_user_sessions(db, user.id)
