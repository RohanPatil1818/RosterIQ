# RosterIQ progress

## Completed and verified
- Read the complete assessment and pasted specification; built the requested FastAPI/Jinja2/PostgreSQL monolith.
- Normalized data, typed schemas, Alembic migration and idempotent fictional seed: 33 employees, 25 brands, 3 pods, 4 processes.
- CP-SAT strict/diagnostic generation, priorities, locks and targeted repair; independent validator and conflict lifecycle.
- Impact analysis, safe backup simulation/application, publication checks, revision protection and audit history.
- Dashboard, management forms, five coverage-aware views, manual editor, conflict center, Copilot and CSV/XLSX exports.
- Manager sessions, CSRF, origin/host checks, rate limits, structured logs and safe deactivation.
- **40 automated tests passed**; final run **50.05s**, one upstream TestClient deprecation warning.
- PostgreSQL 17.12 migration, seed repeatability, fresh-connection persistence and schema drift checks passed.
- Browser generation, filters, editing, backup simulation/application and leave impact verified.
- Docker build and HTTP smoke test passed under 512 MiB; post-run memory sample 175.7 MiB.
- Named feasible and conflicted scenarios saved without resetting data.
- README with all eight assessment answers, architecture/schema/scheduling docs, approach note, deployment guide, audit, demo script and email draft prepared.
- Local Git initialized on main; secrets/runtime files excluded.

## Current local services
- Docker web application: **http://127.0.0.1:8000**.
- PostgreSQL: loopback port **55432**, credentials in ignored `.env`.
- Temporary host Uvicorn and sandbox-hung test processes stopped; Docker now serves the application.
- `docker compose stop` stops services without deleting the database volume.

## Publication work
- Render connection verified; user confirmed **Rohan's workspace** for planning.
- User supplied **https://github.com/RohanPatil1818/RosterIQ** and approved pushing the prepared source to main. The existing initial commit and Apache license are preserved.
- After verifying the source push, prepare a Render Blueprint plan with auto-sync disabled and new resources, then request approval of that plan. Public deployment and paid resources are not yet approved.
- Provider secrets must be configured securely; no real credentials belong in docs/source.

## Remaining external deliverables
- GitHub source publication and Render deployment approval/verification.
- Optional real Groq key and live call verification.
- Recorded 3–5 minute demo and accessible LinkedIn URL.
- Verification of incomplete CC address `talent@datastraw`.
- No submission email sent.

## Decisions and limits
- Backup eligibility does not alter primary ownership counts. Leads carry ordinary capacity limits.
- Groq selects supplied facts; it cannot generate or modify the authoritative schedule.
- Rest is required within partial month weeks; absence counts only under explicit policy. No adjacent-month borrowing or rolling consecutive-day policy.
- No incumbent means no overwrite; UNKNOWN is not infeasibility. Mandatory conflicts block publication.
- Rule changes conservatively revalidate all saved rosters; full historical rule snapshots are not stored.
- Single web process; PostgreSQL coordination lock and process-local rate limits/semaphore.
