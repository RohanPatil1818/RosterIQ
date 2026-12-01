from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
import logging
import secrets
import time
from threading import Lock
from typing import Literal
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, create_model
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from app import models as m
from app.core.config import get_settings
from app.core.database import SessionLocal, engine, get_db
from app.core.logging import configure_logging
from app.core.security import csrf, manager, rate_limit, require_write
from app.schemas import ApiResponse, RecordOutput, RosterOutput, BackupInput, CopilotInput, EditInput, GenerateInput, RepairInput, SCHEMAS
from app.services import backups, copilot, rosters
from app.services.domain import Context
from app.services.exports import export_roster
from app.services.seed import seed
from app.services.validator import evaluate, saved_schedule, validate

settings = get_settings()
configure_logging()
log = logging.getLogger('rosteriq')
generation_lock = Lock()
ROOT = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app):
    with SessionLocal.begin() as db:
        if settings.auto_seed:
            seed(db)
        elif db.get(m.SystemState, 1) is None:
            db.add(m.SystemState(id=1, seeded=False))
    yield


app = FastAPI(title='RosterIQ', version='1.0.0', lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts.split(','))
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, https_only=settings.cookie_secure, same_site='lax', max_age=3600)
app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')
templates = Jinja2Templates(directory=ROOT / 'templates')


@app.middleware('http')
async def security_headers(request, call_next):
    started = time.monotonic()
    response = await call_next(request)
    log.info('request', extra={'route': request.url.path, 'status': response.status_code, 'duration_ms': round((time.monotonic() - started) * 1000, 1)})
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['X-Frame-Options'] = 'DENY'
    if not request.url.path.startswith(('/docs', '/redoc')):
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    if request.url.path.startswith('/api'):
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.exception_handler(IntegrityError)
async def integrity_error(request, exc):
    return JSONResponse(status_code=409, content={'detail': 'This change violates a unique, reference or data constraint. Existing records were preserved.'})


@app.exception_handler(Exception)
async def unexpected_error(request, exc):
    # Deliberately exclude exception text, request bodies, query strings and secrets.
    log.error('request_failed', extra={'route': request.url.path, 'error_type': type(exc).__name__})
    return JSONResponse(status_code=500, content={'detail': 'An unexpected error occurred. No partial change was committed. Please retry or check the server logs.'})


@app.get('/health')
def health(db=Depends(get_db)):
    db.execute(text('SELECT 1'))
    return {'status': 'ok', 'database': engine.dialect.name}


@app.get('/api/session')
def session(request: Request):
    request.session.setdefault('csrf', secrets.token_urlsafe(32))
    return {'data': {'csrf': request.session['csrf'], 'manager': manager(request), 'environment': settings.app_env, 'ai_configured': bool(settings.groq_api_key)}}


class Login(BaseModel):
    password: str = Field(max_length=200)


@app.post('/api/login')
def login(request: Request, payload: Login):
    csrf(request)
    rate_limit(request, 'login', 5, 300)
    if not settings.admin_password or not secrets.compare_digest(settings.admin_password, payload.password):
        raise HTTPException(401, 'Invalid manager credentials')
    request.session.clear()
    request.session.update(manager=True, csrf=secrets.token_urlsafe(32))
    return {'data': {'manager': True, 'csrf': request.session['csrf']}}


@app.post('/api/logout', dependencies=[Depends(require_write)])
def logout(request: Request):
    request.session.clear()
    return {'data': {'logged_out': True}}


@app.get('/api/catalog')
def catalog(db=Depends(get_db)):
    result = {key: [rosters.serialize(x) for x in db.scalars(select(model).order_by(model.id))] for key, model in m.MASTER_MODELS.items()}
    ctx = Context(db, 2026, 12)
    for bp in result['brand-processes']:
        bp['label'] = ctx.label(bp['id'])
    return {'data': result}


