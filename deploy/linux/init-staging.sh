#!/bin/sh
set -eu
umask 077
cd /opt/securechat-lite/current/apps/api
../../.venv/bin/python - <<'PY'
from pathlib import Path
from app.core.config import Settings
from app.core.keyring import load_keyring

config = Settings()
endpoint = config.database_endpoint
if not config.secure_cookie or endpoint.get_backend_name() != 'sqlite' or Path(endpoint.database).exists():
    raise SystemExit('Staging initialization requires production configuration and a new SQLite path.')
load_keyring(config.data_key_file, 'data')
PY
../../.venv/bin/python -m alembic upgrade head
../../.venv/bin/python -m alembic check
exec ../../.venv/bin/python -m app.cli bootstrap-admin --username admin --display-name 'Staging Admin'
