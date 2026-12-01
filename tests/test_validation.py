from datetime import date,timedelta
import pytest
from sqlalchemy import select
from app import models as m
from app.services.engine import generate
from app.services.validator import evaluate
from conftest import manual,short_context


@pytest.mark.parametrize('violation',['ineligible','capacity','leave','comp_off','unavailable','closed_process','duplicate','holiday','mandatory_off'])
def test_independent_validator_rejects_invalid_manual_schedule(db,setup,violation):
    employees,bp,cal,brand=setup(count=1)
    e=employees[0];day=date(2026,12,7)
    if violation=='ineligible':db.scalar(select(m.Allocation)).active=False
    if violation=='capacity':e.capacity_minutes=60
    if violation in ('leave','comp_off'):db.add(m.Leave(employee_id=e.id,start_date=day,end_date=day,kind='L' if violation=='leave' else 'CO'))
    if violation=='unavailable':db.add(m.Availability(employee_id=e.id,on_date=day,available=False))
    if violation=='closed_process':cal.weekdays=[1,2,3,4,5,6]
    if violation=='holiday':
        e.holiday_off=True;db.add(m.Holiday(name='Employee holiday',on_date=day))
    if violation=='mandatory_off':e.mandatory_off_weekdays=[0]
    db.flush();ctx=short_context(db)
    assignments=[(e.id,day,bp.id)]*(2 if violation=='duplicate' else 1)
    entries,assignments=manual(ctx,assignments)
    findings,coverage=evaluate(ctx,entries,assignments)
    assert violation in {f.kind for f in findings}
    assert all(c['allocated']==0 for c in coverage)


def test_cross_brand_capacity_and_incompatible_blocks(db,setup):
    employees,bp,cal,brand=setup(count=1)
    other_brand=m.Brand(name='Second brand',pod_id=brand.pod_id,calendar_id=cal.id)
    db.add(other_brand);db.flush()
    other=m.BrandProcess(brand_id=other_brand.id,process_id=bp.process_id,workload_minutes=120,start_minute=600,end_minute=720)
    bp.start_minute=540;bp.end_minute=660
    db.add(other);db.flush()
    db.add(m.Allocation(employee_id=employees[0].id,brand_process_id=other.id));db.flush()
    ctx=short_context(db);day=ctx.dates[0]
    entries,assignments=manual(ctx,[(employees[0].id,day,b.id) for b in [bp,other]])
    findings,coverage=evaluate(ctx,entries,assignments)
    assert 'overlap' in {f.kind for f in findings}
    assert sum(c['shortage'] for c in coverage)==2
    plan=generate(ctx,2)
    assert plan.diagnostic and len(plan.assignments)==1
    other.start_minute=660;other.end_minute=780;db.flush()
    plan=generate(short_context(db),2)
    assert not plan.diagnostic and len(plan.assignments)==2


def test_leave_not_silently_counted_as_weekly_rest(db,setup):
    employees,bp,*_=setup(count=1,weekly_offs=1)
    dates=[date(2026,12,7)+timedelta(days=i) for i in range(7)]
    db.add(m.Leave(employee_id=employees[0].id,start_date=dates[0],end_date=dates[0]));db.flush()
    ctx=short_context(db,dates)
    entries,assignments=manual(ctx,[(employees[0].id,d,bp.id) for d in dates[1:]])
    findings,_=evaluate(ctx,entries,assignments)
    assert 'weekly_rest' in {f.kind for f in findings}
    employees[0].absence_counts_as_rest=True;db.flush()
    assert 'weekly_rest' not in {f.kind for f in evaluate(short_context(db,dates),entries,assignments)[0]}


def test_invalid_status_does_not_count_as_rest(db,setup):
    employees,bp,*_=setup(count=1,weekly_offs=1)
    employees[0].absence_counts_as_rest=True
    db.flush();ctx=short_context(db);entries,assignments=manual(ctx)
    entries[employees[0].id,ctx.dates[0]]['code']='L'
    kinds={f.kind for f in evaluate(ctx,entries,assignments)[0]}
    assert 'status_mismatch' in kinds and 'weekly_rest' in kinds
