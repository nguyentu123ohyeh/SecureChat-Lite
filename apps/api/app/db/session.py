from collections.abc import Iterator
from pathlib import Path

from fastapi import Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.db.cipher import cipher_driver, open_sqlite, read_sqlite_key
from app.services.messaging import fold


def build_engine(settings: Settings) -> Engine:
    url = settings.database_endpoint
    if url.get_backend_name() != "sqlite":
        return create_engine(url, pool_pre_ping=True, hide_parameters=True)

    file_database = bool(url.database and url.database != ":memory:")
    if file_database:
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)

    # Requests release their SQLite connection when the session closes. A bounded pool
    # can block the same workers that need to complete requests holding its connections.
    pool_options = {"poolclass": NullPool} if file_database and not url.query else {}
    if settings.sqlite_encryption == "sqlcipher":
        path = Path(url.database)
        key = read_sqlite_key(settings.sqlite_key_file)
        engine = create_engine(url, module=cipher_driver(),
                               creator=lambda: open_sqlite(path, settings, mode="rw", key=key),
                               hide_parameters=True, **pool_options)
    else:
        engine = create_engine(url, connect_args={"check_same_thread": False}, hide_parameters=True, **pool_options)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record):
        connection.create_function("casefold", 1, str.casefold, deterministic=True)
        connection.create_function("search_fold", 1, fold, deterministic=True)
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session
