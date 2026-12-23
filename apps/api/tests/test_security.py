import asyncio
import hashlib
import secrets
from datetime import datetime, timedelta

import pytest
from alembic import command
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.requests import Request
from starlette.websockets import WebSocketDisconnect

from app import backup
from app.cli import bootstrap_admin
from app.core.config import Settings
from app.core.security import COOKIE_NAME
from app.main import create_app
from app.services import login_throttle
from app.services.upload_form import parse_upload
from test_attachments import pdf_bytes, sent_file, upload
from test_chat import ADMIN, member, messages_path, send, sign_in, start_direct
from test_groups import create, remove, thread

LOGIN = "/api/auth/login"
ME = "/api/auth/me"


def test_login_account_limit_survives_restart_and_expires(migration, monkeypatch):
    config, settings = migration
    command.upgrade(config, "head")
    settings.login_account_attempts = 2
    settings.login_window_seconds = 60
    now = datetime(2026, 12, 10, 6)
    monkeypatch.setattr(login_throttle, "utc_now", lambda: now)
    valid = {"username": "audit-admin", "password": secrets.token_urlsafe(24)}
    invalid = {**valid, "password": secrets.token_urlsafe(24)}
    with TestClient(create_app(settings), client=("127.0.0.2", 50000)) as first:
        with first.app.state.session_factory() as db:
            assert bootstrap_admin(db, valid["username"], "Admin test", valid["password"])
        assert first.post(LOGIN, json=invalid).status_code == 401
        assert first.post(LOGIN, json={**invalid, "username": " AUDIT-ADMIN "}).status_code == 401
    with TestClient(create_app(settings), client=("127.0.0.3", 50000)) as restarted:
        result = restarted.post(LOGIN, json=valid)
        assert result.status_code == 429 and result.headers["retry-after"] == "60"
        assert "set-cookie" not in result.headers
        now += timedelta(seconds=61)
        assert restarted.post(LOGIN, json=valid).status_code == 200


def test_source_limit_applies_across_accounts_and_ignores_untrusted_forwarding(client):
    client.app.state.settings.login_source_attempts = 2
    for name in ("one-user", "two-user"):
        assert client.post(LOGIN, json={"username": name, "password": secrets.token_urlsafe(16)}).status_code == 401
    denied = client.post(LOGIN, headers={"X-Forwarded-For": "127.0.0.2"}, json={
        "username": "third-user", "password": secrets.token_urlsafe(16),
    })
    assert denied.status_code == 429 and int(denied.headers["retry-after"]) > 0


def test_successful_logins_release_only_their_account_reservation(client, credentials):
    client.app.state.settings.login_account_attempts = 2
    assert client.post(LOGIN, json={**credentials, "password": secrets.token_urlsafe(24)}).status_code == 401
    for _ in range(3):
        assert client.post(LOGIN, json=credentials).status_code == 200
    assert client.post(LOGIN, json={**credentials, "password": secrets.token_urlsafe(24)}).status_code == 401
    assert client.post(LOGIN, json=credentials).status_code == 429


def test_persistent_login_is_opt_in_and_uses_existing_revocation(client, credentials):
    temporary = client.post(LOGIN, json=credentials)
    assert temporary.status_code == 200
    assert 'Max-Age=' not in temporary.headers['set-cookie']
    remembered = client.post(LOGIN, json={**credentials, 'remember_session': True})
    assert remembered.status_code == 200
    assert f'Max-Age={client.app.state.settings.session_hours * 3600}' in remembered.headers['set-cookie']
    assert 'HttpOnly' in remembered.headers['set-cookie'] and 'SameSite=lax' in remembered.headers['set-cookie']
    cookie = remembered.headers['set-cookie'].split(';', 1)[0]
    assert client.post('/api/auth/logout').status_code == 204
    assert client.post('/api/auth/activity', headers={'Cookie': cookie}).status_code == 401
    assert client.get(ME, headers={'Cookie': cookie}).status_code == 401


