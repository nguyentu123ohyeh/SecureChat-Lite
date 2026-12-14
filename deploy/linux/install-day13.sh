#!/bin/sh
# Run as root on the Day 12 staging host, with the original wheelhouse and a verified archive.
set -eu
umask 077

archive=$(realpath "$1")
expected=$2
base=/opt/securechat-lite
current=$base/current
release=$base/releases/day13-$(printf '%.12s' "$expected")
config=/etc/securechat-lite/securechat.env
state=$(mktemp -d /root/securechat-day13.XXXXXXXX)
data=/var/lib/securechat-lite
replacement=$data/$(basename "$state")
old_release=$(readlink -f "$current")
lock=/root/securechat-day12/linux-cp314-x86_64.lock
wheelhouse=/root/securechat-day12/wheelhouse-91566264

test "$(id -u)" = 0
test "$old_release" != "$release"
test ! -e "$release"
test "${#expected}" -eq 64
if grep -Eq '^SECURECHAT_DATABASE_URL=.+$' "$config"; then
    printf 'The Day 13 installer requires the Day 12 SQLite path configuration.\n' >&2
    exit 1
fi
printf '%s  %s\n' "$expected" "$archive" | sha256sum --check --status
printf '%s  %s\n' 53e5f7da148347f25ca65ebbdbe54df99bf644bc63c6687b4de35b31ad6ec719 "$lock" | sha256sum --check --status
cp -a "$config" "$state/original.env"
printf '%s\n' "$old_release" > "$state/original.release"

install -d -m 0755 "$release"
(
    umask 022
    python3 - "$archive" "$release" <<'PY'
from pathlib import PurePosixPath
import stat
import sys
from zipfile import ZipFile

with ZipFile(sys.argv[1]) as bundle:
    names = set()
    for entry in bundle.infolist():
        path = PurePosixPath(entry.filename)
        if (path.is_absolute() or entry.filename != path.as_posix() or '\\' in entry.filename
                or any(part.startswith('.') for part in path.parts)
                or entry.filename.casefold() in names or not stat.S_ISREG(entry.external_attr >> 16)):
            raise ValueError('Unexpected ZIP entry')
        names.add(entry.filename.casefold())
    if bundle.testzip() is not None:
        raise ValueError('Invalid ZIP CRC')
    bundle.extractall(sys.argv[2])
PY
    cd "$release"
    sha256sum --quiet -c SHA256SUMS
    python3 -m venv .venv
    .venv/bin/python -m pip --isolated --disable-pip-version-check install --quiet --require-hashes \
        --no-index --only-binary=:all: --find-links "$wheelhouse" -r "$lock"
    .venv/bin/python -m pip check
    ln -s "$config" .env
)

rollback() {
    status=$?
    trap - EXIT
    if [ "$status" -ne 0 ]; then
        printf 'Deployment failed, restoring Day 12 configuration from %s\n' "$state" >&2
        systemctl stop securechat-lite.service || :
        cp -a "$state/original.env" "$config.rollback"
        mv -f "$config.rollback" "$config"
        ln -s "$old_release" "$current.rollback"
        mv -Tf "$current.rollback" "$current"
        systemctl start securechat-lite.service
    fi
    exit "$status"
}

trap rollback EXIT
systemctl stop securechat-lite.service
if systemctl is-active --quiet securechat-lite-backup.service; then
    printf 'A backup is already running. Wait for it before retrying.\n' >&2
    exit 1
fi
touch "$state/snapshot-start"
systemctl start securechat-lite-backup.service
snapshot=$(find "$data/backups" -mindepth 1 -maxdepth 1 -name 'snapshot-*' -type d \
    -newer "$state/snapshot-start" | sort | tail -n 1)
test -s "$snapshot/backup.scbackup"
printf '%s\n' "$snapshot" > "$state/snapshot.path"
systemd-run --wait --collect --pipe --property=User=securechat-lite --property=Group=securechat-lite \
    --property=UMask=0077 --property=RuntimeDirectory=securechat-lite-day13-restore --property=RuntimeDirectoryMode=0700 \
    --property=LoadCredential=backup-key:/etc/securechat-lite/backup/backup-key.json \
    /usr/local/libexec/securechat-lite-backup-command restore "$snapshot" "$replacement"
test "$(sqlite3 -readonly "$replacement/securechat.sqlite3" 'PRAGMA integrity_check; PRAGMA foreign_key_check;')" = ok
(
    cd "$release/apps/api"
    runuser -u securechat-lite -- env SECURECHAT_SQLITE_PATH="$replacement/securechat.sqlite3" \
        SECURECHAT_UPLOADS_PATH="$replacement/uploads" "$release/.venv/bin/python" -m alembic upgrade head
    runuser -u securechat-lite -- env SECURECHAT_SQLITE_PATH="$replacement/securechat.sqlite3" \
        SECURECHAT_UPLOADS_PATH="$replacement/uploads" "$release/.venv/bin/python" -m alembic check
)
test "$(sqlite3 -readonly "$replacement/securechat.sqlite3" 'PRAGMA integrity_check; PRAGMA foreign_key_check;')" = ok
printf '%s\n' "$replacement" > "$state/replacement.path"

awk -v db="$replacement/securechat.sqlite3" -v files="$replacement/uploads" '
    /^SECURECHAT_SQLITE_PATH=/ { $0="SECURECHAT_SQLITE_PATH=" db; db_set=1 }
    /^SECURECHAT_UPLOADS_PATH=/ { $0="SECURECHAT_UPLOADS_PATH=" files; files_set=1 }
    { print }
    END { if (!db_set || !files_set) exit 1 }
' "$state/original.env" > "$state/updated.env"
install -o root -g securechat-lite -m 0640 "$state/updated.env" "$config.day13"
mv -f "$config.day13" "$config"
ln -s "$release" "$current.day13"
mv -Tf "$current.day13" "$current"
systemctl start securechat-lite.service
curl --retry 12 --retry-connrefused --retry-delay 1 --silent --show-error --fail http://127.0.0.1:18080/api/health
printf '\nDay 13 active. Rollback state: %s\n' "$state"
trap - EXIT
