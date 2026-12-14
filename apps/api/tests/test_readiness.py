import io
import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Event

import pytest
from alembic import command
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select

from app.core.config import Settings
from app.core.encryption import open_message, seal_message
from app.core.keyring import ProtectionError
from app.main import create_app
from app.models.attachment import Attachment
from app.models.chat import Message
from app.services import scanner
from app.storage_audit import inventory
from test_attachments import pdf_bytes, sent_file, upload
from test_chat import member, messages_path, send, sign_in, start_direct


class Scan:
    def __init__(self, outcome=None):
        self.outcome = outcome
        self.contents = []

    def scan(self, stream):
        self.contents.append(stream.read())
        if self.outcome:
            raise self.outcome


@pytest.mark.parametrize(('outcome', 'status'), [(scanner.RejectedAttachment, 422), (scanner.ScannerUnavailable, 503)])
def test_required_scan_rejects_without_publishing_metadata_or_blob(client, credentials, outcome, status):
    owner = sign_in(client, credentials)
    peer = member(owner, 'scan-review', 'Scan Review')
    target = start_direct(owner, peer)
    client.app.state.attachment_scanner = Scan(outcome)
    assert upload(owner, target, 'sample.pdf', pdf_bytes()).status_code == status
    assert peer.get(messages_path(target)).json()['items'] == []
    with client.app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(Attachment)) == 0
    assert not any(path.is_file() and not path.name.startswith('.securechat')
                   for path in client.app.state.storage.root.rglob('*'))


def test_pending_scan_has_no_publication_then_clean_is_downloadable(client, credentials):
    owner = sign_in(client, credentials)
    peer = member(owner, 'scan-pending', 'Scan Pending')
    target = start_direct(owner, peer)
    started, finish = Event(), Event()
    clean = Scan()

    class PausedScan:
        def scan(self, stream):
            started.set()
            assert finish.wait(10)
            clean.scan(stream)

    client.app.state.attachment_scanner = PausedScan()
    with ThreadPoolExecutor(max_workers=1) as worker:
        pending = worker.submit(upload, owner, target, 'sample.pdf', pdf_bytes())
        try:
            assert started.wait(10)
            assert peer.get(messages_path(target)).json()['items'] == []
            assert not any(path.is_file() and not path.name.startswith('.securechat')
                           for path in client.app.state.storage.root.rglob('*'))
        finally:
            finish.set()
        path, _ = sent_file(pending.result(timeout=10))
    assert clean.contents == [pdf_bytes()]
    assert peer.get(f'{path}/download').content == pdf_bytes()


def test_required_scan_gates_old_file_before_decrypt_and_keeps_acl(client, credentials, monkeypatch):
    owner = sign_in(client, credentials)
    peer = member(owner, 'scan-recipient', 'Scan Recipient')
    outsider = member(owner, 'scan-outsider', 'Scan Outsider')
    target = start_direct(owner, peer)
    path, _ = sent_file(upload(owner, target, 'legacy.pdf', pdf_bytes()))
    client.app.state.attachment_scanner = Scan()

    def unexpected_open(*_):
        pytest.fail('Blocked file reached the decrypting storage')

    monkeypatch.setattr(client.app.state.storage, 'open', unexpected_open)
    assert peer.get(f'{path}/download').status_code == 423
    assert outsider.get(f'{path}/download').status_code == 404
    assert peer.get(f'{path}/preview').status_code == 423


@pytest.mark.parametrize(('reply', 'error'), [
    (b'stream: OK\0', None), (b'stream: Demo FOUND\0', scanner.RejectedAttachment),
    (b'stream: size limit ERROR\0', scanner.ScannerUnavailable), (b'stream: OK', scanner.ScannerUnavailable),
])
def test_clamd_adapter_accepts_only_complete_success(monkeypatch, tmp_path, reply, error):
    class LocalSocket:
        def __init__(self):
            self.chunks = []
            self.replies = iter((reply[:4], reply[4:], b''))

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def settimeout(self, value):
            assert 0 < value <= 15

        def connect(self, value):
            assert value == str(tmp_path / 'clamd.sock')

        def sendall(self, part):
            self.chunks.append(part)

        def recv(self, _):
            return next(self.replies)

    mocked = LocalSocket()
    monkeypatch.setattr(scanner.socket, 'AF_UNIX', 1, raising=False)
    monkeypatch.setattr(scanner.socket, 'socket', lambda *_: mocked)
    adapter = scanner.ClamAVScanner(tmp_path / 'clamd.sock', 15)
    if error:
        with pytest.raises(error):
            adapter.scan(io.BytesIO(b'Synthetic fixture'))
    else:
        adapter.scan(io.BytesIO(b'Synthetic fixture'))
    assert mocked.chunks == [b'zINSTREAM\0', b'\0\0\0\x11Synthetic fixture', b'\0' * 4]


