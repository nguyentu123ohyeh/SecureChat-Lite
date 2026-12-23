"""Private database connections using the SQLCipher DB-API driver."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import stat
import sys

from app.core.config import Settings


def cipher_driver():
    try:
        from sqlcipher3 import dbapi2
    except ImportError:
        raise ValueError("SQLCipher driver is unavailable") from None
    return dbapi2


def read_sqlite_key(path: Path) -> bytes:
    with path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or (os.name != "nt" and info.st_mode & 0o077
                                             and not systemd_credential(path, info)):
            raise ValueError("SQLCipher key must be a private regular file")
        key = stream.read(33)
    if len(key) != 32:
        raise ValueError("SQLCipher requires a 32-byte key")
    return key


def systemd_credential(path: Path, info: os.stat_result) -> bool:
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    if not directory or path != Path(directory) / "sqlite-key":
        return False
    parent = path.parent.stat()
    # systemd can grant the service access through an ACL on the read-only credential mount.
    return (
        info.st_uid == parent.st_uid == 0
        and info.st_gid == parent.st_gid
        and parent.st_gid in (0, os.getegid())
        and stat.S_IMODE(info.st_mode) == 0o440
        and stat.S_IMODE(parent.st_mode) == 0o550
        and bool(os.statvfs(path).f_flag & os.ST_RDONLY)
    )


def apply_key(connection, key: bytes) -> None:
    connection.execute(f"""PRAGMA key = "x'{key.hex()}'" """)
    if not connection.execute("PRAGMA cipher_version").fetchone():
        raise ValueError("SQLCipher encryption is unavailable")
    connection.execute("PRAGMA cipher_log_level=NONE")
    connection.execute("PRAGMA cipher_memory_security=ON")
    connection.execute("PRAGMA temp_store=MEMORY")
    connection.execute("SELECT name FROM sqlite_master LIMIT 1").fetchone()


def open_sqlite(path: Path, settings: Settings | None = None, *, mode: str = "ro", key: bytes | None = None):
    uri = path.resolve().as_uri() + f"?mode={mode}"
    if settings is None or settings.sqlite_encryption == "legacy":
        if key is not None:
            raise ValueError("Cannot use a SQLite key without SQLCipher")
        return sqlite3.connect(uri, uri=True)
    driver = cipher_driver()
    key = read_sqlite_key(settings.sqlite_key_file) if key is None else key
    try:
        connection = driver.connect(uri, uri=True, check_same_thread=False)
    except driver.Error:
        raise ValueError("Could not open SQLCipher database") from None
    try:
        apply_key(connection, key)
        return connection
    except driver.Error:
        connection.close()
        raise ValueError("SQLCipher key or database is invalid") from None
    except BaseException:
        connection.close()
        raise


def require_ready_database(settings: Settings) -> None:
    if settings.sqlite_encryption != "sqlcipher":
        raise ValueError("This service requires SQLCipher")
    with closing(open_sqlite(Path(settings.database_endpoint.database), settings)):
        pass


if __name__ == "__main__":
    try:
        require_ready_database(Settings())
    except (OSError, ValueError):
        print("SQLCipher startup blocked. Verify mode, database and private credential.", file=sys.stderr)
        raise SystemExit(1) from None
