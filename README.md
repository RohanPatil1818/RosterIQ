# RosterIQ

**AI-Assisted Workforce Scheduling & Conflict Resolution System**

RosterIQ helps an operations manager plan a monthly workforce across D2C brands, operational processes and pods. It allocates finite employee capacity, respects leave and weekly rest, and exposes process-level coverage gaps before publication.

**Local implementation:** functional FastAPI/PostgreSQL application, tested with fictional sample data.

Source repository: [RohanPatil1818/RosterIQ](https://github.com/RohanPatil1818/RosterIQ). Source publication was verified on 1 December 2026. The existing Apache 2.0 license and repository history are preserved.

## What it does

- Seeds 33 operational employees, three working pod leads, 25 brands and four process types. Twenty brands have one primary owner, two have two owners and three have three owners.
- Maintains employees, pods, brands, processes, calendars, staffing rules, primary/backup eligibility, leave, comp-off, holidays and preferences through browser forms and typed APIs.
- Generates monthly rosters with OR-Tools CP-SAT. Availability, capacity, overlapping fixed blocks, weekly rest and manual locks remain hard constraints.
- Tries full coverage first; only proven infeasibility enables a quantified shortage draft. UNKNOWN is not treated as infeasible.
- Independently validates persisted assignments after generation, manual edits and business-rule changes. Invalid resources never count toward coverage.
- Provides company, pod, brand, process and employee views with relevant daily coverage, sticky employee/date headers and separate conflict markers.
- Simulates backup proposals, supports targeted repair, prevents stale edits, records history and blocks publication when mandatory conflicts remain.
- Exports CSV and Excel, with a separate coverage sheet and spreadsheet formula-injection protection.
- Answers roster questions with verified facts. Optional Groq selects relevant fact IDs; deterministic fallback works without a key. The model cannot write data or invent displayed names/numbers.

## Architecture and technology

```mermaid
flowchart LR
    UI[Jinja2 + Bootstrap + Fetch + Chart.js] --> API[FastAPI]
    API --> Domain[Roster / impact / backup / export services]
    Domain --> Solver[OR-Tools CP-SAT]
    Domain --> Validator[Independent Python validator]
    Domain --> ORM[SQLAlchemy 2]
    ORM --> Database[(PostgreSQL)]
    API --> Facts[Read-only factual context]
    Facts --> AI[Optional Groq fact selection]
```

Python 3.13, FastAPI, Jinja2, Bootstrap 5, vanilla JavaScript, Chart.js, SQLAlchemy 2, PostgreSQL 17, Alembic, Pydantic Settings, OR-Tools, Groq SDK, OpenPyXL and Pytest. The frontend and API are one application. Browser libraries are vendored with licenses; runtime does not depend on a CDN. Pandas arrives through OR-Tools but is not used as the authoritative scheduling model.

The schema is relational: employees belong to pods, brands expose brand-process combinations, and allocation rows connect employees to those combinations as primary or backup resources. Daily status is separate from the employee's multiple process assignments. See the [ER diagram and constraints](docs/DATABASE_SCHEMA.md).

## Quick start on Windows

Use Python 3.13 and Docker Desktop. Run from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.prepare_local
docker compose up -d db
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_data
.\.venv\Scripts\python.exe -m scripts.prepare_demo
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Open [RosterIQ locally](http://127.0.0.1:8001). The optional `prepare_demo` command creates **Demo · feasible December** and **Demo · coverage gap**. Generation from the UI also works without pre-created rosters. Demo helpers preserve existing records; they do not reset your database.

`prepare_local` creates an ignored `.env` with random local database/session secrets and a connection to the loopback-only database on port 55432. It will not overwrite an existing `.env`. Production credentials must be supplied securely by the deployment provider.

For a full local container setup, run `docker compose up --build`; the web container runs migrations, automatically seeds master data once and listens on localhost:8000. Stop any other server using that port first. `docker compose stop` preserves the database volume.

On Linux/macOS, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`. Python package versions are pinned in `requirements.txt`. `requirements.lock.txt` records the complete tested Windows development environment (including test/PDF tooling); use `requirements.txt` for cross-platform production installation.

### Explicit SQLite fallback

For local tests or a quick demo without Docker, set `DATABASE_URL=sqlite:///./rosteriq.db` in `.env`, migrate and seed as above. PostgreSQL is required for production and provides the row-lock serialization guarantee. SQLite is not a substitute for concurrent production operation.

## Configuration

| Variable | Purpose |
|---|---|
| `APP_ENV` | `development` or `production`. Production enforces PostgreSQL, manager password, a strong session secret and secure cookies. |
| `DATABASE_URL` | PostgreSQL URL; `postgres://` and `postgresql://` are normalized to the psycopg driver. |
| `POSTGRES_PASSWORD` | Only for the local Compose database. Generated by `prepare_local`; not used by managed Render PostgreSQL. |
| `SECRET_KEY` | Random session-signing secret, at least 32 characters in production. |
| `ADMIN_PASSWORD` | At least 12 characters in production. An empty password permits local development edits only. |
| `COOKIE_SECURE` | `true` behind HTTPS in production. |
| `ALLOWED_HOSTS` | Comma-separated allowed hostnames. Set your actual Render hostname/custom domain for deployment. |
| `AUTO_SEED` | Seed fictional master data on first startup; repeat runs preserve edits. |
| `SOLVER_TIMEOUT_SECONDS` | Total bounded search budget; default 30, maximum 120. |
| `GROQ_API_KEY` | Optional; configure privately in `.env` or hosting settings. |
| `GROQ_MODEL` | Configurable model ID; defaults to `openai/gpt-oss-20b`, verified available for this demo account. Account availability may differ. |

Use `.env.example` as a reference. Never commit `.env`. Public visitors can browse the fictional demo. Manager authentication is required for writes, roster generation and AI calls in production. Browser writes use signed sessions, CSRF tokens, same-origin validation and request limits. Deploy one web process: its solver semaphore and in-memory rate limiter are intentionally single-process safeguards. Read-only access is for fictional demonstration data, not confidential employee records.

## Scheduling, validation and changes

An eligible assignment consumes configurable integer workload minutes. Fixed intervals also prohibit overlap; flexible processes can share a day within capacity. Each open date/process has its own required headcount. Employee availability and holidays are independent of process opening calendars.

Hard constraints protect approved leave, comp-off, mandatory unavailability, employee holiday restrictions, weekly rest, capacity, incompatible blocks, eligibility and manual locks. Soft objectives favor minimal changes, primary resources, working/off preferences and fairer loads. Diagnostic shortages always have highest priority. The optimizer freezes each priority only when its optimum is proven; it stops refinement on timeout and retains a feasible incumbent.

The independent validator evaluates the saved roster rather than trusting solver flags. It upserts stable conflicts, marks vanished findings resolved, and counts only valid employees toward demand. The dashboard measures fulfilled slots capped at each requirement divided by total required slots. Preference warnings are visible but do not block publication.

Changing leave, capacity, rules or eligibility triggers revalidation of all saved rosters and returns an impact diff. Published rosters return to draft for review. A targeted repair freezes other dates; locked entries remain fixed. A validated backup proposal can clear objectively unavailable employees' unlocked assignments on that date, with that cleanup shown before applying.

See [scheduling mathematics and trade-offs](docs/SCHEDULING_ENGINE.md) and [assumptions](docs/ASSUMPTIONS.md).

## AI assistance

Question → bounded read-only roster context → optional Groq selection of verified fact IDs → server-rendered factual answer. This deliberately limits free-form generation so displayed employee names, counts and eligibility cannot be invented by the model. Missing keys, provider errors, timeouts, invalid JSON and invalid fact IDs fall back to deterministic explanations. Live Groq operation is not claimed until a real configured call is verified. Complex hypothetical changes use the explicit simulation interface.

## API and tests

Interactive API documentation: [Swagger UI](http://127.0.0.1:8000/docs). API consumers first call `/api/session`, retain the session cookie and send `X-CSRF-Token` on writes. In protected environments they log in via `/api/login`. Responses use `data`, with optional impact metadata; errors use `detail` and appropriate HTTP status codes.

Core actions: `/api/rosters/generate`, `/api/rosters/{id}`, `/edit`, `/validate`, `/repair`, `/publish`, `/backups`, `/simulate`, `/backup`, `/history`, `/export`; master CRUD groups correspond to sidebar sections. `/api/dashboard` returns real aggregate metrics; `/api/copilot` is read-only in domain authority even though its bounded request uses POST. `/health` verifies database connectivity.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m scripts.verify_postgres
```

Tests cover operating calendars, process overrides, leave/comp-off, rest, preferences, infeasibility, timeouts, manual invalid schedules, shared staffing, multi-brand overlap/capacity, repair, changes, backups, publication, exports, seeding and security. [The test report](docs/TEST_REPORT.md) records actual results, browser checks and remaining verification limits. Some restricted Windows sandboxes block asyncio's internal loopback socket: run tests in a normal authorized terminal rather than interpreting that infrastructure hang as a scheduling failure.