@app.get('/api/schemas/{entity}')
def entity_schema(entity: str):
    if entity not in SCHEMAS:
        raise HTTPException(404, 'Unknown entity')
    return {'data': SCHEMAS[entity].model_json_schema()}


def register_master(entity, model, schema):
    output = create_model(model.__name__ + 'Output', __base__=(schema, RecordOutput))
    def listing(db=Depends(get_db)):
        return {'data': [rosters.serialize(x) for x in db.scalars(select(model).order_by(model.id))]}

    def save(payload: schema, record_id=None, db=None):
        rosters.coordinate(db)
        record = db.get(model, record_id) if record_id else model()
        if record_id and not record:
            raise HTTPException(404, 'Record not found')
        if model is m.Employee and payload.is_lead and payload.active:
            other = db.scalar(select(m.Employee.id).where(m.Employee.pod_id == payload.pod_id, m.Employee.is_lead.is_(True), m.Employee.active.is_(True), m.Employee.id != (record_id or 0)))
            if other:
                raise HTTPException(422, 'This pod already has an active lead. Update that employee first.')
        before = jsonable_encoder(rosters.serialize(record)) if record_id else None
        for key, value in payload.model_dump().items():
            setattr(record, key, value)
        db.add(record)
        db.flush()
        impact = rosters.revalidate_changes(db, f'{entity}.update' if record_id else f'{entity}.create', {'id': record.id, 'before': before, 'after': payload.model_dump(mode='json')})
        return {'data': rosters.serialize(record), 'impact': impact}

    def create(payload, db=Depends(get_db)):
        return save(payload, db=db)
    create.__annotations__['payload'] = schema

    def update(record_id: int, payload, db=Depends(get_db)):
        return save(payload, record_id, db)
    update.__annotations__['payload'] = schema

    def deactivate(record_id: int, db=Depends(get_db)):
        rosters.coordinate(db)
        record = db.get(model, record_id)
        if not record:
            raise HTTPException(404, 'Record not found')
        record.active = False
        db.flush()
        return {'data': rosters.serialize(record), 'impact': rosters.revalidate_changes(db, f'{entity}.deactivate', {'id': record_id})}

    app.add_api_route(f'/api/{entity}', listing, methods=['GET'], response_model=ApiResponse[list[output]], response_model_exclude_none=True, tags=[entity], name=f'list_{entity}')
    app.add_api_route(f'/api/{entity}', create, methods=['POST'], status_code=201, response_model=ApiResponse[output], response_model_exclude_none=True, dependencies=[Depends(require_write)], tags=[entity], name=f'create_{entity}')
    app.add_api_route(f'/api/{entity}/{{record_id}}', update, methods=['PUT'], response_model=ApiResponse[output], response_model_exclude_none=True, dependencies=[Depends(require_write)], tags=[entity], name=f'update_{entity}')
    app.add_api_route(f'/api/{entity}/{{record_id}}', deactivate, methods=['DELETE'], response_model=ApiResponse[output], response_model_exclude_none=True, dependencies=[Depends(require_write)], tags=[entity], name=f'deactivate_{entity}')


for entity, model in m.MASTER_MODELS.items():
    register_master(entity, model, SCHEMAS[entity])


@app.get('/api/rosters', response_model=ApiResponse[list[RosterOutput]], response_model_exclude_none=True)
def roster_list(db=Depends(get_db)):
    return {'data': [rosters.serialize(x) for x in db.scalars(select(m.Roster).order_by(m.Roster.id.desc()))]}


@app.post('/api/rosters/generate', dependencies=[Depends(require_write)], status_code=201, response_model=ApiResponse[RosterOutput], response_model_exclude_none=True)
def roster_generate(payload: GenerateInput, request: Request, db=Depends(get_db)):
    rate_limit(request, 'solver', 4)
    if not generation_lock.acquire(blocking=False):
        raise HTTPException(429, 'A roster generation is already running')
    try:
        rosters.coordinate(db)
        return {'data': rosters.serialize(rosters.generate_roster(db, payload.year, payload.month, payload.name))}
    finally:
        generation_lock.release()


