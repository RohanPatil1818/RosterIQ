BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 900d3706d17f

CREATE TABLE calendars (
    name VARCHAR(100) NOT NULL,
    weekdays JSON NOT NULL,
    holiday_closed BOOLEAN NOT NULL,
    holiday_group VARCHAR(50) NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (name)
);

CREATE TABLE holidays (
    name VARCHAR(100) NOT NULL,
    on_date DATE NOT NULL,
    holiday_group VARCHAR(50) NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (on_date, holiday_group)
);

CREATE INDEX ix_holidays_on_date ON holidays (on_date);

CREATE TABLE pods (
    name VARCHAR(100) NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (name)
);

CREATE TABLE processes (
    name VARCHAR(100) NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    UNIQUE (name)
);

CREATE TABLE rosters (
    name VARCHAR(100) NOT NULL,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    valid BOOLEAN NOT NULL,
    solver_status VARCHAR(30) NOT NULL,
    strict_status VARCHAR(30) NOT NULL,
    runtime_seconds FLOAT NOT NULL,
    diagnostic BOOLEAN NOT NULL,
    revision INTEGER NOT NULL,
    solver_details JSON NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (status IN ('draft','published')),
    CHECK (month >= 1 AND month <= 12)
);

CREATE TABLE system_state (
    seeded BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id)
);

CREATE TABLE brands (
    name VARCHAR(100) NOT NULL,
    pod_id INTEGER NOT NULL,
    calendar_id INTEGER NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(calendar_id) REFERENCES calendars (id),
    FOREIGN KEY(pod_id) REFERENCES pods (id),
    UNIQUE (name)
);

CREATE INDEX ix_brands_pod_id ON brands (pod_id);

CREATE TABLE change_history (
    roster_id INTEGER,
    action VARCHAR(80) NOT NULL,
    detail JSON NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(roster_id) REFERENCES rosters (id)
);

CREATE INDEX ix_change_history_roster_id ON change_history (roster_id);

CREATE TABLE employees (
    name VARCHAR(100) NOT NULL,
    code VARCHAR(30) NOT NULL,
    pod_id INTEGER NOT NULL,
    is_lead BOOLEAN NOT NULL,
    capacity_minutes INTEGER NOT NULL,
    available_weekdays JSON NOT NULL,
    mandatory_off_weekdays JSON NOT NULL,
    weekly_offs INTEGER NOT NULL,
    absence_counts_as_rest BOOLEAN NOT NULL,
    holiday_off BOOLEAN NOT NULL,
    holiday_group VARCHAR(50) NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (capacity_minutes > 0 AND capacity_minutes <= 1440),
    CHECK (weekly_offs >= 0 AND weekly_offs <= 3),
    FOREIGN KEY(pod_id) REFERENCES pods (id),
    UNIQUE (code)
);

CREATE INDEX ix_employees_pod_id ON employees (pod_id);

CREATE TABLE availability (
    employee_id INTEGER NOT NULL,
    on_date DATE NOT NULL,
    available BOOLEAN NOT NULL,
    capacity_minutes INTEGER NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (capacity_minutes >= 0 AND capacity_minutes <= 1440),
    FOREIGN KEY(employee_id) REFERENCES employees (id),
    UNIQUE (employee_id, on_date)
);

CREATE INDEX ix_availability_employee_id ON availability (employee_id);

CREATE INDEX ix_availability_on_date ON availability (on_date);

CREATE TABLE brand_processes (
    brand_id INTEGER NOT NULL,
    process_id INTEGER NOT NULL,
    calendar_id INTEGER,
    minimum_staff INTEGER NOT NULL,
    workload_minutes INTEGER NOT NULL,
    start_minute INTEGER,
    end_minute INTEGER,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK ((start_minute IS NULL AND end_minute IS NULL) OR (start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute AND workload_minutes = end_minute - start_minute)),
    CHECK (minimum_staff >= 0 AND minimum_staff <= 100),
    CHECK (workload_minutes > 0 AND workload_minutes <= 1440),
    FOREIGN KEY(brand_id) REFERENCES brands (id),
    FOREIGN KEY(calendar_id) REFERENCES calendars (id),
    FOREIGN KEY(process_id) REFERENCES processes (id),
    UNIQUE (brand_id, process_id)
);

CREATE INDEX ix_brand_processes_brand_id ON brand_processes (brand_id);

CREATE INDEX ix_brand_processes_process_id ON brand_processes (process_id);

CREATE TABLE leaves (
    employee_id INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    kind VARCHAR(5) NOT NULL,
    approved BOOLEAN NOT NULL,
    note VARCHAR(300) NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (kind IN ('L','CO')),
    CHECK (end_date >= start_date),
    FOREIGN KEY(employee_id) REFERENCES employees (id)
);

