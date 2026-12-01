# Demo script — approximately 4 minutes 40 seconds

## Preparation

- Start the PostgreSQL service, migrate and seed. Run `python -m scripts.prepare_demo` once. It adds named feasible and deliberately conflicted rosters without overwriting existing drafts.
- Use December 2026. The fixed seed contains planned leave on December 8–9, a comp-off on December 17, and a fictional holiday on December 25. The browser QA workspace additionally contains a clearly named demonstration leave for Amit on December 2.
- Select **Demo · feasible December**. The app should say Valid, 100% coverage and zero mandatory conflicts. Preference warnings are permitted.
- Keep the Conflict Center and architecture document ready. Use fictional data only. No live Groq key is needed.
- For a repeatable manual-gap scenario, choose **Demo · coverage gap**, whose solver details/history identify the exact changed date. It removes Amit from one working day and retains all other assignments.
- For the approved-leave demonstration, inspect Amit's row in the feasible roster and choose a currently working Monday–Saturday with all three GlowCare processes. Add one approved L record for that exact date. The already seeded browser QA leave must not be duplicated. Deactivate the newly added demo leave after recording, then repair if you want to restore the baseline. No destructive reset is required.

## 0:00–0:30 — Explain the problem

“RosterIQ helps an operations manager schedule a shared team across client brands and processes. A working day for a client does not imply that its primary employee can work that day. This system checks process coverage against approved absence, weekly rest, eligibility and real capacity.”

Show the dashboard's 33 employees, 25 brands, three pods and four processes. Point out that all metrics come from the database.

## 0:30–1:10 — Show the model and configurable rules

Open Employees: capacity, weekly-rest quota, mandatory off weekdays and preferences. Explain that the three leads are included in the operational headcount.

Open Brands / Brand processes: GlowCare's single primary employee covers Support, ACC and NDR. Its process calendars differ. Show A (always), B (holidays closed), C (Sundays and holidays closed). Show BrewHouse Support requiring two valid employees, with three eligible primary resources.

Open Allocations: explain primary versus backup; backup eligibility does not change the 80/20 ownership distribution.

## 1:10–2:00 — Generate and inspect a roster

Choose December 2026 and Generate. While solving, explain Boolean assignments and integer workload minutes. The system tries full coverage first, and only relaxes coverage after proven infeasibility. The independent validator then reads the saved roster.

Show W, WO, L and CO codes; show the solver status/runtime and preference warning count. Explain that FEASIBLE does not claim global optimality. Open a cell to inspect actual brand/process assignments and the lock option.

## 2:00–2:40 — Show all five views

Company: whole roster. Pod: Atlas and its lead. Brand: GlowCare, with only its daily process coverage. Process: Customer Support across brands. Employee: Amit's work/off/leave and relevant process demand. Point to Sunday and December 25 coverage differences.

## 2:40–3:45 — Change, diagnose, resolve

Add approved leave for the chosen working date. The impact banner reports affected processes and new mandatory findings. Open Conflict Center: show that unavailable assignments are excluded from valid coverage, producing separate gaps for each impacted GlowCare process.

Open Review backups. Explain that candidates already passed a complete simulation including their other brands, capacity and weekly rest. Simulate one proposal and then explicitly apply it. Resolve the remaining gaps with the same validated approach or targeted repair. Revalidate. Show that mandatory conflicts block publication, then publish the valid roster.

Mention the automated shared-process test: when two of three available resources remain and two are required, there is no false coverage conflict.

## 3:45–4:10 — Copilot and exports

Ask why the roster can or cannot be published. If Groq is configured, it selects relevant verified facts; otherwise the visible deterministic fallback explains the same operational evidence. It has no write authority. Download CSV or Excel and mention formula-injection protection and the separate coverage sheet.

## 4:10–4:40 — Explain architecture and limits

Show the Mermaid architecture: one FastAPI monolith, PostgreSQL, CP-SAT and independent validator. Explain transactional changes, daily locks and version checks. Mention conservative partial-week rest, fixed/flexible workload assumptions, and future adjacent-month scheduling and richer approval workflows.

Close with the practical value: managers can see which processes lose coverage when availability changes and validate a replacement before committing it.
