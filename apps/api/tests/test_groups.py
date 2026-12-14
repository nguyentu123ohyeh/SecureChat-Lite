import secrets
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, Table, select
from starlette.websockets import WebSocketDisconnect

from app.core.security import hash_password
from app.db.base import utc_now
from app.db.session import build_engine
from app.encrypt_legacy import migrate_legacy
from app.main import create_app
from app.models.account import User
from app.models.chat import Conversation, ConversationMember, Message
from test_chat import ADMIN, CONVERSATIONS, member, messages_path, send, sign_in, start_direct

GROUPS = "/api/groups"


@pytest.fixture
def owner(client, credentials):
    return sign_in(client, credentials)


@pytest.fixture
def participant(owner):
    return member(owner, "group-member", "Thành viên nhóm")


@pytest.fixture
def newcomer(owner):
    return member(owner, "new-member", "Thành viên mới")


def create(owner, *invited):
    response = owner.post(GROUPS, json={
        "name": "  Điều phối  ", "description": "Trao đổi nội bộ",
        "member_ids": [actor.id for actor in invited],
    })
    assert response.status_code == 201
    return f"{GROUPS}/{response.json()['id']}", response.json()


def roles(data):
    return {row["user"]["id"]: row["role"] for row in data["members"]}


def thread(path):
    return path.rsplit("/", 1)[-1]


def member_path(path, actor):
    return f"{path}/members/{actor.id}"


def add(owner, path, actor):
    return owner.post(f"{path}/members", json={"user_id": actor.id})


def role(owner, path, actor, value):
    return owner.client.patch(f"{member_path(path, actor)}/role", headers=owner.headers, json={"role": value})


def remove(actor, path, target):
    return actor.client.delete(member_path(path, target), headers=actor.headers)


def edit(actor, path, name):
    return actor.client.patch(path, headers=actor.headers, json={"name": name})


def test_admin_creates_group_as_owner_and_lists_it(owner, participant):
    path, group = create(owner, participant)
    assert group["name"] == "Điều phối"
    assert group["avatar_url"] is None
    assert group["created_by"] == owner.id
    assert group["my_role"] == "owner"
    assert roles(group) == {owner.id: "owner", participant.id: "member"}
    assert group["member_count"] == 2
    assert group["members"][0]["joined_at"].endswith("+00:00")
    assert participant.get(path).json()["my_role"] == "member"
    summary, = participant.get(GROUPS).json()
    assert summary == {"id": group["id"], "name": "Điều phối", "avatar_url": None, "member_count": 2}
    conversation, = owner.get(CONVERSATIONS).json()
    assert conversation["group"] == summary
    assert conversation["membership_id"] == group["membership_id"]


def test_owner_can_add_member(owner, participant):
    path, _ = create(owner)
    with participant.socket() as invited:
        response = add(owner, path, participant)
        assert response.status_code == 200
        assert roles(response.json())[participant.id] == "member"
        assert invited.receive_json() == {"type": "group.member_added", "conversation_id": thread(path)}
    assert participant.get(path).status_code == 200


def test_duplicate_add_is_idempotent_and_does_not_rebroadcast(owner, participant):
    path, original = create(owner, participant, participant, owner)
    with participant.socket() as watcher:
        repeated = add(owner, path, participant)
        assert repeated.status_code == 200
        assert repeated.json() == original
        assert edit(owner, path, "Tên nhóm mới").status_code == 200
        assert watcher.receive_json() == {"type": "group.updated", "conversation_id": thread(path)}


def test_group_member_cannot_manage_group(owner, participant, newcomer):
    path, _ = create(owner, participant)
    assert participant.get(path).status_code == 200
    assert edit(participant, path, "Tên trái phép").status_code == 403
    assert add(participant, path, newcomer).status_code == 403
    assert remove(participant, path, owner).status_code == 403
    assert role(participant, path, participant, "owner").status_code == 403


