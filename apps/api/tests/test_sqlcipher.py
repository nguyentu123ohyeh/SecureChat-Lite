from contextlib import closing
import secrets
import shutil
import sqlite3

from fastapi.testclient import TestClient
import pytest

from app import backup
from app.core.config import Settings
from app.db.cipher import open_sqlite, require_ready_database
from app.main import create_app
from app import migrate_sqlcipher
from test_attachments import pdf_bytes, sent_file, upload
from test_encryption import MARKER, build_history
from test_groups import thread


pytest.importorskip("sqlcipher3.dbapi2")


def cipher_configuration(tmp_path, source):
    key = tmp_path / "database-key"
    key.touch(mode=0o600)
    key.write_bytes(secrets.token_bytes(32))
    return Settings(
        _env_file=None, database_url=None, sqlite_path=tmp_path / "cipher.sqlite3",
        sqlite_encryption="sqlcipher", sqlite_key_file=key,
        uploads_path=tmp_path / "cipher-uploads", data_key_file=source.data_key_file,
        backup_key_file=source.backup_key_file, web_origins=source.web_origins,
    )


def test_sqlcipher_migration_restart_and_backup(client, credentials, tmp_path):
    source = client.app.state.settings
    _, _, direct, _, first, _, body, _, _ = build_history(client, credentials)
    settings = cipher_configuration(tmp_path, source)
    shutil.copytree(source.uploads_path, settings.uploads_path, ignore=shutil.ignore_patterns(".securechat*"))
    migrate_sqlcipher.migrate(source.sqlite_path, settings.sqlite_path, settings)
    assert source.sqlite_path.read_bytes().startswith(b"SQLite format 3")
    with closing(sqlite3.connect(settings.sqlite_path)) as locked:
        with pytest.raises(sqlite3.DatabaseError):
            locked.execute("SELECT name FROM sqlite_master").fetchone()
    with closing(open_sqlite(settings.sqlite_path, settings, mode="rw")) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        connection.execute("BEGIN")
        connection.execute("SELECT count(*) FROM users").fetchone()
        for _ in range(2):
            with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as app:
                assert app.post("/api/auth/login", json=credentials).status_code == 200
                history = app.get(f"/api/conversations/{direct}/messages").json()["items"]
                assert history and history[0]["id"] == first["id"]
        for suffix in ("", "-wal", "-shm"):
            data = settings.sqlite_path.with_name(settings.sqlite_path.name + suffix).read_bytes()
            assert MARKER.encode() not in data and b"Data Protection Member" not in data
        archive = tmp_path / "cipher-backup"
        assert backup.create_backup(settings, archive)["attachments"] == 1
    restored = tmp_path / "restored"
    with pytest.raises(ValueError, match="manifest"):
        backup.restore_backup(archive, tmp_path / "would-be-plaintext", source)
    assert not (tmp_path / "would-be-plaintext").exists()
    assert backup.restore_backup(archive, restored, settings)["format"] == 2
    assert not (restored / backup.DATABASE).read_bytes().startswith(b"SQLite format 3")
    alternate = settings.model_copy(update={"sqlite_path": restored / backup.DATABASE, "uploads_path": restored / "uploads"})
    with TestClient(create_app(alternate), base_url="http://127.0.0.1:8000") as app:
        assert app.post("/api/auth/login", json=credentials).status_code == 200
        assert app.get(f"/api/conversations/{direct}/messages").json()["items"][0]["id"] == first["id"]
    assert body not in (archive / backup.ARCHIVE).read_bytes()
    with closing(open_sqlite(settings.sqlite_path, settings, mode="rw")) as connection:
        assert connection.execute("PRAGMA journal_mode=PERSIST").fetchone() == ("persist",)
        assert connection.execute("PRAGMA temp_store").fetchone() == (2,)
        connection.execute("UPDATE users SET display_name = ? WHERE display_name = ?",
                           ("Synthetic changed metadata", "Data Protection Member"))
        journal = settings.sqlite_path.with_name(settings.sqlite_path.name + "-journal")
        assert journal.is_file() and b"Data Protection Member" not in journal.read_bytes()
        connection.rollback()


