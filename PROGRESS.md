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
- Source published to GitHub; remote main verified. Secrets/runtime files excluded. Publication checks now inspect staged files and packages for likely API credentials.

## Current local services
- Docker web application: **http://127.0.0.1:8000**.
- PostgreSQL: loopback port **55432**, credentials in ignored `.env`.
- Temporary host Uvicorn and sandbox-hung test processes stopped; Docker now serves the application.
- `docker compose stop` stops services without deleting the database volume.

## Publication work
- Render connection verified; user confirmed **Rohan's workspace** for planning.
- User supplied **https://github.com/RohanPatil1818/RosterIQ** and approved pushing the prepared source to main. The existing initial commit and Apache license are preserved.
- Paid Render plan failed with `need_payment_info`. User selected the free web/PostgreSQL plan; Blueprint auto-sync and service auto-deploy are disabled. Public deployment is not yet approved.
- Existing free PostgreSQL slot was occupied; user reports deleting the previous database and authorizes using the available slot. Verify the new plan before applying.
- Provider secrets must be configured securely; no real credentials belong in docs/source.

## Remaining external deliverables
- Render deployment approval/verification.
- Groq authenticated model listing and synthetic JSON request passed with `openai/gpt-oss-20b`. Saved-roster disclosure was blocked by automatic approval review and still needs explicit authorization. Key rotation was recommended after a key was shared in chat.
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
