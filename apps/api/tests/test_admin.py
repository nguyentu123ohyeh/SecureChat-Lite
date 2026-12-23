import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from uuid import UUID, uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.cli import bootstrap_admin
from app.core.security import COOKIE_NAME
from app.db.base import utc_now
from app.main import create_app
from app.models.account import Session, User
from app.models.audit import AdminAuditEvent
from app.services import auth
from test_chat import historical_sign_in, seed_historical_user

USERS = "/api/admin/users"
PROFILE = "/api/auth/me"


def login(client, credentials):
    return client.post("/api/auth/login", json=credentials)


def account_fields(username="member", name="Đỗ Văn Minh", role="member"):
    return {"username": username, "display_name": name, "role": role, "password": secrets.token_urlsafe(24)}


@pytest.fixture
def admin(client, credentials):
    assert login(client, credentials).status_code == 200
    return client


@pytest.fixture
def new_client(client):
    clients = []

    def create():
        other = TestClient(client.app, base_url=str(client.base_url))
        clients.append(other)
        return other

    yield create
    for other in clients:
        other.close()


@pytest.fixture
def member(admin, new_client):
    fields = account_fields()
    created = admin.post(USERS, json=fields)
    assert created.status_code == 201
    profile = created.json()
    credentials = {key: fields[key] for key in ("username", "password")}
    client = new_client()
    assert login(client, credentials).status_code == 200
    return client, profile, credentials


def test_admin_creates_member(admin):
    fields = account_fields(username="  Member.Name  ")
    del fields["role"]
    response = admin.post(USERS, json=fields)
    assert response.status_code == 201
    user = response.json()
    assert user["username"] == "member.name"
    assert user["role"] == "member"
    assert user["is_active"]
    assert user["created_at"].endswith("+00:00")
    assert set(user) == {"id", "username", "display_name", "role", "is_active", "created_at", "updated_at"}
    assert response.headers["cache-control"] == "no-store"
    with admin.app.state.session_factory() as db:
        stored = db.get(User, UUID(user["id"]))
        assert stored.password_hash.startswith("$argon2id$")
        assert fields["password"] not in stored.password_hash


def test_member_cannot_create_account(member):
    client, _, _ = member
    assert client.post(USERS, json=account_fields("new-account")).status_code == 403


def test_member_cannot_lock_account(member):
    client, user, _ = member
    assert client.post(f"{USERS}/{user['id']}/lock").status_code == 403


def test_admin_can_lock_member_and_revoke_sessions(admin, member, new_client):
    client, user, credentials = member
    second = new_client()
    assert login(second, credentials).status_code == 200
    response = admin.post(f"{USERS}/{user['id']}/lock")
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    assert client.get(PROFILE).status_code == second.get(PROFILE).status_code == 401
    with admin.app.state.session_factory() as db:
        sessions = db.scalars(select(Session).where(Session.user_id == UUID(user["id"]))).all()
        assert len(sessions) == 2
        assert all(session.revoked_at is not None for session in sessions)


def test_locked_member_cannot_log_in(admin, member, new_client):
    _, user, credentials = member
    assert admin.post(f"{USERS}/{user['id']}/lock").status_code == 200
    assert login(new_client(), credentials).status_code == 401


def test_admin_unlocks_member_without_restoring_old_sessions(admin, member, new_client):
    client, user, credentials = member
    path = f"{USERS}/{user['id']}"
    assert admin.post(f"{path}/lock").status_code == 200
    response = admin.post(f"{path}/unlock")
    assert response.status_code == 200
    assert response.json()["is_active"] is True
    assert client.get(PROFILE).status_code == 401
    assert login(new_client(), credentials).status_code == 200


def test_revoke_sessions_invalidates_all_old_tokens(admin, member, new_client):
    client, user, credentials = member
    second = new_client()
    assert login(second, credentials).status_code == 200
    assert admin.post(f"{USERS}/{user['id']}/revoke-sessions").status_code == 204
    assert client.get(PROFILE).status_code == second.get(PROFILE).status_code == 401
    assert login(new_client(), credentials).status_code == 200


