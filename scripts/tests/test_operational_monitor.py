import importlib.util
from pathlib import Path
import time


SOURCE = Path(__file__).resolve().parents[2] / 'deploy/linux/monitor.py'
SPEC = importlib.util.spec_from_file_location('operational_monitor', SOURCE)
monitor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(monitor)


def test_only_confirmed_transitions_are_announced():
    state = {'signals': {}, 'retry_at': 0}
    assert monitor.update_signals(state, {'backend': True}) == {}
    assert monitor.update_signals(state, {'backend': False}) == {}
    assert monitor.update_signals(state, {'backend': True}) == {}
    assert monitor.update_signals(state, {'backend': False}) == {}
    assert monitor.update_signals(state, {'backend': False}) == {'backend': False}
    state['signals']['backend']['announced'] = False
    assert monitor.update_signals(state, {'backend': False}) == {}
    assert monitor.update_signals(state, {'backend': True}) == {}
    assert monitor.update_signals(state, {'backend': True}) == {'backend': True}
    state['signals']['backend']['announced'] = True
    assert monitor.update_signals(state, {'backend': True}) == {}


def test_undelivered_transition_remains_eligible(tmp_path):
    state = {'signals': {}, 'retry_at': 120}
    assert monitor.update_signals(state, {'backup': False}) == {}
    assert monitor.update_signals(state, {'backup': False}) == {'backup': False}
    path = tmp_path / 'state.json'
    monitor.save_state(path, state)
    restored = monitor.json.loads(path.read_text())
    assert restored['retry_at'] == 120
    assert monitor.update_signals(restored, {'backup': False}) == {'backup': False}


def test_stale_or_non_boolean_probe_data_is_not_forwarded(tmp_path):
    path = tmp_path / 'sample.json'
    signals = {name: True for name in monitor.SIGNALS if name != 'probe'}
    monitor.save_state(path, {'collected_at': time.time() - 300, 'signals': signals})
    assert monitor.load_sample(path) == {'probe': False}
    monitor.save_state(path, {'collected_at': time.time(), 'signals': signals})
    assert monitor.load_sample(path) == {'probe': True, **signals}
    monitor.save_state(path, {'collected_at': time.time(), 'signals': {**signals, 'database': 'text'}})
    assert monitor.load_sample(path) == {'probe': False}
