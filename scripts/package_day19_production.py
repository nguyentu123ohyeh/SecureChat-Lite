"""Produce an application-only candidate from a verified SecureChat release archive."""

import argparse
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from package_day11 import SECRET_MARKERS, record, sha256


def permit(name):
    path = PurePosixPath(name)
    if path.is_absolute() or path.as_posix() != name or '\\' in name or any(part.startswith('.') for part in path.parts):
        return False
    if name in {'RELEASE.json', 'apps/api/alembic.ini', 'apps/api/requirements.txt'}:
        return True
    if name.startswith(('apps/api/app/', 'apps/api/migrations/')):
        return path.suffix == '.py'
    if not name.startswith('apps/web/dist/'):
        return False
    return name == 'apps/web/dist/release.json' or path.suffix in {
        '.html', '.js', '.css', '.svg', '.ico', '.png', '.woff2', '.webmanifest',
    }


def build(source, output):
    entries = {}
    with ZipFile(source) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError('Invalid source archive')
        manifest = {}
        for line in archive.read('SHA256SUMS').decode().splitlines():
            digest, path = line.split('  ', 1)
            if path in manifest:
                raise ValueError('Duplicate source manifest entry')
            manifest[path] = digest
        if set(manifest) != set(names) - {'SHA256SUMS'}:
            raise ValueError('Source manifest is incomplete')
        for name, digest in manifest.items():
            data = archive.read(name)
            if sha256(data) != digest:
                raise ValueError('Source archive checksum mismatch')
            if permit(name):
                if SECRET_MARKERS.search(data) or data.startswith(b'SQLite format 3\0'):
                    raise ValueError('Sensitive marker in application bundle')
                entries[name] = data
    if json.loads(entries['RELEASE.json']) != json.loads(entries['apps/web/dist/release.json']):
        raise ValueError('Frontend and backend revision mismatch')
    for mandatory in ('apps/api/app/main.py', 'apps/api/alembic.ini', 'apps/web/dist/index.html', 'apps/web/dist/sw.js'):
        if mandatory not in entries:
            raise ValueError('Missing application entry point')
    checksums = ''.join(f'{sha256(entries[name])}  {name}\n' for name in sorted(entries)).encode()
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'x') as bundle:
        for name in sorted(entries):
            record(bundle, name, entries[name])
        record(bundle, 'SHA256SUMS', checksums)
    with ZipFile(output) as bundle:
        if bundle.testzip() is not None or any(bundle.read(name) != data for name, data in entries.items()):
            raise ValueError('Invalid application-only ZIP')
    digest = sha256(output.read_bytes())
    output.with_suffix('.zip.sha256').write_text(f'{digest}  {output.name}\n', encoding='ascii')
    print(f'{len(entries)} application files; SHA-256 {digest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    build(args.source, args.output)
