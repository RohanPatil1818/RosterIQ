"""Package source and documentation only; never include local secrets, databases or caches."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from scripts.check_publication import check_files

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = ['README.md', 'LICENSE', 'PROGRESS.md', 'requirements.txt', 'requirements-dev.txt', 'requirements.lock.txt',
    'Dockerfile', 'docker-compose.yml', 'render.yaml', 'alembic.ini', 'pytest.ini', '.env.example', '.gitignore', '.dockerignore']

if __name__ == '__main__':
    target = ROOT / 'output' / 'RosterIQ-submission.zip'
    target.parent.mkdir(exist_ok=True)
    files = [ROOT / name for name in ROOT_FILES]
    for folder in ['app', 'alembic', 'scripts', 'tests', 'docs']:
        files.extend(p for p in (ROOT / folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    assert all(p.is_relative_to(ROOT) and p.name != '.env' and '.venv' not in p.parts for p in files)
    check_files(files)
    with ZipFile(target, 'w', ZIP_DEFLATED) as archive:
        for path in sorted(set(files)):
            archive.write(path, 'RosterIQ/' + path.relative_to(ROOT).as_posix())
    with ZipFile(target) as archive:
        assert archive.testzip() is None
        assert not any(name.endswith('/.env') or '/.git/' in name or '/.venv/' in name for name in archive.namelist())
        print(f'Packaged {len(archive.namelist())} source/documentation files: {target.name} ({target.stat().st_size} bytes)')