def test_group_admin_manages_members_only(owner, participant, newcomer):
    path, _ = create(owner, participant)
    assert role(owner, path, participant, "admin").status_code == 200
    assert add(participant, path, newcomer).status_code == 200
    assert remove(participant, path, owner).status_code == 403
    assert remove(participant, path, participant).status_code == 403
    assert role(participant, path, newcomer, "admin").status_code == 403
    assert edit(participant, path, "Tên trái phép").status_code == 403
    assert remove(participant, path, newcomer).status_code == 204
    assert newcomer.get(path).status_code == 404


def test_member_sends_to_group_with_author_and_read_state(owner, participant):
    path, _ = create(owner, participant)
    group_id = thread(path)
    first = send(participant, group_id, "Chào cả nhóm")
    second = send(owner, group_id, "Xin chào")
    assert first["sender"]["display_name"] == "Thành viên nhóm"
    assert participant.get(messages_path(group_id)).json()["items"] == [first, second]
    assert participant.get(CONVERSATIONS).json()[0]["unread_count"] == 1
    assert participant.post(f"{CONVERSATIONS}/{group_id}/read", json={"message_id": second["id"]}).status_code == 204
    assert participant.get(CONVERSATIONS).json()[0]["unread_count"] == 0


def test_outsider_cannot_read_group_information_or_history(owner, participant, newcomer):
    path, _ = create(owner, participant)
    send(owner, thread(path))
    assert newcomer.get(path).status_code == 404
    assert newcomer.get(GROUPS).json() == []
    assert newcomer.get(CONVERSATIONS).json() == []
    assert newcomer.get(messages_path(thread(path))).status_code == 404


def test_outsider_cannot_send_to_group(owner, newcomer):
    path, _ = create(owner)
    assert newcomer.post(messages_path(thread(path)), json={"content": "Trái phép"}).status_code == 404


def test_new_member_cannot_read_history_preview_anchor_or_mark_before_join(owner, newcomer):
    path, _ = create(owner)
    group_id = thread(path)
    secret = send(owner, group_id, "Tin trước khi tham gia")
    assert add(owner, path, newcomer).status_code == 200
    assert newcomer.get(messages_path(group_id)).json() == {"items": [], "next_before": None}
    conversation, = newcomer.get(CONVERSATIONS).json()
    assert conversation["unread_count"] == 0 and conversation["last_message"] is None
    assert newcomer.get(messages_path(group_id), params={"before": secret["id"]}).status_code == 404
    assert newcomer.post(f"{CONVERSATIONS}/{group_id}/read", json={"message_id": secret["id"]}).status_code == 404
    latest = send(owner, group_id, "Tin sau khi tham gia")
    assert newcomer.get(messages_path(group_id)).json()["items"] == [latest]
    assert newcomer.get(CONVERSATIONS).json()[0]["unread_count"] == 1


def test_removed_member_cannot_read_new_group_messages_or_receive_them(owner, participant):
    path, _ = create(owner, participant)
    group_id = thread(path)
    direct_id = start_direct(owner, participant)
    with participant.socket() as removed, owner.socket() as retained:
        assert remove(owner, path, participant).status_code == 204
        assert retained.receive_json() == {"type": "group.member_removed", "conversation_id": group_id}
        assert removed.receive_json() == {"type": "conversations.invalidated"}
        send(owner, group_id, "Tin sau khi bị xóa")
        direct = send(owner, direct_id)
        assert removed.receive_json() == {"type": "message.new", "conversation_id": direct_id, "message": direct}
    assert participant.get(messages_path(group_id)).status_code == 404
    assert participant.get(path).status_code == 404
    assert participant.get(GROUPS).json() == []


def test_removed_member_cannot_send_or_mark_read(owner, participant):
    path, _ = create(owner, participant)
    group_id = thread(path)
    message = send(owner, group_id)
    assert remove(owner, path, participant).status_code == 204
    assert participant.post(messages_path(group_id), json={"content": "Sau khi bị xóa"}).status_code == 404
    assert participant.post(f"{CONVERSATIONS}/{group_id}/read", json={"message_id": message["id"]}).status_code == 404


