#!/bin/sh
# Stage an additive organization release, then switch the staging service.
set -eu
umask 077

phase=${1:?prepare or activate}
revision=${2:?full Git revision}
case "$revision" in *[!0-9a-f]*) exit 2 ;; esac
test "${#revision}" -eq 40
base=/opt/securechat-lite
current=$base/current
target=$base/releases/organization-$revision
fallback=$base/releases/organization-rollback-$revision
root=/var/lib/securechat-lite
config=/etc/securechat-lite/securechat.env
expected_schema=0015_accounts_and_avatars
old_schema=0014_personal_folder_icons
old_frontend=37dacbbbf937927f7ebff5e977551543e00bd5dd
old_backend=37dacbbbf937927f7ebff5e977551543e00bd5dd
old=$(readlink -f "$current")
case "$old" in "$base"/releases/*) ;; *) exit 2 ;; esac
if test "$phase" != rollback; then test "$old" != "$target"; fi
test "$old" != "$fallback"

check_release() {
  python3 - "$1" "$2" "$3" <<'PY'
import json, sys
from pathlib import Path

release = Path(sys.argv[1])
for filename, expected in [('RELEASE.json', sys.argv[2]), ('apps/web/dist/release.json', sys.argv[3])]:
    if json.loads((release / filename).read_text())['revision'] != expected:
        raise SystemExit(f'Unexpected revision: {filename}')
PY
}

backup() {
  marker=$(mktemp /run/securechat-organization-backup.XXXXXXXX)
  if systemctl is-active --quiet securechat-lite-backup.service; then exit 1; fi
  systemctl start securechat-lite-backup.service
  snapshot=$(find "$root/backups" -mindepth 1 -maxdepth 1 -type d -name 'snapshot-*' -newer "$marker" | sort | tail -n 1)
  rm -f -- "$marker"
  test -s "$snapshot/backup.scbackup"
  printf '%s\n' "$snapshot"
}

fingerprint() {
  python3 - "$1" <<'PY'
import hashlib, json, sqlite3, sys
from pathlib import Path

db = sqlite3.connect(Path(sys.argv[1]).as_uri() + '?mode=ro', uri=True)
db.execute('BEGIN')
tables = ('users', 'sessions', 'conversations', 'conversation_members', 'group_info', 'messages', 'attachments',
          'saved_conversations', 'conversation_preferences', 'notification_preferences', 'push_subscriptions',
          'departments', 'department_members', 'department_groups', 'personal_folders', 'personal_folder_conversations')
if db.execute('PRAGMA quick_check').fetchall() != [('ok',)] or db.execute('PRAGMA foreign_key_check').fetchone():
    raise SystemExit('SQLite integrity check failed')
for table in tables:
    columns = db.execute(f'PRAGMA table_info({table})').fetchall()
    if not columns:
        raise SystemExit(f'Missing table: {table}')
    added = {
        'users': {'bio', 'avatar_ciphertext', 'avatar_version'},
        'sessions': {'device_label', 'device_platform', 'device_browser', 'device_mode', 'last_activity_at', 'trusted_at'},
        'departments': {'avatar_ciphertext', 'avatar_version'},
    }
    names = tuple(column[1] for column in columns if column[1] not in added.get(table, set()))
    projection = ', '.join(f'"{name}"' for name in names)
    ordered = ', '.join(map(str, range(1, len(names) + 1)))
    hashed = hashlib.sha256()
    count = 0
    for row in db.execute(f'SELECT {projection} FROM {table} ORDER BY {ordered}'):
        hashed.update(json.dumps(row, default=lambda value: value.hex(), separators=(',', ':')).encode() + b'\n')
        count += 1
    print(table, count, hashed.hexdigest())
PY
}

migrate() {
  (
    cd "$target/apps/api"
    runuser -u securechat-lite -- env PYTHONDONTWRITEBYTECODE=1 SECURECHAT_SQLITE_PATH="$1" SECURECHAT_UPLOADS_PATH="$2" \
      "$target/.venv/bin/python" -m alembic upgrade head
    runuser -u securechat-lite -- env PYTHONDONTWRITEBYTECODE=1 SECURECHAT_SQLITE_PATH="$1" SECURECHAT_UPLOADS_PATH="$2" \
      "$target/.venv/bin/python" -m alembic check
  )
}

probe_restore() {
  python3 - "$1" "$2" "$3" "$expected_schema" <<'PY'
import json, os, pwd, socket, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path

release, db, uploads = map(Path, sys.argv[1:4])
interpreter = release / '.venv/bin/python'
account = pwd.getpwnam('securechat-lite')
with socket.socket() as listener:
    listener.bind(('127.0.0.1', 0))
    port = listener.getsockname()[1]
environment = dict(os.environ, SECURECHAT_SQLITE_PATH=str(db), SECURECHAT_UPLOADS_PATH=str(uploads),
                   PYTHONDONTWRITEBYTECODE='1')
process = subprocess.Popen([str(interpreter), '-m', 'uvicorn', 'app.main:create_app', '--factory', '--host', '127.0.0.1',
                            '--port', str(port), '--no-access-log'], cwd=release / 'apps/api', env=environment,
                           user=account.pw_uid, group=account.pw_gid, extra_groups=os.getgrouplist(account.pw_name, account.pw_gid),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(50):
        if process.poll() is not None:
            raise SystemExit('Restored candidate failed startup')
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/release', timeout=.5) as result:
                if json.load(result)['schema'] != sys.argv[4]:
                    raise SystemExit('Restored candidate schema mismatch')
                print(f'PASS restored startup: {release.name}')
                break
        except OSError:
            time.sleep(.2)
    else:
        raise SystemExit('Restored candidate health timed out')
finally:
    process.terminate()
    try:
        process.wait(5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
PY
}

switch() {
  ln -s "$1" "$current.organization-$revision"
  mv -Tf "$current.organization-$revision" "$current"
}

resolve_data_paths() {
  env_paths=$(cd "$old/apps/api" && runuser -u securechat-lite -- env PYTHONDONTWRITEBYTECODE=1 "$old/.venv/bin/python" -c \
    'from app.core.config import Settings; s=Settings(); assert s.database_endpoint.get_backend_name() == "sqlite"; print(s.database_endpoint.database); print(s.upload_directory)')
  db=$(printf '%s\n' "$env_paths" | sed -n '1p')
  uploads=$(printf '%s\n' "$env_paths" | sed -n '2p')
  case "$db:$uploads" in "$root"/*:"$root"/*) ;; *) exit 2 ;; esac
}

rollback_permitted() {
  test "$(sqlite3 -readonly "$db" 'SELECT count(*) FROM login_policies WHERE enabled_at IS NOT NULL;')" = 0
}

if test "$phase" != rollback; then check_release "$old" "$old_backend" "$old_frontend"; fi
case "$phase" in
rollback)
  test "$old" = "$target"
  check_release "$fallback" "$old_backend" "$old_frontend"
  resolve_data_paths
  nginx -t
  systemctl stop securechat-lite.service
  if ! rollback_permitted; then
    systemctl start securechat-lite.service
    printf 'Rollback refused because active device verification policies require this release.\n' >&2
    exit 1
  fi
  if ! switch "$fallback" || ! systemctl start securechat-lite.service; then
    if test "$(readlink -f "$current")" != "$target"; then switch "$target"; fi
    systemctl start securechat-lite.service
    exit 1
  fi
  printf 'Rollback active. Additive schema retained.\n'
  ;;
prepare)
  archive=${3:?release tar.gz}
  checksum=${4:?SHA-256}
  case "$checksum" in *[!0-9a-f]*) exit 2 ;; esac
  test "${#checksum}" -eq 64
  test "$(sha256sum "$archive" | cut -d ' ' -f 1)" = "$checksum"
  test ! -e "$target" && test ! -e "$fallback"
  install -d -m 0755 "$target" "$fallback/apps" "$fallback/apps/web"
  python3 - "$archive" "$target" <<'PY'
import sys, tarfile

with tarfile.open(sys.argv[1], 'r:gz') as bundle:
    seen = set()
    for item in bundle:
        name = item.name
        if (name != 'RELEASE.json' and not name.startswith(('apps/api/', 'apps/web/dist/'))
                or not item.isfile() or name.casefold() in seen):
            raise SystemExit('Unexpected release archive entry')
        seen.add(name.casefold())
        bundle.extract(item, sys.argv[2], filter='data')
PY
  check_release "$target" "$revision" "$revision"
  cp -a "$old/apps/api" "$fallback/apps/api"
  cp -a "$old/apps/web/dist" "$fallback/apps/web/dist"
  cp -a "$old/RELEASE.json" "$fallback/RELEASE.json"
  # The verified older code can read the additive schema. Keep all other startup checks.
  python3 - "$fallback/apps/api/app/main.py" "$old_schema" "$expected_schema" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text()
old = f"SCHEMA_REVISION = '{sys.argv[2]}'"
if text.count(old) != 1:
    raise SystemExit('Unexpected rollback schema check')
path.write_text(text.replace(old, f"SCHEMA_REVISION = '{sys.argv[3]}'"))
PY
  for release in "$target" "$fallback"; do
    ln -s "$old/.venv" "$release/.venv"
    ln -s "$config" "$release/.env"
    chmod 0755 "$release" "$release/apps" "$release/apps/api" "$release/apps/web" "$release/apps/web/dist"
  done
  find "$target/apps" -type d -exec chmod 0755 {} +
  find "$target/apps" -type f -exec chmod 0644 {} +
  chmod 0644 "$target/RELEASE.json"
  runuser -u securechat-lite -- "$target/.venv/bin/python" -m pip check
  wheel="$target/apps/api/pyotp-2.9.0-py3-none-any.whl"
  test "$(sha256sum "$wheel" | cut -d ' ' -f 1)" = '81c2e5865b8ac55e825b0358e496e1d9387c811e85bb40e71a3b29b288963612'
  "$target/.venv/bin/python" -m pip install --no-index --no-deps --no-compile --disable-pip-version-check --target "$target/apps/api" "$wheel"
  find "$target/apps/api/pyotp" "$target/apps/api/pyotp-2.9.0.dist-info" -type d -exec chmod 0755 {} +
  find "$target/apps/api/pyotp" "$target/apps/api/pyotp-2.9.0.dist-info" -type f -exec chmod 0644 {} +
  (cd "$target/apps/api" && runuser -u securechat-lite -- env PYTHONDONTWRITEBYTECODE=1 \
    "$target/.venv/bin/python" -c 'from pyotp import TOTP, random_base32')
  for asset in "$old"/apps/web/dist/assets/*; do
    path="$target/apps/web/dist/assets/$(basename "$asset")"
    test -e "$path" || cp -a "$asset" "$path"
  done
  rehearsal=$(mktemp -d "$root/organization-rehearsal.XXXXXXXX")
  chown securechat-lite:securechat-lite "$rehearsal"
  snapshot=$(backup)
  systemd-run --wait --collect --pipe --property=User=securechat-lite --property=Group=securechat-lite \
    --property=UMask=0077 --property=RuntimeDirectory=securechat-lite-org-restore --property=RuntimeDirectoryMode=0700 \
    --property=LoadCredential=backup-key:/etc/securechat-lite/backup/backup-key.json \
    /usr/local/libexec/securechat-lite-backup-command restore "$snapshot" "$rehearsal/restore"
  db=$rehearsal/restore/securechat.sqlite3
  uploads=$rehearsal/restore/uploads
  fingerprint "$db" > "$rehearsal/before"
  migrate "$db" "$uploads"
  fingerprint "$db" > "$rehearsal/after"
  cmp "$rehearsal/before" "$rehearsal/after"
  probe_restore "$target" "$db" "$uploads"
  probe_restore "$fallback" "$db" "$uploads"
  printf '%s\n' "$snapshot" > "$target/.rehearsal-backup"
  test "$(dirname "$rehearsal")" = "$root"
  case "$(basename "$rehearsal")" in organization-rehearsal.*) rm -rf -- "$rehearsal" ;; *) exit 1 ;; esac
  printf 'PASS backup restore and migration, old rows intact\n'
  ;;
activate)
  test -s "$target/.rehearsal-backup"
  check_release "$target" "$revision" "$revision"
  check_release "$fallback" "$old_backend" "$old_frontend"
  resolve_data_paths
  nginx -t
  rollback() {
    result=$?
    trap - EXIT
    if test "$result" -ne 0; then
      systemctl stop securechat-lite.service || :
      if test "$(sqlite3 -readonly "$db" 'SELECT version_num FROM alembic_version;')" = "$expected_schema"; then
        if rollback_permitted; then switch "$fallback"; else switch "$target"; fi
      else
        switch "$old"
      fi
      systemctl start securechat-lite.service
    fi
    exit "$result"
  }
  trap rollback EXIT
  systemctl stop securechat-lite.service
  snapshot=$(backup)
  printf '%s\n' "$snapshot" > "$target/.activation-backup"
  fingerprint "$db" > "$target/.db-before"
  migrate "$db" "$uploads"
  fingerprint "$db" > "$target/.db-after"
  cmp "$target/.db-before" "$target/.db-after"
  switch "$target"
  systemctl start securechat-lite.service
  for attempt in 1 2 3 4 5 6 7 8 9 10; do
    if curl -fsS http://127.0.0.1:18080/api/release > "$target/.live-release"; then break; fi
    sleep 1
  done
  python3 - "$target/.live-release" "$revision" "$expected_schema" <<'PY'
import json, sys
with open(sys.argv[1]) as source:
    release = json.load(source)
if release != {'revision': sys.argv[2], 'schema': sys.argv[3]}:
    raise SystemExit('Live release verification failed')
PY
  trap - EXIT
  printf 'PASS active frontend/backend %s, schema %s. Rollback: %s\n' "$revision" "$expected_schema" "$fallback"
  ;;
*) exit 2 ;;
esac
