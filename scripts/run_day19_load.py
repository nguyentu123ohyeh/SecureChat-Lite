"""Exercise authenticated synthetic users against a disposable loopback backend."""

import argparse
import asyncio
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import shutil
import sqlite3
import struct
import subprocess
import sys
import threading
import time
from contextlib import closing
from uuid import uuid4

import httpx
from PIL import Image
from websockets.asyncio.client import connect

from run_day13_e2e import API, unused_port, wait_for_health


SEED = '''
import json, sys
from datetime import timedelta
from sqlalchemy.orm import Session
from uuid import uuid4
from app.core.config import Settings
from app.core.encryption import seal_message
from app.core.keyring import load_keyring
from app.core.security import hash_password
from app.db.base import utc_now
from app.db.session import build_engine
from app.models.account import User
from app.models.chat import Conversation, ConversationMember, GroupInfo, Message
from app.services.auth import create_session

settings = Settings()
password = hash_password(json.load(sys.stdin))
keys = load_keyring(settings.data_key_file, 'data')
rooms = []
with Session(build_engine(settings)) as db, db.begin():
    for room in range(20):
        users = [User(username=f'load-{room:02d}-{n}', display_name=f'Synthetic {room}-{n}', password_hash=password)
                 for n in range(5)]
        conversation = Conversation(type='group')
        db.add_all([*users, conversation])
        db.flush()
        db.add(GroupInfo(conversation_id=conversation.id, name=f'Synthetic load room {room}', created_by=users[0].id))
        joined = utc_now() - timedelta(minutes=30)
        db.add_all([ConversationMember(conversation_id=conversation.id, user_id=user.id,
                                      role='owner' if n == 0 else 'member', joined_at=joined)
                    for n, user in enumerate(users)])
        for n in range(60):
            identifier = uuid4()
            db.add(Message(id=identifier, conversation_id=conversation.id, sender_id=users[n % 5].id,
                           content=seal_message(keys, identifier, conversation.id, f'Synthetic history {n}'),
                           created_at=joined + timedelta(seconds=n+1)))
        rooms.append([str(conversation.id), [[user.username, create_session(db, user, timedelta(hours=6))]
                                             for user in users]])
print(json.dumps(rooms))
'''


