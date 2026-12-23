import argparse
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from shutil import move
from tempfile import TemporaryDirectory
from uuid import UUID

from app.backup import DATABASE, attachment_rows, read_database, verify_database, verify_protected_data
from app.core.config import Settings
from app.core.encryption import MESSAGE_VERSION, open_message, seal_message
from app.core.keyring import ProtectionError, load_keyring
from app.services.storage import LocalStorageProvider

SEALED_PREFIX = re.compile(re.escape(MESSAGE_VERSION) + r':[a-f0-9]{32}:')


def migrate_legacy(settings: Settings, destination: Path) -> dict[str, int]:
    if settings.sqlite_encryption != "legacy":
        raise ValueError("Convert legacy rows before exporting to SQLCipher")
    url = settings.database_endpoint
    if url.get_backend_name() != 'sqlite' or not url.database or url.query or url.database == ':memory:':
        raise ValueError('Legacy migration requires a file-backed SQLite DB')
    destination = destination.resolve()
    if destination.exists() or destination.is_relative_to(settings.upload_directory.resolve()):
        raise ValueError('Migration requires a new destination outside the active upload tree')
    keys = load_keyring(settings.data_key_file, 'data')
    with TemporaryDirectory(dir=destination.parent, prefix='.securechat-migrate-') as working:
        stage = Path(working)
        legacy = stage / 'working.sqlite3'
        with closing(read_database(Path(url.database))) as source, closing(sqlite3.connect(legacy)) as copy:
            source.backup(copy)
        clear_storage = LocalStorageProvider(settings.upload_directory, create=False)
        encrypted = LocalStorageProvider(stage / 'uploads', keys=keys)
        with closing(sqlite3.connect(legacy)) as connection:
            verify_database(connection)
            connection.execute('PRAGMA secure_delete=ON')
            with connection:
                messages = 0
                total = connection.execute('SELECT count(*) FROM messages').fetchone()[0]
                last_id = ''
                while batch := connection.execute(
                    'SELECT id, conversation_id, content FROM messages WHERE id > ? ORDER BY id LIMIT 250', (last_id,),
                ).fetchall():
                    sealed = []
                    for identifier, conversation, content in batch:
                        ident, thread = UUID(identifier), UUID(conversation)
                        if SEALED_PREFIX.match(content):
                            try:
                                open_message(keys, ident, thread, content)
                            except ProtectionError:
                                # Legacy text may happen to have the same prefix. Fail closed on ambiguous input.
                                raise ValueError('Ambiguous encrypted or legacy message in source') from None
                            raise ValueError('Source already contains encrypted messages')
                        sealed.append((seal_message(keys, ident, thread, content), identifier))
                    connection.executemany('UPDATE messages SET content = ? WHERE id = ?', sealed)
                    messages += len(sealed)
                    last_id = batch[-1][0]
                if messages != total:
                    raise ValueError('Legacy message count changed during migration')
                for key, size, digest in attachment_rows(connection):
                    with clear_storage.open(key) as source:
                        result = encrypted.save(key, source, content_type='application/octet-stream')
                    if result.size != size or result.sha256 != digest:
                        raise ValueError('Legacy attachment integrity check failed')
            clean = stage / DATABASE
            connection.execute('VACUUM INTO ?', (str(clean),))
        count, _size = verify_protected_data(clean, encrypted.root, keys)
        destination.mkdir(mode=0o700)
        move(clean, destination / DATABASE)
        move(encrypted.root, destination / 'uploads')
        (destination / 'migration.complete').touch(exist_ok=False)
        return {'messages': messages, 'attachments': count}


def main() -> int:
    parser = argparse.ArgumentParser(description='Convert a legacy SQLite snapshot and upload tree into a new protected directory.')
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        result = migrate_legacy(Settings(), args.destination)
    except (OSError, sqlite3.Error, ValueError):
        print('Migration failed. Keep the source and check schema, keys and attachment integrity.', file=sys.stderr)
        return 1
    print(f"Migration verified for {result['messages']} messages and {result['attachments']} attachments.")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
