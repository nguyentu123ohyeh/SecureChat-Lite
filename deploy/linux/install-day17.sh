#!/bin/sh
# Run as root on the Day 16 staging host, with the verified Day 15 wheelhouses and a verified archive.
set -eu
umask 077

archive=$(realpath "$1")
expected=$2
base=/opt/securechat-lite
current=$base/current
release=$base/releases/day17-$(printf '%.12s' "$expected")
config=/etc/securechat-lite/securechat.env
state=$(mktemp -d /root/securechat-day17.XXXXXXXX)
data=/var/lib/securechat-lite
replacement=$data/$(basename "$state")
old_release=$(readlink -f "$current")
lock=/root/securechat-day14.GnHZedOR/combined.lock
wheelhouse=/root/securechat-day12/wheelhouse-91566264
extra=/root/day14-wheels.dX8Rs3k6/wheels

test "$(id -u)" = 0
test "$old_release" = "$base/releases/day16-4b7bbfd1703f"
test ! -e "$release"
test "${#expected}" -eq 64
nginx -t
systemctl is-active --quiet nginx
systemctl is-active --quiet securechat-lite.service
if grep -Eq '^SECURECHAT_DATABASE_URL=.+$' "$config"; then
    printf 'The Day 17 installer requires the Day 16 SQLite path configuration.\n' >&2
    exit 1
fi
printf '%s  %s\n' "$expected" "$archive" | sha256sum --check --status
test -s "$lock"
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
        --no-index --only-binary=:all: --find-links "$wheelhouse" --find-links "$extra" -r "$lock"
    .venv/bin/python -m pip check
    ln -s "$config" .env
    # Keep the immutable frontend assets that existing Day 16 clients may still request during rollout.
    for asset in "$old_release"/apps/web/dist/assets/*; do
        target="$release/apps/web/dist/assets/$(basename "$asset")"
        test -e "$target" || cp -a "$asset" "$target"
    done
)

rollback() {
    status=$?
    trap - EXIT
    if [ "$status" -ne 0 ]; then
        printf 'Deployment failed, restoring Day 16 configuration from %s\n' "$state" >&2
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
    --property=UMask=0077 --property=RuntimeDirectory=securechat-lite-day17-restore --property=RuntimeDirectoryMode=0700 \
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
original_db=$(sed -n 's/^SECURECHAT_SQLITE_PATH=//p' "$state/original.env")
original_uploads=$(sed -n 's/^SECURECHAT_UPLOADS_PATH=//p' "$state/original.env")
python3 - "$original_db" "$replacement/securechat.sqlite3" "$original_uploads" "$replacement/uploads" <<'PYCHECK'
from hashlib import file_digest
from pathlib import Path
import sqlite3
import sys

old, new = [sqlite3.connect(Path(path).as_uri() + '?mode=ro', uri=True) for path in sys.argv[1:3]]
tables = ('users', 'conversations', 'conversation_members', 'group_info', 'messages', 'attachments', 'hidden_messages',
          'group_activity', 'message_mentions', 'pinned_messages', 'conversation_preferences', 'saved_conversations',
          'push_subscriptions')
for table in tables:
    first = old.execute(f'SELECT * FROM {table} ORDER BY 1, 2')
    second = new.execute(f'SELECT * FROM {table} ORDER BY 1, 2')
    count = 0
    while True:
        batch = first.fetchmany(100)
        if batch != second.fetchmany(100):
            raise ValueError(f'Preservation check failed for {table}')
        if not batch:
            break
        count += len(batch)
    print(f'Preserved {table}: {count}')
def inventory(root):
    root = Path(root)
    result = {}
    for path in root.rglob('*'):
        if path.is_file():
            with path.open('rb') as handle:
                result[path.relative_to(root)] = file_digest(handle, 'sha256').hexdigest()
    return result


before, restored = map(inventory, sys.argv[3:5])
expected = {Path(row[0]) for row in old.execute('SELECT storage_key FROM attachments')}
runtime = {Path('.securechat.lock'), Path('.securechat-db')}
if restored.keys() != expected or before.keys() - expected - runtime:
    raise ValueError('Unexpected private upload inventory')
if any(before.get(key) != restored[key] for key in expected):
    raise ValueError('Private upload SHA-256 mismatch')
print(f'Preserved encrypted uploads: {len(restored)}')
PYCHECK
printf 'RESTORE_OK snapshot=%s\n' "$snapshot"

awk -v db="$replacement/securechat.sqlite3" -v files="$replacement/uploads" '
    /^SECURECHAT_SQLITE_PATH=/ { $0="SECURECHAT_SQLITE_PATH=" db; db_set=1 }
    /^SECURECHAT_UPLOADS_PATH=/ { $0="SECURECHAT_UPLOADS_PATH=" files; files_set=1 }
    { print }
    END { if (!db_set || !files_set) exit 1 }
' "$state/original.env" > "$state/updated.env"
install -o root -g securechat-lite -m 0640 "$state/updated.env" "$config.day17"
mv -f "$config.day17" "$config"
ln -s "$release" "$current.day17"
mv -Tf "$current.day17" "$current"
systemctl start securechat-lite.service
curl --retry 12 --retry-connrefused --retry-delay 1 --silent --show-error --fail http://127.0.0.1:18080/api/health
curl --silent --show-error --fail http://127.0.0.1:18080/api/release | python3 -c '
import json, pathlib, sys
api = json.load(sys.stdin)
manifest = json.loads(pathlib.Path(sys.argv[1]).read_text())
assert api["schema"] == "0010_advanced_messaging"
assert api["revision"] == manifest["revision"]
print(api["revision"], api["schema"])
' "$release/apps/web/dist/release.json"
printf '\nDay 17 active. Rollback state: %s\n' "$state"
trap - EXIT
