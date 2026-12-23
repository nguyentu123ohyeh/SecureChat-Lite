from io import BytesIO
from datetime import UTC, datetime, timedelta

from PIL import Image
from starlette.websockets import WebSocketDisconnect
import pytest
from pyotp import TOTP
from app.api import auth
from app.services import mfa

from test_chat import chat_admin, member, sign_in, start_direct  # noqa: F401


def picture():
    with BytesIO() as data:
        Image.new('RGB', (40, 80), 'orange').save(data, 'PNG')
        return data.getvalue()


def test_revoke_devices_by_owner_only_and_keep_the_current_session(chat_admin):
    actor = member(chat_admin, 'phase4-session', 'Device fixture')
    peer = member(chat_admin, 'phase4-peer', 'Peer fixture')
    other = sign_in(actor.client, actor.credentials)
    third = sign_in(actor.client, actor.credentials)
    peer_id = next(item['id'] for item in peer.get('/api/auth/devices').json() if item['current'])
    ids = {item['current']: item['id'] for item in other.get('/api/auth/devices').json() if item['current']}
    path = f"/api/auth/devices/{ids[True]}"
    assert actor.client.patch(path, headers=actor.headers, json={'label': 'Thiết bị thử'}).status_code == 204
    assert actor.client.delete(f'/api/auth/devices/{peer_id}', headers=actor.headers).status_code == 404
    with other.socket() as socket:
        assert actor.client.delete(path, headers=actor.headers).status_code == 204
        with pytest.raises(WebSocketDisconnect):
            socket.receive_json()
    assert other.get('/api/auth/me').status_code == 401
    assert other.post('/api/auth/activity').status_code == 401
    assert actor.client.delete('/api/auth/devices/others', headers=actor.headers).status_code == 204
    assert third.get('/api/auth/me').status_code == 401
    assert actor.get('/api/auth/me').status_code == 200
    assert peer.get('/api/auth/me').status_code == 200


def test_profile_validation_and_realtime(chat_admin):
    actor = member(chat_admin, 'phase4-profile', 'Profile fixture')
    peer = member(chat_admin, 'phase4-viewer', 'Viewer fixture')
    direct = start_direct(actor, peer)
    route = '/api/profiles/me'
    assert actor.client.patch(route, headers=actor.headers, json={'display_name': 'Profile', 'role': 'admin'}).status_code == 422
    with peer.socket() as socket:
        result = actor.client.patch(route, headers=actor.headers, json={'display_name': 'Tên mẫu', 'bio': 'Giới thiệu mẫu'})
        assert result.status_code == 200
        event = socket.receive_json()
        assert event['type'] == 'profile.updated' and event['conversation_id'] == direct
        assert event['profile']['display_name'] == 'Tên mẫu'
    assert actor.client.post(route + '/avatar', headers=actor.headers, content=b'<svg/>').status_code == 415
    result = actor.client.post(route + '/avatar', headers=actor.headers, content=picture())
    assert result.status_code == 200
    avatar_url = result.json()['avatar_url']
    delivered = peer.get(avatar_url)
    assert delivered.status_code == 200 and delivered.headers['content-type'] == 'image/jpeg'
    assert delivered.headers['cache-control'] == 'private, no-store'
    assert actor.client.get(avatar_url, headers={'Cookie': 'securechat_session=invalid'}).status_code == 401
    assert actor.client.delete(route + '/avatar', headers=actor.headers).status_code == 200
    assert peer.get(avatar_url).status_code == 404