@app.get('/api/rosters/{roster_id}')
def roster_view(roster_id: int, scope: Literal['company', 'pod', 'brand', 'process', 'employee'] = 'company', scope_id: int | None = None, search: str = Query(default='', max_length=100), db=Depends(get_db)):
    return {'data': rosters.view(db, rosters.get_roster(db, roster_id), scope, scope_id, search)}


@app.post('/api/rosters/{roster_id}/validate', dependencies=[Depends(require_write)])
def roster_validate(roster_id: int, db=Depends(get_db)):
    rosters.coordinate(db)
    roster = rosters.get_roster(db, roster_id)
    findings, coverage = validate(db, roster)
    return {'data': rosters.summarize(findings, coverage), 'valid': roster.valid}


@app.post('/api/rosters/{roster_id}/edit', dependencies=[Depends(require_write)])
def roster_edit(roster_id: int, payload: EditInput, db=Depends(get_db)):
    rosters.coordinate(db)
    roster = rosters.get_roster(db, roster_id, payload.revision)
    findings = rosters.edit_entry(db, roster, payload)
    return {'data': rosters.serialize(roster), 'mandatory_conflicts': sum(f.severity != 'warning' for f in findings)}


@app.post('/api/rosters/{roster_id}/repair', dependencies=[Depends(require_write)])
def roster_repair(roster_id: int, payload: RepairInput, request: Request, db=Depends(get_db)):
    rate_limit(request, 'solver', 4)
    if not generation_lock.acquire(blocking=False):
        raise HTTPException(429, 'A roster generation is already running')
    try:
        rosters.coordinate(db)
        roster = rosters.get_roster(db, roster_id, payload.revision)
        if any(d.year != roster.year or d.month != roster.month for d in payload.dates):
            raise HTTPException(422, 'Repair dates must belong to this roster month')
        roster = rosters.generate_roster(db, roster.year, roster.month, roster=roster, repair_dates=set(payload.dates) or None)
        return {'data': rosters.serialize(roster)}
    finally:
        generation_lock.release()


@app.post('/api/rosters/{roster_id}/publish', dependencies=[Depends(require_write)])
def roster_publish(roster_id: int, payload: RepairInput, db=Depends(get_db)):
    rosters.coordinate(db)
    roster = rosters.get_roster(db, roster_id, payload.revision)
    validate(db, roster)
    if not roster.valid:
        raise HTTPException(409, 'Publication blocked: resolve all mandatory conflicts first')
    roster.status = 'published'
    roster.revision += 1
    rosters.history(db, roster, 'publish', {'revision': roster.revision})
    return {'data': rosters.serialize(roster)}


@app.get('/api/rosters/{roster_id}/history')
def roster_history(roster_id: int, db=Depends(get_db)):
    rosters.get_roster(db, roster_id)
    return {'data': [rosters.serialize(x) for x in db.scalars(select(m.ChangeHistory).where(m.ChangeHistory.roster_id == roster_id).order_by(m.ChangeHistory.id.desc()))]}


@app.get('/api/rosters/{roster_id}/export')
def roster_export(roster_id: int, format: Literal['csv', 'xlsx'] = 'csv', db=Depends(get_db)):
    data = rosters.view(db, rosters.get_roster(db, roster_id))
    content, media_type = export_roster(data, format)
    return Response(content=content, media_type=media_type, headers={'Content-Disposition': f'attachment; filename="rosteriq-{roster_id}.{format}"'})


@app.get('/api/conflicts')
def conflicts(roster_id: int, severity: str = '', resolved: bool = False, db=Depends(get_db)):
    roster = rosters.get_roster(db, roster_id)
    ctx = Context(db, roster.year, roster.month)
    query = select(m.Conflict).where(m.Conflict.roster_id == roster_id, m.Conflict.resolved == resolved)
    if severity:
        query = query.where(m.Conflict.severity == severity)
    return {'data': [{**rosters.serialize(c), 'label': ctx.label(c.brand_process_id) if c.brand_process_id else 'Employee schedule', 'employees': [ctx.employees[e].name for e in c.employee_ids if e in ctx.employees]} for c in db.scalars(query.order_by(m.Conflict.on_date, m.Conflict.id))]}