@pytest.mark.parametrize("headers", [
    {"Origin": "null"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
    {"Referer": "https://unapproved.invalid/"},
])
def test_browser_write_origin_required_when_browser_metadata_is_untrusted(client, credentials, headers):
    actor = sign_in(client, credentials)
    response = client.post("/api/auth/logout", headers={"Cookie": actor.headers["Cookie"], **headers})
    assert response.status_code == 403
    assert actor.get(ME).status_code == 200


def test_trusted_browser_and_nonbrowser_compatibility_and_api_headers(client, credentials):
    origin = client.app.state.settings.web_origins[0]
    response = client.post(LOGIN, headers={"Sec-Fetch-Site": "same-origin", "Referer": origin + "/"}, json=credentials)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "strict-transport-security" not in response.headers
    assert client.post("/api/auth/logout").status_code == 204


def test_production_cookie_secure_flag_and_hsts_on_isolated_transport(client, credentials):
    origin = "https://securechat.example.test"
    settings = Settings.model_validate({
        **client.app.state.settings.model_dump(), "environment": "production", "web_origins": [origin],
    })
    with TestClient(create_app(settings), base_url=origin) as production:
        assert production.get("/docs").status_code == 404
        assert production.post(LOGIN, headers={"Origin": "http://securechat.example.test"}, json=credentials).status_code == 403
        response = production.post(LOGIN, headers={"Origin": origin}, json=credentials)
        assert response.status_code == 200
        flags = response.headers["set-cookie"].lower()
        assert all(flag in flags for flag in ("secure", "httponly", "samesite=lax", "path=/api"))
        assert response.headers["strict-transport-security"] == "max-age=31536000"
        assert production.get(ME).status_code == 200
        with production.websocket_connect("/api/ws", headers={
            "Origin": origin, "Cookie": f"{COOKIE_NAME}={production.cookies[COOKIE_NAME]}",
        }):
            pass


@pytest.mark.parametrize(("origin", "database_url"), [
    ("http://securechat.example.test", None),
    (None, None),
    ("https://securechat.example.test", "sqlite+pysqlite:///:memory:"),
    ("https://securechat.example.test", "sqlite+pysqlite:///file:chat?mode=memory&uri=true"),
])
def test_production_rejects_insecure_origins_and_ephemeral_database(origin, database_url, tmp_path):
    with pytest.raises(ValidationError):
        Settings.model_validate({
            "environment": "production", "sqlite_path": tmp_path / "chat.sqlite3",
            "web_origins": [origin] if origin else [], "database_url": database_url,
        })


@pytest.mark.parametrize("path", [LOGIN, ADMIN])
def test_auth_and_admin_request_body_limits(client, path):
    response = client.post(path, json={"field": "x" * 65536})
    assert response.status_code == 413


@pytest.mark.parametrize("termination", ["logout", "lock"])
def test_session_termination_closes_websocket_and_rejects_reconnect(client, credentials, termination):
    owner = sign_in(client, credentials)
    reader = member(owner, "audit-reader", "Người nhận")
    with reader.socket() as connection:
        if termination == "logout":
            assert reader.post("/api/auth/logout").status_code == 204
        else:
            assert owner.post(f"{ADMIN}/{reader.id}/lock").status_code == 200
        with pytest.raises(WebSocketDisconnect) as stopped:
            connection.receive_json()
        assert stopped.value.code == 1008
    with pytest.raises(WebSocketDisconnect):
        with reader.socket():
            pytest.fail("An invalid session reconnected")


def test_websocket_capacity_releases_slot_when_tab_closes(client, credentials, monkeypatch):
    actor = sign_in(client, credentials)
    monkeypatch.setattr("app.services.realtime.MAX_SOCKETS_PER_USER", 1)
    with actor.socket():
        with pytest.raises(WebSocketDisconnect):
            with actor.socket():
                pytest.fail("Socket limit accepted a second connection")
    with actor.socket():
        assert actor.get(ME).status_code == 200


def test_websocket_requires_a_single_allowed_origin(client, credentials):
    actor = sign_in(client, credentials)
    origin = client.app.state.settings.web_origins[0]
    for origins in ({}, {"Origin": "null"}, {"Origin": origin, "origin": "null"}):
        headers = {"Cookie": actor.headers["Cookie"], **origins}
        with pytest.raises(WebSocketDisconnect) as denied:
            with client.websocket_connect("/api/ws", headers=headers):
                pytest.fail("An invalid WebSocket origin was accepted")
        assert denied.value.code == 1008


def test_removed_group_member_reconnects_without_group_history_or_file_access(client, credentials):
    owner = sign_in(client, credentials)
    reader = member(owner, "audit-reader", "Người nhận")
    group, _ = create(owner, reader)
    direct = start_direct(owner, reader)
    path, _ = sent_file(upload(owner, thread(group), "protected.pdf", pdf_bytes()))
    assert remove(owner, group, reader).status_code == 204
    with reader.socket() as connected:
        assert reader.get(f"{path}/download").status_code == 404
        assert reader.get(f"{path}/preview").status_code == 404
        assert reader.get(messages_path(thread(group))).status_code == 404
        send(owner, thread(group), "Tin kiểm thử trong nhóm")
        expected = send(owner, direct)
        assert connected.receive_json()["message"] == expected


def test_upload_busy_limit_can_recover(client, credentials):
    owner = sign_in(client, credentials)
    reader = member(owner, "audit-reader", "Người nhận")
    conversation = start_direct(owner, reader)
    slots = client.app.state.upload_slots
    for _ in range(client.app.state.settings.max_concurrent_uploads):
        client.portal.call(slots.acquire)
    try:
        denied = upload(owner, conversation, "pending.pdf", pdf_bytes())
        assert denied.status_code == 429 and denied.headers["retry-after"] == "1"
    finally:
        for _ in range(client.app.state.settings.max_concurrent_uploads):
            client.portal.call(slots.release)
    assert upload(owner, conversation, "pending.pdf", pdf_bytes()).status_code == 201


def test_upload_read_deadline_cleans_partial_spool(tmp_path):
    async def run():
        calls = 0
        async def receive():
            nonlocal calls
            calls += 1
            if calls == 1:
                header = b'--test\r\nContent-Disposition: form-data; name="files"; filename="valid.txt"\r\n\r\n'
                return {"type": "http.request", "body": header + b"a" * 300_000, "more_body": True}
            await asyncio.sleep(2)
        request = Request({"type": "http", "headers": [
            (b"content-type", b"multipart/form-data; boundary=test"),
        ]}, receive)
        with pytest.raises(HTTPException) as failure:
            async with parse_upload(request, 500_000, 1, timeout_seconds=0.1):
                pytest.fail("A partial request was accepted")
        assert failure.value.status_code == 408 and calls == 2
    asyncio.run(run())
    assert not list(tmp_path.iterdir())


def test_sqlite_enforces_foreign_keys(client):
    with client.app.state.session_factory() as db:
        connection = db.connection()
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
        assert connection.exec_driver_sql("PRAGMA integrity_check").scalar() == "ok"
        assert connection.exec_driver_sql("PRAGMA foreign_key_check").first() is None


def test_backup_restore_preserves_history_files_and_roles_but_revokes_old_sessions(client, credentials, tmp_path):
    owner = sign_in(client, credentials)
    reader = member(owner, "audit-reader", "Người nhận")
    direct = start_direct(owner, reader)
    direct_message = send(owner, direct, "Lịch sử cá nhân")
    group, _ = create(owner, reader)
    attachment, _ = sent_file(upload(owner, thread(group), "backup.pdf", pdf_bytes()))
    settings = client.app.state.settings
    source, destination = tmp_path / "backup", tmp_path / "restored"
    assert backup.create_backup(settings, source)["attachments"] == 1
    original_hash = hashlib.sha256((source / backup.ARCHIVE).read_bytes()).hexdigest()
    assert backup.restore_backup(source, destination, settings)["revoked_sessions"] == 2
    assert hashlib.sha256((source / backup.ARCHIVE).read_bytes()).hexdigest() == original_hash
    assert reader.get(ME).status_code == 200
    with pytest.raises(FileExistsError):
        backup.restore_backup(source, destination, settings)
    restored_settings = settings.model_copy(update={
        "sqlite_path": destination / backup.DATABASE, "uploads_path": destination / "uploads",
    })
    with TestClient(create_app(restored_settings), base_url="http://127.0.0.1:8000") as restored:
        assert restored.get(ME, headers=reader.headers).status_code == 401
        restored_reader = sign_in(restored, reader.credentials)
        assert restored_reader.get(ME).json()["role"] == "member"
        assert restored_reader.get(messages_path(direct)).json()["items"] == [direct_message]
        assert restored_reader.get(group).json()["my_role"] == "member"
        assert restored_reader.get(f"{attachment}/download").content == pdf_bytes()
        assert sign_in(restored, credentials).get(ME).json()["role"] == "admin"


def test_restore_rejects_corrupted_attachment_without_completion_marker(client, credentials, tmp_path):
    owner = sign_in(client, credentials)
    reader = member(owner, "audit-reader", "Người nhận")
    assert upload(owner, start_direct(owner, reader), "backup.pdf", pdf_bytes()).status_code == 201
    source, target = tmp_path / "source", tmp_path / "target"
    backup.create_backup(client.app.state.settings, source)
    archive = source / backup.ARCHIVE
    corrupted = bytearray(archive.read_bytes())
    corrupted[-1] ^= 1
    archive.write_bytes(corrupted)
    with pytest.raises(ValueError, match="authentication"):
        backup.restore_backup(source, target, client.app.state.settings)
    assert not (target / backup.MANIFEST).exists()
