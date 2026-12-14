#!/bin/sh
set -eu
umask 077
if [ "$#" -ne 2 ]; then
    echo 'Usage: restore.sh /absolute/backup-directory /absolute/new-restore-directory' >&2
    exit 2
fi
case "$1:$2" in /*:/*) ;; *) echo 'Use absolute paths.' >&2; exit 2 ;; esac
cd /opt/securechat-lite/current/apps/api
exec ../../.venv/bin/python -m app.backup restore "$1" "$2"
