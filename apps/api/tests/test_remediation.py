import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from sqlalchemy import func, select
from starlette.websockets import WebSocketDisconnect

from app.models.audit import AdminAuditEvent
from test_attachments import pdf_bytes, upload
from test_chat import ADMIN, ORIGIN, member, send, sign_in, start_direct
from test_groups import add, create, remove, thread


def test_anonymous_audit_has_a_write_budget(client, credentials):
    actor = sign_in(client, credentials)
    for _ in range(3):
        assert client.get(ADMIN, headers={"Cookie": ""}).status_code == 401
        assert actor.get(ADMIN).status_code == 200
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(AdminAuditEvent).where(AdminAuditEvent.actor_id.is_(None))) == 1
        assert db.scalar(select(func.count()).select_from(AdminAuditEvent).where(AdminAuditEvent.actor_id.is_not(None))) == 3


def test_group_avatars_are_limited_to_local_raster_assets(client, credentials):
    owner = sign_in(client, credentials)
    path, _ = create(owner)
    for value in ("https://outside.invalid/assets/team.png", f"{ORIGIN}/assets/team.svg", f"{ORIGIN}/assets/team.png?v=1"):
        assert owner.post("/api/groups", json={"name": "Audit group", "avatar_url": value}).status_code == 422
        assert client.patch(path, headers=owner.headers, json={"avatar_url": value}).status_code == 422
    assert client.patch(path, headers=owner.headers, json={"avatar_url": f"{ORIGIN}/assets/team.png"}).status_code == 200
    assert client.patch(path, headers=owner.headers, json={"avatar_url": None}).status_code == 200


def test_authentication_telemetry_logs_only_aggregate_outcomes(client, credentials, caplog):
    client.app.state.settings.login_account_attempts = 1
    actor = sign_in(client, credentials)
    fake_password = secrets.token_urlsafe(24)
    payload = {**credentials, "password": fake_password}
    assert client.post("/api/auth/login", json=payload).status_code == 401
    assert client.post("/api/auth/login", json=payload).status_code == 429
    assert actor.post("/api/auth/logout").status_code == 204
    with caplog.at_level("INFO", logger="uvicorn.error"):
        client.app.state.auth_telemetry.flush()
    assert [item.args for item in caplog.records if item.msg == "SecureChat authentication outcomes %s"] == [
        {"accepted": 1, "denied": 1, "logout": 1, "throttled": 1},
    ]
    assert all(value not in caplog.text for value in (actor.token, fake_password, credentials["password"]))


@pytest.mark.parametrize("change", ["lock", "revoke-sessions", "reset-password", "remove", "leave", "remove-rejoin"])
def test_queued_attachment_delivery_obeys_committed_access_change(client, credentials, monkeypatch, change):
    owner = sign_in(client, credentials)
    reader = member(owner, "remediation-reader", "Test Member")
    group, _ = create(owner, reader)
    direct = start_direct(owner, reader)
    hub = client.app.state.chat_hub
    authorization_read, resume, committed = Event(), Event(), Event()
    read_access = hub._delivery_access
    commit = hub.commit_access_change

    def pause_after_read(socket, conversation, timestamp, source):
        decision = read_access(socket, conversation, timestamp, source)
        if str(socket.user_id) == reader.id and str(conversation) == thread(group) and timestamp and not authorization_read.is_set():
            assert decision == (True, True)
            authorization_read.set()
            assert resume.wait(10)
        return decision

    def observe_commit(db):
        commit(db)
        committed.set()

    monkeypatch.setattr(hub, "_delivery_access", pause_after_read)
    monkeypatch.setattr(hub, "commit_access_change", observe_commit)

    def change_access():
        if change in ("remove", "remove-rejoin"):
            return remove(owner, group, reader)
        if change == "leave":
            return reader.post(f"{group}/leave")
        details = {"json": {"password": secrets.token_urlsafe(24)}} if change == "reset-password" else {}
        return owner.post(f"{ADMIN}/{reader.id}/{change}", **details)

    with reader.socket() as socket, ThreadPoolExecutor(max_workers=3) as executor:
        pending = executor.submit(upload, owner, thread(group), "review.pdf", pdf_bytes())
        try:
            assert authorization_read.wait(10)
            removal = executor.submit(change_access)
            assert committed.wait(10)
            if change == "remove-rejoin":
                # The removal response can wait for its invalidation event. The DB commit has completed.
                committed.clear()
                rejoined = executor.submit(add, owner, group, reader)
                assert committed.wait(10)
        finally:
            resume.set()
        assert pending.result(timeout=10).status_code == 201
        assert removal.result(timeout=10).status_code in (200, 204)
        if change == "remove-rejoin":
            assert rejoined.result(timeout=10).status_code == 200
        if change in ("remove", "leave", "remove-rejoin"):
            expected = send(owner, direct)
            for _ in range(5):
                event = socket.receive_json()
                if event["type"] == "message.new":
                    assert event["message"] == expected
                    break
            else:
                pytest.fail("Expected the authorized direct message")
        else:
            with pytest.raises(WebSocketDisconnect) as closed:
                socket.receive_json()
            assert closed.value.code == 1008
