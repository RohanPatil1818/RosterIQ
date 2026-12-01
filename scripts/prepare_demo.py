"""Add repeatable feasible and conflicted roster examples without overwriting user rosters."""
from sqlalchemy import select
from app import models as m
from app.core.database import SessionLocal
from app.services.rosters import coordinate, generate_roster, history, view
from app.services.validator import saved_schedule, validate


def prepare(db):
    coordinate(db)
    feasible = db.scalar(select(m.Roster).where(m.Roster.name == 'Demo · feasible December'))
    if not feasible:
        feasible = generate_roster(db, 2026, 12, 'Demo · feasible December')
    if not feasible.valid:
        raise ValueError('Current rules do not permit a valid demo baseline. Resolve the reported conflicts first.')
    conflicted = db.scalar(select(m.Roster).where(m.Roster.name == 'Demo · coverage gap'))
    if not conflicted:
        entries, assignments = saved_schedule(db, feasible.id)
        amit = db.scalar(select(m.Employee).where(m.Employee.code == 'RIQ-001'))
        day = next(d for (eid, d), row in sorted(entries.items()) if eid == amit.id and row['code'] == 'W' and d.weekday() < 5)
        conflicted = m.Roster(name='Demo · coverage gap',year=2026,month=12,solver_status=feasible.solver_status,
            strict_status=feasible.strict_status,solver_details={'copied_from':feasible.id,'scenario':'One manual weekly off removes the primary employee from all assigned processes.', 'changed_date':day.isoformat()})
        db.add(conflicted);db.flush()
        for (eid,d),entry in entries.items():
            db.add(m.RosterEntry(roster_id=conflicted.id,employee_id=eid,on_date=d,code='WO' if (eid,d)==(amit.id,day) else entry['code']))
        for eid,d,bid in assignments:
            if (eid,d)!=(amit.id,day):
                db.add(m.RosterAssignment(roster_id=conflicted.id,employee_id=eid,on_date=d,brand_process_id=bid))
        validate(db,conflicted)
        history(db,conflicted,'demo_scenario',{'source_roster':feasible.id,'employee_id':amit.id,'date':day.isoformat()})
    return {'feasible':{'id':feasible.id,**view(db,feasible)['summary']},'conflicted':{'id':conflicted.id,**view(db,conflicted)['summary']}}


if __name__=='__main__':
    import json
    with SessionLocal.begin() as db:
        print(json.dumps(prepare(db)))