CREATE INDEX ix_leaves_employee_id ON leaves (employee_id);

CREATE INDEX ix_leaves_start_date ON leaves (start_date);

CREATE TABLE preferences (
    employee_id INTEGER NOT NULL,
    weekday INTEGER NOT NULL,
    prefer_off BOOLEAN NOT NULL,
    weight INTEGER NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (weekday >= 0 AND weekday <= 6),
    CHECK (weight >= 1 AND weight <= 10),
    FOREIGN KEY(employee_id) REFERENCES employees (id),
    UNIQUE (employee_id, weekday)
);

CREATE INDEX ix_preferences_employee_id ON preferences (employee_id);

CREATE TABLE roster_entries (
    roster_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    on_date DATE NOT NULL,
    code VARCHAR(5) NOT NULL,
    locked BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (code IN ('W','WO','L','CO','PH','U')),
    FOREIGN KEY(employee_id) REFERENCES employees (id),
    FOREIGN KEY(roster_id) REFERENCES rosters (id),
    UNIQUE (roster_id, employee_id, on_date)
);

CREATE INDEX ix_roster_entries_employee_id ON roster_entries (employee_id);

CREATE INDEX ix_roster_entries_on_date ON roster_entries (on_date);

CREATE INDEX ix_roster_entries_roster_id ON roster_entries (roster_id);

CREATE TABLE allocations (
    employee_id INTEGER NOT NULL,
    brand_process_id INTEGER NOT NULL,
    role VARCHAR(20) NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK (role IN ('primary','backup')),
    FOREIGN KEY(brand_process_id) REFERENCES brand_processes (id),
    FOREIGN KEY(employee_id) REFERENCES employees (id),
    UNIQUE (employee_id, brand_process_id)
);

CREATE INDEX ix_allocations_brand_process_id ON allocations (brand_process_id);

CREATE INDEX ix_allocations_employee_id ON allocations (employee_id);

CREATE TABLE conflicts (
    roster_id INTEGER NOT NULL,
    key VARCHAR(180) NOT NULL,
    kind VARCHAR(40) NOT NULL,
    severity VARCHAR(20) NOT NULL,
    on_date DATE,
    brand_process_id INTEGER,
    employee_ids JSON NOT NULL,
    required INTEGER NOT NULL,
    allocated INTEGER NOT NULL,
    shortage INTEGER NOT NULL,
    explanation VARCHAR(1000) NOT NULL,
    suggestion VARCHAR(500) NOT NULL,
    resolved BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(brand_process_id) REFERENCES brand_processes (id),
    FOREIGN KEY(roster_id) REFERENCES rosters (id),
    UNIQUE (roster_id, key)
);

CREATE INDEX ix_conflicts_on_date ON conflicts (on_date);

CREATE INDEX ix_conflicts_roster_id ON conflicts (roster_id);

CREATE TABLE coverage_rules (
    brand_process_id INTEGER NOT NULL,
    weekday INTEGER,
    on_date DATE,
    minimum_staff INTEGER NOT NULL,
    open_override BOOLEAN NOT NULL,
    active BOOLEAN NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    CHECK ((weekday IS NULL AND on_date IS NOT NULL) OR (weekday >= 0 AND weekday <= 6 AND on_date IS NULL)),
    CHECK (minimum_staff >= 0 AND minimum_staff <= 100),
    FOREIGN KEY(brand_process_id) REFERENCES brand_processes (id),
    UNIQUE (brand_process_id, on_date),
    UNIQUE (brand_process_id, weekday)
);

CREATE INDEX ix_coverage_rules_brand_process_id ON coverage_rules (brand_process_id);

CREATE TABLE roster_assignments (
    roster_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    on_date DATE NOT NULL,
    brand_process_id INTEGER NOT NULL,
    id SERIAL NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (id),
    FOREIGN KEY(brand_process_id) REFERENCES brand_processes (id),
    FOREIGN KEY(employee_id) REFERENCES employees (id),
    FOREIGN KEY(roster_id) REFERENCES rosters (id),
    UNIQUE (roster_id, employee_id, on_date, brand_process_id)
);

CREATE INDEX ix_roster_assignments_brand_process_id ON roster_assignments (brand_process_id);

CREATE INDEX ix_roster_assignments_employee_id ON roster_assignments (employee_id);

CREATE INDEX ix_roster_assignments_on_date ON roster_assignments (on_date);

CREATE INDEX ix_roster_assignments_roster_id ON roster_assignments (roster_id);

INSERT INTO alembic_version (version_num) VALUES ('900d3706d17f') RETURNING alembic_version.version_num;

COMMIT;
