import argparse
import hashlib
import json
import os
import secrets
import stat
import sys
from dataclasses import dataclass, field
from pathlib import Path


class ProtectionError(ValueError):
    pass


def fingerprint(key: bytes) -> str:
    return hashlib.sha256(key).hexdigest()[:32]


@dataclass(frozen=True)
class Keyring:
    active: str
    keys: dict[str, bytes] = field(repr=False)

    def key(self, identifier: str) -> bytes:
        try:
            return self.keys[identifier]
        except KeyError:
            raise ProtectionError('Data protection key unavailable') from None


def require_private(path: Path) -> None:
    if path.is_symlink():
        raise ProtectionError('Key paths must be regular private files and directories')
    if os.name == 'nt':
        import win32api
        import win32con
        import win32security as security

        handle = security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
        try:
            user = security.GetTokenInformation(handle, security.TokenUser)[0]
        finally:
            handle.Close()
        approved = {security.ConvertSidToStringSid(user), 'S-1-5-18', 'S-1-5-32-544'}
        if path.stat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ProtectionError('Key path cannot be a Windows reparse point')
        owner_and_dacl = security.GetNamedSecurityInfo(
            str(path), security.SE_FILE_OBJECT, security.OWNER_SECURITY_INFORMATION | security.DACL_SECURITY_INFORMATION,
        )
        acl = owner_and_dacl.GetSecurityDescriptorDacl()
        owner = security.ConvertSidToStringSid(owner_and_dacl.GetSecurityDescriptorOwner())
        if acl is None or owner not in approved or any(
            acl.GetAce(index)[0][0] != security.ACCESS_ALLOWED_ACE_TYPE
            or security.ConvertSidToStringSid(acl.GetAce(index)[2]) not in approved | {'S-1-3-4'}
            for index in range(acl.GetAceCount())
        ):
            raise ProtectionError('Key path has an unsafe Windows ACL')
    else:
        info = path.stat()
        if info.st_uid not in (0, os.geteuid()) or stat.S_IMODE(info.st_mode) & 0o077:
            raise ProtectionError('Key path must be private to its owner')


def load_keyring(path: Path | None, purpose: str) -> Keyring:
    if path is None or not path.is_absolute():
        raise ProtectionError('Configure an absolute path to the required private key file')
    try:
        require_private(path.parent)
        require_private(path)
        if not path.is_file() or path.stat().st_size > 128 * 1024:
            raise ValueError
        document = json.loads(path.read_text(encoding='utf-8'))
        if document['version'] != 1 or document['purpose'] != purpose:
            raise ValueError
        keys = {identifier: bytes.fromhex(value) for identifier, value in document['keys'].items()}
        if document['active'] not in keys or any(len(key) != 32 or fingerprint(key) != ident for ident, key in keys.items()):
            raise ValueError
        return Keyring(document['active'], keys)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise ProtectionError('Required key file is missing, invalid or insufficiently protected') from None


def generate_keyring(destination: Path, purpose: str, previous: Path | None = None) -> None:
    if purpose not in ('data', 'backup') or not destination.is_absolute():
        raise ProtectionError('Specify a key purpose and absolute destination')
    keys = dict(load_keyring(previous, purpose).keys) if previous is not None else {}
    if not destination.parent.exists():
        destination.parent.mkdir(mode=0o700)
    require_private(destination.parent)
    key = secrets.token_bytes(32)
    active = fingerprint(key)
    keys[active] = key
    with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w', encoding='utf-8') as stream:
        require_private(destination)
        json.dump({'version': 1, 'purpose': purpose, 'active': active, 'keys': {name: value.hex() for name, value in keys.items()}}, stream)
        stream.flush()
        os.fsync(stream.fileno())


def main() -> int:
    parser = argparse.ArgumentParser(description='Provision a new private key file or stage rotation without overwriting the old file.')
    parser.add_argument('purpose', choices=['data', 'backup'])
    parser.add_argument('destination', type=Path)
    parser.add_argument('--previous', type=Path)
    args = parser.parse_args()
    try:
        generate_keyring(args.destination, args.purpose, args.previous)
    except (OSError, ProtectionError):
        print('Key file was not provisioned. Check permissions, source and unused destination.', file=sys.stderr)
        return 1
    print('Private key file provisioned.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
