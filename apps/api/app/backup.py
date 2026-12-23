import argparse
import hashlib
import json
import os
import sqlite3
import sys
import tarfile
from contextlib import closing
from pathlib import Path
from shutil import copyfileobj, move
from tempfile import TemporaryDirectory
from uuid import UUID

from app.core.config import Settings
from app.core.encryption import AVATAR_CONTEXT, CHUNK_SIZE, EncryptedWriter, decrypt_stream, open_message
from app.core.keyring import load_keyring
from app.db.base import utc_now
from app.db.cipher import open_sqlite, read_sqlite_key
from app.services.storage import KEY_PATTERN, LocalStorageProvider
from app.services.avatars import DEPARTMENT_AVATAR, PERSON_AVATAR
from app.services.mfa import TOTP_CONTEXT

DATABASE = "securechat.sqlite3"
MANIFEST = "manifest.json"
ARCHIVE = 'backup.scbackup'
ARCHIVE_CONTEXT = b'securechat-backup-tar:v1'


def database_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_database(path: Path, settings: Settings | None = None):
    return open_sqlite(path, settings)


def verify_database(connection, *, encrypted: bool = False) -> None:
    if encrypted and connection.execute("PRAGMA cipher_integrity_check").fetchall():
        raise ValueError("SQLCipher page integrity check failed")
    if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")
    if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ValueError("SQLite foreign key check failed")


def verify_message_encryption(connection: sqlite3.Connection, keys) -> None:
    for ident, conversation, value in connection.execute('SELECT id, conversation_id, content FROM messages'):
        open_message(keys, UUID(ident), UUID(conversation), value)
    if any(row[1] == 'avatar_ciphertext' for row in connection.execute('PRAGMA table_info(group_info)')):
        for conversation, value in connection.execute('SELECT conversation_id, avatar_ciphertext FROM group_info WHERE avatar_ciphertext IS NOT NULL'):
            open_message(keys, UUID(conversation), AVATAR_CONTEXT, value)
    if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='push_subscriptions'").fetchone():
        for identifier, session, value in connection.execute('SELECT id, session_id, ciphertext FROM push_subscriptions'):
            open_message(keys, UUID(identifier), UUID(session), value)
    for table, context in (('users', PERSON_AVATAR), ('departments', DEPARTMENT_AVATAR)):
        if any(row[1] == 'avatar_ciphertext' for row in connection.execute(f'PRAGMA table_info({table})')):
            for identifier, value in connection.execute(f'SELECT id, avatar_ciphertext FROM {table} WHERE avatar_ciphertext IS NOT NULL'):
                open_message(keys, UUID(identifier), context, value)
    if connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='login_policies'").fetchone():
        for identifier, value in connection.execute('SELECT user_id, secret_ciphertext FROM login_policies'):
            open_message(keys, UUID(identifier), TOTP_CONTEXT, value)


def verify_protected_data(database: Path, directory: Path, keys, settings: Settings | None = None) -> tuple[int, int]:
    storage = LocalStorageProvider(directory, create=False, keys=keys)
    count = size = 0
    with closing(read_database(database, settings)) as connection:
        verify_database(connection, encrypted=settings is not None and settings.sqlite_encryption == "sqlcipher")
        verify_message_encryption(connection, keys)
        for key, expected_size, expected_hash in attachment_rows(connection):
            with storage.open(key, committed_pending=True) as stream:
                digest = hashlib.sha256()
                actual_size = 0
                while chunk := stream.read(CHUNK_SIZE):
                    digest.update(chunk)
                    actual_size += len(chunk)
            if actual_size != expected_size or digest.hexdigest() != expected_hash:
                raise ValueError('Attachment integrity check failed')
            count += 1
            size += actual_size
    return count, size


def attachment_rows(connection):
    return connection.execute('SELECT storage_key, file_size, sha256 FROM attachments ORDER BY id')


def attachment_keys(database: Path, settings: Settings | None = None) -> set[str]:
    with closing(read_database(database, settings)) as connection:
        keys = {key for key, _, _ in attachment_rows(connection)}
    if any(KEY_PATTERN.fullmatch(key) is None or key[:2] != key[3:5] for key in keys):
        raise ValueError('Invalid attachment key in snapshot')
    return keys


def write_manifest(directory: Path, count: int, size: int, revoked: int = 0, *, encrypted: bool = False) -> dict[str, str | int]:
    manifest = {
        "format": 2 if encrypted else 1, "database_sha256": database_hash(directory / DATABASE),
        "attachments": count, "bytes": size, "revoked_sessions": revoked,
    }
    with (directory / MANIFEST).open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, indent=2)
    return manifest


def validate_backup_keys(settings: Settings, keys, backup_keys) -> bool:
    encrypted = settings.sqlite_encryption == "sqlcipher"
    database_keys = set(keys.keys)
    if encrypted:
        sqlite_key = read_sqlite_key(settings.sqlite_key_file)
        if sqlite_key in (*keys.keys.values(), *backup_keys.keys.values()):
            raise ValueError("SQLite, data and backup keys must be distinct")
    if database_keys & set(backup_keys.keys):
        raise ValueError("Data and backup keys must be distinct")
    return encrypted


