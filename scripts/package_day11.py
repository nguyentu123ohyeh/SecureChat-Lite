"""Build a clean staging archive from an explicit source and artifact allowlist."""
import argparse
import ast
import hashlib
import json
import re
import stat
from pathlib import Path, PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SECRET_MARKERS = re.compile(
    rb'-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----|'
    rb'\b(?:ghp_|github_pat_|AKIA|ASIA|xox[baprs]-|AIza)[a-zA-Z0-9_-]{16,}\b|'
    rb'postgresql(?:\+psycopg)?://[^\s/:]+:[^\s/@]+@[^\s/]+|'
    rb'"purpose"\s*:\s*"(?:data|backup)"\s*,\s*"active"\s*:\s*"[0-9a-f]{32}"',
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def payload(dist: Path):
    for folder in ('apps/api/app', 'apps/api/migrations'):
        for file in (ROOT / folder).rglob('*.py'):
            yield file, file.relative_to(ROOT).as_posix()
    for name in ('apps/api/alembic.ini', 'apps/api/requirements.txt', 'README.md'):
        yield ROOT / name, name
    for folder, glob in (('deploy/linux', '*'), ('docs', '*.md')):
        for file in (ROOT / folder).rglob(glob):
            if file.is_file():
                yield file, file.relative_to(ROOT).as_posix()
    if not (dist / 'index.html').is_file():
        raise ValueError('Build the production frontend before packaging')
    for file in dist.rglob('*'):
        if file.is_file():
            if file != dist / 'release.json' and file.suffix.lower() not in ('.html', '.js', '.css', '.svg', '.ico', '.png', '.woff2', '.webmanifest'):
                raise ValueError('Unexpected frontend artifact')
            yield file, 'apps/web/dist/' + file.relative_to(dist).as_posix()


def record(archive: ZipFile, name: str, data: bytes) -> None:
    entry = ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = (stat.S_IFREG | (0o755 if name.endswith('.sh') else 0o644)) << 16
    archive.writestr(entry, data, compress_type=ZIP_DEFLATED)


def build(dist: Path, target: Path) -> str:
    entries = {}
    for file, name in sorted(payload(dist), key=lambda pair: pair[1]):
        path = PurePosixPath(name)
        if (not file.is_relative_to(ROOT) or file.resolve() != file or name in entries or
                any(part.startswith('.') or part in ('node_modules', 'keys', 'data', '__pycache__') for part in path.parts)):
            raise ValueError('Unexpected file in package allowlist')
        data = file.read_bytes()
        if name.startswith('deploy/linux/'):
            data = data.replace(b'\r\n', b'\n')
        if data.startswith(b'SQLite format 3\0') or SECRET_MARKERS.search(data):
            raise ValueError('Unexpected sensitive marker in release input')
        if file.suffix == '.py':
            ast.parse(data, name)
        entries[name] = data
    if release := entries.get('apps/web/dist/release.json'):
        version = json.loads(release)
        if set(version) != {'revision'} or not re.fullmatch(r'[0-9a-f]{7,40}', version['revision']):
            raise ValueError('Build frontend with VITE_RELEASE_ID set to the source revision')
        entries['RELEASE.json'] = release
    manifest = ''.join(f'{sha256(data)}  {name}\n' for name, data in entries.items()).encode('utf-8')
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(target, 'x') as archive:
        for name, data in entries.items():
            record(archive, name, data)
        record(archive, 'SHA256SUMS', manifest)
    with ZipFile(target) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != {*entries, 'SHA256SUMS'}:
            raise ValueError('Archive structure failed verification')
        for line in archive.read('SHA256SUMS').decode('utf-8').splitlines():
            digest, name = line.split('  ', 1)
            if digest != sha256(archive.read(name)):
                raise ValueError('Archive member SHA-256 failed verification')
    digest = sha256(target.read_bytes())
    with target.with_suffix('.zip.sha256').open('x', encoding='ascii', newline='\n') as checksum:
        checksum.write(f'{digest}  {target.name}\n')
    print(f'{len(entries)} payload files verified, SHA-256 {digest}')
    return digest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frontend_dist', type=Path)
    parser.add_argument('package', type=Path)
    args = parser.parse_args()
    build(args.frontend_dist.resolve(), args.package.resolve())
