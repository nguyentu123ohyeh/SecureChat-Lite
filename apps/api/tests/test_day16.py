from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.base import utc_now
from app.main import create_app
from app.models.account import Session
from test_chat import messages_path, send
from test_day13 import participants  # noqa: F401
from test_groups import add, create, thread


def test_idle_policy_in_production(client, credentials, monkeypatch):
    from app.api import auth as auth_api
    from app.services import auth

    origin = 'https://securechat.example.test'
    settings = client.app.state.settings.model_copy(update={'environment': 'production', 'web_origins': (origin,)})
    with TestClient(create_app(settings), base_url=origin) as browser:
        assert browser.post('/api/auth/login', headers={'Origin': origin}, json=credentials).status_code == 200
        with browser.app.state.session_factory() as db:
            expiry = db.scalar(select(Session.expires_at))
            assert timedelta(minutes=19) < expiry - utc_now() <= timedelta(minutes=20)
        assert browser.get('/api/auth/me').status_code == 200
        monkeypatch.setattr(auth_api, 'utc_now', lambda: expiry - timedelta(minutes=1))
        monkeypatch.setattr(auth, 'utc_now', lambda: expiry - timedelta(minutes=1))
        assert browser.post('/api/auth/activity', headers={'Origin': origin}).status_code == 204
        with browser.app.state.session_factory() as db:
            extended = db.scalar(select(Session.expires_at))
        assert extended > expiry
        monkeypatch.setattr(auth, 'utc_now', lambda: extended + timedelta(seconds=1))
        assert browser.get('/api/auth/me').status_code == 401
        assert browser.post('/api/auth/activity', headers={'Origin': origin}).status_code == 401


def test_pins_return_all_authorized_and_deliver_each_invalidation(participants):
    outsider, owner, peer = participants
    route, _ = create(owner, peer)
    cid = thread(route)
    prefix = f'/api/conversations/{cid}/pins'
    pins = [send(owner, cid, f'Pin sample {index}')['id'] for index in range(3)]
    with peer.socket() as socket:
        for identifier in pins:
            assert owner.post(f'{prefix}/{identifier}', json={'notify': False}).status_code == 204
            assert socket.receive_json() == {'type': 'pins.changed', 'conversation_id': cid}
        assert {item['id'] for item in peer.get(prefix).json()} == set(pins)
        assert owner.client.delete(f'{prefix}/{pins[1]}', headers=owner.headers).status_code == 204
        assert socket.receive_json() == {'type': 'pins.changed', 'conversation_id': cid}
        assert {item['id'] for item in peer.get(prefix).json()} == {pins[0], pins[2]}
    assert add(owner, route, outsider).status_code == 200
    assert outsider.get(prefix).json() == []
    assert outsider.get(f'{messages_path(cid)}/{pins[0]}').status_code == 404
