"""Create an allowlisted deployment archive, excluding credentials and user records."""
import hashlib
import json
import tarfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / '.planning/2026-11-02-ecs-deploy'


def main():
    release = 'ecs-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    files = [ROOT / name for name in ('app.py', 'README.md', 'DATA_SOURCES.md', 'NOTICE.md')]
    for directory in ('backend', 'data', 'dist', 'deploy/ecs'):
        for path in (ROOT / directory).rglob('*'):
            if not path.is_file():
                continue
            relative = path.relative_to(ROOT).as_posix()
            if '__pycache__' in path.parts or '.local.' in path.name or path.name == 'credentials.py':
                continue
            if path.suffix in ('.pyc', '.pyo', '.pem', '.key', '.p12', '.pfx', '.log', '.db') or '.sqlite3' in path.name:
                continue
            if path.name.startswith('.env') or (path.name.endswith('.env') and not path.name.endswith('.example')):
                continue
            if relative in ('data/historical.json', 'data/role-report.json', 'data/role_attributes.json'):
                continue
            if relative.startswith('data/source-audit/') and not relative.startswith('data/source-audit/iftv/'):
                continue
            if relative.startswith('backend/') and path.suffix not in ('.py', '.json', '.txt', '.md'):
                continue
            files.append(path)
    assert (ROOT / 'dist/index.html') in files, 'Build frontend first'
    assert (ROOT / 'data/source-audit/iftv/manifest.json') in files
    assert (ROOT / 'data/runtime/meta.json') in files, 'Run python backend/build_runtime_store.py first'
    assert (ROOT / 'data/runtime/api/season_2026.json.gz') in files, 'Run python backend/build_runtime_store.py first'
    OUT.mkdir(parents=True, exist_ok=True)
    archive = OUT / f'{release}.tar.gz'
    manifest = {}
    with tarfile.open(archive, 'w:gz') as package:
        for path in sorted(set(files)):
            relative = path.relative_to(ROOT).as_posix()
            manifest[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
            package.add(path, arcname=relative, recursive=False)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (OUT / f'{release}.manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (OUT / f'{release}.sha256').write_text(f'{digest}  {archive.name}\n', encoding='ascii')
    print(json.dumps({'archive': str(archive), 'files': len(manifest), 'bytes': archive.stat().st_size, 'sha256': digest}))


if __name__ == '__main__':
    main()