def test_last_owner_must_transfer_before_removal_demotion_or_leave(owner, participant):
    path, _ = create(owner, participant)
    assert remove(owner, path, owner).status_code == 409
    assert role(owner, path, owner, "admin").status_code == 409
    assert owner.post(f"{path}/leave").status_code == 409
    with participant.socket() as watcher:
        transfer = role(owner, path, participant, "owner")
        assert transfer.status_code == 200
        assert roles(transfer.json()) == {owner.id: "admin", participant.id: "owner"}
        assert watcher.receive_json() == {"type": "group.member_role_updated", "conversation_id": thread(path)}
    assert remove(participant, path, owner).status_code == 204
    assert owner.get(path).status_code == 404


def test_offline_group_member_can_fetch_history_on_return(owner, participant):
    path, _ = create(owner, participant)
    assert participant.post("/api/auth/logout").status_code == 204
    expected = send(owner, thread(path), "Tin nhắn nhóm khi offline")
    returning = sign_in(owner.client, participant.credentials)
    assert returning.get(messages_path(thread(path))).json()["items"] == [expected]
    assert returning.get(CONVERSATIONS).json()[0]["unread_count"] == 1


def test_group_message_broadcasts_to_other_members_after_commit(owner, participant, newcomer):
    with participant.socket() as recipient, newcomer.socket() as third:
        path, _ = create(owner, participant, newcomer)
        group_id = thread(path)
        for connection in (recipient, third):
            assert connection.receive_json() == {"type": "group.created", "conversation_id": group_id}
        recipient.send_json({"type": "typing.start", "conversation_id": group_id})
        assert third.receive_json() == {
            "type": "typing.start", "conversation_id": group_id,
            "user_id": participant.id, "display_name": "Thành viên nhóm",
        }
        recipient.send_json({"type": "typing.stop", "conversation_id": group_id})
        assert third.receive_json()["type"] == "typing.stop"
        message = send(owner, group_id)
        for connection in (recipient, third):
            assert connection.receive_json() == {"type": "message.new", "conversation_id": group_id, "message": message}
            assert connection.receive_json() == {"type": "conversation.updated", "conversation_id": group_id}
        assert participant.get(messages_path(group_id)).json()["items"] == [message]


def test_upgrade_retains_preexisting_day3_direct_conversations_and_history(migration):
    config, settings = migration
    command.upgrade(config, "0003_direct_chat")
    engine = build_engine(settings)
    first, second = sorted((uuid4(), uuid4()))
    now = utc_now()
    conversation_id = uuid4()
    message_id = uuid4()
    password = secrets.token_urlsafe(24)
    with engine.begin() as db:
        db.execute(User.__table__.insert(), [
            {"id": first, "username": "old-admin", "display_name": "Admin cũ",
             "role": "admin", "password_hash": hash_password(password)},
            {"id": second, "username": "old-member", "display_name": "Member cũ",
             "role": "member", "password_hash": hash_password(secrets.token_urlsafe(24))},
        ])
        db.execute(Conversation.__table__.insert().values(
            id=conversation_id, type="direct", first_user_id=first, second_user_id=second,
            created_at=now, updated_at=now,
        ))
        day3_members = Table("conversation_members", MetaData(), autoload_with=db)
        db.execute(day3_members.insert(), [
            {"id": uuid4().hex, "conversation_id": conversation_id.hex, "user_id": user.hex,
             "joined_at": now, "last_read_at": now if user == first else None}
            for user in (first, second)
        ])
        db.execute(Message.__table__.insert().values(
            id=message_id, conversation_id=conversation_id, sender_id=second,
            content="Tin nhắn Day 3", created_at=now + timedelta(microseconds=1),
        ))
    engine.dispose()
    command.upgrade(config, "head")
    command.check(config)
    destination = settings.sqlite_path.parent / 'encrypted-history'
    migrate_legacy(settings, destination)
    settings = settings.model_copy(update={'sqlite_path': destination / 'securechat.sqlite3', 'uploads_path': destination / 'uploads'})
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as server:
        viewer = sign_in(server, {"username": "old-admin", "password": password})
        entry, = viewer.get(CONVERSATIONS).json()
        expected = {"id", "type", "peer", "last_message", "unread_count", "last_read_at"}
        assert set(entry) == expected and entry["type"] == "direct"
        assert entry["last_read_at"] == now.isoformat() + "Z"
        assert entry["id"] == str(conversation_id)
        assert viewer.get(messages_path(conversation_id)).json()["items"][0]["id"] == str(message_id)
        assert viewer.post(f"{CONVERSATIONS}/direct", json={"user_id": str(second)}).json()["id"] == str(conversation_id)
        assert send(viewer, conversation_id)["sender"]["id"] == str(first)


