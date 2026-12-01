# Scheduling and validation

## Model

For eligible employee `e`, date `d`, and open brand-process `p`, `x[e,d,p]` is a Boolean assignment. Variables are sparse: blocked days, inactive employees and closed processes create no assignment variable. `work[e,d]` is the maximum of that day's assignment variables. `rest[e,d]` is the opposite of work on ordinary days; blocked absence days contribute zero unless the explicit rest policy permits them.

Hard constraints:

1. Approved leave, approved comp-off, mandatory off weekdays, mandatory weekday availability and employee holiday restrictions prohibit work.
2. Only active allocation records confer eligibility. Backup eligibility has the same capacity limits as primary eligibility.
3. `sum(workload_minutes[p] * x[e,d,p]) <= daily_capacity[e,d]`. A daily override cannot raise normal capacity.
4. Each overlapping pair of fixed intervals satisfies `x_a + x_b <= 1`. Adjacent intervals are compatible. Flexible tasks consume the remaining daily capacity without reserving a fixed interval.
5. Each intersecting Monday-Sunday week has at least the employee's configured rest quota, capped by its in-month day count. The conservative partial-week rule is displayed in the UI; it can make a one-day boundary infeasible for 365-day demand. Adjacent-month schedules are not imported.
6. Strict coverage is `sum(x[e,d,p]) == required[d,p]`. This avoids unnecessary overstaffing; a manually entered extra valid employee is allowed by the validator but cannot inflate the dashboard above 100%.
7. Locked daily statuses and the exact locked assignment set remain fixed. Targeted repair temporarily fixes every day outside the selected dates. Contradictory locks are reported, not discarded.

## Calendars and demand

A process-specific calendar replaces its brand default. The selected calendar's weekdays and holiday group determine opening. A date-specific coverage rule wins over a weekday rule, which wins over the process default. Closed dates have zero demand unless a rule explicitly opens them. Demand and employee capacity are independent.

## Infeasibility and statuses

The first solve asks for hard feasibility. Only a proven `INFEASIBLE` result enables the diagnostic model. Diagnostic coverage introduces integer shortage `s[d,p] >= 0` with `sum(x) + s == required`. Eligibility, approved absence, capacity, overlap, rest and locks stay hard. If those hard constraints themselves conflict, even diagnostics can be infeasible; no roster is overwritten.

`UNKNOWN` means no incumbent was found in the allotted search. `MODEL_INVALID` is not disguised as infeasibility. With no incumbent the API returns a structured 409 and preserves saved data. A later optimization timeout retains the earlier feasible solution and reports `FEASIBLE`; it does not claim optimality.

## Lexicographic objectives

Ordered levels are diagnostic shortage, changes from the previous roster, backup usage, weighted off/work preference violations, and fairness. A level's value is frozen only after optimality is proved. If a stage returns only a feasible incumbent, refinement stops so a lower level cannot undo a higher-priority result. Stage name, solver status and attained value are persisted.

Changes count assignment additions/removals and working-status changes. Fairness minimizes the sum of ranges in monthly workload minutes, rest-day counts and Sunday working counts. Workload units dominate this final combined fairness objective; employees with different roles are not guaranteed equal loads. The default 30-second total budget includes model construction, feasibility and bounded optimization stages. Single-worker CP-SAT and a fixed seed support reproducible tests; time-limited solutions can still vary by machine.

## Independent validation

`validator.evaluate` takes actual daily entries and assignment tuples. It does not import OR-Tools or inspect solver variables. It detects duplicates, inactive/ineligible resources, out-of-month assignments, closed processes, blocked employees, inconsistent status, empty workdays, overload, overlapping blocks, insufficient weekly rest and preference warnings. Unavailable assignments do not count as coverage. For overload/overlap, all that employee's daily assignments are conservatively excluded; insufficient weekly rest invalidates their work within that week. One employee is counted once per coverage unit.

Validation upserts stable conflict keys and marks disappeared findings resolved. It never marks a conflict resolved merely because someone clicked a button. Publication reruns validation and blocks every non-warning finding. Metrics cap fulfillment at the requirement for each date/process.

## Changes and repairs

All master-data changes revalidate saved rosters, return newly introduced/resolved conflict keys and affected dates/employees/processes, and return published rosters to draft. This is conservative and intentionally broader than a dependency-indexed impact scan.

Backup recommendations simulate the complete roster, verify reduced target shortage, reject any new/worsened mandatory conflict, and rank same-pod and primary candidates first. Applying the proposal repeats simulation and checks the roster revision. It also clears unlocked work entries for objectively unavailable employees on that date; that cleanup is disclosed in the proposal. A manual lock is never cleared implicitly.

## References

- [OR-Tools CP-SAT statuses and integer constraints](https://developers.google.com/optimization/cp/cp_solver)
- [SQLAlchemy typed ORM and sessions](https://docs.sqlalchemy.org/en/20/orm/quickstart.html)
