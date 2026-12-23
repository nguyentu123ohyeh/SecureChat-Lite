import secrets
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from starlette.websockets import WebSocketDisconnect

from app.cli import bootstrap_admin
from app.core.security import COOKIE_NAME, hash_password, hash_session_token, verify_password
from app.db.base import utc_now
from app.main import create_app
from app.models.chat import Conversation, ConversationMember, Message

CONVERSATIONS = "/api/conversations"
SEARCH = "/api/users/search"
ADMIN = "/api/admin/users"
ORIGIN = "http://127.0.0.1:5173"


@dataclass
class Actor:
    client: TestClient
    id: str
    token: str = field(repr=False)
    credentials: dict = field(repr=False)

    @property
    def headers(self):
        return {"Cookie": f"{COOKIE_NAME}={self.token}", "Origin": ORIGIN}

    def get(self, path, **kwargs):
        return self.client.get(path, headers=self.headers, **kwargs)

    def post(self, path, **kwargs):
        return self.client.post(path, headers=self.headers, **kwargs)

    def socket(self, **headers):
        return self.client.websocket_connect("/api/ws", headers={**self.headers, **headers})


def sign_in(client, credentials):
    response = client.post("/api/auth/login", headers={"Cookie": ""}, json=credentials)
    assert response.status_code == 200
    return Actor(client, response.json()["id"], response.cookies.get(COOKIE_NAME), credentials)


def historical_sign_in(client, credentials):
    """Issue a session on a schema that predates the login counter migration."""
    with client.app.state.session_factory() as db:
        row = db.execute(text('SELECT id, password_hash FROM users WHERE username = :name AND is_active'),
                         {'name': credentials['username']}).one()
        assert verify_password(credentials['password'], row.password_hash)
        token = secrets.token_urlsafe(32)
        now = utc_now()
        db.execute(text('INSERT INTO sessions (id, user_id, token_hash, expires_at, created_at) '
                        'VALUES (:id, :user, :token, :expires, :created)'),
                   {'id': uuid4().hex, 'user': row.id, 'token': hash_session_token(token),
                    'expires': now + timedelta(hours=24), 'created': now})
        from uuid import UUID
        actor = Actor(client, str(UUID(row.id)), token, credentials)
        db.commit()
    return actor


def seed_historical_user(db, username, display_name, password, role='admin'):
    db.execute(text('INSERT INTO users (id, username, display_name, password_hash, role, is_active, created_at, updated_at) '
                    'VALUES (:id, :username, :display, :password, :role, 1, :now, :now)'),
               {'id': uuid4().hex, 'username': username, 'display': display_name, 'password': hash_password(password),
                'role': role, 'now': utc_now()})
    db.commit()


def member(admin, username, display_name):
    credentials = {"username": username, "password": secrets.token_urlsafe(24)}
    created = admin.post(ADMIN, json={**credentials, "display_name": display_name})
    assert created.status_code == 201
    return sign_in(admin.client, credentials)


@pytest.fixture
def chat_admin(client, credentials):
    return sign_in(client, credentials)


@pytest.fixture
def chat_member(chat_admin):
    return member(chat_admin, "member.chat", "Đỗ Văn Minh")


@pytest.fixture
def outsider(chat_admin):
    return member(chat_admin, "outside", "Người ngoài")


def start_direct(actor, peer):
    response = actor.post(f"{CONVERSATIONS}/direct", json={"user_id": peer.id})
    assert response.status_code == 200
    return response.json()["id"]


def messages_path(thread):
    return f"{CONVERSATIONS}/{thread}/messages"


def send(actor, thread, content="Tin nhắn kiểm thử", key=None):
    response = actor.post(messages_path(thread), json={"content": content, "client_id": key or str(uuid4())})
    assert response.status_code == 201
    return response.json()


def test_admin_search_finds_member(chat_admin, chat_member):
    by_username = chat_admin.get(SEARCH, params={"q": "MEMBER.CHAT"}).json()
    by_name = chat_admin.get(SEARCH, params={"q": "ĐỖ VĂN"}).json()
    assert by_name == by_username == [
        {"id": chat_member.id, "username": "member.chat", "display_name": "Đỗ Văn Minh"},
    ]


def test_member_search_finds_other_active_account(chat_admin, chat_member):
    result = chat_member.get(SEARCH, params={"q": "admin"})
    assert result.status_code == 200
    assert [user["id"] for user in result.json()] == [chat_admin.id]
    assert chat_member.get(SEARCH, params={"q": "member.chat"}).json() == []
    assert chat_member.get(SEARCH, params={"q": "  "}).json() == []
    assert chat_member.get(SEARCH, params={"q": "%"}).json() == []


