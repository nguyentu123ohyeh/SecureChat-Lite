from datetime import timedelta
from uuid import UUID

from app.db.base import utc_now
from app.models.messaging import ConversationPreference
from test_chat import send, start_direct
from test_day13 import participants  # noqa: F401
from test_groups import create, thread


def patch(client, path, value):
    return client.client.patch(path, headers=client.headers, json=value)


def test_timed_mute_is_private_expires_and_filters_push_display(participants):
    outsider, alice, bob = participants
    cid = start_direct(alice, bob)
    message = send(alice, cid, 'Synthetic private notification')
    preferences = f'/api/conversations/{cid}/preferences'
    display = f'/api/push/display/{cid}/{message["id"]}'
    assert outsider.get(display).status_code == 404
    assert patch(outsider, preferences, {'mute_hours': 1}).status_code == 404
    for hours in (1, 8, 24):
        assert patch(bob, preferences, {'mute_hours': hours}).json()['muted']
        assert bob.get('/api/conversations/preferences').json()[cid]['muted_until'].endswith('Z')
        assert bob.get(display).status_code == 404
    with alice.client.app.state.session_factory() as db:
        row = db.get(ConversationPreference, (UUID(bob.id), UUID(cid)))
        row.muted_until = utc_now() - timedelta(seconds=1)
        db.commit()
    assert bob.get(display).json() == {'count': 1, 'sender': None, 'content': None}
    assert patch(bob, preferences, {'muted': True}).json()['muted_until'] is None
    assert bob.get(display).status_code == 404
    assert patch(bob, preferences, {'muted': False}).json()['muted'] is False


def test_preview_defaults_private_respects_account_settings_and_read_badge(participants):
    _, alice, bob = participants
    cid = start_direct(alice, bob)
    message = send(alice, cid, 'Day 18 synthetic preview')
    display = f'/api/push/display/{cid}/{message["id"]}'
    assert bob.get(display).json()['sender'] is None
    assert bob.get(display).headers['cache-control'] == 'no-store'
    assert patch(bob, '/api/push/preview', {'mode': 'sender'}).status_code == 200
    result = bob.get(display).json()
    assert result['sender'] and result['content'] is None
    assert patch(bob, '/api/push/preview', {'mode': 'content'}).status_code == 200
    assert bob.get(display).json()['content'] == 'Day 18 synthetic preview'
    assert alice.get('/api/push/preview').json()['mode'] == 'generic'
    assert bob.get('/api/push/badge').json() == {'count': 1}
    assert bob.post(f'/api/conversations/{cid}/read', json={'message_id': message['id']}).status_code == 204
    assert bob.get('/api/push/badge').json() == {'count': 0}


def test_presence_only_shared_with_authorized_direct_peer(participants):
    outsider, alice, bob = participants
    cid = start_direct(alice, bob)
    endpoint = f'/api/conversations/{cid}/presence'
    assert bob.get(endpoint).json() == {'presence': None}
    assert patch(alice, f'/api/conversations/{cid}/preferences', {'share_presence': True}).status_code == 200
    assert bob.get(endpoint).json() == {'presence': 'offline'}
    assert outsider.get(endpoint).status_code == 404
    group, _ = create(alice, bob)
    assert bob.get(f'/api/conversations/{thread(group)}/presence').status_code == 404
    assert patch(alice, f'/api/conversations/{cid}/preferences', {'share_presence': False}).status_code == 200
    assert bob.get(endpoint).json() == {'presence': None}


def test_pin_choices_only_dispatch_notifications_when_requested(participants, monkeypatch):
    outsider, alice, bob = participants
    group, _ = create(alice, bob)
    cid = thread(group)
    first = send(alice, cid, 'Silent pin')
    second = send(alice, cid, 'Announced pin')
    calls = []

    async def push(conversation, identifier, kind, recipients, actor):
        calls.append((str(conversation), str(identifier), kind, str(actor)))

    monkeypatch.setattr(alice.client.app.state.chat_hub, 'push_activity', push)
    assert alice.post(f'/api/conversations/{cid}/pins/{first["id"]}', json={'notify': False}).status_code == 204
    assert calls == []
    assert bob.post(f'/api/conversations/{cid}/pins/{second["id"]}', json={'notify': True}).status_code == 403
    assert alice.post(f'/api/conversations/{cid}/pins/{second["id"]}', json={'notify': True}).status_code == 204
    assert calls == [(cid, second['id'], 'pin', alice.id)]
    assert outsider.get(f'/api/push/display/{cid}/{second["id"]}?kind=pin').status_code == 404


def test_draft_encryption_key_is_bound_to_live_session(participants):
    _, alice, bob = participants
    route = '/api/auth/draft-key'
    first = alice.get(route)
    assert len(first.json()['key']) == 64 and first.headers['cache-control'] == 'no-store'
    assert alice.get(route).json() == first.json()
    assert bob.get(route).json() != first.json()
    assert alice.post('/api/auth/logout').status_code == 204
    assert alice.get(route).status_code == 401


def test_device_draft_scope_is_distinct_and_bound_to_live_session(participants):
    _, alice, bob = participants
    route = '/api/auth/draft-scope'
    first = alice.get(route)
    scope = first.json()['scope']
    assert set(first.json()) == {'scope'} and len(scope) == 64
    assert first.headers['cache-control'] == 'no-store'
    assert alice.get(route).json() == first.json()
    assert alice.get('/api/auth/draft-key').json()['key'] != scope
    assert bob.get(route).json() != first.json()
    assert alice.post('/api/auth/logout').status_code == 204
    assert alice.get(route).status_code == 401
