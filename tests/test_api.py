from datetime import date
from io import BytesIO
import json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from app import models as m
from app.core.database import get_db
from app.main import app,settings
from app.core import security
from app.services import copilot
from app.services.rosters import generate_roster


@pytest.fixture
def client(db,setup,monkeypatch):
    setup(count=3,weekly_offs=1)
    monkeypatch.setattr(settings,'solver_timeout_seconds',3)
    monkeypatch.setattr(settings,'admin_password','')
    monkeypatch.setattr(settings,'app_env','development')
    monkeypatch.setattr(settings,'groq_api_key','')
    security._calls.clear()
    def dependency():
        yield db
        db.flush()
    app.dependency_overrides[get_db]=dependency
    # No lifespan: fixtures own their isolated schema; no live demo data is touched.
    client=TestClient(app)
    token=client.get('/api/session').json()['data']['csrf']
    client.headers['X-CSRF-Token']=token
    yield client
    app.dependency_overrides.clear()


def make_roster(client):
    response=client.post('/api/rosters/generate',json={'year':2026,'month':12})
    assert response.status_code==201,response.text
    return response.json()['data']


def test_complete_change_backup_publish_and_export_flow(client,db):
    roster=make_roster(client);rid=roster['id']
    assert roster['valid']
    for scope,scope_id in [('company',None),('pod',1),('brand',1),('process',1),('employee',1)]:
        params={'scope':scope}
        if scope_id:params['scope_id']=scope_id
        data=client.get(f'/api/rosters/{rid}',params=params).json()['data']
        assert data['rows'] and data['coverage']
    data=client.get(f'/api/rosters/{rid}').json()['data']
    working=next((row,day) for row in data['rows'] for day in row['days'] if day['code']=='W')
    row,day=working
    result=client.post('/api/leaves',json={'employee_id':row['id'],'start_date':day['date'],'end_date':day['date'],'approved':True})
    assert result.status_code==201,result.text
    assert result.json()['impact'][0]['new_conflicts']
    roster=client.get('/api/rosters').json()['data'][0]
    assert not roster['valid']
    assert client.post(f'/api/rosters/{rid}/publish',json={'revision':roster['revision']}).status_code==409
    bid=day['assignments'][0]['id']
    candidates=client.get(f'/api/rosters/{rid}/backups',params={'brand_process_id':bid,'on_date':day['date']}).json()['data']
    assert candidates
    payload={'employee_id':candidates[0]['employee_id'],'brand_process_id':bid,'on_date':day['date'],'revision':roster['revision']}
    before=client.get(f'/api/rosters/{rid}').json()['data']
    assert client.post(f'/api/rosters/{rid}/simulate',json=payload).json()['data']['safe']
    assert client.get(f'/api/rosters/{rid}').json()['data']==before
    applied=client.post(f'/api/rosters/{rid}/backup',json=payload)
    assert applied.status_code==200,applied.text
    roster=client.get('/api/rosters').json()['data'][0]
    assert roster['valid']
    assert client.post(f'/api/rosters/{rid}/publish',json={'revision':roster['revision']}).status_code==200
    assert client.get(f'/api/rosters/{rid}/history').json()['data']
    csv=client.get(f'/api/rosters/{rid}/export?format=csv')
    assert csv.status_code==200 and b'Employee' in csv.content
    xlsx=client.get(f'/api/rosters/{rid}/export?format=xlsx')
    wb=load_workbook(BytesIO(xlsx.content))
    assert wb.sheetnames==['Employee roster','Process coverage']


def test_manual_invalid_assignment_revision_and_validation(client,db):
    r=make_roster(client)
    data=client.get(f"/api/rosters/{r['id']}").json()['data']
    row,day=next((row,day) for row in data['rows'] for day in row['days'] if day['code']=='W')
    edited=client.post(f"/api/rosters/{r['id']}/edit",json={'employee_id':row['id'],'on_date':day['date'],'code':'WO','brand_process_ids':[],'revision':r['revision'],'locked':True})
    assert edited.status_code==200 and not edited.json()['data']['valid']
    assert client.post(f"/api/rosters/{r['id']}/repair",json={'revision':r['revision']}).status_code==409
    validate=client.post(f"/api/rosters/{r['id']}/validate")
    assert validate.status_code==200 and not validate.json()['valid']


def test_minimum_staffing_change_and_master_crud(client,db):
    r=make_roster(client)
    bp=client.get('/api/brand-processes').json()['data'][0]
    payload={k:v for k,v in bp.items() if k not in ['id','created_at','updated_at']}
    payload['minimum_staff']=4
    changed=client.put(f"/api/brand-processes/{bp['id']}",json=payload)
    assert changed.status_code==200 and changed.json()['impact'][0]['new_conflicts']
    created=client.post('/api/processes',json={'name':'New Process'})
    assert created.status_code==201
    pid=created.json()['data']['id']
    assert client.put(f'/api/processes/{pid}',json={'name':'Renamed Process'}).status_code==200
    assert client.delete(f'/api/processes/{pid}').json()['data']['active'] is False