def test_department_avatar_manager_permission_does_not_grant_chat_access(chat_admin):
    manager = member(chat_admin, 'phase4-manager', 'Manager fixture')
    employee = member(chat_admin, 'phase4-employee', 'Employee fixture')
    outside = member(chat_admin, 'phase4-outside', 'Outside fixture')
    resource = '/api/admin/departments'
    identifier = chat_admin.post(resource, json={'name': 'Phòng ban mẫu'}).json()['id']
    for actor, role in [(manager, 'manager'), (employee, 'member')]:
        assert chat_admin.client.put(f'{resource}/{identifier}/members/{actor.id}',
                                     headers=chat_admin.headers, json={'role': role}).status_code == 204
    avatar = f'/api/organization/departments/{identifier}/avatar'
    assert employee.client.post(avatar, headers=employee.headers, content=picture()).status_code == 404
    assert manager.client.post(avatar, headers=manager.headers, content=picture()).status_code == 204
    assert employee.get(avatar).status_code == 200
    assert outside.get(avatar).status_code == 404
    assert manager.get('/api/organization').json()['departments'][0]['avatar_url'].startswith(avatar + '?v=')
    assert manager.client.delete(avatar, headers=manager.headers).status_code == 204
    assert employee.get(avatar).status_code == 404


def test_verified_login_secondary_factor_replay_expiry_and_recovery(chat_admin, monkeypatch):
    actor = member(chat_admin, 'phase4-verify', 'Verification fixture')
    attacker = member(chat_admin, 'phase4-proof', 'Other account fixture')
    now = datetime.now(UTC).replace(tzinfo=None)
    monkeypatch.setattr(auth, 'utc_now', lambda: now)
    monkeypatch.setattr(mfa, 'utc_now', lambda: now)
    root = '/api/auth'
    enroll = actor.post(root + '/verification/setup', json={'password': actor.credentials['password']})
    assert enroll.status_code == 200
    totp = TOTP(enroll.json()['secret'])
    code = totp.at(now.replace(tzinfo=UTC))
    setup = actor.post(root + '/verification/enable', json={'code': code})
    assert setup.status_code == 200
    recovery = setup.json()['recovery_codes'][0]

    def open_request():
        response = actor.client.post(root + '/login', json=actor.credentials, headers={'Cookie': ''})
        assert response.status_code == 202
        assert response.json()['expires_in'] == 180
        assert response.cookies.get(auth.COOKIE_NAME) is None
        token = response.cookies.get(mfa.CHALLENGE_COOKIE)
        assert token
        return {'Cookie': f'{mfa.CHALLENGE_COOKIE}={token}'}

    with actor.socket() as socket:
        unverified = open_request()
        assert socket.receive_json() == {'type': 'login.notice'}
    assert actor.client.get('/api/conversations', headers=unverified).status_code == 401
    def complete(headers, value=''):
        return actor.client.post(root + '/challenge', json={'code': value}, headers=headers)
    assert complete(unverified, code).status_code == 403
    assert complete(unverified, 'not-the-code').status_code == 403
    now += timedelta(seconds=35)
    assert complete(unverified, totp.at(now.replace(tzinfo=UTC))).status_code == 200
    assert complete(unverified, code).status_code == 410
    second = open_request()
    request_id = actor.get(root + '/verification/requests').json()[0]['id']
    assert attacker.post(f'{root}/verification/requests/{request_id}', json={'approve': True}).status_code == 404
    assert actor.post(f'{root}/verification/requests/{request_id}', json={'approve': False}).status_code == 204
    assert complete(second).status_code == 410
    now += timedelta(seconds=185)
    third = open_request()
    now += timedelta(seconds=185)
    assert complete(third, recovery).status_code == 410
    fourth = open_request()
    for _ in range(5):
        assert complete(fourth, 'not-the-code').status_code == 403
    assert complete(fourth, recovery).status_code == 429
    now += timedelta(seconds=35)
    fifth = open_request()
    assert complete(fifth, recovery).status_code == 200
    now += timedelta(seconds=35)
    sixth = open_request()
    assert complete(sixth, recovery).status_code == 403
    request_id = actor.get(root + '/verification/requests').json()[0]['id']
    assert actor.post(f'{root}/verification/requests/{request_id}', json={'approve': True}).status_code == 204
    assert complete(sixth).status_code == 200
