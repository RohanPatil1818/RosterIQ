"""Reject likely API secrets and local runtime files before source publication."""
from pathlib import Path
import argparse
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TOKEN = re.compile(r'gsk_[A-Za-z0-9]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')


def local_secrets():
    path = ROOT / '.env'
    if not path.exists():
        return []
    return [value.strip().strip('\"\'') for line in path.read_text(encoding='utf-8').splitlines()
            if '=' in line for key, value in [line.split('=', 1)]
            if any(word in key.upper() for word in ('KEY', 'PASSWORD', 'SECRET')) and len(value.strip()) >= 16]


def check_content(name, content, secrets):
    path = Path(name)
    if path.name == '.env' or path.suffix == '.db' or any(part in {'.venv', '.git', '__pycache__'} for part in path.parts):
        raise ValueError(f'Runtime file must not be published: {name}')
    text = content.decode('utf-8')
    if TOKEN.search(text) or any(value in text for value in secrets):
        raise ValueError(f'Possible credential in {name}; remove it before publication.')
    if path.name == '.env.example':
        for line in text.splitlines():
            if line.startswith('GROQ_API_KEY=') and line.partition('=')[2].strip():
                raise ValueError('GROQ_API_KEY must be empty in .env.example.')


def check_files(paths):
    secrets = local_secrets()
    for path in paths:
        check_content(path.relative_to(ROOT).as_posix(), path.read_bytes(), secrets)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--staged', action='store_true', help='Inspect the exact Git index to be committed.')
    args = parser.parse_args()
    names = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).splitlines()
    secrets = local_secrets()
    for name in names:
        content = subprocess.check_output(['git', 'show', ':' + name], cwd=ROOT) if args.staged else (ROOT / name).read_bytes()
        check_content(name, content, secrets)
    print(f'Publication checks passed for {len(names)} {"staged" if args.staged else "working"} files.')
