from alembic import context

from app.core.config import Settings
from app.db.base import Base
from app.db.session import build_engine
from app.models import account, attachment, audit, chat, push  # noqa: F401  Registers tables in Base.metadata.

settings = context.config.attributes.get("settings") or Settings()

if context.is_offline_mode():
    context.configure(
        url=settings.database_endpoint,
        target_metadata=Base.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = build_engine(settings)
    try:
        with engine.connect() as connection:
            sqlite = connection.dialect.name == "sqlite"
            if sqlite:
                # SQLite batch migrations recreate referenced tables. Check the entire database before committing.
                connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
                connection.commit()
            try:
                context.configure(
                    connection=connection, target_metadata=Base.metadata, transactional_ddl=True,
                )
                with context.begin_transaction():
                    if sqlite:
                        connection.exec_driver_sql("BEGIN IMMEDIATE")
                    context.run_migrations()
                    if sqlite and connection.exec_driver_sql("PRAGMA foreign_key_check").first():
                        raise RuntimeError("Migration would leave invalid foreign keys")
            finally:
                if sqlite:
                    connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                    connection.commit()
    finally:
        engine.dispose()
