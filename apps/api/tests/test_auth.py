import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from getpass import GetPassWarning
from threading import Barrier
from warnings import warn

import pytest
from sqlalchemy import select, update

from app import cli
from app.core.security import COOKIE_NAME, hash_session_token
from app.db.base import utc_now
from app.models.account import Session, User

ORIGIN = "http://127.0.0.1:5173"


def login(client, credentials, origin=ORIGIN):
    return client.post("/api/auth/login", json=credentials, headers={"Origin": origin})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_bootstrap_only_once_and_hashes_password(client, credentials, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [
        "cli", "bootstrap-admin", "--username", "second", "--display-name", "Second",
    ])
    assert cli.main() == 1
    captured = capsys.readouterr()
    assert credentials["password"] not in captured.out + captured.err
    with client.app.state.session_factory() as db:
        user, = db.scalars(select(User)).all()
        assert user.username == "admin"
        assert user.role == "admin"
        assert user.password_hash.startswith("$argon2id$")
        assert credentials["password"] not in user.password_hash


def test_concurrent_bootstrap_creates_one_admin(client):
    barrier = Barrier(2)

    def attempt(username):
        with client.app.state.session_factory() as db:
            barrier.wait(timeout=5)
            return cli.bootstrap_admin(db, username, username, secrets.token_urlsafe(24))

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(attempt, ["first", "second"]))
    assert sorted(outcomes) == [False, True]


def test_cli_refuses_password_echo_fallback(client, monkeypatch):
    monkeypatch.setattr(sys, "argv", [
        "cli", "bootstrap-admin", "--username", "admin", "--display-name", "Admin",
    ])

    def unavailable(_prompt):
        warn("Echo could not be disabled", GetPassWarning)
        pytest.fail("CLI fell back to an echoed password prompt")

    monkeypatch.setattr(cli, "getpass", unavailable)
    assert cli.main() == 1
    with client.app.state.session_factory() as db:
        assert db.scalar(select(User)) is None


def test_login_and_me_expose_only_public_profile(client, credentials):
    assert client.get("/api/auth/me").status_code == 401
    response = login(client, credentials)
    assert response.status_code == 200
    assert set(response.json()) == {"id", "username", "display_name", "role"}
    assert response.json()["username"] == "admin"
    assert response.headers["cache-control"] == "no-store"
    cookie = response.headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("httponly", "samesite=lax", "path=/api"))
    assert "max-age" not in cookie and "expires=" not in cookie
    profile = client.get("/api/auth/me")
    assert profile.status_code == 200
    assert profile.json() == response.json()
    with client.app.state.session_factory() as db:
        session, = db.scalars(select(Session)).all()
        token = client.cookies.get(COOKIE_NAME)
        assert session.token_hash == hash_session_token(token)
        assert session.token_hash != token


def test_wrong_password_and_unknown_user_denied(client, credentials):
    wrong = login(client, {**credentials, "password": secrets.token_urlsafe(24)})
    unknown = login(client, {**credentials, "username": "unknown"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert "set-cookie" not in wrong.headers


def test_locked_account_cannot_login_or_use_existing_session(client, credentials):
    assert login(client, credentials).status_code == 200
    with client.app.state.session_factory.begin() as db:
        db.execute(update(User).values(is_active=False))
    assert login(client, credentials).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_expired_session_denied(client, credentials):
    assert login(client, credentials).status_code == 200
    with client.app.state.session_factory.begin() as db:
        db.execute(update(Session).values(expires_at=utc_now() - timedelta(seconds=1)))
    assert client.get("/api/auth/me").status_code == 401


def test_logout_revokes_session_on_server(client, credentials):
    assert login(client, credentials).status_code == 200
    token = client.cookies.get(COOKIE_NAME)
    assert client.post("/api/auth/logout", headers={"Origin": ORIGIN}).status_code == 204
    assert client.cookies.get(COOKIE_NAME) is None
    client.cookies.set(COOKIE_NAME, token, domain="127.0.0.1", path="/api")
    assert client.get("/api/auth/me").status_code == 401
    with client.app.state.session_factory() as db:
        assert db.scalar(select(Session)).revoked_at is not None


def test_untrusted_origin_cannot_change_session(client, credentials):
    assert login(client, credentials, "https://untrusted.invalid").status_code == 403
    assert login(client, credentials).status_code == 200
    assert client.post("/api/auth/logout", headers={"Origin": "null"}).status_code == 403
    assert client.get("/api/auth/me").status_code == 200


def test_no_public_registration_or_validation_echo(client, credentials):
    assert client.post("/api/auth/register", json=credentials).status_code == 404
    response = login(client, {**credentials, "unexpected": credentials["password"]})
    assert response.status_code == 422
    assert credentials["password"] not in response.text
