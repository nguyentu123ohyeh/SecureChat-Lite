import hashlib
import secrets
import struct
from uuid import uuid4

import pytest

from test_attachments import image_bytes, pdf_bytes
from test_chat import member, messages_path, send, sign_in, start_direct
from test_groups import add, create, thread


@pytest.fixture
def participants(client, credentials):
    admin = sign_in(client, credentials)
    alice = member(admin, 'day13-alice', 'Người thử A')
    bob = member(admin, 'day13-bob', 'Người thử B')
    return admin, alice, bob


def test_reply_access_edit_hide_and_recall(participants):
    admin, alice, bob = participants
    conversation = start_direct(alice, bob)
    path = messages_path(conversation)
    original = send(alice, conversation, 'Mốc dữ liệu giả')
    original_url = f"{path}/{original['id']}"
    response = bob.post(path, json={'content': 'Đã đọc 🙂', 'reply_to_id': original['id']})
    assert response.status_code == 201
    reply = response.json()
    assert reply['reply']['sender']['id'] == alice.id
    assert admin.get(original_url).status_code == 404
    assert bob.client.patch(original_url, headers=bob.headers, json={'content': 'Không được phép'}).status_code == 403
    with bob.socket() as ws:
        edit = alice.client.patch(original_url, headers=alice.headers, json={'content': 'Nội dung đã sửa'})
        assert edit.status_code == 200 and edit.json()['edited_at']
        assert ws.receive_json()['type'] == 'message.changed'
        assert bob.get(f"{path}/{reply['id']}").json()['reply']['content'] == 'Nội dung đã sửa'
    assert bob.client.delete(original_url, headers=bob.headers).status_code == 204
    assert bob.get(original_url).status_code == 404
    assert alice.get(original_url).status_code == 200
    assert bob.get(f"{path}/{reply['id']}").json()['reply'] is None
    assert alice.client.delete(original_url + '?recall=true', headers=alice.headers).status_code == 204
    assert alice.get(original_url).status_code == 404


def test_reply_preview_never_discloses_before_join(participants):
    admin, alice, bob = participants
    path, _ = create(alice, bob)
    group = thread(path)
    source = send(alice, group, 'Chỉ thành viên ban đầu')
    assert add(alice, path, admin).status_code == 200
    with admin.socket() as ws:
        response = alice.post(messages_path(group), json={'content': 'Trả lời', 'reply_to_id': source['id']})
        assert response.status_code == 201 and response.json()['reply']['id'] == source['id']
        event = ws.receive_json()
        assert event['message']['reply'] is None
        viewer = admin.get(f"{messages_path(group)}/{response.json()['id']}").json()
        assert viewer['has_reply'] and viewer['reply'] is None


def test_forward_copies_attachment_without_granting_source_access(participants):
    admin, alice, bob = participants
    source = start_direct(alice, bob)
    target = start_direct(alice, admin)
    data = pdf_bytes()
    name = 'Bản thử 中文 & +.pdf'
    route = messages_path(source).removesuffix('/messages') + '/attachments'
    assert alice.post(route, data={'sha256': '["wrong"]'}, files={'files': (name, data, 'application/pdf')}).status_code == 422
    upload = alice.post(route, files={'files': (name, data, 'application/pdf')})
    assert upload.status_code == 201
    item = upload.json()
    href = f"{messages_path(source)}/{item['id']}/forward"
    fields = {'conversation_id': target, 'client_id': str(uuid4())}
    assert admin.post(href, json=fields).status_code == 404
    assert bob.post(href, json=fields).status_code == 404
    forwarded = alice.post(href, json=fields)
    assert forwarded.status_code == 201 and forwarded.json()['forwarded']
    assert alice.post(href, json=fields).json()['id'] == forwarded.json()['id']
    original = item['attachments'][0]['id']
    copy = forwarded.json()['attachments'][0]['id']
    assert original != copy
    assert admin.get(f'/api/attachments/{original}/download').status_code == 404
    response = admin.get(f'/api/attachments/{copy}/download')
    assert response.status_code == 200 and response.content == data
    assert response.headers['x-content-sha256'] == hashlib.sha256(data).hexdigest()
    assert bob.get(f'/api/attachments/{copy}/download').status_code == 404


def test_avatar_owner_and_member_scope(participants):
    admin, alice, bob = participants
    path, _ = create(alice, bob)
    route = path + '/avatar'
    data = image_bytes('png')
    assert bob.post(route, content=data).status_code == 403
    assert alice.post(route, content=b'not raster').status_code == 415
    upload = alice.post(route, content=data)
    assert upload.status_code == 200 and upload.json()['avatar_url'].startswith(route)
    assert bob.get(route).headers['content-type'] == 'image/jpeg'
    assert admin.get(route).status_code == 404


def test_mp4_signature_and_download(participants):
    _, alice, bob = participants
    cid = start_direct(alice, bob)
    route = f'/api/conversations/{cid}/attachments'

    def box(kind, content):
        return struct.pack('>I4s', len(content) + 8, kind) + content

    data = box(b'ftyp', b'isom\0\0\0\0') + box(b'moov', b'') + box(b'mdat', b'synthetic')
    assert alice.post(route, files={'files': ('movie.mp4', b'invalid', 'video/mp4')}).status_code == 415
    response = alice.post(route, files={'files': ('movie.mp4', data, 'video/mp4')})
    assert response.status_code == 201
    ident = response.json()['attachments'][0]['id']
    assert bob.get(f'/api/attachments/{ident}/download').content == data


def test_change_password_revokes_other_sessions(participants):
    _, alice, _ = participants
    another = sign_in(alice.client, alice.credentials)
    replacement = secrets.token_urlsafe(24)
    response = alice.post('/api/auth/password', json={
        'current_password': alice.credentials['password'], 'new_password': replacement,
    })
    assert response.status_code == 204
    assert alice.get('/api/auth/me').status_code == another.get('/api/auth/me').status_code == 401
    assert alice.client.post('/api/auth/login', headers={'Cookie': ''}, json=alice.credentials).status_code == 401
    restored = sign_in(alice.client, {**alice.credentials, 'password': replacement})
    assert restored.id == alice.id


def test_auth_logs_only_outcome_counts(participants, caplog):
    _, alice, _ = participants
    secret = secrets.token_urlsafe(24)
    with caplog.at_level('INFO', logger='uvicorn.error'):
        rejected = alice.post('/api/auth/password', json={'current_password': secret, 'new_password': 'short'})
        assert rejected.status_code == 422 and secret not in rejected.text
        alice.client.app.state.auth_telemetry.flush()
    assert 'SecureChat authentication outcomes' in caplog.text
    assert secret not in caplog.text and alice.token not in caplog.text and alice.credentials['password'] not in caplog.text
    assert alice.token not in repr(alice) and alice.credentials['password'] not in repr(alice)
