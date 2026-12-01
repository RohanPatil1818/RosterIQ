from datetime import date
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.core.database import Base
from app import models as m
from app.services.domain import Context


@pytest.fixture
def db():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    @event.listens_for(engine, 'connect')
    def fk(connection, record):
        connection.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, expire_on_commit=False)() as session:
        yield session
    engine.dispose()


@pytest.fixture
def setup(db):
    def make(count=3, required=1, weekly_offs=0, weekdays=None, holiday_closed=False):
        pod = m.Pod(name='Test Pod')
        calendar = m.OperatingCalendar(name='Test Calendar', weekdays=weekdays if weekdays is not None else list(range(7)), holiday_closed=holiday_closed)
        process = m.Process(name='Support')
        db.add_all([pod, calendar, process, m.SystemState(id=1, seeded=True)])
        db.flush()
        brand = m.Brand(name='Test Brand', pod_id=pod.id, calendar_id=calendar.id)
        db.add(brand)
        db.flush()
        bp = m.BrandProcess(brand_id=brand.id, process_id=process.id, minimum_staff=required, workload_minutes=120)
        db.add(bp)
        db.flush()
        employees = []
        for i in range(count):
            e = m.Employee(name=f'Employee {i}', code=f'T{i}', pod_id=pod.id, weekly_offs=weekly_offs)
            db.add(e)
            db.flush()
            employees.append(e)
            db.add(m.Allocation(employee_id=e.id, brand_process_id=bp.id, role='primary' if i == 0 else 'backup'))
        db.flush()
        return employees, bp, calendar, brand
    return make


def short_context(db, dates=None):
    ctx = Context(db, 2026, 12)
    ctx.dates = dates or [date(2026, 12, 7)]
    ctx.demand = {(bid, d): ctx.required(bp, d) for bid, bp in ctx.bps.items() for d in ctx.dates}
    return ctx


def manual(ctx, assignments=()):
    entries = {(eid, d): {'code': ctx.blocked(e, d) or 'WO', 'locked': False} for eid, e in ctx.active_employees.items() for d in ctx.dates}
    for eid, d, bid in assignments:
        entries[eid, d] = {'code': 'W', 'locked': False}
    return entries, list(assignments)
