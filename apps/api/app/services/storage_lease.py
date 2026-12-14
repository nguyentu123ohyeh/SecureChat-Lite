import hashlib
import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import BinaryIO


class StorageBusy(OSError):
    pass


@dataclass
class Lease:
    file: BinaryIO
    identity: str
    runtime: bool
    users: int = 1
    ready: bool = False


_guard = Lock()
_leases: dict[Path, Lease] = {}


def storage_identity(endpoint) -> str:
    if endpoint.get_backend_name() == 'sqlite':
        location = 'sqlite:' + os.path.normcase(str(Path(endpoint.database).resolve()))
    else:
        location = endpoint.render_as_string(hide_password=True)
    return hashlib.sha256(location.encode('utf-8')).hexdigest()


def _exclusive(file: BinaryIO) -> None:
    file.seek(0)
    if os.name == 'nt':
        import msvcrt
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextmanager
def storage_lease(root: Path, identity: str, *, runtime: bool = False):
    """A process lease keeps offline recovery out of a running upload tree."""
    with _guard:
        lease = _leases.get(root)
        first = lease is None
        if lease is not None:
            if not (runtime and lease.runtime and lease.ready and lease.identity == identity):
                raise StorageBusy('Upload storage is in use')
            lease.users += 1
        else:
            lock = root / '.securechat.lock'
            if lock.resolve() != lock:
                raise ValueError('Invalid storage lease path')
            handle = lock.open('a+b')
            try:
                _exclusive(handle)
            except OSError:
                handle.close()
                raise StorageBusy('Upload storage is in use') from None
            lease = Lease(handle, identity, runtime)
            _leases[root] = lease
    try:
        binding = root / '.securechat-db'
        if binding.resolve() != binding:
            raise ValueError('Invalid storage binding path')
        if first and runtime and not binding.exists():
            with binding.open('x', encoding='ascii') as file:
                file.write(identity + '\n')
                file.flush()
                os.fsync(file.fileno())
        if binding.read_text(encoding='ascii').strip() != identity:
            raise ValueError('Upload storage is paired with another database path')
        yield lease, first
    finally:
        with _guard:
            lease.users -= 1
            if not lease.users:
                lease.file.close()
                del _leases[root]