def test_invalid_backup_and_unknown_preserve_schedule(client,db,monkeypatch):
    r=make_roster(client)
    before=client.get(f"/api/rosters/{r['id']}").json()
    payload={'employee_id':999,'brand_process_id':1,'on_date':'2026-12-01','revision':r['revision']}
    assert client.post(f"/api/rosters/{r['id']}/backup",json=payload).status_code==422
    monkeypatch.setattr(settings,'solver_timeout_seconds',0)
    failed=client.post(f"/api/rosters/{r['id']}/repair",json={'revision':r['revision']})
    assert failed.status_code==409 and failed.json()['detail']['solver_status']=='UNKNOWN'
    assert client.get(f"/api/rosters/{r['id']}").json()==before


def test_targeted_repair_preserves_other_dates(client,db):
    r=make_roster(client);rid=r['id']
    before=client.get(f'/api/rosters/{rid}').json()['data']
    response=client.post(f'/api/rosters/{rid}/repair',json={'revision':r['revision'],'dates':['2026-12-10']})
    assert response.status_code==200,response.text
    after=client.get(f'/api/rosters/{rid}').json()['data']
    assert [[d for d in row['days'] if d['date']!='2026-12-10'] for row in before['rows']]==[[d for d in row['days'] if d['date']!='2026-12-10'] for row in after['rows']]


def test_core_and_copilot_without_key_and_failure(client,db,monkeypatch):
    r=make_roster(client)
    payload={'roster_id':r['id'],'question':'Why can this roster be published?'}
    result=client.post('/api/copilot',json=payload)
    assert result.status_code==200 and result.json()['data']['mode']=='deterministic'
    monkeypatch.setattr(settings,'groq_api_key','test-not-a-real-key')
    def unavailable(*args,**kwargs):raise TimeoutError('simulated API timeout')
    monkeypatch.setattr(copilot,'Groq',unavailable)
    response=client.post('/api/copilot',json=payload)
    assert response.status_code==200 and 'unavailable' in response.json()['data']['notice']


@pytest.mark.parametrize('content,mode', [
    ('{"fact_ids":[1,0,1],"answer":"Invented employee and 999999 slots"}', 'groq'),
    ('{"fact_ids":[999999]}', 'deterministic'),
    ('not valid JSON', 'deterministic'),
])
def test_copilot_renders_only_validated_facts(client, monkeypatch, content, mode):
    roster = make_roster(client)
    captured = {}
    def create(**kwargs):
        captured.update(json.loads(kwargs['messages'][1]['content']))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])
    monkeypatch.setattr(settings, 'groq_api_key', 'test-not-a-real-key')
    monkeypatch.setattr(copilot, 'Groq', lambda **kwargs: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    response = client.post('/api/copilot', json={'roster_id':roster['id'], 'question':'Can this roster be published?'})
    assert response.status_code == 200
    result = response.json()['data']
    assert result['mode'] == mode and result['read_only']
    assert 'Invented employee' not in result['answer']
    if mode == 'groq':
        assert result['answer'] == '\n\n'.join(captured['facts'][str(i)] for i in [1,0])
    else:
        assert 'unavailable' in result['notice'] and result['answer']


def test_security_csrf_auth_origin_and_validation(client,monkeypatch):
    client.headers.pop('X-CSRF-Token')
    assert client.post('/api/processes',json={'name':'No csrf'}).status_code==403
    token=client.get('/api/session').json()['data']['csrf'];client.headers['X-CSRF-Token']=token
    monkeypatch.setattr(settings,'admin_password','local-test-password-only')
    monkeypatch.setattr(settings,'app_env','production')
    assert client.post('/api/processes',json={'name':'No auth'}).status_code==401
    response=client.post('/api/login',json={'password':'local-test-password-only'})
    assert response.status_code==200
    client.headers['X-CSRF-Token']=response.json()['data']['csrf']
    assert client.post('/api/processes',json={'name':'Allowed'}).status_code==201
    assert client.post('/api/processes',json={'name':'Wrong origin'},headers={'Origin':'https://evil.invalid'}).status_code==403
    assert client.post('/api/rosters/generate',json={'year':2026,'month':13}).status_code==422
    assert client.post('/api/brand-processes',json={'brand_id':1,'process_id':1,'start_minute':100}).status_code==422


def test_web_pages_and_schema(client):
    for path in ['/','/employees','/brands','/pods','/allocations','/calendars','/leaves','/roster','/conflicts','/copilot','/settings','/docs','/openapi.json']:
        response=client.get(path)
        assert response.status_code==200,(path,response.text)
    schema=client.get('/openapi.json').json()
    assert 'requestBody' in schema['paths']['/api/employees']['post']