def test_search_excludes_locked_and_cannot_open_direct_with_locked(chat_admin, chat_member):
    assert chat_admin.post(f"{ADMIN}/{chat_member.id}/lock").status_code == 200
    assert chat_admin.get(SEARCH, params={"q": "member"}).json() == []
    assert chat_admin.post(f"{CONVERSATIONS}/direct", json={"user_id": chat_member.id}).status_code == 404
    assert chat_member.get(SEARCH, params={"q": "admin"}).status_code == 401


def test_direct_creates_exactly_two_members(chat_admin, chat_member):
    thread = start_direct(chat_admin, chat_member)
    for actor, peer in ((chat_admin, chat_member), (chat_member, chat_admin)):
        response = actor.get(CONVERSATIONS)
        assert response.status_code == 200
        conversation, = response.json()
        assert conversation["id"] == thread
        assert conversation["type"] == "direct"
        assert conversation["peer"]["id"] == peer.id
        assert conversation["last_message"] is None
    with chat_admin.client.app.state.session_factory() as db:
        assert {str(user_id) for user_id in db.scalars(select(ConversationMember.user_id))} == {
            chat_admin.id, chat_member.id,
        }


def test_reopening_direct_concurrently_from_both_sides_never_duplicates(chat_admin, chat_member):
    barrier = Barrier(2)

    def start(actor, peer):
        barrier.wait(timeout=5)
        return start_direct(actor, peer)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(start, chat_admin, chat_member)
        second = executor.submit(start, chat_member, chat_admin)
        assert first.result(timeout=8) == second.result(timeout=8)
    assert start_direct(chat_admin, chat_member) == start_direct(chat_member, chat_admin)
    with chat_admin.client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Conversation)) == 1
        assert db.scalar(select(func.count()).select_from(ConversationMember)) == 2


def test_member_sends_message_with_safe_sender_profile(chat_admin, chat_member):
    thread = start_direct(chat_admin, chat_member)
    message = send(chat_member, thread, "  Xin chào  ")
    assert message["content"] == "Xin chào"
    assert message["conversation_id"] == thread
    assert set(message["sender"]) == {"id", "username", "display_name"}
    assert message["sender"]["id"] == chat_member.id
    assert message["created_at"].endswith("+00:00")


def test_recipient_reads_history_in_order_and_unread_cursor_is_monotonic(chat_admin, chat_member):
    thread = start_direct(chat_admin, chat_member)
    first, second, third = (send(chat_admin, thread, f"Tin {index}") for index in range(3))
    latest = chat_member.get(messages_path(thread), params={"limit": 2}).json()
    assert latest == {"items": [second, third], "next_before": second["id"]}
    older = chat_member.get(messages_path(thread), params={"before": latest["next_before"], "limit": 2}).json()
    assert older == {"items": [first], "next_before": None}
    summary, = chat_member.get(CONVERSATIONS).json()
    assert summary["unread_count"] == 3
    assert summary["last_message"] == third
    for message in (second, first):
        assert chat_member.post(f"{CONVERSATIONS}/{thread}/read", json={"message_id": message["id"]}).status_code == 204
        assert chat_member.get(CONVERSATIONS).json()[0]["unread_count"] == 1


def test_messages_survive_backend_restart(migration):
    config, settings = migration
    command.upgrade(config, "head")
    credentials = {"username": "durable", "password": secrets.token_urlsafe(24)}
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as server:
        with server.app.state.session_factory() as db:
            assert bootstrap_admin(db, "durable", "Admin lưu trữ", credentials["password"])
        sender = sign_in(server, credentials)
        receiver = member(sender, "recipient", "Người nhận")
        thread = start_direct(sender, receiver)
        expected = send(sender, thread, "Còn sau khi khởi động lại")
        headers = receiver.headers
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as restarted:
        result = restarted.get(messages_path(thread), headers=headers)
        assert result.status_code == 200
        assert result.json()["items"] == [expected]


def test_outsider_cannot_list_or_read_history(chat_admin, chat_member, outsider):
    thread = start_direct(chat_admin, chat_member)
    send(chat_admin, thread)
    assert outsider.get(CONVERSATIONS).json() == []
    assert outsider.get(messages_path(thread)).status_code == 404


def test_outsider_cannot_send_or_mark_read(chat_admin, chat_member, outsider):
    thread = start_direct(chat_admin, chat_member)
    message = send(chat_admin, thread)
    assert outsider.post(messages_path(thread), json={"content": "Không được phép"}).status_code == 404
    assert outsider.post(f"{CONVERSATIONS}/{thread}/read", json={"message_id": message["id"]}).status_code == 404
    assert outsider.post(messages_path(uuid4()), json={"content": "Không tồn tại"}).status_code == 404


