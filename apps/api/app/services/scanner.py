import socket
import struct
from pathlib import Path
from time import monotonic
from typing import BinaryIO, Protocol

from app.core.encryption import CHUNK_SIZE


class RejectedAttachment(Exception):
    pass


class ScannerUnavailable(Exception):
    pass


class AttachmentScanner(Protocol):
    def scan(self, stream: BinaryIO) -> None: ...


class ClamAVScanner:
    def __init__(self, address: Path, timeout: int):
        self.address = address
        self.timeout = timeout

    def scan(self, stream: BinaryIO) -> None:
        deadline = monotonic() + self.timeout

        def bound(connection):
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ScannerUnavailable
            connection.settimeout(remaining)

        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                bound(connection)
                connection.connect(str(self.address))
                bound(connection)
                connection.sendall(b'zINSTREAM\0')
                while block := stream.read(CHUNK_SIZE):
                    bound(connection)
                    connection.sendall(struct.pack('!I', len(block)) + block)
                bound(connection)
                connection.sendall(b'\0' * 4)
                reply = bytearray()
                while len(reply) < 1024 and b'\0' not in reply:
                    bound(connection)
                    part = connection.recv(1024 - len(reply))
                    if not part:
                        break
                    reply.extend(part)
        except (AttributeError, OSError):
            raise ScannerUnavailable from None

        if reply == b'stream: OK\0':
            return
        if reply.startswith(b'stream: ') and reply.endswith(b' FOUND\0') and reply.count(b'\0') == 1:
            raise RejectedAttachment
        raise ScannerUnavailable
