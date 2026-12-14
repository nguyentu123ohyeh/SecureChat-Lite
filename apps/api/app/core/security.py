import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

COOKIE_NAME = "securechat_session"
COOKIE_PATH = "/api"

_hasher = PasswordHasher(type=Type.ID)
_dummy_hash = _hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _dummy_hash, password)
    except (InvalidHashError, VerificationError):
        return False
    return password_hash is not None


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