@app.get('/api/rosters/{roster_id}/backups')
def backup_candidates(roster_id: int, brand_process_id: int, on_date: date, request: Request, db=Depends(get_db)):
    rate_limit(request, 'recommend', 20)
    return {'data': backups.recommend(db, rosters.get_roster(db, roster_id), brand_process_id, on_date)}


@app.post('/api/rosters/{roster_id}/simulate', dependencies=[Depends(require_write)])
def backup_simulate(roster_id: int, payload: BackupInput, db=Depends(get_db)):
    roster = rosters.get_roster(db, roster_id, payload.revision)
    result = backups.simulate(db, roster, payload.employee_id, payload.brand_process_id, payload.on_date)
    return {'data': {k: v for k, v in result.items() if not k.startswith('_')}}


@app.post('/api/rosters/{roster_id}/backup', dependencies=[Depends(require_write)])
def backup_apply(roster_id: int, payload: BackupInput, db=Depends(get_db)):
    rosters.coordinate(db)
    return {'data': backups.apply_backup(db, rosters.get_roster(db, roster_id, payload.revision), payload)}


@app.post('/api/copilot', dependencies=[Depends(require_write)])
def ask_copilot(payload: CopilotInput, request: Request, db=Depends(get_db)):
    rate_limit(request, 'copilot', 10)
    return {'data': copilot.answer(db, rosters.get_roster(db, payload.roster_id), payload.question)}


@app.get('/api/dashboard')
def dashboard(roster_id: int | None = None, db=Depends(get_db)):
    roster = rosters.get_roster(db, roster_id) if roster_id else db.scalar(select(m.Roster).order_by(m.Roster.id.desc()).limit(1))
    counts = {name: db.scalar(select(func.count()).select_from(model).where(model.active.is_(True))) for name, model in [('employees', m.Employee), ('brands', m.Brand), ('pods', m.Pod), ('processes', m.Process)]}
    if not roster:
        return {'data': {'counts': counts, 'roster': None}}
    data = rosters.view(db, roster)
    grouped = {}
    for field in ('pod_id', 'brand_id', 'on_date'):
        groups = {}
        for c in data['coverage']:
            group = groups.setdefault(str(c[field]), {'required': 0, 'fulfilled': 0, 'shortage': 0})
            group['required'] += c['required']
            group['fulfilled'] += min(c['required'], c['allocated'])
            group['shortage'] += c['shortage']
        grouped[field] = groups
    statuses = {code: sum(d['code'] == code for row in data['rows'] for d in row['days']) for code in ('W', 'WO', 'L', 'CO', 'PH', 'U')}
    return {'data': {'counts': counts, 'roster': rosters.serialize(roster), 'summary': data['summary'], 'statuses': statuses, 'groups': grouped}}


PAGES = {'dashboard': 'Operations overview', 'employees': 'People & capacity', 'brands': 'Brands & processes', 'pods': 'Operational pods', 'allocations': 'Resource allocations', 'calendars': 'Calendars & rules', 'leaves': 'Leave & availability', 'roster': 'Monthly roster', 'conflicts': 'Conflict center', 'copilot': 'Roster Copilot', 'settings': 'Settings & system'}


@app.get('/')
@app.get('/{page}')
def web_page(request: Request, page: str = 'dashboard'):
    if page not in PAGES:
        raise HTTPException(404, 'Page not found')
    request.session.setdefault('csrf', secrets.token_urlsafe(32))
    return templates.TemplateResponse(request=request, name='page.html', context={'page': page, 'title': PAGES[page], 'pages': PAGES, 'manager': manager(request), 'environment': settings.app_env})
