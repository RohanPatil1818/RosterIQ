"""Independent evaluator: consumes saved entries/assignments, never solver variables."""
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from datetime import date
from itertools import combinations
from sqlalchemy import select
from app import models as m
from app.services.domain import Context, overlaps, weeks


@dataclass
class Finding:
    key: str
    kind: str
    severity: str
    on_date: date | None
    explanation: str
    brand_process_id: int | None = None
    employee_ids: list = field(default_factory=list)
    required: int = 0
    allocated: int = 0
    shortage: int = 0
    suggestion: str = 'Review eligibility, availability and rest; use a validated backup or adjust the agreed staffing requirement.'


def saved_schedule(db, roster_id):
    entries = {(x.employee_id, x.on_date): {'code': x.code, 'locked': x.locked} for x in db.scalars(select(m.RosterEntry).where(m.RosterEntry.roster_id == roster_id))}
    assignments = [(x.employee_id, x.on_date, x.brand_process_id) for x in db.scalars(select(m.RosterAssignment).where(m.RosterAssignment.roster_id == roster_id))]
    return entries, assignments


def evaluate(ctx, entries, assignments):
    findings, invalid = [], set()
    by_employee, by_demand = defaultdict(list), defaultdict(set)
    seen = set()

    def issue(kind, day, eid=None, bid=None, text='', severity='mandatory'):
        findings.append(Finding(f'{kind}:{day}:{eid}:{bid}', kind, severity, day, text,
            brand_process_id=bid, employee_ids=[eid] if eid else []))

    for eid, day, bid in assignments:
        key = (eid, day, bid)
        if key in seen:
            issue('duplicate', day, eid, bid, 'Employee is assigned twice to the same coverage unit.')
            invalid.add(key)
        seen.add(key)
        by_employee[eid, day].append(bid)
        if day not in ctx.dates or eid not in ctx.active_employees or bid not in ctx.bps:
            issue('invalid_reference', day, eid, bid if bid in ctx.bps else None, 'Assignment is outside the roster month or uses an inactive/missing employee or process.')
            invalid.add(key)
            continue
        if (eid, bid) not in ctx.allocations:
            issue('ineligible', day, eid, bid, 'Employee is not an eligible primary or backup resource.')
            invalid.add(key)
        if ctx.demand[bid, day] == 0:
            issue('closed_process', day, eid, bid, 'Process is closed or has zero staffing demand.')
            invalid.add(key)
        blocked = ctx.blocked(ctx.employees[eid], day)
        if blocked:
            issue({'L': 'leave', 'CO': 'comp_off', 'WO': 'mandatory_off', 'PH': 'holiday', 'U': 'unavailable'}[blocked], day, eid, bid, f'Employee is unavailable ({blocked}); this assignment cannot count as coverage.')
            invalid.add(key)
        if entries.get((eid, day), {}).get('code') != 'W':
            issue('entry_mismatch', day, eid, bid, 'Assignment exists but daily entry is not marked working.')
            invalid.add(key)
    for (eid, day), bids in by_employee.items():
        employee = ctx.employees.get(eid)
        known = [ctx.bps[b] for b in set(bids) if b in ctx.bps]
        if employee and sum(b.workload_minutes for b in known) > ctx.capacity(employee, day):
            issue('capacity', day, eid, text='Daily assigned workload exceeds employee capacity. None of this day’s allocations count until corrected.')
            invalid.update((eid, day, b) for b in bids)
        if any(overlaps(a, b) for a, b in combinations(known, 2)):
            issue('overlap', day, eid, text='Fixed time blocks overlap. This employee’s daily allocations are invalid.')
            invalid.update((eid, day, b) for b in bids)
    for eid, employee in ctx.active_employees.items():
        for day in ctx.dates:
            entry = entries.get((eid, day))
            blocked = ctx.blocked(employee, day)
            if not entry:
                issue('missing_entry', day, eid, text='Daily employee schedule is missing.')
            elif entry['code'] != 'W' and entry['code'] != (blocked or 'WO'):
                issue('status_mismatch', day, eid, text=f"Daily status {entry['code']} does not match authoritative availability {blocked or 'WO'}.")
            elif entry['code'] == 'W' and not by_employee[eid, day]:
                issue('empty_workday', day, eid, text='Working entry has no assigned process.')
        for start, days in weeks(ctx.dates).items():
            rest = 0
            for day in days:
                code = entries.get((eid, day), {}).get('code')
                blocked = ctx.blocked(employee, day)
                no_work = not by_employee[eid, day]
                rest += int(bool(no_work and ((code == 'WO' and blocked in (None, 'WO')) or (employee.absence_counts_as_rest and blocked and code == blocked))))
            if rest < min(employee.weekly_offs, len(days)):
                issue('weekly_rest', days[0], eid, text=f'Week beginning {start}: {rest} valid rest days; {min(employee.weekly_offs, len(days))} required. Leave counts only under explicit policy.')
                invalid.update((eid, d, b) for d in days for b in by_employee[eid, d])
    for eid, day, bid in seen - invalid:
        by_demand[bid, day].add(eid)
    coverage = []
    for (bid, day), required in ctx.demand.items():
        if not required:
            continue
        actual = len(by_demand[bid, day])
        shortage = max(0, required - actual)
        bp = ctx.bps[bid]
        coverage.append({'brand_process_id': bid, 'brand_id': bp.brand_id, 'process_id': bp.process_id,
            'pod_id': ctx.brands[bp.brand_id].pod_id, 'on_date': day.isoformat(), 'label': ctx.label(bid),
            'required': required, 'allocated': actual, 'shortage': shortage, 'employee_ids': sorted(by_demand[bid, day])})
        if shortage:
            affected = sorted({e for e, d, b in assignments if d == day and b == bid} | {e for e, b in ctx.allocations if b == bid and ctx.allocations[e, b].role == 'primary'})
            findings.append(Finding(f'coverage:{day}:{bid}', 'coverage', 'critical', day,
                f'{ctx.label(bid)} requires {required} employee(s); {actual} valid allocation(s), shortage {shortage}.',
                bid, affected, required, actual, shortage))
    for pref in ctx.preferences:
        for day in ctx.dates:
            if day.weekday() != pref.weekday or pref.employee_id not in ctx.active_employees or ctx.blocked(ctx.employees[pref.employee_id], day):
                continue
            code = entries.get((pref.employee_id, day), {}).get('code')
            if code and ((pref.prefer_off and code == 'W') or (not pref.prefer_off and code != 'W')):
                issue('preference', day, pref.employee_id, text='Preferred working/off pattern could not be satisfied; mandatory rules take priority.', severity='warning')
    return findings, coverage


def validate(db, roster):
    db.flush()
    ctx = Context(db, roster.year, roster.month)
    entries, assignments = saved_schedule(db, roster.id)
    findings, coverage = evaluate(ctx, entries, assignments)
    old = {c.key: c for c in db.scalars(select(m.Conflict).where(m.Conflict.roster_id == roster.id))}
    active_keys = set()
    for finding in findings:
        active_keys.add(finding.key)
        data = asdict(finding)
        if finding.key in old:
            record = old[finding.key]
            for key, value in data.items():
                setattr(record, key, value)
            record.resolved = False
        else:
            db.add(m.Conflict(roster_id=roster.id, **data))
    for key, record in old.items():
        if key not in active_keys:
            record.resolved = True
    roster.valid = bool(entries) and not any(f.severity != 'warning' for f in findings)
    if not roster.valid:
        roster.status = 'draft'
    db.flush()
    return findings, coverage