def metrics(samples):
    sorted_samples = sorted(samples)
    if not sorted_samples:
        return {'n': 0}
    return {'n': len(samples), **{
        f'p{p}_ms': round(sorted_samples[(len(samples) * p + 99) // 100 - 1], 2) for p in (50, 95, 99)
    }}


class Device:
    def __init__(self, client, origin):
        self.client = client
        self.origin = origin
        self.connection = None
        self.reader = None
        self.received = {}

    async def open(self):
        cookie = '; '.join(f'{key}={value}' for key, value in self.client.cookies.items())
        self.connection = await connect(
            self.origin.replace('http:', 'ws:') + '/api/ws', origin=self.origin,
            additional_headers={'Cookie': cookie}, open_timeout=20,
        )
        self.reader = asyncio.create_task(self.read())

    async def read(self):
        async for payload in self.connection:
            event = json.loads(payload)
            if event['type'] == 'message.new':
                self.received.setdefault(event['message']['id'], []).append(time.perf_counter())

    async def close(self):
        if self.connection is None:
            return
        await self.connection.close()
        try:
            await self.reader
        finally:
            self.connection = None
            self.reader = None


async def request(client, method, path, expected=200, **kwargs):
    response = await client.request(method, '/api/' + path, **kwargs)
    if response.status_code != expected:
        raise RuntimeError(f'{method} {path.split("/")[0]} returned {response.status_code} (expected {expected})')
    return response


async def batch(*jobs):
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(job) for job in jobs]
    return [task.result() for task in tasks]


async def send_round(room, devices, turn, samples, retries=False):
    sender = devices[turn % len(devices)]
    route = f'conversations/{room}/messages'
    body = {'content': f'Synthetic load message {uuid4()}', 'client_id': str(uuid4())}
    started = time.perf_counter()
    response = await request(sender.client, 'POST', route, 201, json=body)
    samples['send'].append((time.perf_counter() - started) * 1000)
    identifier = response.json()['id']
    if retries:
        again = await request(sender.client, 'POST', route, 201, json=body)
        if again.json()['id'] != identifier:
            raise RuntimeError('Retry returned a different message')
    deadline = time.monotonic() + 15
    while any(identifier not in peer.received for peer in devices):
        if time.monotonic() > deadline:
            raise RuntimeError('Expected realtime message was not received')
        await asyncio.sleep(.01)
    for peer in devices:
        received, = peer.received.pop(identifier)
        if peer is not sender:
            samples['receive'].append((received - started) * 1000)
    return identifier


async def history(room, device, samples, expected):
    started = time.perf_counter()
    rows = (await request(device.client, 'GET', f'conversations/{room}/messages?limit=40')).json()['items']
    samples['history'].append((time.perf_counter() - started) * 1000)
    ordering = [(row['created_at'], row['id']) for row in rows]
    if ordering != sorted(ordering) or len(set(ordering)) != len(ordering):
        raise RuntimeError('History ordering or uniqueness changed')
    recent = [row['id'] for row in rows if row['id'] in expected]
    if recent != expected:
        raise RuntimeError('History lost or reordered a committed message')


def files(video_path):
    image = io.BytesIO()
    Image.new('RGB', (320, 240), '#1c5f80').save(image, 'PNG')
    def box(kind, content):
        return struct.pack('>I4s', len(content) + 8, kind) + content
    video = (video_path.read_bytes() if video_path else
             box(b'ftyp', b'isom\0\0\0\0') + box(b'moov', b'') + box(b'mdat', bytes(262144)))
    return [
        ('fixture.png', image.getvalue(), 'image/png'),
        ('fixture.mp4', video, 'video/mp4'),
        ('fixture.txt', b'day19 synthetic attachment\n' * 2500, 'text/plain'),
    ]


async def transfer(room, sender, recipient, fixture, samples):
    filename, content, mime = fixture
    digest = hashlib.sha256(content).hexdigest()
    started = time.perf_counter()
    response = await request(sender.client, 'POST', f'conversations/{room}/attachments', 201,
                             data={'client_id': str(uuid4()), 'sha256': json.dumps([digest])},
                             files=[('files', (filename, content, mime))])
    samples['upload'].append((time.perf_counter() - started) * 1000)
    attachment, = response.json()['attachments']
    started = time.perf_counter()
    result = await request(recipient.client, 'GET', f"attachments/{attachment['id']}/download")
    samples['download'].append((time.perf_counter() - started) * 1000)
    if hashlib.sha256(result.content).hexdigest() != digest:
        raise RuntimeError('Downloaded file hash mismatch')


async def run(origin, room_rows, duration, attachments, tiers, soak_users):
    rooms = []
    devices_created = []
    throttle = asyncio.Semaphore(8)
    limits = httpx.Limits(keepalive_expiry=2.5)

    async def login(username, token):
        client = httpx.AsyncClient(base_url=origin, headers={'Origin': origin}, limits=limits,
                                   timeout=25, trust_env=False)
        device = Device(client, origin)
        devices_created.append(device)
        client.cookies.set('securechat_session', token, path='/api')
        async with throttle:
            identity = await request(client, 'GET', 'auth/me')
            if identity.json()['username'] != username:
                raise RuntimeError('Synthetic session identity mismatch')
        return device

    try:
        active_count = max((*tiers, soak_users if duration else 0))
        for room, names in room_rows[:active_count // 5]:
            rooms.append((room, await batch(*(login(*entry) for entry in names))))
        for count in tiers:
            active = rooms[:count // 5]
            devices = [device for _, peers in active for device in peers]
            samples = {key: [] for key in ('send', 'receive', 'history', 'upload', 'download', 'reconnect')}
            expected = {room: [] for room, _ in active}
            await batch(*(d.open() for d in devices if d.connection is None))
            for turn in range(3):
                ids = await batch(*(send_round(room, peers, turn, samples, retries=True) for room, peers in active))
                for (room, _), identifier in zip(active, ids):
                    expected[room].append(identifier)
                await asyncio.sleep(.3)
            await batch(*(history(room, peer, samples, expected[room]) for room, peers in active for peer in peers))
            await batch(*(transfer(active[i % len(active)][0], active[i % len(active)][1][i % 5],
                                            active[i % len(active)][1][(i+1) % 5], fixture, samples)
                                   for i, fixture in enumerate(attachments)))
            await batch(*(d.close() for d in devices))
            started = time.perf_counter()
            await batch(*(d.open() for d in devices))
            samples['reconnect'].append((time.perf_counter() - started) * 1000)
            for room, peers in active:
                for device in peers:
                    device.received.clear()
            print(json.dumps({'phase': 'tier', 'users': count, 'rooms': len(active),
                              'stats': {key: metrics(s) for key, s in samples.items()}, 'result': 'PASS'}), flush=True)

        if duration == 0:
            return
        totals = {key: [] for key in ('send', 'receive', 'history', 'upload', 'download', 'reconnect')}
        soak_rooms = rooms[:soak_users // 5]
        await batch(*(device.close() for _, peers in rooms[soak_users // 5:] for device in peers))
        await batch(*(device.open() for _, peers in soak_rooms for device in peers
                               if device.connection is None))
        recent = {room: [] for room, _ in soak_rooms}
        clock = time.monotonic()
        turn = 0
        print(json.dumps({'phase': 'soak_started', 'seconds': duration, 'users': soak_users, 'rooms': len(soak_rooms)}), flush=True)
        while time.monotonic() - clock < duration:
            ids = await batch(*(send_round(room, peers, turn, totals, retries=turn % 10 == 0)
                                         for room, peers in soak_rooms))
            for (room, _), identifier in zip(soak_rooms, ids):
                recent[room] = (recent[room] + [identifier])[-10:]
            if turn % 4 == 0:
                await batch(*(history(room, peers[turn % 5], totals, recent[room]) for room, peers in soak_rooms))
            if turn and turn % 20 == 0:
                all_devices = [device for _, peers in soak_rooms for device in peers]
                await batch(*(d.close() for d in all_devices))
                started = time.perf_counter()
                await batch(*(d.open() for d in all_devices))
                totals['reconnect'].append((time.perf_counter() - started) * 1000)
                await batch(*(transfer(soak_rooms[i % len(soak_rooms)][0], soak_rooms[i % len(soak_rooms)][1][0],
                                                soak_rooms[i % len(soak_rooms)][1][1], fixture, totals)
                                       for i, fixture in enumerate(attachments)))
                for device in all_devices:
                    device.received.clear()
                print(json.dumps({'phase': 'soak_progress', 'rounds': turn + 1,
                                  'seconds': round(time.monotonic() - clock)}), flush=True)
            turn += 1
            await asyncio.sleep(min(12, max(0, duration - (time.monotonic() - clock))))
        print(json.dumps({'phase': 'soak_complete', 'elapsed_seconds': round(time.monotonic() - clock, 3),
                          'rounds': turn, 'stats': {key: metrics(s) for key, s in totals.items()},
                          'result': 'PASS'}), flush=True)
    finally:
        sockets = await asyncio.gather(*(device.close() for device in devices_created), return_exceptions=True)
        clients = await asyncio.gather(*(device.client.aclose() for device in devices_created), return_exceptions=True)
        failures = [result for result in (*sockets, *clients) if isinstance(result, BaseException)]
        if failures:
            raise BaseExceptionGroup('Load client cleanup failed', failures)
        pending = asyncio.all_tasks() - {asyncio.current_task()}
        if pending:
            raise RuntimeError(f'Load client retained {len(pending)} pending tasks')
        print(json.dumps({'phase': 'clients_closed', 'clients': len(devices_created), 'pending_tasks': len(pending)}),
              flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=int, default=7200)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--video', type=Path)
    parser.add_argument('--tiers', nargs='*', type=int, choices=(10, 25, 50, 100), default=[10, 25, 50, 100])
    parser.add_argument('--soak-users', type=int, choices=(10, 25, 50, 100), default=50)
    args = parser.parse_args()
    if args.seconds < 0 or (args.seconds == 0 and not args.tiers):
        parser.error('Specify at least one tier or a positive soak duration')
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    database = directory / 'synthetic.sqlite3'
    port = unused_port()
    origin = f'http://127.0.0.1:{port}'
    env = {key: value for key, value in os.environ.items() if not key.startswith('SECURECHAT_')}
    env.update(SECURECHAT_ENVIRONMENT='development', PYTHONDONTWRITEBYTECODE='1',
               SECURECHAT_DATABASE_URL='sqlite+pysqlite:///' + database.as_posix(),
               SECURECHAT_SQLITE_PATH=str(database), SECURECHAT_UPLOADS_PATH=str(directory / 'uploads'),
               SECURECHAT_DATA_KEY_FILE=str(directory / 'keys/data.json'),
               SECURECHAT_ATTACHMENT_SCANNING='disabled', SECURECHAT_WEB_ORIGINS=json.dumps([origin]))
    password = secrets.token_urlsafe(28)
    for command in (['-m', 'app.core.keyring', 'data', env['SECURECHAT_DATA_KEY_FILE']],
                    ['-m', 'alembic', 'upgrade', 'head']):
        subprocess.run([sys.executable, *command], cwd=API, env=env, check=True)
    rooms = json.loads(subprocess.check_output([sys.executable, '-c', SEED], cwd=API, env=env,
                                               input=json.dumps(password).encode()))
    stop_file = directory / 'backend.stop'
    env['PYTHONPATH'] = str(API)
    with (directory / 'backend.log').open('wb') as log:
        process = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name('run_day19_backend.py')), str(port), str(stop_file)],
            cwd=API, env=env,
            stdout=log, stderr=subprocess.STDOUT,
        )
        try:
            wait_for_health(origin, [process])
            (directory / 'backend.pid').write_text(str(process.pid), encoding='ascii')
            print(json.dumps({'phase': 'health', 'port': port, 'disk_free_bytes': shutil.disk_usage(directory).free}), flush=True)
            callback_errors = []
            initial_threads = set(threading.enumerate())
            with asyncio.Runner() as runner:
                loop = runner.get_loop()

                def report_callback_error(loop, context):
                    callback_errors.append(context.get('message'))
                    loop.default_exception_handler(context)

                loop.set_exception_handler(report_callback_error)
                runner.run(run(origin, rooms, args.seconds, files(args.video), args.tiers, args.soak_users))
            if callback_errors:
                raise RuntimeError(f'Load client logged {len(callback_errors)} unhandled loop errors')
            remaining_threads = set(threading.enumerate()) - initial_threads
            if remaining_threads:
                raise RuntimeError(f'Load client retained {len(remaining_threads)} threads')
            print(json.dumps({'phase': 'runner_closed', 'unhandled_callbacks': len(callback_errors),
                              'pending_threads': len(remaining_threads)}), flush=True)
        finally:
            stop_file.touch()
            try:
                code = process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
                raise
            if code:
                raise RuntimeError(f'Load backend stopped with status {code}')
            print(json.dumps({'phase': 'backend_closed', 'exit_code': code}), flush=True)
        with closing(sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
            assert not db.execute('PRAGMA foreign_key_check').fetchall()
            print(json.dumps({'phase': 'database', 'bytes': database.stat().st_size,
                              'messages': db.execute('SELECT count(*) FROM messages').fetchone()[0],
                              'attachments': db.execute('SELECT count(*) FROM attachments').fetchone()[0],
                              'result': 'PASS'}), flush=True)


if __name__ == '__main__':
    main()
