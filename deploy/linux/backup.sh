#!/bin/sh
set -eu
umask 077
cd /opt/securechat-lite/current/apps/api
stamp=$(date -u +%Y%m%dT%H%M%SZ)
exec ../../.venv/bin/python -m app.backup create "/var/lib/securechat-lite/backups/snapshot-$stamp"
