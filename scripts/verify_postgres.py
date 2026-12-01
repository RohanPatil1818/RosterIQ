"""Non-destructive persistence/migration verification of the configured PostgreSQL DB."""
import json
from sqlalchemy import func, select, text
from app.core.database import SessionLocal, engine
from app import models as m
from app.services.seed import seed
from app.services.validator import validate
from app.services.rosters import view

if __name__=='__main__':
    assert engine.dialect.name=='postgresql'
    with SessionLocal.begin() as db:
        assert seed(db) is False
        ids=list(db.scalars(select(m.Roster.id)))
        assert ids
    engine.dispose()
    with SessionLocal.begin() as db:
        reports=[]
        for roster in db.scalars(select(m.Roster).order_by(m.Roster.id)):
            validate(db,roster)
            reports.append({'id':roster.id,'name':roster.name,'valid':roster.valid,**view(db,roster)['summary']})
        print(json.dumps({'database':'postgresql','version':db.scalar(text('SHOW server_version')),
            'migration':db.scalar(text('SELECT version_num FROM alembic_version')),
            'employees':db.scalar(select(func.count()).select_from(m.Employee)),
            'rosters':reports,'seed_repeatable':True}))