def test_revoked_session_cannot_use_websocket_and_open_socket_closes(chat_admin, chat_member):
    with chat_member.socket() as connected:
        assert chat_admin.post(f"{ADMIN}/{chat_member.id}/revoke-sessions").status_code == 204
        with pytest.raises(WebSocketDisconnect) as closed:
            connected.receive_json()
        assert closed.value.code == 1008
    with pytest.raises(WebSocketDisconnect):
        with chat_member.socket():
            pytest.fail("Revoked cookie accepted")


def test_new_message_broadcast_after_commit_to_members_only(chat_admin, chat_member, outsider):
    thread = start_direct(chat_admin, chat_member)
    with chat_member.socket() as receiver, outsider.socket() as outside_socket:
        message = send(chat_admin, thread)
        assert receiver.receive_json() == {"type": "message.new", "conversation_id": thread, "message": message}
        assert receiver.receive_json() == {"type": "conversation.updated", "conversation_id": thread}
        assert chat_member.get(messages_path(thread)).json()["items"] == [message]
        other_thread = start_direct(chat_admin, outsider)
        assert outside_socket.receive_json() == {"type": "conversation.updated", "conversation_id": other_thread}


def test_offline_recipient_can_fetch_persisted_message(chat_admin, chat_member):
    thread = start_direct(chat_admin, chat_member)
    assert chat_member.post("/api/auth/logout").status_code == 204
    expected = send(chat_admin, thread, "Tin nhắn khi người nhận offline")
    returning = sign_in(chat_admin.client, chat_member.credentials)
    assert returning.get(CONVERSATIONS).json()[0]["unread_count"] == 1
    assert returning.get(messages_path(thread)).json()["items"] == [expected]


def test_blank_oversized_or_locked_sender_rejected(chat_admin, chat_member):
    thread = start_direct(chat_admin, chat_member)
    for content in ("", "  \n\t ", "a" * 4001):
        assert chat_member.post(messages_path(thread), json={"content": content}).status_code == 422
    oversized = chat_member.post(messages_path(thread), json={"content": "a" * 70_000})
    assert oversized.status_code == 413
    assert chat_admin.post(f"{ADMIN}/{chat_member.id}/lock").status_code == 200
    assert chat_member.post(messages_path(thread), json={"content": "Tài khoản khóa"}).status_code == 401
    assert chat_admin.get(messages_path(thread)).json()["items"] == []


def test_same_message_key_after_socket_reconnect_creates_no_duplicate(chat_admin, chat_member):
    thread = start_direct(chat_admin, chat_member)
    key = str(uuid4())
    with chat_member.socket() as receiver:
        first = send(chat_admin, thread, key=key)
        assert receiver.receive_json()["message"] == first
    with chat_member.socket() as reconnected:
        assert send(chat_admin, thread, key=key) == first
        assert chat_admin.post(messages_path(thread), json={
            "content": "Nội dung khác", "client_id": key,
        }).status_code == 409
        second = send(chat_admin, thread, "Sau khi kết nối lại")
        assert reconnected.receive_json()["message"] == second
    assert chat_member.get(messages_path(thread)).json()["items"] == [first, second]
    with chat_admin.client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Message)) == 2


def test_typing_checks_membership_and_websocket_payload_origin(chat_admin, chat_member, outsider):
    thread = start_direct(chat_admin, chat_member)
    other_thread = start_direct(chat_admin, outsider)
    with pytest.raises(WebSocketDisconnect):
        with chat_member.socket(Origin="https://invalid.example"):
            pytest.fail("Wrong origin accepted")
    with chat_admin.socket() as listener, outsider.socket() as source, chat_member.socket() as member_socket:
        source.send_json({"type": "typing.start", "conversation_id": thread})
        # A rejected frame shouldn't be delivered, and a different client can still send.
        member_socket.send_json({"type": "typing.start", "conversation_id": thread})
        assert listener.receive_json() == {"type": "typing.start", "conversation_id": thread, "user_id": chat_member.id}
        member_socket.send_json({"type": "typing.stop", "conversation_id": thread})
        assert listener.receive_json()["type"] == "typing.stop"
        with outsider.socket() as reconnected:
            reconnected.send_json({"type": "typing.start", "conversation_id": other_thread})
            assert listener.receive_json()["conversation_id"] == other_thread
        source.send_text("x" * 1025)
        with pytest.raises(WebSocketDisconnect) as closed:
            source.receive_json()
        assert closed.value.code == 1009


def test_basic_rate_limit_applies_only_to_new_messages(chat_admin, chat_member):
    thread = start_direct(chat_admin, chat_member)
    key = str(uuid4())
    first = send(chat_admin, thread, key=key)
    for _ in range(19):
        send(chat_admin, thread)
    assert chat_admin.post(messages_path(thread), json={"content": "Quá giới hạn"}).status_code == 429
    assert send(chat_admin, thread, key=key) == first
    assert send(chat_member, thread)["sender"]["id"] == chat_member.id
