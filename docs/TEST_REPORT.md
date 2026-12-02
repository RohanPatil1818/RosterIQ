# Test report

Verification date: **1 December 2026** (Asia/Calcutta). These are actual observations, not projected hosting performance.

## Automated tests

Command: `python -m pytest -q -o faulthandler_timeout=60`.

**Final run: 40 passed, 1 dependency deprecation warning, 50.05 seconds.** An earlier full run took 27.97 seconds; the final run overlapped container build activity. Timing is not a benchmark. No assertions were weakened and no failures were suppressed.

- Scheduling/independent validation subset: **32 passed in 14.46 seconds**.
- Eight API tests cover leave/impact/backup/publish/export, five views, manual edits, stale revisions, staffing-rule changes, CRUD, targeted repair, missing-key/provider-failure fallback, authentication, CSRF, origin checks, typed schemas and major page routes.
- Starlette warns that its current TestClient deprecates the `httpx` adapter in favor of `httpx2`; compatibility worked in the tested environment. The warning is not filtered.
- The Windows sandbox initially blocked asyncio's internal loopback socket. Authorized reruns outside it passed. The hung owned test processes were stopped; no application test was waived.
- Follow-up Copilot checks on 2 December: **4 passed**. Synthetic fixtures verify successful fact selection/deduplication, exclusion of invented prose, rejection of unknown fact IDs/malformed JSON, and missing-key/provider-failure fallback. These checks make no live API calls.

## Requested scenario mapping

| Check | Test evidence |
|---|---|
| Sunday/public holiday operations and closures | Four `test_operating_calendars` cases |
| Per-process calendars, weekday/date demand | `test_process_override_and_date_priority` |
| Single primary absent; approved leave/comp-off | `test_approved_absence_prevents_assignment` and invalid-manual tests |
| Two required, one available | `test_insufficient_two_person_staffing` |
| Two remaining staff cover a shared process | `test_shared_process_absence_still_covered` |
| Multi-brand capacity/overlap | `test_cross_brand_capacity_and_incompatible_blocks` and capacity case |
| Weekly rest and leave/rest distinction | `test_rest_leave_and_mandatory_policy`, `test_leave_not_silently_counted_as_weekly_rest` |
| Preference optimization and mandatory priority | `test_preferences_optimized_when_possible`, `test_mandatory_coverage_overrides_preference` |
| Infeasibility vs UNKNOWN | Shortage test and `test_unknown_is_not_infeasibility` |
| Leave after generation, safe/invalid backups | `test_complete_change_backup_publish_and_export_flow`, `test_invalid_backup_and_unknown_preserve_schedule` |
| Requirement changes and manual changes | `test_minimum_staffing_change_and_master_crud`, `test_manual_invalid_assignment_revision_and_validation` |
| Publication blocked/allowed appropriately | Full API lifecycle test |
| Month lengths and leap year | Four `test_month_lengths` cases |
| Partial weeks and locks | `test_conservative_partial_week_boundary`, lock preservation/conflict test |
| Seed and conflict refresh idempotency | `test_seed_distribution_repeatability_and_full_month` |
| No Groq key and provider failure | `test_core_and_copilot_without_key_and_failure` |
| Independent invalid-manual detection | Nine cases plus rest/status/overlap tests |
| Targeted repair preserves other dates | `test_targeted_repair_preserves_other_dates` |

## PostgreSQL and migrations

- PostgreSQL **17.12**, local Docker service on loopback port 55432.
- Alembic revision **900d3706d17f** applied successfully.
- `alembic check`: **No new upgrade operations detected**.
- Repeat seed returned unchanged; existing edits were preserved.
- Fresh connections verified committed schedules and reran independent validation.
- Ownership counts: 20 single-primary brands, two with two primaries, three with three primaries; 33 employees, three operational leads.
- Named feasible demo: **2,345 required, 2,345 fulfilled, zero mandatory conflicts**.
- Named conflicted demo: **2,345 required, 2,342 fulfilled, three shortages and three critical conflicts**.
- Browser QA's modified roster remains a clearly conflicted draft alongside the clean named demo. No existing data was reset.

## Browser workflows

Actual browser checks against PostgreSQL:

1. Dashboard displayed real master counts.
2. December generation: **100% coverage, zero mandatory conflicts, FEASIBLE, 11.01 seconds** in that run; preference warnings remained visible.
3. GlowCare brand view: **87/87 slots**, primary employee and eligible backups displayed.
4. Amit's December 1 manual W→WO edit created **three process gaps**; WO remained visible alongside conflict markers.
5. Severity filtering, backup review and simulation worked.
6. Applying Nisha as a validated backup resolved one process shortage and recorded history.
7. Approved leave for Amit on December 2 produced **six new mandatory findings** across **three processes**: blocked assignments and resulting coverage gaps.
8. Desktop/narrow layouts inspected. A management-form label association issue was corrected. Monthly table scrolling and sticky names/dates work.
9. Final container dashboard rendered. No console errors were observed during the inspected backup flow.

All five scope APIs and navigation pages are automated checks. The browser did not exercise every field combination; schema/API coverage is described above.

## Docker and HTTP smoke test

- Linux/Python 3.13 Docker build and dependency installation passed.
- Non-root web container started, migrated and connected to PostgreSQL.
- `/health`: `{"status":"ok","database":"postgresql"}`.
- Web container bounded to **512 MiB RAM** during the smoke test.
- HTTP generation: valid December roster, **FEASIBLE, 10.991 seconds**.
- Scope results: company 33 employee rows / 2,319 date-process units; pod 11 / 960; brand 3 / 87; process 31 / 727; employee 1 / 191. Units differ from staffing slots because some units require two employees.
- HTTP validation, HTML pages, vendored CSS/Chart.js and Excel download passed.
- Memory sampled after the run: **175.7 MiB / 512 MiB**. This is not a measured peak or a Render guarantee.
- JavaScript syntax check and Python compilation passed.
- Git ignores `.env`, `.venv`, local databases and output. Packaging uses an explicit source/document allowlist and checks ZIP integrity.

## Verification limits

- Source publication verified on remote main. Render public deployment is not yet performed; reviewed deployment still requires approval.
- On 2 December 2026, authenticated Groq model listing and a synthetic JSON fact-selection call passed with `openai/gpt-oss-20b`. The former model returned 404 and was absent from the account's model list. Automatic approval review blocked sending saved roster facts externally; that end-to-end provider check remains unperformed. Missing-key/failure behavior passed.
- No recorded demo, real LinkedIn URL or sent submission email is claimed.
- No hosting load benchmark, overnight shifts, adjacent-month rest import, rolling consecutive-day policy or enterprise authentication is claimed.
- Conservative partial-week rest and global revalidation of historical drafts remain documented trade-offs.
