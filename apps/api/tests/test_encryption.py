import hashlib
import sqlite3
from contextlib import closing
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import backup, encrypt_legacy
from app.core.encryption import CHUNK_SIZE
from app.core.keyring import ProtectionError, generate_keyring, load_keyring
from app.main import create_app
from app.models.attachment import Attachment
from app.models.chat import Message
from test_attachments import pdf_bytes, sent_file, upload
from test_chat import member, messages_path, send, sign_in, start_direct
from test_groups import create, thread

MARKER = 'SecureChat synthetic message marker for byte-level verification 79a4219'


def build_history(client, credentials):
    owner = sign_in(client, credentials)
    reader = member(owner, 'data-protection-reader', 'Data Protection Member')
    direct = start_direct(owner, reader)
    first = send(owner, direct, MARKER)
    group, _ = create(owner, reader)
    second = send(reader, thread(group), MARKER)
    body = pdf_bytes()
    path, public = sent_file(upload(owner, thread(group), 'fixture.pdf', body))
    return owner, reader, direct, group, first, second, body, path, public


def test_db_wal_shm_attachments_and_archive_exclude_plaintext(client, credentials, tmp_path):
    settings = client.app.state.settings
    with closing(sqlite3.connect(settings.sqlite_path)) as keeper:
        assert keeper.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
        # Keep an actual read snapshot open to retain the WAL even when each app session
        # closes its physical connection. Inspect both sidecars while writes are retained.
        keeper.execute('BEGIN')
        keeper.execute('SELECT count(*) FROM messages').fetchone()
        _, reader, direct, group, first, second, body, path, _ = build_history(client, credentials)
        for suffix in ('', '-wal', '-shm'):
            raw = settings.sqlite_path.with_name(settings.sqlite_path.name + suffix)
            assert raw.is_file() and MARKER.encode() not in raw.read_bytes()
        with client.app.state.session_factory() as db:
            ciphertext = list(db.scalars(select(Message.content)))
            assert ciphertext[0] != ciphertext[1]
            row = db.scalar(select(Attachment))
            disk = settings.upload_directory / row.storage_key
            assert not disk.read_bytes().startswith(b'%PDF-') and body not in disk.read_bytes()
        assert reader.get(messages_path(direct)).json()['items'] == [first]
        assert reader.get(messages_path(thread(group))).json()['items'][0] == second
        assert hashlib.sha256(reader.get(f'{path}/download').content).digest() == hashlib.sha256(body).digest()
        destination = tmp_path / 'protected-backup'
        assert backup.create_backup(settings, destination)['attachments'] == 1
        assert {file.name for file in destination.iterdir()} == {backup.ARCHIVE}
        payload = (destination / backup.ARCHIVE).read_bytes()
        assert MARKER.encode() not in payload and b'SQLite format 3' not in payload and body not in payload
        if settings.data_key_file.read_bytes() in payload or settings.backup_key_file.read_bytes() in payload:
            pytest.fail('A private key file appeared in the backup bytes')


def test_corrupted_message_and_attachment_fail_closed(client, credentials):
    _, reader, direct, _, first, _, _, path, public = build_history(client, credentials)
    with client.app.state.session_factory() as db:
        message = db.get(Message, UUID(first['id']))
        message.content = message.content[:40] + ('A' if message.content[40] != 'A' else 'B') + message.content[41:]
        attachment = db.get(Attachment, UUID(public['id']))
        disk = client.app.state.storage.root / attachment.storage_key
        db.commit()
    damaged = bytearray(disk.read_bytes())
    damaged[-1] ^= 1
    disk.write_bytes(damaged)
    for result in (reader.get(messages_path(direct)), reader.get(f'{path}/download')):
        assert result.status_code == 503
        assert result.json() == {'detail': 'Protected data unavailable'}


def test_multiframe_upload_and_truncated_blob(client, credentials):
    owner = sign_in(client, credentials)
    reader = member(owner, 'data-stream-reader', 'Stream Member')
    payload = b'x' * (2 * CHUNK_SIZE) + b'last bytes'
    path, _ = sent_file(upload(owner, start_direct(owner, reader), 'large.txt', payload, mime='text/plain'))
    assert reader.get(f'{path}/download').content == payload
    with client.app.state.session_factory() as db:
        disk = client.app.state.storage.root / db.scalar(select(Attachment)).storage_key
    assert payload not in disk.read_bytes()
    with disk.open('r+b') as stream:
        stream.truncate(disk.stat().st_size - 32)
    assert reader.get(f'{path}/download').status_code == 503


