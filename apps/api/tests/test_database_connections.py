from uuid import uuid4

from sqlalchemy import text

from app.core.config import Settings
from app.db.session import build_engine


def test_development_sqlite_memory_uri_retains_database_between_sessions():
    settings = Settings(_env_file=None, environment='development',
                        database_url=f'sqlite+pysqlite:///file:day20-{uuid4()}?mode=memory&cache=shared&uri=true')
    engine = build_engine(settings)
    try:
        with engine.begin() as connection:
            connection.execute(text('CREATE TABLE scratch (id INTEGER PRIMARY KEY)'))
            connection.execute(text('INSERT INTO scratch (id) VALUES (7)'))
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT id FROM scratch')) == 7
            assert connection.scalar(text('PRAGMA foreign_keys')) == 1
    finally:
        engine.dispose()
