from copy import deepcopy
from fastapi import HTTPException
from sqlalchemy import delete
from app import models as m
from app.services.domain import Context
from app.services.validator import evaluate, saved_schedule, validate
from app.services.rosters import history


def simulate(db, roster, employee_id, bid, day):
    ctx = Context(db, roster.year, roster.month)
    entries, assignments = saved_schedule(db, roster.id)
    baseline, _ = evaluate(ctx, entries, assignments)
    before = {f.key for f in baseline if f.severity != 'warning'}
    candidate = ctx.active_employees.get(employee_id)
    if not candidate or day not in ctx.dates or bid not in ctx.bps or (employee_id, bid) not in ctx.allocations:
        return {'safe': False, 'reason': 'Candidate, date or eligibility is invalid'}
    if ctx.blocked(candidate, day) or entries.get((employee_id, day), {}).get('locked'):
        return {'safe': False, 'reason': 'Candidate is unavailable or their daily entry is locked'}
    target_key = f'coverage:{day}:{bid}'
    target = next((f for f in baseline if f.key == target_key), None)
    if not target:
        return {'safe': False, 'reason': 'There is no coverage shortage for this process and date'}
    if (employee_id, day, bid) in assignments:
        return {'safe': False, 'reason': 'Employee is already allocated; duplicate staffing cannot close a gap'}
    proposed = deepcopy(entries)
    remaining = list(assignments)
    cleaned = []
    # Remove only objectively unavailable, unlocked assignments. This makes the resolution
    # visible and avoids leaving a leave/work contradiction behind after adding a backup.
    for (eid, d), entry in proposed.items():
        employee = ctx.employees.get(eid)
        blocked = ctx.blocked(employee, d) if employee else 'U'
        if d == day and blocked and not entry['locked']:
            entry['code'] = blocked
            remaining = [a for a in remaining if a[:2] != (eid, d)]
            cleaned.append(eid)
    proposed[employee_id, day] = {'code': 'W', 'locked': False}
    remaining.append((employee_id, day, bid))
    after, _ = evaluate(ctx, proposed, remaining)
    new = [f for f in after if f.severity != 'warning' and f.key not in before]
    worsened = [f for f in after if f.kind == 'coverage' and f.shortage > next((old.shortage for old in baseline if old.key == f.key), 0)]
    new_target = next((f.shortage for f in after if f.key == target_key), 0)
    safe = not new and not worsened and new_target < target.shortage
    return {'safe': safe, 'reason': 'Validated against capacity, availability, eligibility, overlap and weekly rest.' if safe else 'Proposal introduces or worsens a mandatory conflict.',
        'employee_id': employee_id, 'employee_name': candidate.name, 'remaining_shortage': new_target,
        'cleared_unavailable_employees': cleaned, 'new_conflicts': [f.explanation for f in new + worsened],
        '_entries': proposed, '_assignments': remaining}


def recommend(db, roster, bid, day):
    ctx = Context(db, roster.year, roster.month)
    if bid not in ctx.bps:
        raise HTTPException(404, 'Brand-process not found')
    results = []
    for (eid, b), allocation in ctx.allocations.items():
        if b != bid:
            continue
        simulation = simulate(db, roster, eid, bid, day)
        if simulation['safe']:
            employee = ctx.employees[eid]
            simulation['role'] = allocation.role
            simulation['same_pod'] = employee.pod_id == ctx.brands[ctx.bps[bid].brand_id].pod_id
            results.append({k: v for k, v in simulation.items() if not k.startswith('_')})
    return sorted(results, key=lambda r: (not r['same_pod'], r['role'] != 'primary', r['employee_name']))


def apply_backup(db, roster, data):
    proposal = simulate(db, roster, data.employee_id, data.brand_process_id, data.on_date)
    if not proposal['safe']:
        raise HTTPException(422, {k: v for k, v in proposal.items() if not k.startswith('_')})
    db.execute(delete(m.RosterAssignment).where(m.RosterAssignment.roster_id == roster.id))
    db.execute(delete(m.RosterEntry).where(m.RosterEntry.roster_id == roster.id))
    for (eid, day), entry in proposal['_entries'].items():
        db.add(m.RosterEntry(roster_id=roster.id, employee_id=eid, on_date=day, **entry))
    for eid, day, bid in proposal['_assignments']:
        db.add(m.RosterAssignment(roster_id=roster.id, employee_id=eid, on_date=day, brand_process_id=bid))
    roster.revision += 1
    roster.status = 'draft'
    validate(db, roster)
    public = {k: v for k, v in proposal.items() if not k.startswith('_')}
    history(db, roster, 'apply_backup', {**public, 'date': data.on_date.isoformat(), 'brand_process_id': data.brand_process_id})
    return public