def create_backup(settings: Settings, destination: Path) -> dict[str, str | int]:
    url = settings.database_endpoint
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:" or url.query:
        raise ValueError("Backup requires a file-backed SQLite database")
    destination = destination.resolve()
    if destination.is_relative_to(settings.upload_directory.resolve()):
        raise ValueError("Backup destination must be outside the active uploads directory")
    keys = load_keyring(settings.data_key_file, 'data')
    backup_keys = load_keyring(settings.backup_key_file, 'backup')
    encrypted = validate_backup_keys(settings, keys, backup_keys)
    if destination.exists():
        raise FileExistsError(destination)
    with TemporaryDirectory(dir=destination.parent, prefix='.securechat-backup-') as working:
        stage = Path(working)
        database = stage / DATABASE
        with (
            closing(read_database(Path(url.database), settings)) as source,
            closing(open_sqlite(database, settings, mode="rwc")) as snapshot,
        ):
            verify_message_encryption(source, keys)
            source.backup(snapshot)
        storage = LocalStorageProvider(settings.upload_directory, create=False)
        count, size = verify_protected_data(database, storage.root, keys, settings)
        manifest = write_manifest(stage, count, size, encrypted=encrypted)
        with (stage / ARCHIVE).open('xb') as target:
            writer = EncryptedWriter(target, backup_keys, ARCHIVE_CONTEXT)
            with tarfile.open(fileobj=writer, mode='w|') as archive:
                archive.add(database, arcname=DATABASE)
                archive.add(stage / MANIFEST, arcname=MANIFEST)
                for key in sorted(attachment_keys(database, settings)):
                    with storage.open_ciphertext(key, committed_pending=True) as stream:
                        entry = tarfile.TarInfo(f'uploads/{key}')
                        entry.size = os.fstat(stream.fileno()).st_size
                        entry.mode = 0o600
                        archive.addfile(entry, stream)
            writer.finish()
        destination.mkdir(mode=0o700)
        # Move the completed file on the same filesystem. A failed archive never becomes a published bundle.
        (stage / ARCHIVE).rename(destination / ARCHIVE)
    return manifest


def restore_backup(source: Path, destination: Path, settings: Settings | None = None) -> dict[str, str | int]:
    settings = settings or Settings()
    source, destination = source.resolve(), destination.resolve()
    if destination.is_relative_to(source):
        raise ValueError("Restore destination must be outside the backup directory")
    if destination.exists():
        raise FileExistsError(destination)
    keys = load_keyring(settings.data_key_file, 'data')
    backup_keys = load_keyring(settings.backup_key_file, 'backup')
    encrypted = validate_backup_keys(settings, keys, backup_keys)
    with TemporaryDirectory(dir=destination.parent, prefix='.securechat-restore-') as working:
        stage = Path(working)
        names = set()
        with (source / ARCHIVE).open('rb') as raw, decrypt_stream(raw, backup_keys, ARCHIVE_CONTEXT) as decoded:
            with tarfile.open(fileobj=decoded, mode='r|') as archive:
                for item in archive:
                    name = item.name
                    object_key = name.removeprefix('uploads/')
                    if not item.isreg() or name in names or (
                        name not in (DATABASE, MANIFEST) and not (
                            name.startswith('uploads/') and KEY_PATTERN.fullmatch(object_key)
                        )
                    ):
                        raise ValueError('Unexpected archive entry')
                    names.add(name)
                    path = stage / name
                    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    with archive.extractfile(item) as archived, path.open('xb') as target:
                        copyfileobj(archived, target, CHUNK_SIZE)
            while decoded.read(CHUNK_SIZE):
                pass
        database = stage / DATABASE
        manifest = json.loads((stage / MANIFEST).read_text(encoding='utf-8'))
        if manifest.get('format') != (2 if encrypted else 1) or manifest.get('database_sha256') != database_hash(database):
            raise ValueError('Backup manifest or database checksum is invalid')
        expected_names = {DATABASE, MANIFEST} | {f'uploads/{key}' for key in attachment_keys(database, settings)}
        if names != expected_names:
            raise ValueError('Backup archive is incomplete')
        count, size = verify_protected_data(database, stage / 'uploads', keys, settings)
        if (count, size) != (manifest.get('attachments'), manifest.get('bytes')):
            raise ValueError('Backup attachment totals do not match')
        with closing(open_sqlite(database, settings, mode="rw")) as restored, restored:
            revoked = restored.execute(
                'UPDATE sessions SET revoked_at = ? WHERE revoked_at IS NULL', (utc_now().isoformat(sep=' '),),
            ).rowcount
            if restored.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='login_challenges'").fetchone():
                restored.execute('DELETE FROM login_challenges')
                restored.execute('DELETE FROM recovery_codes')
            verify_database(restored, encrypted=encrypted)
        destination.mkdir(mode=0o700)
        move(database, destination / DATABASE)
        (stage / 'uploads').mkdir(mode=0o700, exist_ok=True)
        move(stage / 'uploads', destination / 'uploads')
        return write_manifest(destination, count, size, revoked, encrypted=encrypted)


def main() -> int:
    parser = argparse.ArgumentParser(description="Back up or restore SQLite and private uploads in a new directory.")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create")
    create.add_argument("destination", type=Path)
    restore = commands.add_parser("restore")
    restore.add_argument("source", type=Path)
    restore.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        result = (
            create_backup(Settings(), args.destination) if args.command == "create"
            else restore_backup(args.source, args.destination)
        )
    except (OSError, sqlite3.Error, ValueError, tarfile.TarError):
        print("Backup or restore failed. Check the source, storage integrity and unused destination.", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
