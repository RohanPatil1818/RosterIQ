from datetime import date, timedelta
from collections import Counter, defaultdict
import pytest
from sqlalchemy import select
from app import models as m
from app.services.domain import Context, month_dates, weeks
from app.services.engine import generate
from app.services.seed import seed
from app.services.validator import evaluate, validate
from app.services.rosters import generate_roster, view
from conftest import manual, short_context


@pytest.mark.parametrize('weekdays,holiday_closed,day,holiday,expected',[
    (list(range(7)),False,date(2026,12,6),False,1),
    (list(range(7)),False,date(2026,12,25),True,1),
    (list(range(6)),False,date(2026,12,6),False,0),
    (list(range(7)),True,date(2026,12,25),True,0),
])
def test_operating_calendars(db,setup,weekdays,holiday_closed,day,holiday,expected):
    employees,bp,calendar,brand=setup(weekdays=weekdays,holiday_closed=holiday_closed)
    if holiday:
        db.add(m.Holiday(name='Test Holiday',on_date=day))
    db.flush()
    assert Context(db,2026,12).required(bp,day)==expected


def test_process_override_and_date_priority(db,setup):
    _,bp,cal,brand=setup(weekdays=list(range(6)))
    process=m.Process(name='Retention'); always=m.OperatingCalendar(name='Always',weekdays=list(range(7)))
    db.add_all([process,always]);db.flush()
    other=m.BrandProcess(brand_id=brand.id,process_id=process.id,calendar_id=always.id)
    db.add(other);db.flush()
    day=date(2026,12,6)
    assert Context(db,2026,12).required(bp,day)==0
    assert Context(db,2026,12).required(other,day)==1
    db.add_all([m.CoverageRule(brand_process_id=bp.id,weekday=6,minimum_staff=2,open_override=True),m.CoverageRule(brand_process_id=bp.id,on_date=day,minimum_staff=3,open_override=True)])
    db.flush()
    assert Context(db,2026,12).required(bp,day)==3


@pytest.mark.parametrize('kind',['L','CO'])
def test_approved_absence_prevents_assignment(db,setup,kind):
    employees,bp,*_=setup(count=1)
    day=date(2026,12,7)
    db.add(m.Leave(employee_id=employees[0].id,start_date=day,end_date=day,kind=kind));db.flush()
    ctx=short_context(db);plan=generate(ctx,2)
    assert plan.strict_status=='INFEASIBLE' and plan.diagnostic
    assert not plan.assignments
    assert plan.entries[employees[0].id,day]==kind
    findings,coverage=evaluate(ctx,{k:{'code':v,'locked':False} for k,v in plan.entries.items()},list(plan.assignments))
    assert sum(c['shortage'] for c in coverage)==1


def test_insufficient_two_person_staffing(db,setup):
    setup(count=1,required=2)
    plan=generate(short_context(db),2)
    assert plan.strict_status=='INFEASIBLE' and plan.diagnostic and len(plan.assignments)==1
    assert next(s for s in plan.details['stages'] if s['objective']=='shortage')['value']==1


def test_shared_process_absence_still_covered(db,setup):
    employees,bp,*_=setup(count=3,required=2)
    day=date(2026,12,7)
    db.add(m.Leave(employee_id=employees[0].id,start_date=day,end_date=day));db.flush()
    ctx=short_context(db);plan=generate(ctx,2)
    assert not plan.diagnostic and len(plan.assignments)==2
    assert all(e!=employees[0].id for e,_,_ in plan.assignments)


def test_rest_leave_and_mandatory_policy(db,setup):
    employees,bp,*_=setup(count=2,weekly_offs=1)
    dates=[date(2026,12,7)+timedelta(days=i) for i in range(7)]
    db.add(m.Leave(employee_id=employees[0].id,start_date=dates[0],end_date=dates[0]));db.flush()
    ctx=short_context(db,dates);plan=generate(ctx,3)
    assert plan.entries[employees[0].id,dates[0]]=='L'
    for e in employees:
        assert sum(plan.entries[e.id,d]=='WO' for d in dates)>=1
    entries={k:{'code':v,'locked':False} for k,v in plan.entries.items()}
    assert not [f for f in evaluate(ctx,entries,list(plan.assignments))[0] if f.severity!='warning']


def test_preferences_optimized_when_possible(db,setup):
    employees,bp,*_=setup(count=2)
    for allocation in db.scalars(select(m.Allocation)):
        allocation.role='primary'
    db.add(m.Preference(employee_id=employees[0].id,weekday=0,prefer_off=True,weight=10));db.flush()
    plan=generate(short_context(db),2)
    assert plan.entries[employees[0].id,date(2026,12,7)]=='WO'


def test_mandatory_coverage_overrides_preference(db,setup):
    employees,bp,*_=setup(count=1)
    db.add(m.Preference(employee_id=employees[0].id,weekday=0,prefer_off=True));db.flush()
    plan=generate(short_context(db),2)
    assert plan.entries[employees[0].id,date(2026,12,7)]=='W' and not plan.diagnostic


def test_unknown_is_not_infeasibility(db,setup):
    setup()
    plan=generate(short_context(db),timeout=0)
    assert plan.status=='UNKNOWN' and plan.strict_status=='UNKNOWN'
    assert not plan.diagnostic and not plan.entries


@pytest.mark.parametrize('year,month,length',[(2024,2,29),(2026,2,28),(2026,4,30),(2026,12,31)])
def test_month_lengths(year,month,length):
    dates=month_dates(year,month)
    assert len(dates)==length and dates[-1].day==length


def test_conservative_partial_week_boundary(db,setup):
    employees,bp,*_=setup(count=1,weekly_offs=1)
    ctx=short_context(db,[date(2026,12,1)])
    plan=generate(ctx,2)
    assert plan.diagnostic and plan.entries[employees[0].id,ctx.dates[0]]=='WO'


def test_locks_are_preserved_and_inconsistent_locks_reported(db,setup):
    employees,bp,*_=setup(count=2)
    ctx=short_context(db);day=ctx.dates[0]
    entries,assignments=manual(ctx,[(employees[1].id,day,bp.id)])
    entries[employees[1].id,day]['locked']=True
    plan=generate(ctx,2,entries,set(assignments))
    assert (employees[1].id,day,bp.id) in plan.assignments
    db.add(m.Leave(employee_id=employees[1].id,start_date=day,end_date=day));db.flush()
    failed=generate(short_context(db),2,entries,set(assignments))
    assert failed.status=='INFEASIBLE' and not failed.entries


def test_seed_distribution_repeatability_and_full_month(db):
    assert seed(db)
    assert not seed(db)
    ctx=Context(db,2026,12)
    assert len(ctx.employees)==33 and len(ctx.brands)==25 and len(ctx.pods)==3 and len(ctx.processes)==4
    assert sum(e.is_lead for e in ctx.employees.values())==3
    owners=defaultdict(set)
    for (eid,bid),a in ctx.allocations.items():
        if a.role=='primary':owners[ctx.bps[bid].brand_id].add(eid)
    assert Counter(map(len,owners.values()))=={1:20,2:2,3:3}
    roster=generate_roster(db,2026,12)
    assert roster.valid and not roster.diagnostic
    assert view(db,roster)['summary']['coverage_rate']==100
    before=db.scalars(select(m.Conflict)).all()
    validate(db,roster);validate(db,roster)
    assert len(db.scalars(select(m.Conflict)).all())==len(before)