def test_reset_password_changes_login_and_revokes_old_sessions(admin, member, new_client):
    client, user, credentials = member
    password = secrets.token_urlsafe(24)
    response = admin.post(f"{USERS}/{user['id']}/reset-password", json={"password": password})
    assert response.status_code == 204
    assert client.get(PROFILE).status_code == 401
    assert login(new_client(), credentials).status_code == 401
    assert login(new_client(), {**credentials, "password": password}).status_code == 200


def test_last_active_admin_cannot_be_locked_or_demoted(admin):
    actor_id = admin.get(PROFILE).json()["id"]
    path = f"{USERS}/{actor_id}"
    assert admin.post(f"{path}/lock").status_code == 409
    assert admin.patch(path, json={"role": "member"}).status_code == 409
    assert admin.get(PROFILE).json()["role"] == "admin"


def test_member_cannot_escalate_by_forging_request(admin, member):
    client, user, _ = member
    path = f"{USERS}/{user['id']}"
    actor = admin.get(PROFILE).json()["id"]
    assert client.patch(path, json={"role": "admin"}, headers={
        "X-Role": "admin", "X-User-Id": actor,
    }).status_code == 403
    assert client.patch(PROFILE, json={"role": "admin"}).status_code == 405
    assert admin.patch(path, json={"is_active": False, "password_hash": "forged"}).status_code == 422
    assert admin.get(path).json()["role"] == "member"


def test_audit_records_actor_action_target_time_and_result(admin, member, new_client):
    client, user, credentials = member
    actor_id = UUID(admin.get(PROFILE).json()["id"])
    member_id = UUID(user["id"])
    missing = uuid4()
    token = client.cookies.get(COOKIE_NAME)
    start = utc_now()
    path = f"{USERS}/{member_id}"
    assert client.post(f"{path}/lock").status_code == 403
    assert admin.get(f"{USERS}/{missing}").status_code == 404
    assert new_client().get(USERS).status_code == 401
    assert admin.patch(path, content="{", headers={"Content-Type": "application/json"}).status_code == 422
    assert admin.patch(path, json={"is_active": False}).status_code == 422
    assert admin.post(f"{USERS}/{actor_id}/lock").status_code == 409
    assert admin.post(USERS, json=account_fields(user["username"])).status_code == 409
    assert admin.post(f"{path}/lock", headers={"Origin": "https://untrusted.invalid"}).status_code == 403
    assert admin.post(f"{path}/lock").status_code == 200
    with admin.app.state.session_factory() as db:
        events = db.scalars(select(AdminAuditEvent).order_by(AdminAuditEvent.occurred_at)).all()
        assert [(e.action, e.actor_id, e.target_user_id, e.succeeded, e.status_code) for e in events] == [
            ("create_user", actor_id, member_id, True, 201),
            ("lock_user", member_id, member_id, False, 403),
            ("get_user", actor_id, missing, False, 404),
            ("list_users", None, None, False, 401),
            ("update_user", actor_id, member_id, False, 422),
            ("update_user", actor_id, member_id, False, 422),
            ("lock_user", actor_id, actor_id, False, 409),
            ("create_user", actor_id, member_id, False, 409),
            ("lock_user", actor_id, member_id, False, 403),
            ("lock_user", actor_id, member_id, True, 200),
        ]
        assert all(start <= event.occurred_at <= utc_now() for event in events[1:])
        recorded_values = repr([
            [getattr(event, column.name) for column in AdminAuditEvent.__table__.columns]
            for event in events
        ])
        assert credentials["password"] not in recorded_values
        assert token not in recorded_values


