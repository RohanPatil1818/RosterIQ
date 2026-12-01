from dataclasses import asdict
from sqlalchemy import delete, select
from fastapi import HTTPException
from app import models as m
from app.core.config import get_settings
from app.services.domain import BOUNDARY_NOTE, Context
from app.services.engine import generate
from app.services.validator import evaluate, saved_schedule, validate


def serialize(record):
    return {column.name: getattr(record, column.name) for column in record.__table__.columns}


def coordinate(db):
    # PostgreSQL row lock serializes configuration mutations and roster generation.
    db.scalar(select(m.SystemState).where(m.SystemState.id == 1).with_for_update())


def get_roster(db, roster_id, revision=None):
    roster = db.get(m.Roster, roster_id)
    if not roster:
        raise HTTPException(404, 'Roster not found')
    if revision is not None and revision != roster.revision:
        raise HTTPException(409, 'Roster changed. Reload before applying this action.')
    return roster


def history(db, roster, action, detail):
    db.add(m.ChangeHistory(roster_id=roster.id if roster else None, action=action, detail=detail))


def generate_roster(db, year, month, name='', roster=None, repair_dates=None):
    ctx = Context(db, year, month)
    if not ctx.active_employees or not any(ctx.demand.values()):
        raise HTTPException(422, 'Configure active employees, processes and demand before generating')
    entries, assignments = saved_schedule(db, roster.id) if roster else ({}, [])
    plan = generate(ctx, get_settings().solver_timeout_seconds, entries, set(assignments), repair_dates)
    if not plan.entries:
        raise HTTPException(409, {'solver_status': plan.status, 'strict_status': plan.strict_status,
            'message': plan.details.get('message'), 'existing_roster_preserved': True})
    if not roster:
        roster = m.Roster(year=year, month=month, name=name or f'{year}-{month:02} Operations')
        db.add(roster)
        db.flush()
    else:
        db.execute(delete(m.RosterAssignment).where(m.RosterAssignment.roster_id == roster.id))
        db.execute(delete(m.RosterEntry).where(m.RosterEntry.roster_id == roster.id))
        roster.revision += 1
    for (eid, day), code in plan.entries.items():
        db.add(m.RosterEntry(roster_id=roster.id, employee_id=eid, on_date=day, code=code, locked=entries.get((eid, day), {}).get('locked', False)))
    for eid, day, bid in plan.assignments:
        db.add(m.RosterAssignment(roster_id=roster.id, employee_id=eid, on_date=day, brand_process_id=bid))
    roster.solver_status, roster.strict_status = plan.status, plan.strict_status
    roster.runtime_seconds, roster.diagnostic = plan.runtime, plan.diagnostic
    roster.solver_details = {**plan.details, 'boundary_note': BOUNDARY_NOTE}
    roster.status = 'draft'
    validate(db, roster)
    history(db, roster, 'generate' if not entries else 'repair', {'solver_status': plan.status, 'diagnostic': plan.diagnostic, 'dates': [d.isoformat() for d in repair_dates] if repair_dates else 'all'})
    return roster


def conflict_keys(db, roster_id):
    return {c.key for c in db.scalars(select(m.Conflict).where(m.Conflict.roster_id == roster_id, m.Conflict.resolved.is_(False), m.Conflict.severity != 'warning'))}


def revalidate_changes(db, action, detail):
    impacts = []
    for roster in db.scalars(select(m.Roster)):
        before = conflict_keys(db, roster.id)
        was_published = roster.status == 'published'
        findings, coverage = validate(db, roster)
        after = {f.key for f in findings if f.severity != 'warning'}
        roster.status = 'draft'  # Rule changes require fresh manager approval, even if still valid.
        roster.revision += 1
        impacted = [f for f in findings if f.key in after - before]
        impact = {'roster_id': roster.id, 'new_conflicts': sorted(after - before), 'resolved_conflicts': sorted(before - after),
            'affected_dates': sorted({f.on_date.isoformat() for f in impacted if f.on_date}),
            'affected_employees': sorted({e for f in impacted for e in f.employee_ids}),
            'affected_brand_processes': sorted({f.brand_process_id for f in impacted if f.brand_process_id}),
            'was_published': was_published, 'valid': roster.valid}
        impacts.append(impact)
        history(db, roster, action, {**detail, 'impact': impact})
    if not impacts:
        history(db, None, action, detail)
    return impacts


