from hashlib import sha256
from io import BytesIO
from uuid import UUID, uuid4

from alembic import command

from app import backup
from app.core.encryption import seal_message
from app.core.keyring import load_keyring
from app.db.session import build_engine
from app.models.account import User
from app.models.attachment import Attachment
from app.models.chat import Conversation, ConversationMember, Message
from app.models.messaging import GroupActivity, Mention
from app.services.messaging import fold
from app.services.storage import LocalStorageProvider
from test_chat import messages_path, send, start_direct
from test_day13 import participants  # noqa: F401
from test_groups import add, create, thread


def test_search_normalization_keeps_chinese_and_matches_vietnamese():
    assert fold('ĐIỆN thoại, 中文') == 'dien thoai, 中文'


def test_mentions_bind_account_and_enforce_group_role(participants):
    admin, alice, bob = participants
    group, _ = create(alice, bob)
    cid = thread(group)
    route = messages_path(cid)
    denied = bob.post(route, json={'content': 'Thông báo @all'})
    assert denied.status_code == 403
    mentioned = send(alice, cid, '@day13-bob @admin đã xong')
    assert mentioned['mention_labels'] == ['day13-bob']
    assert bob.get(f'{route}/{mentioned["id"]}').json()['mentioned']
    assert admin.get(f'{route}/{mentioned["id"]}').status_code == 404
    unread = next(item for item in bob.get('/api/conversations').json() if item['id'] == cid)
    assert unread['unread_mention_id'] == mentioned['id']
    assert bob.post(f'{route}/search', json={'mentioned': True}).json()['items'][0]['id'] == mentioned['id']
    with alice.client.app.state.session_factory() as db:
        row = db.get(Mention, (UUID(mentioned['id']), UUID(bob.id)))
        assert row is not None and row.label == 'day13-bob'
    assert send(alice, cid, '@all chú ý')['mention_labels'] == ['all']
    assert alice.post(route, json={'content': '@all lần nữa'}).status_code == 429


def test_group_activity_and_pins_use_current_and_historical_rights(participants):
    admin, alice, bob = participants
    group, _ = create(alice, bob)
    cid = thread(group)
    route = messages_path(cid)
    activity, = alice.get(route + '?include_events=true').json()['items']
    assert activity['system'] and 'đã tạo nhóm' in activity['content']
    assert alice.client.patch(f'{route}/{activity["id"]}', headers=alice.headers, json={'content': 'Giả mạo'}).status_code == 403
    item = send(alice, cid, 'Tài liệu kế toán')
    pin = f'/api/conversations/{cid}/pins'
    assert bob.post(f'{pin}/{item["id"]}', json={'notify': False}).status_code == 403
    assert alice.post(f'{pin}/{item["id"]}', json={'notify': False}).status_code == 204
    assert bob.get(pin).json()[0]['id'] == item['id']
    assert admin.get(pin).status_code == 404
    assert add(alice, group, admin).status_code == 200
    assert admin.get(pin).json() == []
    assert admin.post('/api/conversations/search', json={'query': 'tai lieu ke toan'}).json()['items'] == []
    assert bob.post('/api/conversations/search', json={'query': 'tai lieu ke toan'}).json()['items'][0]['id'] == item['id']
    assert alice.client.delete(f'{route}/{item["id"]}?recall=true', headers=alice.headers).status_code == 204
    assert bob.get(pin).json() == []
    with alice.client.app.state.session_factory() as db:
        assert db.get(GroupActivity, UUID(activity['id'])) is not None
        assert db.get(Message, UUID(activity['id'])).content != activity['content']