def test_admin_lists_searches_and_updates_users(admin, member):
    _, user, _ = member
    search = admin.get(USERS, params={"search": "ĐỖ VĂN"})
    assert [item["id"] for item in search.json()["items"]] == [user["id"]]
    assert admin.get(USERS, params={"search": "MEMBER"}).json()["items"][0]["id"] == user["id"]
    assert not admin.get(USERS, params={"search": "%"}).json()["items"]
    assert admin.get(USERS, params={"limit": 1}).json()["has_more"]
    path = f"{USERS}/{user['id']}"
    updated = admin.patch(path, json={"username": "renamed", "display_name": "Tên mới"})
    assert updated.status_code == 200
    assert admin.get(path).json()["username"] == "renamed"
    assert updated.json()["display_name"] == "Tên mới"
    assert admin.post(USERS, json=account_fields("  RENAMED  ")).status_code == 409
    origin = admin.app.state.settings.web_origins[0]
    preflight = admin.options(path, headers={"Origin": origin, "Access-Control-Request-Method": "PATCH"})
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin


def test_member_has_no_other_admin_permissions(member):
    client, user, _ = member
    path = f"{USERS}/{user['id']}"
    for url in (USERS, path):
        assert client.get(url).status_code == 403
    for action in ("unlock", "revoke-sessions", "reset-password"):
        assert client.post(f"{path}/{action}", json={"password": secrets.token_urlsafe(24)}).status_code == 403


def test_role_change_revokes_session_before_new_privileges_apply(admin, member):
    client, user, credentials = member
    assert admin.patch(f"{USERS}/{user['id']}", json={"role": "admin"}).status_code == 200
    assert client.get(USERS).status_code == 401
    assert login(client, credentials).json()["role"] == "admin"
    assert client.get(USERS).status_code == 200


def test_concurrent_admin_locks_preserve_one_active_admin(admin, new_client):
    first_id = admin.get(PROFILE).json()["id"]
    fields = account_fields("admin2", "Admin 2", "admin")
    second_id = admin.post(USERS, json=fields).json()["id"]
    second = new_client()
    assert login(second, {"username": fields["username"], "password": fields["password"]}).status_code == 200
    barrier = Barrier(2)

    def lock_self(client, actor_id):
        barrier.wait(timeout=5)
        return client.post(f"{USERS}/{actor_id}/lock").status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_attempt = executor.submit(lock_self, admin, first_id)
        second_attempt = executor.submit(lock_self, second, second_id)
        assert sorted((first_attempt.result(), second_attempt.result())) == [200, 409]
    with admin.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(User).where(User.is_active.is_(True))) == 1


def test_password_reset_rejects_login_already_checking_old_password(admin, member, new_client, monkeypatch):
    _, user, credentials = member
    original = auth.authenticate
    checked = Event()
    changed = Event()

    def pause_after_password_check(db, supplied):
        account = original(db, supplied)
        checked.set()
        assert changed.wait(timeout=8)
        return account

    monkeypatch.setattr(auth, "authenticate", pause_after_password_check)
    other = new_client()
    with ThreadPoolExecutor(max_workers=1) as executor:
        pending_login = executor.submit(login, other, credentials)
        try:
            assert checked.wait(timeout=8)
            reset = admin.post(f"{USERS}/{user['id']}/reset-password", json={
                "password": secrets.token_urlsafe(24),
            })
            assert reset.status_code == 204
        finally:
            changed.set()
        assert pending_login.result().status_code == 401


def test_migration_preserves_day1_users_and_sessions(migration):
    config, settings = migration
    command.upgrade(config, "0001_accounts")
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as client:
        credentials = {"username": "day1", "password": secrets.token_urlsafe(24)}
        with client.app.state.session_factory() as db:
            seed_historical_user(db, "day1", "Admin Day 1", credentials["password"])
        actor = historical_sign_in(client, credentials)
        before = {"id": actor.id, "username": "day1", "display_name": "Admin Day 1", "role": "admin"}
        command.upgrade(config, "head")
        command.check(config)
        assert actor.get(PROFILE).json() == before
        assert actor.get(USERS).json()["items"][0]["id"] == before["id"]
