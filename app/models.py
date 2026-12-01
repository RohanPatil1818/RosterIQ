from datetime import date, datetime, timezone
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Record:
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SystemState(Record, Base):
    __tablename__ = 'system_state'
    seeded: Mapped[bool] = mapped_column(default=False)


class Pod(Record, Base):
    __tablename__ = 'pods'
    name: Mapped[str] = mapped_column(String(100), unique=True)
    active: Mapped[bool] = mapped_column(default=True)
    employees: Mapped[list['Employee']] = relationship(back_populates='pod')


class Employee(Record, Base):
    __tablename__ = 'employees'
    __table_args__ = (CheckConstraint('capacity_minutes > 0 AND capacity_minutes <= 1440'), CheckConstraint('weekly_offs >= 0 AND weekly_offs <= 3'))
    name: Mapped[str] = mapped_column(String(100))
    code: Mapped[str] = mapped_column(String(30), unique=True)
    pod_id: Mapped[int] = mapped_column(ForeignKey('pods.id'), index=True)
    is_lead: Mapped[bool] = mapped_column(default=False)
    capacity_minutes: Mapped[int] = mapped_column(default=480)
    available_weekdays: Mapped[list] = mapped_column(JSON, default=lambda: list(range(7)))
    mandatory_off_weekdays: Mapped[list] = mapped_column(JSON, default=list)
    weekly_offs: Mapped[int] = mapped_column(default=1)
    absence_counts_as_rest: Mapped[bool] = mapped_column(default=False)
    holiday_off: Mapped[bool] = mapped_column(default=False)
    holiday_group: Mapped[str] = mapped_column(String(50), default='IN-DEMO')
    active: Mapped[bool] = mapped_column(default=True)
    pod: Mapped[Pod] = relationship(back_populates='employees')


class OperatingCalendar(Record, Base):
    __tablename__ = 'calendars'
    name: Mapped[str] = mapped_column(String(100), unique=True)
    weekdays: Mapped[list] = mapped_column(JSON, default=lambda: list(range(7)))
    holiday_closed: Mapped[bool] = mapped_column(default=False)
    holiday_group: Mapped[str] = mapped_column(String(50), default='IN-DEMO')
    active: Mapped[bool] = mapped_column(default=True)


class Brand(Record, Base):
    __tablename__ = 'brands'
    name: Mapped[str] = mapped_column(String(100), unique=True)
    pod_id: Mapped[int] = mapped_column(ForeignKey('pods.id'), index=True)
    calendar_id: Mapped[int] = mapped_column(ForeignKey('calendars.id'))
    active: Mapped[bool] = mapped_column(default=True)
    processes: Mapped[list['BrandProcess']] = relationship(back_populates='brand')


class Process(Record, Base):
    __tablename__ = 'processes'
    name: Mapped[str] = mapped_column(String(100), unique=True)
    active: Mapped[bool] = mapped_column(default=True)


class BrandProcess(Record, Base):
    __tablename__ = 'brand_processes'
    __table_args__ = (
        UniqueConstraint('brand_id', 'process_id'),
        CheckConstraint('minimum_staff >= 0 AND minimum_staff <= 100'),
        CheckConstraint('workload_minutes > 0 AND workload_minutes <= 1440'),
        CheckConstraint('(start_minute IS NULL AND end_minute IS NULL) OR (start_minute >= 0 AND end_minute <= 1440 AND end_minute > start_minute AND workload_minutes = end_minute - start_minute)'),
    )
    brand_id: Mapped[int] = mapped_column(ForeignKey('brands.id'), index=True)
    process_id: Mapped[int] = mapped_column(ForeignKey('processes.id'), index=True)
    calendar_id: Mapped[int | None] = mapped_column(ForeignKey('calendars.id'), nullable=True)
    minimum_staff: Mapped[int] = mapped_column(default=1)
    workload_minutes: Mapped[int] = mapped_column(default=60)
    start_minute: Mapped[int | None] = mapped_column(nullable=True)
    end_minute: Mapped[int | None] = mapped_column(nullable=True)
    active: Mapped[bool] = mapped_column(default=True)
    brand: Mapped[Brand] = relationship(back_populates='processes')


class CoverageRule(Record, Base):
    __tablename__ = 'coverage_rules'
    __table_args__ = (
        UniqueConstraint('brand_process_id', 'weekday'), UniqueConstraint('brand_process_id', 'on_date'),
        CheckConstraint('(weekday IS NULL AND on_date IS NOT NULL) OR (weekday >= 0 AND weekday <= 6 AND on_date IS NULL)'),
        CheckConstraint('minimum_staff >= 0 AND minimum_staff <= 100'),
    )
    brand_process_id: Mapped[int] = mapped_column(ForeignKey('brand_processes.id'), index=True)
    weekday: Mapped[int | None] = mapped_column(nullable=True)
    on_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    minimum_staff: Mapped[int] = mapped_column(default=1)
    open_override: Mapped[bool] = mapped_column(default=False)
    active: Mapped[bool] = mapped_column(default=True)


class Allocation(Record, Base):
    __tablename__ = 'allocations'
    __table_args__ = (UniqueConstraint('employee_id', 'brand_process_id'), CheckConstraint("role IN ('primary','backup')"))
    employee_id: Mapped[int] = mapped_column(ForeignKey('employees.id'), index=True)
    brand_process_id: Mapped[int] = mapped_column(ForeignKey('brand_processes.id'), index=True)
    role: Mapped[str] = mapped_column(String(20), default='primary')
    active: Mapped[bool] = mapped_column(default=True)


