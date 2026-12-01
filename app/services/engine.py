"""Sparse CP-SAT scheduler. No database writes and no LLM dependency."""
from collections import defaultdict
from dataclasses import dataclass, field
from time import monotonic
from ortools.sat.python import cp_model
from app.services.domain import overlaps, weeks


@dataclass
class Plan:
    status: str
    strict_status: str
    diagnostic: bool = False
    entries: dict = field(default_factory=dict)
    assignments: set = field(default_factory=set)
    runtime: float = 0
    details: dict = field(default_factory=dict)


def generate(ctx, timeout=30, existing_entries=None, existing_assignments=None, repair_dates=None):
    started = monotonic()
    existing_entries = existing_entries or {}
    existing_assignments = existing_assignments or set()
    locks = {k: v for k, v in existing_entries.items() if v['locked'] or (repair_dates and k[1] not in repair_dates)}
    if any(eid not in ctx.active_employees or day not in ctx.dates for eid, day in locks):
        return Plan(status='INFEASIBLE', strict_status='INFEASIBLE', details={'message': 'A locked entry refers to an inactive employee or out-of-month date. Unlock it explicitly before regeneration.'})

    def build(diagnostic):
        model = cp_model.CpModel()
        x, work, rest = {}, {}, {}
        by_day, by_demand = defaultdict(list), defaultdict(list)
        for (eid, bid), allocation in ctx.allocations.items():
            employee = ctx.active_employees.get(eid)
            if employee is None:
                continue
            for day in ctx.dates:
                if ctx.demand.get((bid, day), 0) > 0 and not ctx.blocked(employee, day):
                    var = model.new_bool_var(f'x_{eid}_{day}_{bid}')
                    x[eid, day, bid] = var
                    by_day[eid, day].append((bid, var))
                    by_demand[bid, day].append(var)
        preferences, backups, changes = [], [], []
        loads, off_counts, sunday_counts = [], [], []
        for eid, employee in ctx.active_employees.items():
            employee_load, employee_rest, sunday_work = [], [], []
            for day in ctx.dates:
                assigned = by_day[eid, day]
                w = model.new_bool_var(f'work_{eid}_{day}')
                off = model.new_bool_var(f'rest_{eid}_{day}')
                work[eid, day], rest[eid, day] = w, off
                if assigned:
                    model.add_max_equality(w, [v for _, v in assigned])
                else:
                    model.add(w == 0)
                blocked = ctx.blocked(employee, day)
                if blocked:
                    model.add(w == 0)
                    model.add(off == int(blocked == 'WO' or employee.absence_counts_as_rest))
                else:
                    model.add(off + w == 1)
                load = sum(ctx.bps[bid].workload_minutes * var for bid, var in assigned)
                model.add(load <= ctx.capacity(employee, day))
                for index, (bid, var) in enumerate(assigned):
                    for bid2, var2 in assigned[index + 1:]:
                        if overlaps(ctx.bps[bid], ctx.bps[bid2]):
                            model.add(var + var2 <= 1)
                if (eid, day) in locks:
                    lock = locks[eid, day]
                    expected = {b for e, d, b in existing_assignments if e == eid and d == day}
                    actual_code = blocked or ('W' if expected else 'WO')
                    if lock['code'] != actual_code or any((eid, day, b) not in x for b in expected):
                        model.add(False)
                    for bid, var in assigned:
                        model.add(var == int(bid in expected))
                if (eid, day) in existing_entries:
                    changes.append(1 - w if existing_entries[eid, day]['code'] == 'W' else w)
                employee_load.append(load)
                employee_rest.append(off)
                if day.weekday() == 6:
                    sunday_work.append(w)
            for days in weeks(ctx.dates).values():
                model.add(sum(rest[eid, d] for d in days) >= min(employee.weekly_offs, len(days)))
            monthly_load = model.new_int_var(0, 1440 * len(ctx.dates), f'load_{eid}')
            model.add(monthly_load == sum(employee_load))
            loads.append(monthly_load)
            off_counts.append(sum(employee_rest))
            sunday_counts.append(sum(sunday_work))
        for pref in ctx.preferences:
            for day in ctx.dates:
                if day.weekday() == pref.weekday and (pref.employee_id, day) in work and not ctx.blocked(ctx.employees[pref.employee_id], day):
                    w = work[pref.employee_id, day]
                    preferences.append(pref.weight * (w if pref.prefer_off else 1 - w))
        for key, var in x.items():
            eid, _, bid = key
            if ctx.allocations[eid, bid].role == 'backup':
                backups.append(var)
            if existing_entries:
                changes.append(1 - var if key in existing_assignments else var)
        shortage = []
        for (bid, day), required in ctx.demand.items():
            if required:
                actual = sum(by_demand[bid, day])
                if diagnostic:
                    short = model.new_int_var(0, required, f'short_{bid}_{day}')
                    model.add(actual + short == required)
                    shortage.append(short)
                else:
                    model.add(actual == required)
        fairness = []
        for index, (values, bound) in enumerate(((loads, 1440 * len(ctx.dates)), (off_counts, len(ctx.dates)), (sunday_counts, len(ctx.dates)))):
            if values:
                maximum = model.new_int_var(0, bound, f'max_{index}')
                minimum = model.new_int_var(0, bound, f'min_{index}')
                model.add_max_equality(maximum, values)
                model.add_min_equality(minimum, values)
                fairness.append(maximum - minimum)
        objectives = []
        if diagnostic:
            objectives.append(('shortage', sum(shortage)))
        if existing_entries:
            objectives.append(('changes', sum(changes)))
        objectives += [('backups', sum(backups)), ('preferences', sum(preferences)), ('fairness', sum(fairness))]
        return model, x, work, objectives

    def solve(model, seconds):
        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = max(0, seconds)
        solver.parameters.num_search_workers = 1
        solver.parameters.random_seed = 42
        status = solver.solve(model)
        return solver, solver.status_name(status)

    model, x, work, objectives = build(False)
    solver, strict = solve(model, max(0, timeout - (monotonic() - started)) / 2)
    diagnostic = strict == 'INFEASIBLE'
    stages = []
    if diagnostic:
        model, x, work, objectives = build(True)
        # Keep all employee-safety and manual-lock constraints in diagnostic mode.
        first_name, first_expression = objectives.pop(0)
        model.minimize(first_expression)
        solver, status = solve(model, max(0, timeout - (monotonic() - started)) * .65)
        stages.append({'objective': first_name, 'status': status})
        if status in ('OPTIMAL', 'FEASIBLE'):
            stages[-1]['value'] = int(solver.value(first_expression))
            if status == 'OPTIMAL':
                model.add(first_expression == solver.value(first_expression))
            else:
                objectives = []  # Never trade shortages for lower-priority preferences.
    else:
        status = strict
    plan = Plan(status=status, strict_status=strict, diagnostic=diagnostic)
    if status not in ('OPTIMAL', 'FEASIBLE'):
        plan.runtime = monotonic() - started
        plan.details = {'stages': stages, 'message': 'No incumbent. UNKNOWN is not proof of infeasibility. Check locks if both strict and diagnostic models are infeasible.'}
        return plan

    def capture(current):
        plan.assignments = {key for key, var in x.items() if current.value(var)}
        plan.entries = {(eid, day): ctx.blocked(e, day) or ('W' if current.value(work[eid, day]) else 'WO') for eid, e in ctx.active_employees.items() for day in ctx.dates}

    capture(solver)
    for index, (name, expression) in enumerate(objectives):
        remaining = timeout - (monotonic() - started)
        if remaining <= .01:
            plan.status = 'FEASIBLE'
            break
        model.minimize(expression)
        current, stage_status = solve(model, remaining / (len(objectives) - index))
        stage = {'objective': name, 'status': stage_status}
        stages.append(stage)
        if stage_status in ('OPTIMAL', 'FEASIBLE'):
            capture(current)
            stage['value'] = int(current.value(expression))
            plan.status = stage_status
            if stage_status == 'OPTIMAL':
                model.add(expression == current.value(expression))
            else:
                break
        else:
            plan.status = 'FEASIBLE'  # Retain the previously verified incumbent.
            break
    plan.runtime = monotonic() - started
    plan.details = {'stages': stages, 'variables': len(x), 'locks': len(locks), 'optimization': 'Lexicographic; freeze a level only when optimal. Stop refinement on timeout.'}
    return plan
