import secrets
import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app import cli
from app.core.config import Settings
from app.core.keyring import generate_keyring
from app.main import create_app


class Credentials(dict):
    def __repr__(self):
        return 'Credentials(<redacted>)'


@pytest.fixture
def migration(tmp_path):
    path = tmp_path / "test.sqlite3"
    data_keys = tmp_path / 'keys' / 'data.json'
    backup_keys = tmp_path / 'keys' / 'backup.json'
    generate_keyring(data_keys, 'data')
    generate_keyring(backup_keys, 'backup')
    settings = Settings(
        _env_file=None, environment="development", database_url=None, sqlite_path=path, uploads_path=tmp_path / "uploads",
        session_hours=24, web_origins=("http://127.0.0.1:5173",), data_key_file=data_keys, backup_key_file=backup_keys,
    )
    config = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    config.attributes["settings"] = settings
    return config, settings


@pytest.fixture
def client(migration, monkeypatch):
    config, settings = migration
    command.upgrade(config, "head")
    assert settings.sqlite_path.is_file()
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as test_client:
        yield test_client


@pytest.fixture
def credentials(client, monkeypatch):
    password = secrets.token_urlsafe(24)
    monkeypatch.setattr(cli, "getpass", lambda _prompt: password)
    monkeypatch.setattr(sys, "argv", [
        "cli", "bootstrap-admin", "--username", "Admin", "--display-name", "Quản trị viên",
    ])
    assert cli.main() == 0
    return Credentials(username="admin", password=password)