def production(settings, **updates):
    return settings.model_copy(update={'environment': 'production', 'web_origins': ('https://chat.example.test',), **updates})


def test_production_does_not_create_empty_schema_or_accept_old_revision(migration):
    config, settings = migration
    for stage in ('missing', 'old', 'misstamped'):
        if stage == 'old':
            command.upgrade(config, '0006_login_throttle')
        if stage == 'misstamped':
            with closing(sqlite3.connect(settings.sqlite_path)) as db, db:
                db.execute("UPDATE alembic_version SET version_num = '0007_attachment_scans'")
        with pytest.raises(ProtectionError):
            with TestClient(create_app(production(settings))):
                pytest.fail('Production opened uninitialized storage')
        if stage == 'missing':
            assert not settings.sqlite_path.exists()
    with closing(sqlite3.connect(settings.sqlite_path)) as db, db:
        db.execute("UPDATE alembic_version SET version_num = '0006_login_throttle'")
    command.upgrade(config, 'head')
    with TestClient(create_app(production(settings)), base_url='https://chat.example.test') as client:
        assert client.get('/api/health').json() == {'status': 'ok'}


def test_production_rejects_missing_key_and_unmigrated_plaintext(client, credentials):
    owner = sign_in(client, credentials)
    peer = member(owner, 'legacy-review', 'Legacy Review')
    target = start_direct(owner, peer)
    send(owner, target, 'Synthetic initial history')
    settings = client.app.state.settings
    with pytest.raises(ProtectionError):
        with TestClient(create_app(production(settings, data_key_file=None))):
            pytest.fail('Production opened without data key')
    with client.app.state.session_factory.begin() as db:
        db.scalar(select(Message)).content = 'Synthetic legacy text'
    with pytest.raises(ProtectionError, match='offline migration'):
        with TestClient(create_app(production(settings))):
            pytest.fail('Production accepted legacy plaintext')


def test_required_scan_cannot_start_with_unset_socket():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, attachment_scanning='required', clamav_socket=None)


def test_message_nonces_and_record_context_are_distinct(client, credentials):
    owner = sign_in(client, credentials)
    peer = member(owner, 'encryption-context', 'Encryption Context')
    target = start_direct(owner, peer)
    send(owner, target, 'Synthetic AEAD fixture')
    send(owner, target, 'Synthetic AEAD fixture')
    with client.app.state.session_factory() as db:
        first, second = db.scalars(select(Message).order_by(Message.created_at)).all()
        keys = db.info['data_keys']
        assert seal_message(keys, first.id, first.conversation_id, 'Synthetic AEAD fixture') != first.content
        assert open_message(keys, first.id, first.conversation_id, first.content) == 'Synthetic AEAD fixture'
        with pytest.raises(ProtectionError):
            open_message(keys, second.id, second.conversation_id, first.content)


def test_read_only_storage_inventory_finds_blob_after_process_stops_before_commit(client):
    settings = client.app.state.settings
    root = Path(__file__).resolve().parents[1]
    code = '''
import io, os, sys
from pathlib import Path
from app.core.keyring import load_keyring
from app.services.storage import LocalStorageProvider, new_storage_key
store = LocalStorageProvider(Path(sys.argv[1]), keys=load_keyring(Path(sys.argv[2]), 'data'))
store.save(new_storage_key(), io.BytesIO(b'Synthetic interruption fixture'), content_type='text/plain')
os._exit(27)
'''
    result = subprocess.run([sys.executable, '-c', code, settings.upload_directory, settings.data_key_file],
                            cwd=root, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}, capture_output=True, timeout=20)
    assert result.returncode == 27
    before = {p for p in settings.upload_directory.rglob('*') if p.is_file()}
    found = inventory(settings.sqlite_path, settings.upload_directory)
    assert found['referenced'] == 0 and found['missing'] == 0 and found['orphans'] == 1
    assert found['orphan_bytes'] > 0
    assert {p for p in settings.upload_directory.rglob('*') if p.is_file()} == before
