import struct
from uuid import UUID

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from sqlalchemy import select

from app.models.push import PushSubscription
from app.services.push import WebPush, urlsafe, valid_endpoint
from test_chat import messages_path, send, start_direct
from test_day13 import participants  # noqa: F401  Registers the shared fixture.
from test_groups import add, create, thread


def test_search_scope_and_recall_placeholder(participants):
    admin, alice, bob = participants
    group, _ = create(alice, bob)
    conversation = thread(group)
    path = messages_path(conversation)
    secret = send(alice, conversation, 'Chỉ thành viên trước khi tham gia')
    query = {'query': 'thành VIÊN'}
    assert admin.post(path + '/search', json=query).status_code == 404
    assert add(alice, group, admin).status_code == 200
    assert admin.post(path + '/search', json=query).json()['items'] == []
    assert [item['id'] for item in bob.post(path + '/search', json=query).json()['items']] == [secret['id']]
    url = f"{path}/{secret['id']}"
    assert alice.client.delete(url + '?recall=true', headers=alice.headers).status_code == 204
    assert bob.get(url).status_code == 404
    placeholder = bob.get(url + '?include_recalled=true').json()
    assert placeholder['recalled'] and not placeholder['content'] and not placeholder['attachments']
    assert admin.get(url + '?include_recalled=true').status_code == 404
    assert bob.post(path + '/search', json=query).json()['items'] == []


def test_video_range_uses_existing_authorization(participants):
    admin, alice, bob = participants
    conversation = start_direct(alice, bob)

    def box(kind, content):
        return struct.pack('>I4s', len(content) + 8, kind) + content

    data = box(b'ftyp', b'isom\0\0\0\0') + box(b'moov', b'') + box(b'mdat', b'synthetic')
    sent = alice.post(f'/api/conversations/{conversation}/attachments',
                      files={'files': ('test.mp4', data, 'video/mp4')}).json()
    url = f"/api/attachments/{sent['attachments'][0]['id']}/preview"
    response = bob.client.get(url, headers=bob.headers | {'Range': 'bytes=2-8'})
    assert response.status_code == 206 and response.content == data[2:9]
    assert response.headers['content-range'] == f'bytes 2-8/{len(data)}'
    assert response.headers['cache-control'] == 'no-store'
    assert bob.client.get(url, headers=bob.headers | {'Range': 'bytes=-3'}).content == data[-3:]
    assert bob.client.get(url, headers=bob.headers | {'Range': 'bytes=999-'}).status_code == 416
    assert admin.client.get(url, headers=admin.headers | {'Range': 'bytes=0-1'}).status_code == 404
    assert bob.client.get(url, headers={'Cookie': '', 'Range': 'bytes=0-1'}).status_code == 401


def test_private_push_session_and_audience(participants, tmp_path, monkeypatch):
    admin, alice, bob = participants
    key = ec.generate_private_key(ec.SECP256R1())
    pem = tmp_path / 'push.pem'
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    service = WebPush(alice.client.app.state.session_factory, pem, 'https://example.invalid')
    alice.client.app.state.web_push = service
    expected = []
    monkeypatch.setattr('app.services.push.webpush', lambda subscription, payload, **options:
                        expected.append((subscription['endpoint'], payload)))
    public = urlsafe(key.public_key().public_bytes(serialization.Encoding.X962,
                                                  serialization.PublicFormat.UncompressedPoint))
    for actor, label in [(alice, 'alice'), (bob, 'bob'), (admin, 'admin')]:
        data = {'endpoint': f'https://fcm.googleapis.com/fcm/send/{label}',
                'keys': {'p256dh': public, 'auth': urlsafe(bytes(16))}}
        assert actor.post('/api/push/subscription', json=data).status_code == 204
        response = actor.get('/api/push/settings')
        assert response.json()['enabled'] and response.headers['cache-control'] == 'no-store'
    assert not valid_endpoint('https://fcm.googleapis.com.example.invalid/send')
    assert not valid_endpoint('https://fcm.googleapis.com@127.0.0.1/send')
    assert not valid_endpoint('https://fcm.googleapis.com:8080/send')
    assert valid_endpoint('https://web.push.apple.com/Qw')
    with service.factory() as db:
        stored = db.scalars(select(PushSubscription)).all()
        assert len(stored) == 3 and all('googleapis' not in item.ciphertext for item in stored)

    conversation = start_direct(alice, bob)
    message = send(alice, conversation, 'Nội dung riêng tư')
    service.deliver(UUID(conversation), UUID(message['id']))
    assert len(expected) == 1 and expected[0][0].endswith('/bob')
    assert conversation in expected[0][1] and 'Nội dung riêng tư' not in expected[0][1]
    expected.clear()
    assert bob.post('/api/auth/logout').status_code == 204
    service.deliver(UUID(conversation), UUID(message['id']))
    assert not expected


def test_provider_removes_expired_subscription_without_logging_its_address(participants, tmp_path, monkeypatch, caplog):
    from pywebpush import WebPushException
    from requests import Response

    _, alice, bob = participants
    key = ec.generate_private_key(ec.SECP256R1())
    pem = tmp_path / 'fixture-push.pem'
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
    service = WebPush(alice.client.app.state.session_factory, pem, 'https://example.invalid')
    alice.client.app.state.web_push = service
    endpoint = 'https://fcm.googleapis.com/fcm/send/private-synthetic-identity'
    assert bob.post('/api/push/subscription', json={
        'endpoint': endpoint,
        'keys': {'p256dh': service.public_key, 'auth': urlsafe(bytes(16))},
    }).status_code == 204
    assert bob.get('/api/push/settings').json()['enabled']

    def expired(*_args, **_kwargs):
        response = Response()
        response.status_code = 410
        response.url = endpoint
        raise WebPushException(f'Subscription expired: {endpoint}', response=response)

    monkeypatch.setattr('app.services.push.webpush', expired)
    conversation = start_direct(alice, bob)
    message = send(alice, conversation, 'Tin thử Push riêng tư')
    with caplog.at_level('INFO', logger='app.services.push'):
        service.deliver(UUID(conversation), UUID(message['id']))
    assert not bob.get('/api/push/settings').json()['enabled']
    assert 'HTTP 410' in caplog.text
    assert endpoint not in caplog.text
    assert 'Tin thử Push riêng tư' not in caplog.text
