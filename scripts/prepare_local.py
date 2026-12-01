"""Create ignored local credentials; never prints secrets or overwrites an existing .env."""
from pathlib import Path
import secrets

if __name__ == '__main__':
    target = Path('.env')
    if target.exists():
        print('Existing .env preserved.')
    else:
        password = secrets.token_hex(24)
        target.write_text(f'APP_ENV=development\nDATABASE_URL=postgresql+psycopg://rosteriq:{password}@127.0.0.1:55432/rosteriq\nPOSTGRES_PASSWORD={password}\nSECRET_KEY={secrets.token_hex(32)}\nAUTO_SEED=true\nCOOKIE_SECURE=false\nALLOWED_HOSTS=localhost,127.0.0.1,testserver\n', encoding='utf-8')
        print('Created ignored .env for the isolated local PostgreSQL service. No credentials displayed.')