def test_saved_and_preferences_are_account_private(participants):
    _, alice, bob = participants
    cid = alice.post('/api/conversations/saved').json()['id']
    assert alice.post('/api/conversations/saved').json()['id'] == cid
    saved = send(alice, cid, 'Ghi chú riêng')
    assert bob.get(messages_path(cid)).status_code == 404
    assert alice.post(f'/api/groups/{cid}/members', json={'user_id': bob.id}).status_code == 404
    assert bob.post('/api/conversations/search', json={'query': 'Ghi chú riêng'}).json()['items'] == []
    assert alice.post('/api/conversations/search', json={'query': 'ghi chu rieng'}).json()['items'][0]['id'] == saved['id']

    direct = start_direct(alice, bob)
    pref = f'/api/conversations/{direct}/preferences'
    assert alice.client.patch(pref, headers=alice.headers, json={'pinned': True, 'muted': True, 'archived': True}).status_code == 200
    assert alice.get('/api/conversations/preferences').json()[direct]['muted']
    assert direct not in bob.get('/api/conversations/preferences').json()
    assert bob.get(f'/api/conversations/{direct}/presence').json() == {'presence': None}
    assert alice.client.patch(pref, headers=alice.headers, json={'share_presence': True}).status_code == 200
    assert bob.get(f'/api/conversations/{direct}/presence').json() == {'presence': 'offline'}
    with alice.socket():
        assert bob.get(f'/api/conversations/{direct}/presence').json() == {'presence': 'online'}


def test_readers_are_visible_to_sender_only(participants):
    admin, alice, bob = participants
    cid = start_direct(alice, bob)
    message = send(alice, cid, 'Tin thử xác nhận')
    path = f'{messages_path(cid)}/{message["id"]}/readers'
    assert alice.get(path).json() == []
    assert bob.post(f'/api/conversations/{cid}/read', json={'message_id': message['id']}).status_code == 204
    assert [person['id'] for person in alice.get(path).json()] == [bob.id]
    assert bob.get(path).status_code == 403
    assert admin.get(path).status_code == 404


def test_restore_and_migrate_day14_keeps_protected_rows_and_file(migration, tmp_path):
    config, settings = migration
    command.upgrade(config, '0009_push_subscriptions')
    owner, peer = sorted((uuid4(), uuid4()))
    conversation, message, file_id = uuid4(), uuid4(), uuid4()
    sample = 'Day 14 synthetic continuity'
    data = b'Synthetic file to verify migration continuity'
    key = f'{file_id.hex[:2]}/{file_id.hex}'
    keys = load_keyring(settings.data_key_file, 'data')
    LocalStorageProvider(settings.upload_directory, keys=keys).save(key, BytesIO(data), content_type='text/plain')
    encrypted = seal_message(keys, message, conversation, sample)
    engine = build_engine(settings)
    with engine.begin() as connection:
        connection.execute(User.__table__.insert(), [
            {'id': person, 'username': name, 'display_name': name, 'password_hash': 'synthetic fixture'}
            for person, name in [(owner, 'continuity-a'), (peer, 'continuity-b')]
        ])
        connection.execute(Conversation.__table__.insert().values(
            id=conversation, type='direct', first_user_id=owner, second_user_id=peer,
        ))
        connection.execute(ConversationMember.__table__.insert(), [
            {'conversation_id': conversation, 'user_id': person} for person in (owner, peer)
        ])
        connection.execute(Message.__table__.insert().values(
            id=message, conversation_id=conversation, sender_id=owner, content=encrypted,
        ))
        connection.execute(Attachment.__table__.insert().values(
            id=file_id, conversation_id=conversation, message_id=message, uploader_id=owner, position=0,
            original_filename='day14.txt', storage_key=key, mime_type='text/plain', file_extension='txt',
            file_size=len(data), sha256=sha256(data).hexdigest(),
        ))
    engine.dispose()
    snapshot, restored = tmp_path / 'snapshot', tmp_path / 'restored'
    backup.create_backup(settings, snapshot)
    assert backup.restore_backup(snapshot, restored, settings)['attachments'] == 1
    config.attributes['settings'] = settings.model_copy(update={
        'sqlite_path': restored / backup.DATABASE, 'uploads_path': restored / 'uploads',
    })
    command.upgrade(config, 'head')
    command.check(config)
    result = build_engine(config.attributes['settings'])
    with result.connect() as connection:
        assert {row.id for row in connection.execute(User.__table__.select())} == {owner, peer}
        assert connection.execute(Message.__table__.select()).one().content == encrypted
        assert connection.execute(Attachment.__table__.select()).one().sha256 == sha256(data).hexdigest()
    with LocalStorageProvider(restored / 'uploads', keys=keys).open(key) as stream:
        assert stream.read() == data
    result.dispose()
