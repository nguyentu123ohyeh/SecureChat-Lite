import asyncio
import json
import socket
import subprocess
import sys
from pathlib import Path

import pytest


RUNNER = Path(__file__).resolve().parents[1] / 'run_day19_load.py'


def test_failed_batch_joins_cancelled_sibling(monkeypatch):
    monkeypatch.syspath_prepend(str(RUNNER.parent))
    from run_day19_load import batch

    async def scenario():
        started = asyncio.Event()
        cancelled = asyncio.Event()

        async def waiting_peer():
            try:
                started.set()
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        async def failed_peer():
            await started.wait()
            raise ValueError('Synthetic request failure')

        with pytest.raises(ExceptionGroup) as raised:
            await batch(waiting_peer(), failed_peer())
        assert [type(item) for item in raised.value.exceptions] == [ValueError]
        assert cancelled.is_set()

    asyncio.run(scenario())


@pytest.mark.parametrize('cycle', range(1, 4))
def test_fifty_clients_reconnect_then_shutdown_without_leaks(tmp_path, cycle):
    target = tmp_path / 'synthetic'
    run = subprocess.run(
        [sys.executable, str(RUNNER), '--seconds', '0', '--tiers', '50', '--output', str(target)],
        capture_output=True, text=True, timeout=100,
    )
    assert run.returncode == 0, run.stderr
    assert not run.stderr
    entries = {event['phase']: event for line in run.stdout.splitlines() if line.startswith('{')
               for event in [json.loads(line)]}
    load = entries['tier']
    assert load['users'] == 50 and load['result'] == 'PASS'
    assert {name: data['n'] for name, data in load['stats'].items()} == {
        'send': 30, 'receive': 120, 'history': 50, 'upload': 3, 'download': 3, 'reconnect': 1,
    }
    assert entries['clients_closed'] == {'phase': 'clients_closed', 'clients': 50, 'pending_tasks': 0}
    assert entries['backend_closed']['exit_code'] == 0
    assert entries['runner_closed'] == {'phase': 'runner_closed', 'unhandled_callbacks': 0, 'pending_threads': 0}
    assert entries['database']['result'] == 'PASS'
    assert entries['database']['messages'] == 1233 and entries['database']['attachments'] == 3
    backend = (target / 'backend.log').read_text(encoding='utf-8')
    assert 'Application shutdown complete.' in backend
    assert 'Load backend released all connections and request tasks.' in backend
    assert not any(marker in backend for marker in ('ERROR:', 'Traceback', 'database is locked'))
    with socket.socket() as listener:
        listener.settimeout(1)
        assert listener.connect_ex(('127.0.0.1', entries['health']['port'])) != 0
    print(json.dumps({'cycle': cycle, 'status': 'PASS', 'stats': load['stats'],
                      'clients_closed': entries['clients_closed'], 'database': entries['database']}))
