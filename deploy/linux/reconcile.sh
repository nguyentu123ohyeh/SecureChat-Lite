#!/bin/sh
set -eu
cd /opt/securechat-lite/current/apps/api
exec ../../.venv/bin/python -m app.storage_audit "$@"
