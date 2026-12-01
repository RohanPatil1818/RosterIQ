from datetime import date, datetime
from typing import Annotated, Literal, Generic, TypeVar
from pydantic import BaseModel, ConfigDict, Field, model_validator

ID = Annotated[int, Field(gt=0)]
Weekdays = Annotated[list[Annotated[int, Field(ge=0, le=6)]], Field(max_length=7)]
Name = Annotated[str, Field(min_length=1, max_length=100, pattern=r'.*\S.*')]


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Named(Input):
    name: Name
    active: bool = True


class EmployeeInput(Named):
    code: Annotated[str, Field(min_length=1, max_length=30)]
    pod_id: ID
    is_lead: bool = False
    capacity_minutes: int = Field(default=480, gt=0, le=1440)
    available_weekdays: Weekdays = Field(default_factory=lambda: list(range(7)))
    mandatory_off_weekdays: Weekdays = Field(default_factory=list)
    weekly_offs: int = Field(default=1, ge=0, le=3)
    absence_counts_as_rest: bool = False
    holiday_off: bool = False
    holiday_group: str = Field(default='IN-DEMO', min_length=1, max_length=50)


class CalendarInput(Named):
    weekdays: Weekdays = Field(default_factory=lambda: list(range(7)))
    holiday_closed: bool = False
    holiday_group: str = Field(default='IN-DEMO', min_length=1, max_length=50)


class BrandInput(Named):
    pod_id: ID
    calendar_id: ID


class BrandProcessInput(Input):
    brand_id: ID
    process_id: ID
    calendar_id: ID | None = None
    minimum_staff: int = Field(default=1, ge=0, le=100)
    workload_minutes: int = Field(default=60, gt=0, le=1440)
    start_minute: int | None = Field(default=None, ge=0, le=1439)
    end_minute: int | None = Field(default=None, gt=0, le=1440)
    active: bool = True

    @model_validator(mode='after')
    def block(self):
        if (self.start_minute is None) != (self.end_minute is None):
            raise ValueError('Provide both start_minute and end_minute')
        if self.start_minute is not None and self.end_minute - self.start_minute != self.workload_minutes:
            raise ValueError('Fixed block duration must equal workload_minutes')
        return self


class CoverageInput(Input):
    brand_process_id: ID
    weekday: int | None = Field(default=None, ge=0, le=6)
    on_date: date | None = None
    minimum_staff: int = Field(default=1, ge=0, le=100)
    open_override: bool = False
    active: bool = True

    @model_validator(mode='after')
    def one_selector(self):
        if (self.weekday is None) == (self.on_date is None):
            raise ValueError('Specify exactly one of weekday or on_date')
        return self


class AllocationInput(Input):
    employee_id: ID
    brand_process_id: ID
    role: Literal['primary', 'backup'] = 'primary'
    active: bool = True


class AvailabilityInput(Input):
    employee_id: ID
    on_date: date
    available: bool = True
    capacity_minutes: int = Field(default=480, ge=0, le=1440)
    active: bool = True


class LeaveInput(Input):
    employee_id: ID
    start_date: date
    end_date: date
    kind: Literal['L', 'CO'] = 'L'
    approved: bool = True
    note: str = Field(default='', max_length=300)
    active: bool = True

    @model_validator(mode='after')
    def dates(self):
        if self.end_date < self.start_date:
            raise ValueError('end_date must not precede start_date')
        return self


class HolidayInput(Named):
    on_date: date
    holiday_group: str = Field(default='IN-DEMO', min_length=1, max_length=50)


class PreferenceInput(Input):
    employee_id: ID
    weekday: int = Field(default=6, ge=0, le=6)
    prefer_off: bool = True
    weight: int = Field(default=1, ge=1, le=10)
    active: bool = True


SCHEMAS = {'employees': EmployeeInput, 'pods': Named, 'brands': BrandInput, 'processes': Named,
    'brand-processes': BrandProcessInput, 'allocations': AllocationInput, 'calendars': CalendarInput,
    'coverage-rules': CoverageInput, 'availability': AvailabilityInput, 'leaves': LeaveInput,
    'holidays': HolidayInput, 'preferences': PreferenceInput}


class GenerateInput(Input):
    year: int = Field(ge=2020, le=2100)
    month: int = Field(ge=1, le=12)
    name: str = Field(default='', max_length=100)


class EditInput(Input):
    employee_id: ID
    on_date: date
    code: Literal['W', 'WO', 'L', 'CO', 'PH', 'U']
    brand_process_ids: list[ID] = Field(default_factory=list, max_length=100)
    locked: bool = False
    revision: ID

    @model_validator(mode='after')
    def assignments(self):
        if len(set(self.brand_process_ids)) != len(self.brand_process_ids):
            raise ValueError('Duplicate assignments are not allowed')
        if bool(self.brand_process_ids) != (self.code == 'W'):
            raise ValueError('W requires assignments; off statuses cannot have assignments')
        return self


class RepairInput(Input):
    revision: ID
    dates: list[date] = Field(default_factory=list, max_length=31)


class BackupInput(Input):
    employee_id: ID
    brand_process_id: ID
    on_date: date
    revision: ID


class CopilotInput(Input):
    roster_id: ID
    question: str = Field(min_length=1, max_length=1000)


T = TypeVar('T')


class ApiResponse(BaseModel, Generic[T]):
    data: T
    impact: list[dict] | None = None


class RecordOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime


class RosterOutput(RecordOutput):
    name: str
    year: int
    month: int
    status: Literal['draft', 'published']
    valid: bool
    solver_status: str
    strict_status: str
    runtime_seconds: float
    diagnostic: bool
    revision: int
    solver_details: dict