def test_sqlcipher_rejects_wrong_key_missing_key_and_plaintext(client, tmp_path):
    source = client.app.state.settings
    settings = cipher_configuration(tmp_path, source)
    with pytest.raises(ValueError, match="requires SQLCipher"):
        require_ready_database(source)
    with pytest.raises(ValueError, match="SQLCipher"):
        with TestClient(create_app(settings.model_copy(update={"sqlite_path": source.sqlite_path}))):
            pass
    migrate_sqlcipher.migrate(source.sqlite_path, settings.sqlite_path, settings)
    require_ready_database(settings)
    settings.sqlite_key_file.write_bytes(secrets.token_bytes(32))
    with pytest.raises(ValueError, match="SQLCipher"):
        with TestClient(create_app(settings)):
            pass
    settings.sqlite_key_file.unlink()
    with pytest.raises(FileNotFoundError):
        with TestClient(create_app(settings)):
            pass


def test_failed_sqlcipher_verification_does_not_publish(client, tmp_path, monkeypatch):
    source = client.app.state.settings
    settings = cipher_configuration(tmp_path, source)
    original = source.sqlite_path.read_bytes()

    def interrupt(*_):
        raise OSError("Synthetic export interruption")

    with monkeypatch.context() as stub:
        stub.setattr(migrate_sqlcipher, "compare", interrupt)
        with pytest.raises(OSError, match="Synthetic export interruption"):
            migrate_sqlcipher.migrate(source.sqlite_path, settings.sqlite_path, settings)
    assert source.sqlite_path.read_bytes() == original
    assert not settings.sqlite_path.exists()
    migrate_sqlcipher.migrate(source.sqlite_path, settings.sqlite_path, settings)
    with pytest.raises(ValueError, match="new destination"):
        migrate_sqlcipher.migrate(source.sqlite_path, settings.sqlite_path, settings)


def test_restore_rollback_retains_post_cutover_writes(client, credentials, tmp_path):
    source = client.app.state.settings
    owner, reader, direct, group_path, first, _, _, _, _ = build_history(client, credentials)
    group = thread(group_path)
    department = owner.post("/api/admin/departments", json={"name": "Synthetic Phase 52"}).json()["id"]
    membership = owner.client.put(f"/api/admin/departments/{department}/members/{reader.id}",
                                  headers=owner.headers, json={"role": "member"})
    association = owner.client.put(f"/api/admin/departments/{department}/groups/{group}", headers=owner.headers)
    assert (membership.status_code, association.status_code) == (204, 204)
    folder = owner.post("/api/folders", json={"name": "Synthetic rollback folder"}).json()["id"]
    link = owner.client.put(f"/api/folders/{folder}/conversations/{direct}", headers=owner.headers)
    assert link.status_code == 204
    settings = cipher_configuration(tmp_path, source)
    shutil.copytree(source.uploads_path, settings.uploads_path, ignore=shutil.ignore_patterns(".securechat*"))
    migrate_sqlcipher.migrate(source.sqlite_path, settings.sqlite_path, settings)
    new_text = "Synthetic write after SQLCipher cutover"
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as app:
        assert app.post("/api/auth/login", json=credentials).status_code == 200
        message = app.post(f"/api/conversations/{direct}/messages", json={"content": new_text})
        assert message.status_code == 201
        content = pdf_bytes()
        path, _ = sent_file(upload(app, direct, "phase52-rollback.pdf", content))
        assert app.get(f"{path}/download").content == content
    archive = tmp_path / "post-cutover-backup"
    assert backup.create_backup(settings, archive)["attachments"] == 2
    recovered = tmp_path / "rollback-target"
    assert backup.restore_backup(archive, recovered, settings)["format"] == 2
    rollback = settings.model_copy(update={"sqlite_path": recovered / backup.DATABASE, "uploads_path": recovered / "uploads"})
    with closing(open_sqlite(rollback.sqlite_path, rollback)) as db:
        backup.verify_database(db, encrypted=True)
        assert db.execute("SELECT COUNT(*) FROM attachments").fetchone() == (2,)
    with TestClient(create_app(rollback), base_url="http://127.0.0.1:8000") as app:
        assert app.post("/api/auth/login", json=credentials).status_code == 200
        catalog = app.get("/api/organization").json()
        assert [(entry["id"], entry["conversation_ids"]) for entry in catalog["folders"]] == [(folder, [direct])]
        assert app.get(f"/api/admin/departments/{department}").json()["groups"][0]["id"] == group
        history = app.get(f"/api/conversations/{direct}/messages").json()["items"]
        assert {entry["id"] for entry in history} >= {first["id"], message.json()["id"]}
        assert any(entry["content"] == new_text for entry in history)
        assert app.get(f"{path}/download").content == content
