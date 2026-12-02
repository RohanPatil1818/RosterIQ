# Deployment guide

## Local development already exercised

The local database is PostgreSQL 17 in a Docker container, listening only on `127.0.0.1:55432`. Generated credentials are in ignored `.env`. Run `python -m scripts.prepare_local` only when creating a new local environment; existing `.env` is preserved.

```powershell
docker desktop start
docker compose up -d db
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_data
.\.venv\Scripts\python.exe -m scripts.prepare_demo
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Alternatively use `docker compose up --build` for both services. `docker compose stop` stops services while retaining data. Do not remove the database volume to troubleshoot a normal error.

## Render preparation

`render.yaml` describes a free Docker web service (0.1 CPU / 512 MB) and free managed PostgreSQL 17 database (0.1 CPU / 256 MB, fixed 1 GB storage), selected by the user for the assessment demo. Automatic code deployment is disabled, and database access is restricted to Render's private network. Render generates a strong manager password and session secret. Review the actual Render plan before approving creation.

The free web service sleeps after 15 minutes of inactivity; a cold start can take about one minute. Its database expires after 30 days, and only one free PostgreSQL database can be active in a workspace. Free services share workspace usage limits; this workspace also hosts other apps. The smaller CPU allocation may need more time to find a feasible monthly roster; UNKNOWN is reported honestly. [Render free-plan limits](https://render.com/docs/free).

For a later paid deployment, the previously reviewed compute choices were `0.5c-512mb` and `0.1c-256mb` with 1 GB database storage: approximately $13.30/month before taxes, other usage or workspace charges at prices checked 1 December 2026. This alternative is not authorized. [Render pricing](https://render.com/pricing).

The startup module runs `alembic upgrade head`, then Uvicorn on `0.0.0.0:$PORT` with one worker. App startup atomically seeds fictional master data only when the seed marker is absent. A health check at `/health` verifies SQL connectivity.

### Required user action / access

1. Provide or connect the intended GitHub repository and authorize pushing this source. Review that `.env`, databases, caches, `.venv`, logs and generated credentials are excluded. No token needs to be placed in source or chat.
2. In Render, create a Blueprint linked to that repository, or authorize this exact deployment through your signed-in session. Approve the selected service/database costs and public application access before provisioning.
3. After deployment, retrieve the generated `ADMIN_PASSWORD` privately from the service's Environment page, or replace it there with a password of at least 12 characters. The blueprint also generates `SECRET_KEY` and injects the managed database URL. Do not reuse local database credentials.
4. Keep `APP_ENV=production` and `COOKIE_SECURE=true`. Set `ALLOWED_HOSTS` to your actual generated hostname and any custom domain. The blueprint permits Render subdomains as a bootstrap setting; tighten it once the hostname is known.
5. `AUTO_SEED=true` is appropriate only for this fictional assessment demo. Keep one process and the 30-second solver limit. The current controls are intentionally not distributed across multiple replicas.
6. Leave `GROQ_API_KEY` empty for deterministic mode. If desired, configure a key privately and select a model available to your account. The default remains configurable because provider entitlements and models can change.
7. Deploy and check logs for migration/health success. Run `python -m scripts.prepare_demo` from a Render shell if named example rosters are desired, or generate through the manager UI.

### Verification after deployment

- Open the exact public HTTPS URL and `/health`; verify the returned database is PostgreSQL.
- Confirm the expected fictional master-data counts and the three lead assignments.
- Confirm anonymous visitors can browse but cannot mutate or trigger expensive AI/generation calls.
- Log in as manager; select December 2026 and generate a roster.
- Inspect all five views, Sunday and holiday differences, conflicts and preference warnings.
- Make a manual edit, then add approved leave on a working date; verify impacted processes and excluded invalid staffing.
- Simulate and apply a safe backup; try an invalid proposal and verify rejection.
- Validate, repair and publish a valid roster; verify invalid publication is blocked.
- Download CSV/XLSX, reload the site, and verify persisted state.
- Test the configured Groq call or explicitly document deterministic fallback.
- Record actual container memory and solver latency on the chosen plan; local timing is not a guarantee.

### Secrets and operational limits

Never expose an unrestricted development server publicly. Production refuses SQLite, weak/default session secrets, missing manager passwords and insecure cookies. Read-only demo pages are intended for fictional data only. Every write requires a session CSRF token; there is no cross-origin write CORS allowance. Credentials/request bodies are excluded from application structured logs. The public demo is not designed to host confidential real HR records.

Back up the managed database before changing or downgrading migrations. Application startup only upgrades; no destructive reset runs automatically. Master-data deactivation preserves references. Keep the Postgres volume or managed database when rebuilding the web image.

## Current external blockers

Source is published at `https://github.com/RohanPatil1818/RosterIQ`. No public Render deployment has been approved or verified. The first paid Blueprint plan failed with `need_payment_info`; the user selected free-plan preparation. The free database slot was occupied; the user reports freeing it, and Render planning must confirm availability. A Groq key is configured only in ignored local settings; a synthetic provider request passed, but sending saved roster facts externally still requires authorization. A recorded demo URL and LinkedIn URL remain user-supplied submission items.

## Official references checked

- [Render FastAPI deployment](https://render.com/docs/deploy-fastapi)
- [Render Blueprint specification](https://render.com/docs/blueprint-spec)
- [Groq supported models](https://console.groq.com/docs/models)
