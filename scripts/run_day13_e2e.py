"""Run the Day 13 browser regression against a fresh, synthetic local instance."""

import argparse
import contextlib
import http.cookiejar
import json
import os
from pathlib import Path
from sqlite3 import connect
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
API = ROOT / 'apps/api'
WEB = ROOT / 'apps/web'


def unused_port() -> int:
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


class Site:
    def __init__(self, origin: str):
        self.origin = origin
        jar = http.cookiejar.CookieJar()
        self.client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def post(self, route: str, body: dict) -> dict:
        request = urllib.request.Request(self.origin + '/api/' + route, json.dumps(body).encode(), {
            'Content-Type': 'application/json', 'Origin': self.origin,
        })
        with self.client.open(request, timeout=8) as response:
            return json.load(response)


def wait_for_health(origin: str, processes: list[subprocess.Popen]) -> None:
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if any(process.poll() is not None for process in processes):
            raise RuntimeError('Test server exited before the health check')
        try:
            with urllib.request.urlopen(origin + '/api/health', timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError('Test server health check timed out')


def run(browser: str, dist: Path, day14: bool = False, day15: bool = False, day16: bool = False,
        day17: bool = False, soak: bool = False, benchmark: bool = False, upgrade_from: Path | None = None,
        day18: bool = False, timeline_priority: bool = False, device_drafts: bool = False,
        encryption_devices: bool = False, mls_browser_dist: Path | None = None,
        organization: bool = False, emoji_layout: bool = False, evidence_dir: Path | None = None) -> int:
    python = ROOT / ('.venv/Scripts/python.exe' if os.name == 'nt' else '.venv/bin/python')
    directory = ROOT / '.verification' / f'day13-e2e-{uuid4().hex[:10]}'
    directory.mkdir(parents=True)
    served = directory / 'release' if upgrade_from or mls_browser_dist else dist
    if upgrade_from or mls_browser_dist:
        shutil.copytree(upgrade_from or dist, served)
    if mls_browser_dist:
        modules = served / 'securechat-test-mls'
        modules.mkdir()
        for filename in ('openmls_wasm.js', 'openmls_wasm_bg.wasm'):
            shutil.copyfile(mls_browser_dist / filename, modules / filename)
        shutil.copyfile(WEB / 'src/services/openMlsWorker.mjs', modules / 'openMlsWorker.mjs')
    backend, frontend = unused_port(), unused_port()
    while backend == frontend:
        frontend = unused_port()
    origin = f'http://127.0.0.1:{frontend}'
    database = directory / 'synthetic.sqlite3'
    env = {key: value for key, value in os.environ.items() if not key.startswith(('SECURECHAT_', 'VITE_'))}
    env.update({
        'PYTHONDONTWRITEBYTECODE': '1', 'SECURECHAT_ENVIRONMENT': 'development',
        'SECURECHAT_E2EE_DEVICE_ENROLLMENT': 'true' if encryption_devices else 'false',
        'SECURECHAT_E2EE_CIPHERTEXT_RELAY': 'true' if mls_browser_dist else 'false',
        'SECURECHAT_DATABASE_URL': 'sqlite+pysqlite:///' + database.as_posix(), 'SECURECHAT_SQLITE_PATH': str(database),
        'SECURECHAT_UPLOADS_PATH': str(directory / 'uploads'), 'SECURECHAT_DATA_KEY_FILE': str(directory / 'keys/data.json'),
        'SECURECHAT_ATTACHMENT_SCANNING': 'disabled', 'SECURECHAT_WEB_ORIGINS': json.dumps([origin]),
        'SECURECHAT_DEV_API_TARGET': f'http://127.0.0.1:{backend}',
    })
    admin = {'username': 'fixture-admin', 'password': secrets.token_urlsafe(24)}
    bootstrap = '''
import json, sys
from sqlalchemy.orm import Session
from app.cli import bootstrap_admin
from app.core.config import Settings
from app.db.session import build_engine
with Session(build_engine(Settings())) as db:
    account = json.load(sys.stdin)
    assert bootstrap_admin(db, account['username'], 'Fixture Admin', account['password'])
'''
    subprocess.run([python, '-m', 'app.core.keyring', 'data', env['SECURECHAT_DATA_KEY_FILE']], cwd=API, env=env, check=True)
    if mls_browser_dist:
        env['SECURECHAT_BACKUP_KEY_FILE'] = str(directory / 'keys/backup.json')
        subprocess.run([python, '-m', 'app.core.keyring', 'backup', env['SECURECHAT_BACKUP_KEY_FILE']],
                       cwd=API, env=env, check=True)
    subprocess.run([python, '-m', 'alembic', 'upgrade', 'head'], cwd=API, env=env, check=True)
    subprocess.run([python, '-c', bootstrap], input=json.dumps(admin).encode(), cwd=API, env=env, check=True)
    workers = []
    api_log = (directory / 'api-startup.log').open('wb')
    web_log = (directory / 'web-startup.log').open('wb')
    try:
        workers.append(subprocess.Popen([python, '-m', 'uvicorn', 'app.main:create_app', '--factory', '--port', str(backend),
                                         '--ws', 'websockets-sansio', '--no-access-log'], cwd=API, env=env,
                                        stdout=api_log, stderr=subprocess.STDOUT))
        # Each fixture has its own port and backend. Upgrade fixtures also have a private writable dist.
        workers.append(subprocess.Popen(['node', 'node_modules/vite/bin/vite.js', 'preview', '--bypass-lock', '--port', str(frontend),
                                         '--outDir', str(served)], cwd=WEB, env=env,
                                        stdout=web_log, stderr=subprocess.STDOUT))
        try:
            wait_for_health(origin, workers)
        except RuntimeError:
            print(f'Test server startup logs: {directory.relative_to(ROOT)}')
            raise
        site = Site(origin)
        site.post('auth/login', admin)
        accounts = [
            {'username': name, 'password': secrets.token_urlsafe(24), 'label': label}
            for name, label in [('fixture-alice', 'Thiết bị A'), ('fixture-bob', 'Thiết bị B')]
        ]
        if mls_browser_dist:
            accounts.append({'username': 'fixture-charlie', 'password': secrets.token_urlsafe(24), 'label': 'Thiết bị C'})
        ids = [site.post('admin/users', {'username': item['username'], 'password': item['password'],
                                        'display_name': item['label']})['id'] for item in accounts]
        alice = Site(origin)
        alice.post('auth/login', {key: accounts[0][key] for key in ('username', 'password')})
        direct = alice.post('conversations/direct', {'user_id': ids[1]})
        group = 'Nhóm thử · Kiểm tra tiêu đề nhóm dài trên màn hình điện thoại' if day14 or day15 else 'Nhóm E2E Day 13'
        group_id = alice.post('groups', {'name': group, 'member_ids': ids[1:]})['id']
        if timeline_priority:
            alice.post(f'conversations/{group_id}/messages', {'content': 'Synthetic first timeline message'})
        if soak or benchmark or upgrade_from:
            seed = """
import json, sys
from datetime import timedelta
from uuid import UUID, uuid4
from sqlalchemy.orm import Session
from app.core.config import Settings
from app.core.encryption import seal_message
from app.core.keyring import load_keyring
from app.db.base import utc_now
from app.db.session import build_engine
from app.models.chat import Conversation, Message
settings = Settings()
conversation, owner = map(UUID, json.load(sys.stdin))
keys = load_keyring(settings.data_key_file, 'data')
end = utc_now()
with Session(build_engine(settings)) as db:
    for index in range(1200):
        item = uuid4()
        text = f'Day 17 synthetic history {index:04d}'
        db.add(Message(id=item, conversation_id=conversation, sender_id=owner,
                       content=seal_message(keys, item, conversation, text),
                       created_at=end - timedelta(seconds=1200 - index)))
    db.get(Conversation, conversation).updated_at = end
    db.commit()
"""
            subprocess.run([python, '-c', seed], cwd=API, env=env, check=True,
                           input=json.dumps([direct['id'], ids[0]]).encode())
        with tempfile.TemporaryDirectory(prefix='browser-', dir=directory) as profiles:
            fixture = {'url': origin + '/', 'accounts': accounts, 'group': group, 'browser': browser}
            if organization:
                fixture['admin'] = admin
                screenshots = ROOT / '.verification' / 'organization' / 'screenshots'
                screenshots.mkdir(parents=True, exist_ok=True)
                fixture['organizationScreenshots'] = str(screenshots)
            if timeline_priority:
                fixture['timelineGroupId'] = group_id
            if mls_browser_dist:
                fixture['relay'] = {'conversationId': direct['id'], 'groupId': group_id, 'accountIds': ids}
            if browser != 'webkit':
                fixture['profiles'] = profiles
            fixture['day14'] = day14 or day15
            fixture['deviceDrafts'] = device_drafts
            fixture['day15'] = day15
            fixture['day17'] = day17
            fixture['day18'] = day18
            if day15:
                fixture['screenshots'] = str(ROOT / '.verification' / 'day15' / 'screenshots')
            if day16:
                from PIL import Image

                pdf = directory / 'sample.pdf'
                avatar = directory / 'sample.png'
                image = Image.new('RGB', (75, 100), '#176070')
                image.save(pdf, 'PDF')
                image.save(avatar, 'PNG')
                fixture.update(day16=True, pdf=str(pdf), avatar=str(avatar),
                               screenshots=str(evidence_dir or ROOT / '.verification' / 'day16' / 'screenshots'))
            if soak or benchmark or upgrade_from:
                fixture['conversation'] = direct['id']
            if upgrade_from:
                fixture.update(upgrade_directory=str(served), release=str(dist))
            if day17:
                screenshots = evidence_dir or ROOT / '.verification' / ('day18' if day18 else 'day17') / 'screenshots'
                screenshots.mkdir(parents=True, exist_ok=True)
                fixture['screenshots'] = str(screenshots)
            if emoji_layout:
                snapshots = evidence_dir or ROOT / '.verification' / 'phase4' / 'layout'
                snapshots.mkdir(parents=True, exist_ok=True)
                fixture.update(emojiScreenshots=str(snapshots), recordOverflow=os.getenv('SECURECHAT_RECORD_EMOJI_OVERFLOW') == '1')
            test = ('tests/emoji-layout-e2e.mjs' if emoji_layout else
                    'tests/organization-e2e.mjs' if organization else
                    'tests/day22-encryption-devices.mjs' if encryption_devices else
                    'tests/day21-timeline-priority.mjs' if timeline_priority else
                    'tests/day17-soak.mjs' if soak else 'tests/day17-perf.mjs' if benchmark else
                    'tests/day17-upgrade.mjs' if upgrade_from else 'tests/day13-e2e.mjs')
            result = subprocess.run(['node', test], cwd=WEB, input=json.dumps(fixture).encode(),
                                    timeout=3900 if soak else 180).returncode
            if mls_browser_dist and result == 0:
                verify_encrypted_recovery(python, directory, database, env)
            return result
    finally:
        for worker in workers:
            with contextlib.suppress(OSError):
                worker.terminate()
        for worker in workers:
            try:
                worker.wait(timeout=5)
            except subprocess.TimeoutExpired:
                worker.kill()
                worker.wait(timeout=5)
        api_log.close()
        web_log.close()


def verify_encrypted_recovery(python, directory, database, env):
    plaintext = b'Day22 synthetic ciphertext only'
    snapshot, restored = directory / 'snapshot', directory / 'restored'
    subprocess.run([python, '-m', 'app.backup', 'create', str(snapshot)], cwd=API, env=env, check=True,
                   stdout=subprocess.DEVNULL)
    subprocess.run([python, '-m', 'app.backup', 'restore', str(snapshot), str(restored)], cwd=API, env=env,
                   check=True, stdout=subprocess.DEVNULL)
    def relay_rows(path):
        with connect(path) as saved:
            assert saved.execute('PRAGMA integrity_check').fetchone() == ('ok',)
            assert saved.execute('PRAGMA foreign_key_check').fetchone() is None
            return saved.execute('SELECT ciphertext FROM encrypted_events ORDER BY sequence').fetchall()
    original = relay_rows(database)
    assert len(original) == 4 and all(plaintext not in row[0] for row in original)
    assert relay_rows(restored / 'securechat.sqlite3') == original
    for path in [*directory.glob('synthetic.sqlite3*'), *restored.glob('securechat.sqlite3*'),
                 snapshot / 'backup.scbackup', directory / 'api-startup.log', directory / 'web-startup.log']:
        assert plaintext not in path.read_bytes()
    print('PASS SQLite integrity, ciphertext restore and synthetic plaintext checks.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', choices=('chrome', 'msedge', 'webkit'), default='chrome')
    parser.add_argument('--dist', type=Path, default=WEB / 'dist')
    parser.add_argument('--day14', action='store_true')
    parser.add_argument('--day15', action='store_true')
    parser.add_argument('--day16', action='store_true')
    parser.add_argument('--day17', action='store_true')
    parser.add_argument('--day18', action='store_true')
    parser.add_argument('--soak', action='store_true')
    parser.add_argument('--benchmark', action='store_true')
    parser.add_argument('--upgrade-from', type=Path)
    parser.add_argument('--timeline-priority', action='store_true')
    parser.add_argument('--device-drafts', action='store_true')
    parser.add_argument('--encryption-devices', action='store_true')
    parser.add_argument('--mls-browser-dist', type=Path)
    parser.add_argument('--organization', action='store_true')
    parser.add_argument('--emoji-layout', action='store_true')
    parser.add_argument('--evidence-dir', type=Path, help='Save screenshots outside the historical evidence folders')
    options = parser.parse_args()
    raise SystemExit(run(options.browser, options.dist.resolve(), options.day14,
                         options.day15 or options.day16 or options.day17 or options.day18,
                         options.day16 or options.day17 or options.day18,
                         options.day17 or options.day18, options.soak, options.benchmark,
                         options.upgrade_from.resolve() if options.upgrade_from else None, options.day18,
                         options.timeline_priority, options.device_drafts, options.encryption_devices or bool(options.mls_browser_dist),
                         options.mls_browser_dist.resolve() if options.mls_browser_dist else None,
                         options.organization, options.emoji_layout,
                         options.evidence_dir.resolve() if options.evidence_dir else None))
