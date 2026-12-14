import base64
import hashlib
import io
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path
from threading import Event
from time import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from alembic import command
from fastapi.testclient import TestClient

from app import backup
from app.cli import bootstrap_admin
from app.main import create_app
from app.services.storage import new_storage_key
from app.services.storage_lease import StorageBusy, storage_identity
from app.storage_audit import inventory, recover_database
from test_attachments import pdf_bytes, sent_file, upload
from test_chat import member, messages_path, sign_in, start_direct

API = Path(__file__).resolve().parents[1]


def subprocess_environment(settings):
    return {**os.environ, 'SECURECHAT_ENVIRONMENT': 'development', 'SECURECHAT_DATABASE_URL': '',
            'SECURECHAT_SQLITE_PATH': str(settings.sqlite_path), 'SECURECHAT_UPLOADS_PATH': str(settings.uploads_path),
            'SECURECHAT_DATA_KEY_FILE': str(settings.data_key_file), 'PYTHONDONTWRITEBYTECODE': '1',
            'SECURECHAT_WEB_ORIGINS': '["http://127.0.0.1:5173"]'}


@pytest.mark.parametrize('phase', ['during_stage', 'before_commit', 'after_commit', 'after_link'])
def test_worker_process_exit_recovers_only_committed_uploads(migration, phase):
    config, settings = migration
    command.upgrade(config, 'head')
    creds = {'username': 'lifecycle-admin', 'password': secrets.token_urlsafe(24)}
    with TestClient(create_app(settings)) as app:
        with app.app.state.session_factory() as db:
            assert bootstrap_admin(db, creds['username'], 'Lifecycle Admin', creds['password'])
        actor = sign_in(app, creds)
        peer = member(actor, 'lifecycle-peer', 'Lifecycle Peer')
        thread = start_direct(actor, peer)
    code = '''
import base64, json, os, sys
from fastapi.testclient import TestClient
from app.core.encryption import EncryptedWriter
from app.main import create_app
from app.services.storage import LocalStorageProvider
case = json.load(sys.stdin)
with TestClient(create_app()) as client:
    if case['phase'] == 'during_stage':
        EncryptedWriter.finish = lambda *_: os._exit(27)
    elif case['phase'] == 'before_commit':
        stage = LocalStorageProvider.stage
        def interrupted(*args, **kwargs):
            stage(*args, **kwargs)
            os._exit(27)
        LocalStorageProvider.stage = interrupted
    elif case['phase'] == 'after_commit':
        LocalStorageProvider.publish = lambda *_: os._exit(27)
    else:
        LocalStorageProvider.discard_pending = lambda *_: os._exit(27)
    client.post(case['path'], headers=case['headers'], files={'files': ('fixture.pdf', base64.b64decode(case['body']), 'application/pdf')})
    os._exit(99)
'''
    data = pdf_bytes()
    result = subprocess.run([sys.executable, '-c', code], cwd=API, env=subprocess_environment(settings), input=json.dumps({
        'phase': phase, 'path': f'/api/conversations/{thread}/attachments', 'headers': actor.headers,
        'body': base64.b64encode(data).decode('ascii'),
    }), text=True, capture_output=True, timeout=25)
    assert result.returncode == 27
    before = inventory(settings.sqlite_path, settings.upload_directory)
    assert before['orphans'] == 0 and before['missing'] == 0
    committed = phase in ('after_commit', 'after_link')
    assert before['referenced'] == int(committed)
    assert before['pending_referenced'] == int(phase == 'after_commit')
    assert before['pending_unreferenced'] == int(phase == 'before_commit')
    assert before['scratch'] == int(phase == 'during_stage')
    if phase == 'after_commit':
        bundle = settings.sqlite_path.parent / 'pending-backup'
        assert backup.create_backup(settings, bundle)['attachments'] == 1
        target = settings.sqlite_path.parent / 'pending-restored'
        assert backup.restore_backup(bundle, target, settings)['attachments'] == 1
        assert inventory(target / backup.DATABASE, target / 'uploads')['missing'] == 0
        assert inventory(settings.sqlite_path, settings.upload_directory) == before
    with TestClient(create_app(settings)) as restarted:
        peer.client = restarted
        messages = peer.get(messages_path(thread)).json()['items']
        if committed:
            file, = messages[0]['attachments']
            downloaded = peer.get(f"/api/attachments/{file['id']}/download")
            assert downloaded.status_code == 200 and hashlib.sha256(downloaded.content).digest() == hashlib.sha256(data).digest()
        else:
            assert not messages
    assert not inventory(settings.sqlite_path, settings.upload_directory)['pending_referenced']
    assert not inventory(settings.sqlite_path, settings.upload_directory)['pending_unreferenced']
    assert not list((settings.upload_directory / '.staging').iterdir())
    assert len(list((settings.upload_directory / '.quarantine').glob('*'))) == int(not committed)
    again = recover_database(settings.sqlite_path, settings.upload_directory, storage_identity(settings.database_endpoint))
    assert again['published'] == again['quarantined_pending'] == again['quarantined_scratch'] == 0


