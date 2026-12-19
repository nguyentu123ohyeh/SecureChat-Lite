"""Collect local operational signals and deliver status changes to Telegram."""

import argparse
import base64
import contextlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit


SIGNALS = {
    'probe': 'Bộ thu thập tín hiệu',
    'backend': 'SecureChat backend',
    'nginx': 'NGINX và HTTPS',
    'websocket': 'Đường kết nối WSS',
    'database': 'SQLite',
    'disk': 'Dung lượng ổ đĩa',
    'memory': 'RAM',
    'cpu': 'CPU',
    'backup': 'Backup định kỳ',
    'certificate': 'Chứng chỉ TLS',
}


def systemctl(*args):
    return subprocess.run(['/usr/bin/systemctl', *args], capture_output=True, text=True, timeout=4, check=True).stdout


def health(connection):
    try:
        connection.request('GET', '/api/health')
        response = connection.getresponse()
        return response.status == 200 and json.loads(response.read(2048)).get('status') == 'ok'
    finally:
        connection.close()


def websocket_gate(host, port, origin):
    connection = http.client.HTTPSConnection(host, port, timeout=4)
    try:
        connection.request('GET', '/api/ws', headers={
            'Origin': origin,
            'Connection': 'Upgrade',
            'Upgrade': 'websocket',
            'Sec-WebSocket-Key': base64.b64encode(os.urandom(16)).decode('ascii'),
            'Sec-WebSocket-Version': '13',
        })
        # An anonymous upgrade must reach the backend authentication gate and be refused.
        return connection.getresponse().status == 403
    finally:
        connection.close()


def database_ok(path):
    uri = Path(path).resolve().as_uri() + '?mode=ro'
    with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
        deadline = time.monotonic() + 3
        db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
        return bool(db.execute('SELECT version_num FROM alembic_version').fetchone()) and (
            db.execute('PRAGMA quick_check(1)').fetchone() == ('ok',)
        )


def memory_used_percent():
    fields = {name: int(value.split()[0]) for name, value in
              (line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())}
    return 100 * (fields['MemTotal'] - fields['MemAvailable']) / fields['MemTotal']


def cpu_counters():
    fields = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    return sum(fields), fields[3] + fields[4]


def cpu_used_percent():
    start_total, start_idle = cpu_counters()
    time.sleep(1)
    total, idle = cpu_counters()
    return 100 * (1 - (idle - start_idle) / (total - start_total))


def disk_used_percent(path):
    disk = shutil.disk_usage(path)
    return disk.used * 100 / disk.total


def backup_ok(directory, max_age_hours):
    if systemctl('show', 'securechat-lite-backup.service', '--property=Result', '--value').strip() != 'success':
        return False
    snapshots = (path.stat().st_mtime for path in Path(directory).glob('snapshot-*/backup.scbackup')
                 if path.stat().st_size > 0)
    latest = max(snapshots, default=0)
    return 0 <= time.time() - latest <= max_age_hours * 3600


def certificate_ok(host, port, warn_hours):
    with socket.create_connection((host, port), timeout=4) as connection:
        with ssl.create_default_context().wrap_socket(connection, server_hostname=host) as tls:
            expires = ssl.cert_time_to_seconds(tls.getpeercert()['notAfter'])
            return expires - time.time() > warn_hours * 3600


def collect(config):
    origin = config['origin'].rstrip('/')
    url = urlsplit(origin)
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.path or url.query or url.fragment:
        raise ValueError('Origin must be a bare HTTPS origin')
    host, port = url.hostname, url.port or 443
    checks = {
        'backend': lambda: systemctl('is-active', 'securechat-lite.service').strip() == 'active'
        and health(http.client.HTTPConnection('127.0.0.1', config.get('backend_port', 18080), timeout=4)),
        'nginx': lambda: systemctl('is-active', 'nginx.service').strip() == 'active'
        and health(http.client.HTTPSConnection(host, port, timeout=4)),
        'websocket': lambda: websocket_gate(host, port, origin),
        'database': lambda: database_ok(config['database']),
        'disk': lambda: disk_used_percent(config['data_directory']) < config.get('disk_warn_percent', 85),
        'memory': lambda: memory_used_percent() < config.get('memory_warn_percent', 90),
        'cpu': lambda: cpu_used_percent() < config.get('cpu_warn_percent', 90),
        'backup': lambda: backup_ok(config['backup_directory'], config.get('backup_max_age_hours', 28)),
        'certificate': lambda: certificate_ok(host, port, config.get('certificate_warn_hours', 72)),
    }
    status = {}
    for name, check in checks.items():
        try:
            status[name] = bool(check())
        except (OSError, http.client.HTTPException, json.JSONDecodeError, ValueError, AttributeError,
                KeyError, sqlite3.Error, subprocess.SubprocessError, ZeroDivisionError):
            status[name] = False
    return status