def edit_entry(db, roster, data):
    ctx = Context(db, roster.year, roster.month)
    if data.on_date not in ctx.dates or data.employee_id not in ctx.active_employees:
        raise HTTPException(422, 'Employee or date is outside this roster')
    if any(b not in ctx.bps for b in data.brand_process_ids):
        raise HTTPException(422, 'Unknown brand-process')
    entry = db.scalar(select(m.RosterEntry).where(m.RosterEntry.roster_id == roster.id, m.RosterEntry.employee_id == data.employee_id, m.RosterEntry.on_date == data.on_date))
    before = serialize(entry) if entry else None
    if not entry:
        entry = m.RosterEntry(roster_id=roster.id, employee_id=data.employee_id, on_date=data.on_date)
        db.add(entry)
    entry.code, entry.locked = data.code, data.locked
    db.execute(delete(m.RosterAssignment).where(m.RosterAssignment.roster_id == roster.id, m.RosterAssignment.employee_id == data.employee_id, m.RosterAssignment.on_date == data.on_date))
    for bid in data.brand_process_ids:
        db.add(m.RosterAssignment(roster_id=roster.id, employee_id=data.employee_id, on_date=data.on_date, brand_process_id=bid))
    roster.revision += 1
    roster.status = 'draft'
    findings, _ = validate(db, roster)
    history(db, roster, 'manual_edit', {'employee_id': data.employee_id, 'date': data.on_date.isoformat(), 'before': {'code': before['code'], 'locked': before['locked']} if before else None, 'after': data.model_dump(mode='json')})
    return findings


def view(db, roster, scope='company', scope_id=None, search=''):
    ctx = Context(db, roster.year, roster.month)
    entries, assignments = saved_schedule(db, roster.id)
    findings, coverage = evaluate(ctx, entries, assignments)
    employees = list(ctx.active_employees.values())
    if scope == 'pod' and scope_id:
        employees = [e for e in employees if e.pod_id == scope_id]
        coverage = [c for c in coverage if c['pod_id'] == scope_id]
    elif scope in ('brand', 'process') and scope_id:
        field = 'brand_id' if scope == 'brand' else 'process_id'
        bids = {b.id for b in ctx.bps.values() if getattr(b, field) == scope_id}
        eids = {e for e, b in ctx.allocations if b in bids} | {e for e, _, b in assignments if b in bids}
        employees = [e for e in employees if e.id in eids]
        coverage = [c for c in coverage if c[field] == scope_id]
    elif scope == 'employee' and scope_id:
        employees = [e for e in employees if e.id == scope_id]
        bids = {b for e, b in ctx.allocations if e == scope_id} | {b for e, _, b in assignments if e == scope_id}
        coverage = [c for c in coverage if c['brand_process_id'] in bids]
    if search:
        employees = [e for e in employees if search.casefold() in (e.name + e.code).casefold()]
    by_cell = {}
    for eid, day, bid in assignments:
        by_cell.setdefault((eid, day), []).append({'id': bid, 'label': ctx.label(bid), 'minutes': ctx.bps[bid].workload_minutes})
    rows = []
    for e in employees:
        rows.append({'id': e.id, 'name': e.name, 'code': e.code, 'pod': ctx.pods[e.pod_id].name,
            'days': [{'date': d.isoformat(), **entries.get((e.id, d), {'code': 'U', 'locked': False}),
                'assignments': by_cell.get((e.id, d), []),
                'conflict': any(f.on_date == d and e.id in f.employee_ids and f.severity != 'warning' for f in findings)} for d in ctx.dates]})
    return {'roster': serialize(roster), 'dates': [d.isoformat() for d in ctx.dates], 'rows': rows,
        'coverage': coverage, 'summary': summarize(findings, coverage), 'boundary_note': BOUNDARY_NOTE}


def summarize(findings, coverage):
    required = sum(c['required'] for c in coverage)
    fulfilled = sum(min(c['required'], c['allocated']) for c in coverage)
    return {'required': required, 'fulfilled': fulfilled, 'shortage': required - fulfilled,
        'coverage_rate': round(100 * fulfilled / required, 1) if required else 100,
        'mandatory_conflicts': sum(f.severity != 'warning' for f in findings), 'warnings': sum(f.severity == 'warning' for f in findings)}
