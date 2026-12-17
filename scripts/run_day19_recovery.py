"""Measure backend restart, application restore and rollback on synthetic loopback data."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time

import httpx

from run_day13_e2e import API, unused_port, wait_for_health


def cli(api, env, *command, body=None):
    return subprocess.check_output([sys.executable, *command], cwd=api, env=env,
                                   input=body, stderr=subprocess.STDOUT)


def paths(env, root):
    database = root / 'synthetic.sqlite3'
    return env | {
        'SECURECHAT_SQLITE_PATH': str(database),
        'SECURECHAT_DATABASE_URL': 'sqlite+pysqlite:///' + database.as_posix(),
        'SECURECHAT_UPLOADS_PATH': str(root / 'uploads'),
    }


@contextmanager
def serve(api, env, port, logfile):
    origin = f'http://127.0.0.1:{port}'
    with logfile.open('ab') as log:
        process = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:create_app', '--factory', '--host', '127.0.0.1',
             '--port', str(port), '--ws', 'websockets-sansio', '--no-access-log'],
            cwd=api, env=env | {'SECURECHAT_WEB_ORIGINS': json.dumps([origin])}, stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            wait_for_health(origin, [process])
            yield origin
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=20)


def client(origin):
    return httpx.Client(base_url=origin, headers={'Origin': origin}, timeout=15, trust_env=False)


def check(response, status):
    if response.status_code != status:
        raise RuntimeError(f'Expected HTTP {status}, received {response.status_code}')
    return response


def verify(site, room, content, attachment, digest):
    history = check(site.get(f'/api/conversations/{room}/messages'), 200).json()['items']
    assert sum(item['content'] == content for item in history) == 1
    result = check(site.get(f'/api/attachments/{attachment}/download'), 200)
    assert hashlib.sha256(result.content).hexdigest() == result.headers['X-Content-SHA256'] == digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--day17-source', type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    keys = root / 'keys'
    env = paths({key: value for key, value in os.environ.items() if not key.startswith('SECURECHAT_')}, root)
    env.update(SECURECHAT_ENVIRONMENT='development', PYTHONDONTWRITEBYTECODE='1',
               SECURECHAT_ATTACHMENT_SCANNING='disabled',
               SECURECHAT_DATA_KEY_FILE=str(keys / 'data.json'), SECURECHAT_BACKUP_KEY_FILE=str(keys / 'backup.json'))
    for purpose in ('data', 'backup'):
        cli(API, env, '-m', 'app.core.keyring', purpose, str(keys / f'{purpose}.json'))
    cli(API, env, '-m', 'alembic', 'upgrade', 'head')
    admin = {'username': 'recovery-admin', 'password': secrets.token_urlsafe(24)}
    peer = {'username': 'recovery-member', 'password': secrets.token_urlsafe(24)}
    bootstrap = '''
import json, sys
from sqlalchemy.orm import Session
from app.cli import bootstrap_admin
from app.core.config import Settings
from app.db.session import build_engine
account = json.load(sys.stdin)
with Session(build_engine(Settings())) as db:
    assert bootstrap_admin(db, account['username'], 'Day 19 synthetic admin', account['password'])
'''
    cli(API, env, '-c', bootstrap, body=json.dumps(admin).encode())
    content = 'Day 19 synthetic recovery plaintext'
    data = b'Day 19 synthetic recovery file\n' * 100
    digest = hashlib.sha256(data).hexdigest()
    port = unused_port()
    with serve(API, env, port, root / 'source.log') as origin, client(origin) as user:
        check(user.post('/api/auth/login', json=admin), 200)
        member = check(user.post('/api/admin/users', json={**peer, 'display_name': 'Synthetic recipient'}), 201).json()['id']
        room = check(user.post('/api/conversations/direct', json={'user_id': member}), 200).json()['id']
        check(user.post(f'/api/conversations/{room}/messages', json={'content': content}), 201)
        item, = check(user.post(f'/api/conversations/{room}/attachments',
                               data={'sha256': json.dumps([digest])}, files=[('files', ('recovery.txt', data, 'text/plain'))]),
                      201).json()['attachments']
        cookies = user.cookies
    with client(origin) as user:
        try:
            user.get('/api/health')
        except httpx.ConnectError:
            pass
        else:
            raise RuntimeError('Expected isolated backend to be stopped')
    start = time.perf_counter()
    with serve(API, env, port, root / 'restart.log') as origin, client(origin) as user:
        user.cookies = cookies
        verify(user, room, content, item['id'], digest)
        print(json.dumps({'phase': 'restart', 'readback_ms': round((time.perf_counter() - start) * 1000, 2)}))
    snapshot = root / 'snapshot'
    start = time.perf_counter()
    cli(API, env, '-m', 'app.backup', 'create', str(snapshot))
    print(json.dumps({'phase': 'backup', 'elapsed_ms': round((time.perf_counter() - start) * 1000, 2)}))
    destination = root / 'restored'
    start = time.perf_counter()
    cli(API, env, '-m', 'app.backup', 'restore', str(snapshot), str(destination))
    recovered = paths(env, destination)
    recovered = recovered | {'SECURECHAT_SQLITE_PATH': str(destination / 'securechat.sqlite3'),
                             'SECURECHAT_DATABASE_URL': 'sqlite+pysqlite:///' + (destination / 'securechat.sqlite3').as_posix()}
    with serve(API, recovered, unused_port(), root / 'restore.log') as origin, client(origin) as user:
        user.cookies = cookies
        check(user.get('/api/auth/me'), 401)
        check(user.post('/api/auth/login', json=admin), 200)
        verify(user, room, content, item['id'], digest)
        print(json.dumps({'phase': 'restore', 'readback_ms': round((time.perf_counter() - start) * 1000, 2)}))
    rollback = root / 'rollback'
    shutil.copytree(destination, rollback, ignore=shutil.ignore_patterns('.securechat.lock', '.securechat-db'))
    rollback_env = paths(env, rollback) | {'SECURECHAT_SQLITE_PATH': str(rollback / 'securechat.sqlite3'),
        'SECURECHAT_DATABASE_URL': 'sqlite+pysqlite:///' + (rollback / 'securechat.sqlite3').as_posix()}
    start = time.perf_counter()
    cli(API, rollback_env, '-m', 'alembic', 'downgrade', '0010_advanced_messaging')
    with serve(args.day17_source.resolve() / 'apps/api', rollback_env, unused_port(),
               root / 'rollback.log') as origin, client(origin) as user:
        check(user.post('/api/auth/login', json=admin), 200)
        verify(user, room, content, item['id'], digest)
        print(json.dumps({'phase': 'rollback', 'readback_ms': round((time.perf_counter() - start) * 1000, 2)}))


if __name__ == '__main__':
    main()