def update_signals(state, status):
    changed = {}
    for name, healthy in status.items():
        entry = state['signals'].setdefault(name, {'observed': True, 'count': 0, 'announced': True})
        entry['count'] = min(entry['count'] + 1, 2) if entry['observed'] == healthy else 1
        entry['observed'] = healthy
        if entry['count'] == 2 and entry['announced'] != healthy:
            changed[name] = healthy
    return changed


class DeliveryError(Exception):
    def __init__(self, status, retry_after=0):
        super().__init__(status)
        self.retry_after = retry_after


def telegram(text, credentials):
    bot = (credentials / 'telegram-token').read_text(encoding='ascii').strip()
    chat = (credentials / 'telegram-chat-id').read_text(encoding='ascii').strip()
    if not re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]{20,}', bot) or not re.fullmatch(r'-?[0-9]{1,20}', chat):
        raise DeliveryError('invalid Telegram credentials')
    connection = http.client.HTTPSConnection('api.telegram.org', timeout=10)
    try:
        connection.request('POST', '/bot' + bot + '/sendMessage',
                           body=json.dumps({'chat_id': chat, 'text': text}).encode(),
                           headers={'Content-Type': 'application/json'})
        response = connection.getresponse()
        result = json.loads(response.read(16_384))
        if response.status != 200 or result.get('ok') is not True:
            delay = result.get('parameters', {}).get('retry_after', 0)
            raise DeliveryError(f'Telegram HTTP {response.status}', delay if isinstance(delay, int) else 0)
    except (OSError, http.client.HTTPException, ValueError, AttributeError):
        raise DeliveryError('Telegram request failed') from None
    finally:
        connection.close()


def save_state(path, state, *, mode=0o600):
    descriptor, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            json.dump(state, handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_sample(path):
    try:
        with path.open(encoding='utf-8') as handle:
            payload = json.loads(handle.read(4096))
        status = payload['signals']
        expected = SIGNALS.keys() - {'probe'}
        if not 0 <= time.time() - payload['collected_at'] <= 240:
            return {'probe': False}
        if set(status) == expected and all(type(value) is bool for value in status.values()):
            return {'probe': True, **status}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return {'probe': False}


def notify(sample, path, credentials):
    import fcntl

    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = json.loads(path.read_text()) if path.is_file() else {'signals': {}, 'retry_at': 0}
        changed = update_signals(state, load_sample(sample))
        now = time.time()
        print(json.dumps({name: entry['observed'] for name, entry in state['signals'].items()}))
        deliver = changed and now >= state['retry_at']
        if deliver:
            # Persist cooldown before sending because a timeout can occur after Telegram accepts a message.
            state['retry_at'] = now + 120
        save_state(path, state)
        if not deliver:
            return
        lines = [f"{'Phục hồi' if healthy else 'Sự cố'} · {SIGNALS[name]}" for name, healthy in changed.items()]
        try:
            telegram('SecureChat System Alerts\n' + '\n'.join(lines), credentials)
        except DeliveryError as error:
            state['retry_at'] = max(state['retry_at'], now + max(0, error.retry_after))
            save_state(path, state)
            raise
        for name, healthy in changed.items():
            state['signals'][name]['announced'] = healthy
        save_state(path, state)
        print('Telegram accepted an operational alert.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('probe', 'sample', 'notify', 'test-message'))
    parser.add_argument('--config', type=Path, default=Path('/etc/securechat-lite/monitor.json'))
    parser.add_argument('--state', type=Path, default=Path('/var/lib/securechat-lite-monitor/state.json'))
    parser.add_argument('--sample', type=Path, default=Path('/run/securechat-lite-monitor-probe/status.json'))
    args = parser.parse_args()
    try:
        if args.action == 'test-message':
            telegram('SecureChat System Alerts · Tin thử. Vui lòng xác nhận đã nhận.', Path(os.environ['CREDENTIALS_DIRECTORY']))
            print('Telegram accepted the test alert. Administrator confirmation is pending.')
        elif args.action == 'notify':
            notify(args.sample, args.state, Path(os.environ['CREDENTIALS_DIRECTORY']))
        else:
            status = collect(json.loads(args.config.read_text()))
            print(json.dumps(status))
            if args.action == 'sample':
                save_state(args.sample, {'collected_at': time.time(), 'signals': status}, mode=0o644)
            elif not all(status.values()):
                return 1
    except DeliveryError as error:
        print(f'Monitor delivery failed: {error}', file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError):
        print('Monitor configuration or state unavailable.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
