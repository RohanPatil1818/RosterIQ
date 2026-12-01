from app.core.database import SessionLocal
from app.services.seed import seed

if __name__ == '__main__':
    with SessionLocal.begin() as session:
        changed = seed(session)
        print('Fictional sample dataset initialized.' if changed else 'Dataset already initialized; existing edits preserved.')