def test_revoked_group_session_cannot_connect_to_websocket(owner, participant):
    create(owner, participant)
    with participant.socket() as connected:
        assert owner.post(f"{ADMIN}/{participant.id}/revoke-sessions").status_code == 204
        with pytest.raises(WebSocketDisconnect):
            connected.receive_json()
    with pytest.raises(WebSocketDisconnect):
        with participant.socket():
            pytest.fail("The revoked session was accepted")


def test_member_leaves_and_rejoins_with_a_distinct_period(owner, participant):
    path, _ = create(owner, participant)
    group_id = thread(path)
    old_key = str(uuid4())
    old = send(participant, group_id, "Mốc trước khi rời", key=old_key)
    before = participant.get(path).json()["membership_id"]
    with owner.socket() as watcher:
        assert participant.post(f"{path}/leave").status_code == 204
        assert watcher.receive_json() == {"type": "group.member_left", "conversation_id": group_id}
    assert participant.post(messages_path(group_id), json={"content": "Sau khi rời"}).status_code == 404
    send(owner, group_id, "Trong thời gian vắng")
    assert add(owner, path, participant).status_code == 200
    after = participant.get(path).json()["membership_id"]
    assert before != after
    assert participant.get(messages_path(group_id)).json()["items"] == [old]
    retry = participant.post(messages_path(group_id), json={"content": old["content"], "client_id": old_key})
    assert retry.status_code == 201 and retry.json()["id"] == old["id"]
    with participant.socket() as rejoined:
        hub = owner.client.app.state.chat_hub
        timestamp = datetime.fromisoformat(old["created_at"]).replace(tzinfo=None)
        owner.client.portal.call(hub.publish_message, UUID(group_id), timestamp, old)
        # Only a data-free refresh can reach the new membership from this delayed broadcast.
        assert rejoined.receive_json() == {"type": "conversation.updated", "conversation_id": group_id}
        current = send(owner, group_id, "Sau khi tham gia lại")
        assert rejoined.receive_json()["message"] == current
        assert participant.get(messages_path(group_id)).json()["items"] == [old, current]
    with owner.client.app.state.session_factory() as db:
        periods = db.scalars(select(ConversationMember).where(
            ConversationMember.conversation_id == UUID(group_id),
            ConversationMember.user_id == UUID(participant.id),
        ).order_by(ConversationMember.joined_at)).all()
        assert len(periods) == 2
        assert periods[0].joined_at < periods[0].left_at < periods[1].joined_at
        assert periods[1].left_at is None


def test_locked_account_cannot_join_even_via_group_create(owner, participant):
    path, _ = create(owner)
    assert owner.post(f"{ADMIN}/{participant.id}/lock").status_code == 200
    assert add(owner, path, participant).status_code == 404
    assert owner.post(GROUPS, json={"name": "Nhóm lỗi", "member_ids": [participant.id]}).status_code == 404
    assert len(owner.get(GROUPS).json()) == 1