class Availability(Record, Base):
    __tablename__ = 'availability'
    __table_args__ = (UniqueConstraint('employee_id', 'on_date'), CheckConstraint('capacity_minutes >= 0 AND capacity_minutes <= 1440'))
    employee_id: Mapped[int] = mapped_column(ForeignKey('employees.id'), index=True)
    on_date: Mapped[date] = mapped_column(Date, index=True)
    available: Mapped[bool] = mapped_column(default=True)
    capacity_minutes: Mapped[int] = mapped_column(default=480)
    active: Mapped[bool] = mapped_column(default=True)


class Leave(Record, Base):
    __tablename__ = 'leaves'
    __table_args__ = (CheckConstraint('end_date >= start_date'), CheckConstraint("kind IN ('L','CO')"))
    employee_id: Mapped[int] = mapped_column(ForeignKey('employees.id'), index=True)
    start_date: Mapped[date] = mapped_column(Date, index=True)
    end_date: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(5), default='L')
    approved: Mapped[bool] = mapped_column(default=True)
    note: Mapped[str] = mapped_column(String(300), default='')
    active: Mapped[bool] = mapped_column(default=True)


class Holiday(Record, Base):
    __tablename__ = 'holidays'
    __table_args__ = (UniqueConstraint('on_date', 'holiday_group'),)
    name: Mapped[str] = mapped_column(String(100))
    on_date: Mapped[date] = mapped_column(Date, index=True)
    holiday_group: Mapped[str] = mapped_column(String(50), default='IN-DEMO')
    active: Mapped[bool] = mapped_column(default=True)


class Preference(Record, Base):
    __tablename__ = 'preferences'
    __table_args__ = (UniqueConstraint('employee_id', 'weekday'), CheckConstraint('weekday >= 0 AND weekday <= 6'), CheckConstraint('weight >= 1 AND weight <= 10'))
    employee_id: Mapped[int] = mapped_column(ForeignKey('employees.id'), index=True)
    weekday: Mapped[int] = mapped_column(default=6)
    prefer_off: Mapped[bool] = mapped_column(default=True)
    weight: Mapped[int] = mapped_column(default=1)
    active: Mapped[bool] = mapped_column(default=True)


class Roster(Record, Base):
    __tablename__ = 'rosters'
    __table_args__ = (CheckConstraint('month >= 1 AND month <= 12'), CheckConstraint("status IN ('draft','published')"))
    name: Mapped[str] = mapped_column(String(100))
    year: Mapped[int] = mapped_column()
    month: Mapped[int] = mapped_column()
    status: Mapped[str] = mapped_column(String(20), default='draft')
    valid: Mapped[bool] = mapped_column(default=False)
    solver_status: Mapped[str] = mapped_column(String(30), default='UNKNOWN')
    strict_status: Mapped[str] = mapped_column(String(30), default='UNKNOWN')
    runtime_seconds: Mapped[float] = mapped_column(default=0)
    diagnostic: Mapped[bool] = mapped_column(default=False)
    revision: Mapped[int] = mapped_column(default=1)
    solver_details: Mapped[dict] = mapped_column(JSON, default=dict)


class RosterEntry(Record, Base):
    __tablename__ = 'roster_entries'
    __table_args__ = (UniqueConstraint('roster_id', 'employee_id', 'on_date'), CheckConstraint("code IN ('W','WO','L','CO','PH','U')"))
    roster_id: Mapped[int] = mapped_column(ForeignKey('rosters.id'), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey('employees.id'), index=True)
    on_date: Mapped[date] = mapped_column(Date, index=True)
    code: Mapped[str] = mapped_column(String(5))
    locked: Mapped[bool] = mapped_column(default=False)


class RosterAssignment(Record, Base):
    __tablename__ = 'roster_assignments'
    __table_args__ = (UniqueConstraint('roster_id', 'employee_id', 'on_date', 'brand_process_id'),)
    roster_id: Mapped[int] = mapped_column(ForeignKey('rosters.id'), index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey('employees.id'), index=True)
    on_date: Mapped[date] = mapped_column(Date, index=True)
    brand_process_id: Mapped[int] = mapped_column(ForeignKey('brand_processes.id'), index=True)


class Conflict(Record, Base):
    __tablename__ = 'conflicts'
    __table_args__ = (UniqueConstraint('roster_id', 'key'),)
    roster_id: Mapped[int] = mapped_column(ForeignKey('rosters.id'), index=True)
    key: Mapped[str] = mapped_column(String(180))
    kind: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(20))
    on_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    brand_process_id: Mapped[int | None] = mapped_column(ForeignKey('brand_processes.id'), nullable=True)
    employee_ids: Mapped[list] = mapped_column(JSON, default=list)
    required: Mapped[int] = mapped_column(default=0)
    allocated: Mapped[int] = mapped_column(default=0)
    shortage: Mapped[int] = mapped_column(default=0)
    explanation: Mapped[str] = mapped_column(String(1000))
    suggestion: Mapped[str] = mapped_column(String(500))
    resolved: Mapped[bool] = mapped_column(default=False)


class ChangeHistory(Record, Base):
    __tablename__ = 'change_history'
    roster_id: Mapped[int | None] = mapped_column(ForeignKey('rosters.id'), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(80))
    detail: Mapped[dict] = mapped_column(JSON)


MASTER_MODELS = {'employees': Employee, 'pods': Pod, 'brands': Brand, 'processes': Process,
    'brand-processes': BrandProcess, 'allocations': Allocation, 'calendars': OperatingCalendar,
    'coverage-rules': CoverageRule, 'availability': Availability, 'leaves': Leave,
    'holidays': Holiday, 'preferences': Preference}
