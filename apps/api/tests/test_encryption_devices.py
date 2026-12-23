from sqlite3 import connect
from uuid import uuid4

from alembic import command
from nacl.signing import SigningKey
from pydantic import ValidationError
import pytest

from app.core.config import Settings

from test_attachments import pdf_bytes, sent_file, upload
from test_chat import send, start_direct
from test_day13 import participants  # noqa: F401


ROUTE = '/api/auth/encryption-devices'


def proof(client, key=None, device=None):
    key = key or SigningKey.generate()
    device = device or str(uuid4())
    public = key.verify_key.encode().hex()
    scope_response = client.get(f'{ROUTE}/scope')
    assert scope_response.headers['cache-control'] == 'no-store'
    scope = scope_response.json()['scope']
    payload = f'securechat:device-enrollment:v1\n{client.id}\n{device}\n{public}\n{scope}'
    return {'id': device, 'signing_key': public, 'proof': key.sign(payload.encode()).signature.hex()}


def test_device_enrollment_requires_flag(participants):
    _, alice, _ = participants
    assert alice.get(ROUTE).status_code == 404


def test_experimental_encryption_settings_fail_closed():
    with pytest.raises(ValidationError, match='limited to the lab'):
        Settings(_env_file=None, environment='production', e2ee_device_enrollment=True)
    with pytest.raises(ValidationError, match='requires device enrollment'):
        Settings(_env_file=None, e2ee_ciphertext_relay=True)


def test_device_enrollment_is_account_bound_and_revocation_is_permanent(participants, monkeypatch):
    _, alice, bob = participants
    monkeypatch.setattr(alice.client.app.state.settings, 'e2ee_device_enrollment', True)
    key = SigningKey.generate()
    enrollment = proof(alice, key)
    incompatible = {**enrollment, 'signing_key': SigningKey.generate().verify_key.encode().hex()}
    assert alice.post(ROUTE, json=incompatible).status_code == 422
    assert bob.post(ROUTE, json=enrollment).status_code == 422
    registered = alice.post(ROUTE, json=enrollment)
    assert registered.status_code == 200
    assert set(registered.json()) == {'id', 'signing_key', 'created_at', 'revoked_at'}
    assert alice.post(ROUTE, json=enrollment).json() == registered.json()
    assert alice.post(ROUTE, json=proof(alice, key)).status_code == 409
    assert bob.get(ROUTE).json() == []
    revoke = f'{ROUTE}/{enrollment["id"]}/revoke'
    assert bob.post(revoke).status_code == 404
    assert alice.post(revoke).status_code == 204
    assert alice.post(revoke).status_code == 204
    assert alice.post(ROUTE, json=enrollment).status_code == 409
    assert alice.get(ROUTE).json()[0]['revoked_at'] is not None
    assert alice.post('/api/auth/logout').status_code == 204
    assert alice.get(ROUTE).status_code == 401


def test_migration_preserves_legacy_accounts_history_and_attachments(participants, migration):
    _, alice, bob = participants
    config, settings = migration
    conversation = start_direct(alice, bob)
    send(alice, conversation, 'Synthetic legacy history for migration')
    original = pdf_bytes()
    attachment, _ = sent_file(upload(alice, conversation, 'synthetic-legacy.pdf', original, 'application/pdf'))
    command.downgrade(config, '0011_notification_controls')
    content = f'{attachment}/download'
    selected_columns = {}

    def legacy_rows():
        with connect(settings.sqlite_path) as db:
            assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
            assert db.execute('PRAGMA foreign_key_check').fetchone() is None
            for name in ('users', 'conversations', 'messages', 'attachments'):
                selected_columns.setdefault(name, ', '.join(f'"{column[1]}"' for column in db.execute(f'PRAGMA table_info({name})')))
            return [db.execute(f'SELECT {columns} FROM {name} ORDER BY id').fetchall()
                    for name, columns in selected_columns.items()]

    previous = legacy_rows()
    command.upgrade(config, 'head')
    command.check(config)
    assert legacy_rows() == previous
    assert bob.get(content).content == original
    command.downgrade(config, '0011_notification_controls')
    assert legacy_rows() == previous
    command.upgrade(config, 'head')
    assert bob.get(content).content == original
