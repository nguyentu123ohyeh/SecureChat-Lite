import base64
import binascii
import io
from uuid import UUID

from nacl import bindings as sodium
from nacl.exceptions import CryptoError

from app.core.keyring import Keyring, ProtectionError

CHUNK_SIZE = 64 * 1024
MESSAGE_VERSION = 'sc:m1'
AVATAR_CONTEXT = UUID(int=0)
STREAM_VERSION = b'SCSTREAM\x01'
OVERHEAD = sodium.crypto_secretstream_xchacha20poly1305_ABYTES


def seal_message(keys: Keyring, message: UUID, conversation: UUID, content: str) -> str:
    prefix = f'{MESSAGE_VERSION}:{keys.active}:'
    nonce = sodium.randombytes(sodium.crypto_aead_xchacha20poly1305_ietf_NPUBBYTES)
    aad = prefix.encode('ascii') + message.bytes + conversation.bytes
    ciphertext = sodium.crypto_aead_xchacha20poly1305_ietf_encrypt(content.encode('utf-8'), aad, nonce, keys.key(keys.active))
    return prefix + base64.b64encode(nonce + ciphertext).decode('ascii')


def message_key_id(prefix: str) -> str:
    kind, version, identifier, separator = prefix.split(':', 3)
    if f'{kind}:{version}' != MESSAGE_VERSION or len(identifier) != 32 or separator:
        raise ProtectionError('Expected encrypted message content')
    return identifier


def open_message(keys: Keyring, message: UUID, conversation: UUID, value: str) -> str:
    try:
        prefix = value[:39]
        identifier = message_key_id(prefix)
        data = base64.b64decode(value[39:], validate=True)
        length = sodium.crypto_aead_xchacha20poly1305_ietf_NPUBBYTES
        aad = prefix.encode('ascii') + message.bytes + conversation.bytes
        return sodium.crypto_aead_xchacha20poly1305_ietf_decrypt(data[length:], aad, data[:length], keys.key(identifier)).decode('utf-8')
    except (ValueError, TypeError, binascii.Error, CryptoError):
        raise ProtectionError('Message authentication failed') from None


class EncryptedWriter:
    def __init__(self, target, keys: Keyring, context: bytes):
        self.target = target
        self.state = sodium.crypto_secretstream_xchacha20poly1305_state()
        prefix = STREAM_VERSION + keys.active.encode('ascii')
        self.aad = prefix + b'\0' + context
        self.buffer = bytearray()
        target.write(prefix + sodium.crypto_secretstream_xchacha20poly1305_init_push(self.state, keys.key(keys.active)))

    def write(self, data):
        view = memoryview(data)
        for start in range(0, len(view), CHUNK_SIZE):
            self.buffer.extend(view[start:start + CHUNK_SIZE])
            if len(self.buffer) >= CHUNK_SIZE:
                self._push(bytes(self.buffer[:CHUNK_SIZE]), sodium.crypto_secretstream_xchacha20poly1305_TAG_MESSAGE)
                del self.buffer[:CHUNK_SIZE]
        return len(view)

    def _push(self, data: bytes, tag: int) -> None:
        encrypted = sodium.crypto_secretstream_xchacha20poly1305_push(self.state, data, self.aad, tag)
        self.target.write(len(encrypted).to_bytes(4, 'big'))
        self.target.write(encrypted)

    def finish(self) -> None:
        self._push(bytes(self.buffer), sodium.crypto_secretstream_xchacha20poly1305_TAG_FINAL)
        self.buffer.clear()


class EncryptedReader(io.RawIOBase):
    def __init__(self, source, keys: Keyring, context: bytes):
        self.source = source
        self.state = sodium.crypto_secretstream_xchacha20poly1305_state()
        prefix = self._exact(len(STREAM_VERSION) + 32)
        if not prefix.startswith(STREAM_VERSION):
            raise ProtectionError('Unknown encrypted stream format')
        self.aad = prefix + b'\0' + context
        try:
            identifier = prefix[len(STREAM_VERSION):].decode('ascii')
            header = self._exact(sodium.crypto_secretstream_xchacha20poly1305_HEADERBYTES)
            sodium.crypto_secretstream_xchacha20poly1305_init_pull(self.state, header, keys.key(identifier))
        except (CryptoError, ValueError) as exc:
            raise ProtectionError('Encrypted stream header is invalid') from exc
        self.pending = b''
        self.finished = False

    def readable(self):
        return True

    def _exact(self, length):
        block = self.source.read(length)
        if len(block) != length:
            raise ProtectionError('Encrypted stream is truncated')
        return block

    def readinto(self, target):
        if not self.pending and not self.finished:
            length = int.from_bytes(self._exact(4), 'big')
            if not OVERHEAD <= length <= CHUNK_SIZE + OVERHEAD:
                raise ProtectionError('Encrypted stream frame length is invalid')
            try:
                self.pending, tag = sodium.crypto_secretstream_xchacha20poly1305_pull(self.state, self._exact(length), self.aad)
            except CryptoError as exc:
                raise ProtectionError('Encrypted stream authentication failed') from exc
            if tag == sodium.crypto_secretstream_xchacha20poly1305_TAG_FINAL:
                if self.source.read(1):
                    raise ProtectionError('Unexpected data after encrypted stream')
                self.finished = True
            elif tag != sodium.crypto_secretstream_xchacha20poly1305_TAG_MESSAGE or len(self.pending) != CHUNK_SIZE:
                raise ProtectionError('Encrypted stream frame is invalid')
        size = min(len(target), len(self.pending))
        target[:size] = self.pending[:size]
        self.pending = self.pending[size:]
        return size


def decrypt_stream(source, keys: Keyring, context: bytes) -> io.BufferedReader:
    return io.BufferedReader(EncryptedReader(source, keys, context), buffer_size=CHUNK_SIZE)
