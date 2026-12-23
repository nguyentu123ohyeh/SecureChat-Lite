"""Offline copy of a verified SQLite database into a new SQLCipher file."""

import argparse
from contextlib import closing
from itertools import zip_longest
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from app.backup import verify_database
from app.core.config import Settings
from app.db.cipher import cipher_driver, open_sqlite, read_sqlite_key


def schema(db):
    return db.execute("SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name").fetchall()


def compare(source, destination):
    original = schema(source)
    if original != schema(destination):
        raise ValueError("SQLCipher export altered the schema")
    missing = object()
    for category, name, _, _ in original:
        if category != "table":
            continue
        identifier = '"' + name.replace('"', '""') + '"'
        # Sorting by every column keeps the comparison bounded and covers WITHOUT ROWID tables.
        columns = source.execute(f"PRAGMA table_info({identifier})").fetchall()
        order = ", ".join(str(column[0] + 1) for column in columns)
        statement = f"SELECT * FROM {identifier} ORDER BY {order}"
        if any(a != b for a, b in zip_longest(source.execute(statement), destination.execute(statement), fillvalue=missing)):
            raise ValueError("SQLCipher export altered database rows")


def migrate(source: Path, destination: Path, settings: Settings):
    source, destination = source.resolve(), destination.resolve()
    if settings.sqlite_encryption != "sqlcipher" or source == destination or destination.exists():
        raise ValueError("SQLCipher migration requires a new destination and an explicit key")
    if Path(settings.database_endpoint.database).resolve() != destination:
        raise ValueError("SQLCipher destination must match the configured database")
    if destination.is_relative_to(settings.upload_directory.resolve()):
        raise ValueError("SQLCipher database cannot be placed inside the attachment directory")
    driver = cipher_driver()
    key = read_sqlite_key(settings.sqlite_key_file)
    with TemporaryDirectory(prefix=".securechat-cipher-", dir=destination.parent) as directory:
        staged = Path(directory) / "encrypted.sqlite3"
        staged.touch(mode=0o600, exist_ok=False)
        try:
            with closing(driver.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
                original.execute("PRAGMA cipher_log_level=NONE")
                original.execute("PRAGMA temp_store=MEMORY")
                original.execute(f"""ATTACH DATABASE ? AS encrypted KEY "x'{key.hex()}'" """, (str(staged),))
                with original:
                    original.execute("BEGIN")
                    verify_database(original)
                    original.execute("SELECT sqlcipher_export('encrypted')")
                    for setting in ("user_version", "application_id"):
                        value, = original.execute(f"PRAGMA main.{setting}").fetchone()
                        original.execute(f"PRAGMA encrypted.{setting}={int(value)}")
                    original.execute("COMMIT")
                original.execute("DETACH DATABASE encrypted")
                with closing(open_sqlite(staged, settings)) as encrypted:
                    verify_database(encrypted, encrypted=True)
                    compare(original, encrypted)
        except driver.Error:
            raise ValueError("SQLCipher export or verification failed") from None
        with staged.open("r+b") as stream:
            os.fsync(stream.fileno())
        os.link(staged, destination)
        if os.name == "posix":
            parent = os.open(destination.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    try:
        settings = Settings()
        migrate(args.source, Path(settings.database_endpoint.database), settings)
    except (OSError, ValueError, TypeError):
        print("SQLCipher migration stopped. Check the offline source, destination and private key.", file=sys.stderr)
        return 1
    print("SQLCipher export verified and published to the configured path.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
