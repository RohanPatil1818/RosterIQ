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

`render.yaml` describes a Docker web service (0.5 CPU / 512 MB) and managed PostgreSQL 17 database (0.1 CPU / 256 MB, 1 GB storage). The current plan IDs are `0.5c-512mb` and `0.1c-256mb`, formerly Starter and Basic-256MB. Automatic code deployment is disabled, and database access is restricted to Render's private network. Review the actual Render plan before approving creation. Nothing in local setup authorizes public publication or paid infrastructure.

Pricing checked 1 December 2026: web compute is $7/month, database compute $6/month, and database storage is listed at $0.30/GB/month. Budget approximately $13.30/month for these resources before taxes, bandwidth/other usage and any workspace charges; the provider's reviewed plan is authoritative. [Render pricing](https://render.com/pricing) and [compute plan names](https://render.com/docs/compute-plans).

The startup module runs `alembic upgrade head`, then Uvicorn on `0.0.0.0:$PORT` with one worker. App startup atomically seeds fictional master data only when the seed marker is absent. A health check at `/health` verifies SQL connectivity.

### Required user action / access

1. Provide or connect the intended GitHub repository and authorize pushing this source. Review that `.env`, databases, caches, `.venv`, logs and generated credentials are excluded. No token needs to be placed in source or chat.
2. In Render, create a Blueprint linked to that repository, or authorize this exact deployment through your signed-in session. Approve the selected service/database costs and public application access before provisioning.
3. Configure `ADMIN_PASSWORD` privately (minimum 12 characters). The blueprint generates `SECRET_KEY` and injects the managed database URL. Do not reuse local database credentials.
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

No public Render deployment has been approved or verified. Render is connected and the user confirmed Rohan's workspace for planning. The user supplied `https://github.com/RohanPatil1818/RosterIQ`; source publication remains subject to approval. No live Groq key, recorded demo URL or LinkedIn URL has been supplied. Local implementation and automated/browser checks do not remove these submission gates.

## Official references checked

- [Render FastAPI deployment](https://render.com/docs/deploy-fastapi)
- [Render Blueprint specification](https://render.com/docs/blueprint-spec)
- [Groq supported models](https://console.groq.com/docs/models)