def test_reconciliation_cannot_race_active_upload(client, credentials, monkeypatch):
    owner = sign_in(client, credentials)
    peer = member(owner, 'lifecycle-concurrent', 'Concurrent Member')
    thread = start_direct(owner, peer)
    settings = client.app.state.settings
    storage = client.app.state.storage
    start, finish = Event(), Event()
    stage = storage.stage

    def paused(*args, **kwargs):
        result = stage(*args, **kwargs)
        start.set()
        assert finish.wait(12)
        return result

    monkeypatch.setattr(storage, 'stage', paused)
    with ThreadPoolExecutor(max_workers=1) as executor:
        active = executor.submit(upload, owner, thread, 'fixture.pdf', pdf_bytes())
        try:
            assert start.wait(10)
            assert inventory(settings.sqlite_path, settings.upload_directory)['pending_unreferenced'] == 1
            with pytest.raises(StorageBusy):
                recover_database(settings.sqlite_path, settings.upload_directory, storage_identity(settings.database_endpoint))
            command = subprocess.run([sys.executable, '-m', 'app.storage_audit', '--recover'], cwd=API,
                                     env=subprocess_environment(settings), capture_output=True, timeout=10)
            assert command.returncode == 1 and b'in use' in command.stderr
            assert not peer.get(messages_path(thread)).json()['items']
        finally:
            finish.set()
        path, _ = sent_file(active.result(timeout=12))
    assert peer.get(f'{path}/download').content == pdf_bytes()


def test_legacy_quarantine_is_explicit_aged_and_idempotent(migration):
    config, settings = migration
    command.upgrade(config, 'head')
    with TestClient(create_app(settings)) as app:
        store = app.app.state.storage
        creds = {'username': 'retention-admin', 'password': secrets.token_urlsafe(24)}
        with app.app.state.session_factory() as db:
            assert bootstrap_admin(db, creds['username'], 'Retention Admin', creds['password'])
        owner = sign_in(app, creds)
        peer = member(owner, 'retention-member', 'Retention Member')
        sent_file(upload(owner, start_direct(owner, peer), 'referenced.pdf', pdf_bytes()))
        protected, = (path for folder in store.root.glob('[a-f0-9][a-f0-9]') for path in folder.iterdir())
    old, recent = new_storage_key(), new_storage_key()
    for key in (old, recent):
        store.save(key, io.BytesIO(b'Synthetic orphan'), content_type='text/plain')
    age = time() - 169 * 3600
    os.utime(store._path(old), (age, age))
    os.utime(protected, (age, age))
    identity = storage_identity(settings.database_endpoint)
    with pytest.raises(ValueError):
        recover_database(settings.sqlite_path, settings.upload_directory, 'unpaired', quarantine_legacy=True)
    with pytest.raises(ValueError):
        recover_database(settings.sqlite_path, settings.upload_directory, identity, quarantine_legacy=True, minimum_age_hours=1)
    assert recover_database(settings.sqlite_path, settings.upload_directory, identity)['orphans'] == 2
    assert recover_database(settings.sqlite_path, settings.upload_directory, identity, quarantine_legacy=True)['quarantined_legacy'] == 1
    assert store.exists(recent) and not store.exists(old)
    assert protected.is_file()
    assert len(list(store.quarantine.iterdir())) == 1
    assert recover_database(settings.sqlite_path, settings.upload_directory, identity, quarantine_legacy=True)['quarantined_legacy'] == 0