def test_missing_wrong_and_rotated_data_keyring(client, credentials, tmp_path):
    _, reader, direct, _, first, _, _, _, _ = build_history(client, credentials)
    settings = client.app.state.settings
    wrong = settings.data_key_file.parent / 'wrong.json'
    generate_keyring(wrong, 'data')
    for path in (None, wrong):
        with pytest.raises(ProtectionError):
            with TestClient(create_app(settings.model_copy(update={'data_key_file': path}))):
                pytest.fail('Backend opened protected data without the required keys')
    rotated = settings.data_key_file.parent / 'rotated.json'
    generate_keyring(rotated, 'data', settings.data_key_file)
    previous = load_keyring(settings.data_key_file, 'data')
    next_ring = load_keyring(rotated, 'data')
    assert next_ring.active != previous.active and next_ring.keys.keys() > previous.keys.keys()
    with pytest.raises(FileExistsError):
        generate_keyring(rotated, 'data', settings.data_key_file)
    with TestClient(create_app(settings.model_copy(update={'data_key_file': rotated}))) as restarted:
        signed_in = sign_in(restarted, reader.credentials)
        assert signed_in.get(messages_path(direct)).json()['items'] == [first]
        after = send(signed_in, direct, 'Message under new key')
        with restarted.app.state.session_factory() as db:
            assert next_ring.active in db.get(Message, UUID(after['id'])).content[:39]


def test_wrong_backup_key_or_missing_data_key_cannot_publish_restore(client, credentials, tmp_path):
    build_history(client, credentials)
    settings = client.app.state.settings
    source = tmp_path / 'source'
    destination = tmp_path / 'never-published'
    backup.create_backup(settings, source)
    wrong = settings.backup_key_file.parent / 'unrelated-backup.json'
    generate_keyring(wrong, 'backup')
    for update in ({'backup_key_file': wrong}, {'data_key_file': None}):
        with pytest.raises(ProtectionError):
            backup.restore_backup(source, destination, settings.model_copy(update=update))
        assert not destination.exists()


def test_migration_keeps_legacy_data_and_survives_interruption(client, credentials, tmp_path, monkeypatch):
    _, reader, direct, group, first, second, body, path, public = build_history(client, credentials)
    live = client.app.state.settings
    legacy_dir = tmp_path / 'old'
    legacy_dir.mkdir()
    legacy = legacy_dir / backup.DATABASE
    with closing(backup.read_database(live.sqlite_path)) as source, closing(sqlite3.connect(legacy)) as target:
        source.backup(target)
        # The legacy importer operates on databases that predate system activity.
        target.execute('DELETE FROM messages WHERE id IN (SELECT message_id FROM group_activity)')
        target.execute('DELETE FROM group_activity')
        target.executemany('UPDATE messages SET content=? WHERE id=?', [
            (MARKER, UUID(first['id']).hex), (MARKER, UUID(second['id']).hex), ('', UUID(public['message_id']).hex),
        ])
        target.commit()
        key = target.execute('SELECT storage_key FROM attachments').fetchone()[0]
    legacy_uploads = legacy_dir / 'uploads'
    physical = legacy_uploads / key
    physical.parent.mkdir(parents=True)
    physical.write_bytes(body)
    original = backup.database_hash(legacy)
    settings = live.model_copy(update={'sqlite_path': legacy, 'uploads_path': legacy_uploads})
    destination = tmp_path / 'migration-result'
    with monkeypatch.context() as interrupted:
        def stop(*_):
            raise RuntimeError('Synthetic interruption before publication')
        interrupted.setattr(encrypt_legacy, 'verify_protected_data', stop)
        with pytest.raises(RuntimeError, match='Synthetic interruption'):
            encrypt_legacy.migrate_legacy(settings, destination)
    assert not destination.exists() and original == backup.database_hash(legacy)
    assert encrypt_legacy.migrate_legacy(settings, destination) == {'messages': 3, 'attachments': 1}
    assert (destination / 'migration.complete').exists()
    assert original == backup.database_hash(legacy) and physical.read_bytes() == body
    assert MARKER.encode() not in (destination / backup.DATABASE).read_bytes()
    with TestClient(create_app(live.model_copy(update={
        'sqlite_path': destination / backup.DATABASE, 'uploads_path': destination / 'uploads',
    }))) as migrated:
        viewer = sign_in(migrated, reader.credentials)
        assert viewer.get(messages_path(direct)).json()['items'] == [first]
        assert viewer.get(messages_path(thread(group))).json()['items'][0] == second
        assert viewer.get(group).json()['my_role'] == 'member'
        assert viewer.get(f'{path}/download').content == body
