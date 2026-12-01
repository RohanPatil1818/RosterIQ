# Database schema

PostgreSQL is authoritative in production and in the verified local demo. SQLAlchemy 2 declarative models are in `app/models.py`; versioned Alembic operations are in `alembic/versions/`.

```mermaid
erDiagram
    POD ||--o{ EMPLOYEE : contains
    POD ||--o{ BRAND : oversees
    CALENDAR ||--o{ BRAND : defaults
    BRAND ||--o{ BRAND_PROCESS : offers
    PROCESS ||--o{ BRAND_PROCESS : identifies
    CALENDAR ||--o{ BRAND_PROCESS : overrides
    EMPLOYEE ||--o{ ALLOCATION : eligible
    BRAND_PROCESS ||--o{ ALLOCATION : staffed_by
    BRAND_PROCESS ||--o{ COVERAGE_RULE : demands
    EMPLOYEE ||--o{ AVAILABILITY : overrides
    EMPLOYEE ||--o{ LEAVE : takes
    EMPLOYEE ||--o{ PREFERENCE : prefers
    ROSTER ||--o{ ROSTER_ENTRY : daily_status
    EMPLOYEE ||--o{ ROSTER_ENTRY : scheduled
    ROSTER ||--o{ ROSTER_ASSIGNMENT : allocates
    EMPLOYEE ||--o{ ROSTER_ASSIGNMENT : performs
    BRAND_PROCESS ||--o{ ROSTER_ASSIGNMENT : covered
    ROSTER ||--o{ CONFLICT : validates
    ROSTER ||--o{ CHANGE_HISTORY : records
```

| Table | Responsibility and constraints |
|---|---|
| `pods` | Unique pod name; active flag. |
| `employees` | Unique employee code; pod FK; lead flag; capacity minutes, availability weekdays, mandatory off weekdays, rest quota and holiday policy. A serialized service check permits one active lead per pod. |
| `calendars` | Named configurable open weekdays and holiday group. |
| `brands` | Unique name, operational pod, default calendar. |
| `processes` | Reusable process catalogue: Support, ACC, NDR, Retention. |
| `brand_processes` | Unique brand/process pair; optional calendar override; default minimum staff; workload minutes; optional fixed interval. |
| `allocations` | Unique employee/brand-process eligibility; primary or backup; no implicit cross-brand eligibility. |
| `coverage_rules` | A date or weekday selector, minimum staff, and explicit open override; unique selectors per process. |
| `availability` | One daily override per employee; can reduce capacity or block a day. |
| `leaves` | Inclusive date range; leave or comp-off; approval and active flags. |
| `holidays` | Unique date/group pair. Calendar-group codes are configurable classifications. |
| `preferences` | Unique employee/weekday pair; off/work preference and weight. |
| `rosters` | Month/year, lifecycle, validity, solver statuses, time, diagnostic flag, objective evidence, revision. Multiple alternative drafts are allowed. |
| `roster_entries` | Unique roster/employee/date; one status and a daily lock. |
| `roster_assignments` | Unique roster/employee/date/process; references existing entities with restrictive FKs. |
| `conflicts` | Stable unique roster/key, severity, affected employee IDs, demand, actual valid staffing, shortage, explanation, suggestion and resolved flag. |
| `change_history` | Immutable application audit events with before/after payload and impact. |
| `system_state` | Seed marker and PostgreSQL coordination lock. |

Every table has an integer primary key and UTC creation/update timestamps. Foreign keys and frequently filtered dates have indexes. Employee-ID arrays in conflict records and JSON history are derived audit payloads; authoritative eligibility and assignments remain relational. Calendar weekday lists are bounded sets stored in JSON; no business entity is represented by an unrestricted JSON blob.

Master-data deletion is deactivation. References and prior roster rows remain intact. Configuration mutations, validation and audit inserts share one transaction. Regeneration replaces entries atomically only after a solver incumbent exists. A row lock serializes mutations; roster revisions reject stale edits. The initial migration contains concrete operations rather than importing mutable application metadata.
