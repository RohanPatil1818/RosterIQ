# Assumptions and boundaries

- The assessment permits any stack; the user's FastAPI/PostgreSQL/CP-SAT stack is retained. Groq is optional and never authoritative.
- All seed data is fictional. The three pod leads are among the 33 operational employees and carry ordinary capacity limits.
- Primary allocations alone determine the 20/25 single-resource brand distribution. Backup eligibility never changes that count.
- Work consumes integer minutes. Flexible work fits within daily capacity; fixed time blocks additionally cannot overlap. No overnight shifts or travel-time model in this submission.
- One distinct weekly off is required per Monday-Sunday week by default. Leave, comp-off, unavailable days and holiday offs do not count as weekly rest unless the employee's explicit policy allows it.
- Every intersecting partial week requires the configured rest count, capped at the number of in-month dates. This conservative boundary policy does not borrow rest from a missing adjacent month. Boundary assumptions are exposed in every roster. Rolling consecutive-day limits are not implemented.
- Calendar weekdays use Monday=0 through Sunday=6. Process calendars override a brand's default calendar; they do not intersect it. A date-specific coverage rule takes precedence over a weekday rule, then the process default. An override can explicitly open an otherwise closed day.
- Holidays belong to a configurable calendar group. Employee holiday restrictions and process holiday closures are separate settings.
- Editing master rules revalidates existing rosters and returns their impact. Published rosters affected by changes return to draft; audit events retain the change.
- A fixed time block's length is its workload. Flexible work has no reserved clock time and uses remaining capacity. All eligibility must be configured explicitly.
- SQLite is only a local/test convenience when PostgreSQL is unavailable. Production configuration rejects SQLite.
- Public visitors have read-only access. Manager login is required for mutations in production. Local development with an empty ADMIN_PASSWORD permits editing, still subject to CSRF protection.
- Notifications, multi-level approvals, alternative-plan comparison, overnight shifts and a recorded demo video are outside implemented scope unless later completed and verified.
