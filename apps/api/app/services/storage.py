import hashlib
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO, ContextManager, Iterator, Protocol
from uuid import uuid4

from app.core.encryption import CHUNK_SIZE, EncryptedWriter, decrypt_stream
from app.core.keyring import Keyring

KEY_PATTERN = re.compile(r"[a-f0-9]{2}/[a-f0-9]{32}")
PENDING_PATTERN = re.compile(r"pending-([a-f0-9]{32})\.blob")
PART_PATTERN = re.compile(r"securechat-[a-zA-Z0-9_-]+\.part")


@dataclass(frozen=True)
class StoredObject:
    size: int
    sha256: str


class ObjectStorage(Protocol):
    """Private byte storage addressed only by server-generated keys."""

    def stage(self, key: str, stream: BinaryIO, *, content_type: str) -> StoredObject: ...

    def publish(self, key: str) -> bool: ...

    def discard_pending(self, key: str) -> None: ...

    def open(self, key: str) -> ContextManager[BinaryIO]: ...

    def exists(self, key: str) -> bool: ...


def new_storage_key() -> str:
    value = uuid4().hex
    return f"{value[:2]}/{value}"


def sync_directory(path: Path) -> None:
    if os.name != 'nt':
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


class LocalStorageProvider:
    def __init__(self, root: Path, *, create: bool = True, keys: Keyring | None = None):
        self.root = root.resolve()
        self.keys = keys
        self.staging = self.root / ".staging"
        self.quarantine = self.root / '.quarantine'
        if create:
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.staging.mkdir(mode=0o700, exist_ok=True)
        if self.staging.resolve() != self.staging:
            raise ValueError("Storage staging directory must stay under the upload root")

    def _path(self, key: str) -> Path:
        if not KEY_PATTERN.fullmatch(key) or key[:2] != key[3:5]:
            raise ValueError("Invalid storage key")
        path = self.root / key
        if path.resolve() != path:
            raise ValueError("Storage object must stay under the upload root")
        return path

    def save(self, key: str, stream: BinaryIO, *, content_type: str) -> StoredObject:
        """Copy a standalone object for offline conversion, outside the live upload transaction."""
        result = self.stage(key, stream, content_type=content_type)
        if not self.publish(key):
            raise FileNotFoundError('Staged attachment is unavailable')
        return result

    def pending_path(self, key: str) -> Path:
        target = self._path(key)
        pending = self.staging / f'pending-{target.name}.blob'
        if pending.resolve() != pending:
            raise ValueError('Invalid staged attachment path')
        return pending

    def stage(self, key: str, stream: BinaryIO, *, content_type: str) -> StoredObject:
        target = self.pending_path(key)
        if self.exists(key):
            raise FileExistsError('Attachment key already in use')
        digest = hashlib.sha256()
        size = 0
        temporary: Path | None = None
        try:
            with NamedTemporaryFile(dir=self.staging, prefix="securechat-", suffix=".part", delete=False) as file:
                temporary = Path(file.name)
                writer = EncryptedWriter(file, self.keys, b'attachment:' + key.encode('ascii')) if self.keys else file
                while block := stream.read(CHUNK_SIZE):
                    writer.write(block)
                    digest.update(block)
                    size += len(block)
                if self.keys:
                    writer.finish()
                file.flush()
                os.fsync(file.fileno())
            os.link(temporary, target)
            sync_directory(self.root)
            sync_directory(self.staging)
        finally:
            if temporary:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    # Offline recovery handles interrupted or locked scratch files.
                    pass
        return StoredObject(size=size, sha256=digest.hexdigest())

    def publish(self, key: str) -> bool:
        target = self._path(key)
        pending = self.pending_path(key)
        if pending.is_file():
            target.parent.mkdir(mode=0o700, exist_ok=True)
            try:
                os.link(pending, target)
            except FileExistsError:
                try:
                    if not pending.samefile(target):
                        raise ValueError('Attachment publication conflicts with an existing blob')
                except FileNotFoundError:
                    pass  # A concurrent publisher removed its staging link.
            except FileNotFoundError:
                if not target.is_file():
                    return False
            sync_directory(self.root)
            sync_directory(target.parent)
            try:
                self.discard_pending(key)
            except PermissionError:
                # Windows may retain an open backup handle. The published link is already durable.
                pass
        return target.is_file()

    def discard_pending(self, key: str) -> None:
        self.pending_path(key).unlink(missing_ok=True)
        sync_directory(self.staging)

    def quarantine_path(self, source: Path) -> None:
        if source.resolve() != source or not source.is_file() or self.quarantine.resolve() != self.quarantine:
            raise ValueError('Invalid quarantine path')
        self.quarantine.mkdir(mode=0o700, exist_ok=True)
        source.rename(self.quarantine / f'{uuid4().hex}-{source.name}')
        sync_directory(self.quarantine)
        sync_directory(source.parent)

    def pending_objects(self):
        for path in self.staging.glob('pending-*.blob'):
            match = PENDING_PATTERN.fullmatch(path.name)
            if match and path.resolve() == path and path.is_file():
                identifier = match[1]
                yield f'{identifier[:2]}/{identifier}', path

    def scratch_objects(self):
        for path in self.staging.glob('securechat-*.part'):
            if PART_PATTERN.fullmatch(path.name) and path.resolve() == path and path.is_file():
                yield path

    @contextmanager
    def open_ciphertext(self, key: str, *, committed_pending: bool = False) -> Iterator[BinaryIO]:
        target = self._path(key)
        try:
            stream = target.open('rb')
        except FileNotFoundError:
            if not committed_pending:
                raise
            try:
                stream = self.pending_path(key).open('rb')
            except FileNotFoundError:
                stream = target.open('rb')  # Publication may have just removed the staged link.
        with stream:
            yield stream

    @contextmanager
    def open(self, key: str, *, committed_pending: bool = False) -> Iterator[BinaryIO]:
        with self.open_ciphertext(key, committed_pending=committed_pending) as stream:
            if self.keys is None:
                yield stream
                return
            context = b'attachment:' + key.encode('ascii')
            with decrypt_stream(stream, self.keys, context) as checked:
                while checked.read(CHUNK_SIZE):
                    pass
            stream.seek(0)
            with decrypt_stream(stream, self.keys, context) as decoded:
                yield decoded

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)
