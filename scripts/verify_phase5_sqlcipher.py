"""Exercise SQLCipher export and rollback with a disposable SecureChat schema."""

from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile

from sqlcipher3 import dbapi2 as cipher


ROOT = Path(__file__).resolve().parents[1]
MARKER = "PHASE5 synthetic private account label"


def snapshot(connection):
    assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert not connection.execute("PRAGMA foreign_key_check").fetchall()
    schema = connection.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_master ORDER BY type, name"
    ).fetchall()
    tables = {}
    for kind, name, _, _ in schema:
        if kind == "table":
            identifier = '"' + name.replace('"', '""') + '"'
            tables[name] = sorted(connection.execute(f"SELECT * FROM {identifier}").fetchall(), key=repr)
    return schema, tables


def set_key(connection, key):
    connection.execute(f"""PRAGMA key = "x'{key.hex()}'" """)


def assert_unreadable(connection):
    try:
        connection.execute("SELECT name FROM sqlite_master").fetchone()
    except cipher.DatabaseError:
        return
    raise AssertionError("SQLCipher metadata was readable without the correct key")


def verify_application(api, env, encrypted, key, password):
    probe = """
import json
import sys

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.pool import NullPool
from sqlcipher3 import dbapi2 as cipher

from app import main
from app.core.config import Settings
from app.services.messaging import fold

fixture = json.load(sys.stdin)
settings = Settings(_env_file=None, database_url='sqlite+pysqlite:///' + fixture['database'])

def engine_for_lab(settings):
    def connect():
        connection = cipher.connect(settings.database_endpoint.database, check_same_thread=False)
        try:
            connection.execute("PRAGMA key = \\"x'%s'\\"" % fixture['key'])
            connection.execute("SELECT name FROM sqlite_master LIMIT 1").fetchone()
            return connection
        except BaseException:
            connection.close()
            raise

    engine = create_engine(settings.database_endpoint, module=cipher, creator=connect,
                           poolclass=NullPool, hide_parameters=True)

    @event.listens_for(engine, 'connect')
    def configure(connection, _record):
        connection.create_function('casefold', 1, str.casefold, deterministic=True)
        connection.create_function('search_fold', 1, fold, deterministic=True)
        connection.execute('PRAGMA foreign_keys=ON')

    return engine

# Scope the adapter to this probe. The runtime package and backup code use their normal database driver.
main.build_engine = engine_for_lab
with TestClient(main.create_app(settings)) as client:
    login = client.post('/api/auth/login', json={
        'username': 'synthetic-cipher-fixture', 'password': fixture['password'],
    })
    assert login.status_code == 200
    assert client.get('/api/auth/me').status_code == 200
    assert client.post('/api/auth/logout').status_code == 204
    assert client.get('/api/auth/me').status_code == 401
"""
    encoded = json.dumps({"database": encrypted.as_posix(), "key": key.hex(), "password": password})
    subprocess.run([sys.executable, "-c", probe], input=encoded, text=True, cwd=api, env=env, check=True)


def verify(directory: Path):
    source = directory / "source.sqlite3"
    encrypted = directory / "encrypted.sqlite3"
    env = {name: value for name, value in os.environ.items() if not name.startswith("SECURECHAT_")}
    env.update(SECURECHAT_ENVIRONMENT="development", SECURECHAT_DATABASE_URL=f"sqlite+pysqlite:///{source.as_posix()}",
               SECURECHAT_SQLITE_PATH=str(source), SECURECHAT_UPLOADS_PATH=str(directory / "uploads"),
               SECURECHAT_DATA_KEY_FILE=str(directory / "synthetic-data-key.json"))
    api = ROOT / "apps/api"
    subprocess.run([sys.executable, "-m", "app.core.keyring", "data", env["SECURECHAT_DATA_KEY_FILE"]],
                   cwd=api, env=env, check=True, stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=api, env=env, check=True)
    seed = """
import sys
from sqlalchemy.orm import Session
from app.cli import bootstrap_admin
from app.core.config import Settings
from app.db.session import build_engine
with Session(build_engine(Settings())) as db:
    assert bootstrap_admin(db, 'synthetic-cipher-fixture', sys.argv[1], sys.stdin.read())
"""
    password = secrets.token_urlsafe(32)
    subprocess.run([sys.executable, "-c", seed, MARKER], input=password,
                   text=True, cwd=api, env=env, check=True)
    with closing(sqlite3.connect(source)) as baseline:
        assert baseline.execute("SELECT version_num FROM alembic_version").fetchone() == ("0015_accounts_and_avatars",)
        expected = snapshot(baseline)
    assert MARKER.encode() in source.read_bytes()
    key = secrets.token_bytes(32)
    with closing(cipher.connect(str(source))) as export:
        version = export.execute("PRAGMA cipher_version").fetchone()[0]
        export.execute(f"""ATTACH DATABASE ? AS encrypted KEY "x'{key.hex()}'" """, (str(encrypted),))
        export.execute("SELECT sqlcipher_export('encrypted')")
        export.execute("DETACH DATABASE encrypted")
    with closing(cipher.connect(str(encrypted))) as secured:
        set_key(secured, key)
        assert not secured.execute("PRAGMA cipher_integrity_check").fetchall()
        assert snapshot(secured) == expected
        assert secured.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        secured.execute("CREATE TABLE synthetic_wal_check (marker TEXT)")
        secured.execute("INSERT INTO synthetic_wal_check VALUES (?)", (MARKER,))
        secured.commit()
        for path in [encrypted, Path(str(encrypted) + "-wal"), Path(str(encrypted) + "-shm")]:
            assert path.is_file() and MARKER.encode() not in path.read_bytes()
    for incorrect in (None, secrets.token_bytes(32)):
        with closing(cipher.connect(str(encrypted))) as locked:
            if incorrect is not None:
                set_key(locked, incorrect)
            assert_unreadable(locked)
    verify_application(api, env, encrypted, key, password)
    assert MARKER.encode() not in encrypted.read_bytes()
    with closing(sqlite3.connect(source)) as rollback:
        assert snapshot(rollback) == expected
    print(f"PASS SQLCipher {version} synthetic export, schema/rows, WAL/SHM marker and source rollback.")
    print("PASS isolated SecureChat authentication and session revocation through a lab SQLCipher adapter.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="securechat-phase5-sqlcipher-") as folder:
        verify(Path(folder))
