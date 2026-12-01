"""Factual calendar/availability calculations, shared by independent solver and validator."""
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy import select
from app import models as m


def month_dates(year: int, month: int) -> list[date]:
    return [date(year, month, d) for d in range(1, monthrange(year, month)[1] + 1)]


def weeks(dates):
    result = defaultdict(list)
    for day in dates:
        result[day - timedelta(days=day.weekday())].append(day)
    return result


class Context:
    def __init__(self, db, year, month):
        self.dates = month_dates(year, month)
        self.employees = {x.id: x for x in db.scalars(select(m.Employee))}
        self.brands = {x.id: x for x in db.scalars(select(m.Brand))}
        self.processes = {x.id: x for x in db.scalars(select(m.Process))}
        self.pods = {x.id: x for x in db.scalars(select(m.Pod))}
        self.calendars = {x.id: x for x in db.scalars(select(m.OperatingCalendar))}
        self.bps = {x.id: x for x in db.scalars(select(m.BrandProcess))}
        self.allocations = {(x.employee_id, x.brand_process_id): x for x in db.scalars(select(m.Allocation).where(m.Allocation.active.is_(True)))}
        self.rules = list(db.scalars(select(m.CoverageRule).where(m.CoverageRule.active.is_(True))))
        self.holidays = {(x.holiday_group, x.on_date) for x in db.scalars(select(m.Holiday).where(m.Holiday.active.is_(True)))}
        self.availability = {(x.employee_id, x.on_date): x for x in db.scalars(select(m.Availability).where(m.Availability.active.is_(True)))}
        self.leaves = list(db.scalars(select(m.Leave).where(m.Leave.active.is_(True), m.Leave.approved.is_(True))))
        self.preferences = list(db.scalars(select(m.Preference).where(m.Preference.active.is_(True))))
        self.active_employees = {i: e for i, e in self.employees.items() if e.active and self.pods[e.pod_id].active}
        self.demand = {(b.id, day): self.required(b, day) for b in self.bps.values() for day in self.dates}

    def required(self, bp, day):
        brand = self.brands[bp.brand_id]
        calendar = self.calendars[bp.calendar_id or brand.calendar_id]
        if not (bp.active and brand.active and self.processes[bp.process_id].active and calendar.active and self.pods[brand.pod_id].active):
            return 0
        rules = [r for r in self.rules if r.brand_process_id == bp.id]
        rule = next((r for r in rules if r.on_date == day), None)
        if rule is None:
            rule = next((r for r in rules if r.weekday == day.weekday()), None)
        open_day = day.weekday() in calendar.weekdays and not (calendar.holiday_closed and (calendar.holiday_group, day) in self.holidays)
        if rule and rule.open_override:
            open_day = True
        return (rule.minimum_staff if rule else bp.minimum_staff) if open_day else 0

    def blocked(self, employee, day):
        if employee.id not in self.active_employees:
            return 'U'
        for leave in self.leaves:
            if leave.employee_id == employee.id and leave.start_date <= day <= leave.end_date:
                return leave.kind
        if employee.holiday_off and (employee.holiday_group, day) in self.holidays:
            return 'PH'
        if day.weekday() in employee.mandatory_off_weekdays:
            return 'WO'
        override = self.availability.get((employee.id, day))
        if day.weekday() not in employee.available_weekdays or (override and (not override.available or override.capacity_minutes == 0)):
            return 'U'
        return None

    def capacity(self, employee, day):
        override = self.availability.get((employee.id, day))
        return min(employee.capacity_minutes, override.capacity_minutes) if override else employee.capacity_minutes

    def label(self, bp_id):
        bp = self.bps[bp_id]
        return f'{self.brands[bp.brand_id].name} / {self.processes[bp.process_id].name}'


def overlaps(a, b):
    return a.start_minute is not None and b.start_minute is not None and a.start_minute < b.end_minute and b.start_minute < a.end_minute


BOUNDARY_NOTE = 'Each intersecting Monday–Sunday week requires its rest quota within this month (capped by in-month days); adjacent months are not borrowed.'
