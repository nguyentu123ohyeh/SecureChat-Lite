import argparse
import json
import sqlite3
import sys
from pathlib import Path
from time import time

from app.backup import attachment_keys
from app.core.config import Settings
from app.services.storage import KEY_PATTERN, LocalStorageProvider
from app.services.storage_lease import StorageBusy, storage_identity, storage_lease


def published_objects(storage):
    for prefix in storage.root.glob('[a-f0-9][a-f0-9]'):
        if prefix.resolve() != prefix:
            continue
        for blob in prefix.glob('*') if prefix.is_dir() else ():
            key = f'{prefix.name}/{blob.name}'
            if KEY_PATTERN.fullmatch(key) and key[:2] == key[3:5] and blob.resolve() == blob and blob.is_file():
                yield key, blob


def inventory(database: Path, uploads: Path, settings: Settings | None = None) -> dict[str, int]:
    expected = attachment_keys(database, settings)
    storage = LocalStorageProvider(uploads, create=False)
    observed = dict(published_objects(storage))
    pending = {key for key, _ in storage.pending_objects()}
    orphans = observed.keys() - expected
    return {'referenced': len(expected), 'missing': len(expected - observed.keys() - pending),
            'orphans': len(orphans), 'orphan_bytes': sum(observed[key].stat().st_size for key in orphans),
            'pending_referenced': len((expected & pending) - observed.keys()),
            'pending_unreferenced': len(pending - expected), 'scratch': sum(1 for _ in storage.scratch_objects())}


def recover_pending(storage: LocalStorageProvider, expected: set[str]) -> dict[str, int]:
    result = {'published': 0, 'quarantined_pending': 0, 'quarantined_scratch': 0}
    for key, path in storage.pending_objects():
        if key in expected:
            if not storage.publish(key):
                raise OSError('Could not recover a referenced attachment')
            result['published'] += 1
        else:
            storage.quarantine_path(path)
            result['quarantined_pending'] += 1
    for path in storage.scratch_objects():
        storage.quarantine_path(path)
        result['quarantined_scratch'] += 1
    return result


def recover_database(database: Path, uploads: Path, identity: str, *, quarantine_legacy: bool = False,
                     minimum_age_hours: int = 168, settings: Settings | None = None) -> dict[str, int]:
    if minimum_age_hours < 168:
        raise ValueError('Legacy quarantine requires a minimum age of seven days')
    storage = LocalStorageProvider(uploads, create=False)
    with storage_lease(storage.root, identity):
        expected = attachment_keys(database, settings)
        result = recover_pending(storage, expected)
        result['quarantined_legacy'] = 0
        if quarantine_legacy:
            threshold = time() - minimum_age_hours * 3600
            for key, path in published_objects(storage):
                if key not in expected and path.stat().st_mtime <= threshold:
                    storage.quarantine_path(path)
                    result['quarantined_legacy'] += 1
        return result | inventory(database, uploads, settings)


def main() -> int:
    parser = argparse.ArgumentParser(description='Report upload consistency. Recovery is offline and never permanently deletes data.')
    parser.add_argument('--recover', action='store_true')
    parser.add_argument('--quarantine-legacy', action='store_true')
    parser.add_argument('--minimum-age-hours', type=int, default=168)
    args = parser.parse_args()
    if args.quarantine_legacy and not args.recover:
        parser.error('--quarantine-legacy requires --recover')
    settings = Settings()
    endpoint = settings.database_endpoint
    if endpoint.get_backend_name() != 'sqlite' or not endpoint.database or endpoint.database == ':memory:' or endpoint.query:
        print('A file-backed SQLite database is required.', file=sys.stderr)
        return 1
    try:
        database = Path(endpoint.database)
        if args.recover:
            result = recover_database(database, settings.upload_directory, storage_identity(endpoint),
                                      quarantine_legacy=args.quarantine_legacy, minimum_age_hours=args.minimum_age_hours,
                                      settings=settings)
        else:
            result = inventory(database, settings.upload_directory, settings)
        print(json.dumps(result))
    except StorageBusy:
        print('Upload tree is in use. Stop the matching backend before recovery.', file=sys.stderr)
        return 1
    except (OSError, sqlite3.Error, ValueError):
        print('Storage inventory failed.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
