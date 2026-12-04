"""Module 1 (Core HR & Workforce Administration) Pydantic Schemas."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Phase 0 Starter Summary Contract (Preserved for WorkspaceHomePage & tests)
# ---------------------------------------------------------------------------
class StarterMetric(BaseModel):
    label: str
    value: str
    hint: str


class RoadmapTaskItem(BaseModel):
    spec_id: str
    title: str
    summary: str


class ModuleStarterSummaryOut(BaseModel):
    module_id: str
    module_name: str
    owner_slot: str
    api_prefix: str
    metrics: list[StarterMetric]
    roadmap: list[RoadmapTaskItem]


# ---------------------------------------------------------------------------
# 1.2.2 Organization & Position Management
# ---------------------------------------------------------------------------
class DepartmentCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=24)
    name: str = Field(..., min_length=2, max_length=120)
    description: str | None = None
    annual_budget: float = Field(default=0.0, ge=0.0)
    parent_department_id: int | None = None
    head_employee_id: int | None = None


class DepartmentUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=24)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = None
    annual_budget: float | None = Field(default=None, ge=0.0)
    parent_department_id: int | None = None
    head_employee_id: int | None = None


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: str | None
    annual_budget: float | None = None  # Redacted for EMPLOYEE
    parent_department_id: int | None
    parent_department_name: str | None = None
    head_employee_id: int | None
    head_employee_name: str | None = None
    active_headcount: int = 0
    approved_headcount: int = 0
    annual_salary_spend: float | None = None  # Redacted for EMPLOYEE
    budget_utilization_pct: float | None = None  # Redacted for EMPLOYEE


class PositionCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    title: str = Field(..., min_length=2, max_length=140)
    department_id: int
    level: str = Field(default="MID", min_length=2, max_length=32)
    min_salary: float = Field(..., gt=0)
    max_salary: float = Field(..., gt=0)
    approved_headcount: int = Field(default=1, ge=1)
    is_critical_role: bool = False
    description: str | None = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_salary_range(self) -> "PositionCreate":
        if self.min_salary > self.max_salary:
            raise ValueError("min_salary cannot exceed max_salary.")
        return self


class PositionUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=32)
    title: str | None = Field(default=None, min_length=2, max_length=140)
    department_id: int | None = None
    level: str | None = Field(default=None, min_length=2, max_length=32)
    min_salary: float | None = Field(default=None, gt=0)
    max_salary: float | None = Field(default=None, gt=0)
    approved_headcount: int | None = Field(default=None, ge=1)
    is_critical_role: bool | None = None
    description: str | None = None
    is_active: bool | None = None


class PositionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    title: str
    department_id: int
    department_name: str
    level: str
    min_salary: float | None = None  # Redacted for EMPLOYEE
    max_salary: float | None = None  # Redacted for EMPLOYEE
    approved_headcount: int
    filled_headcount: int = 0
    open_headcount: int = 0
    is_critical_role: bool
    description: str | None
    is_active: bool


class OrgChartEmployeeNode(BaseModel):
    id: int
    employee_code: str
    full_name: str
    email: str
    position_title: str
    department_id: int
    department_name: str
    work_arrangement: str
    status: str
    direct_report_count: int = 0
    children: list["OrgChartEmployeeNode"] = Field(default_factory=list)


class OrgChartDepartmentNode(BaseModel):
    id: int
    code: str
    name: str
    head_employee_name: str | None = None
    active_headcount: int = 0
    approved_headcount: int = 0
    annual_budget: float | None = None
    children: list["OrgChartDepartmentNode"] = Field(default_factory=list)


class OrgChartResponse(BaseModel):
    reporting_tree: list[OrgChartEmployeeNode]
    department_tree: list[OrgChartDepartmentNode]
    total_active_employees: int
    total_approved_headcount: int
    total_departments: int


# ---------------------------------------------------------------------------
# 1.2.1 Employee Information Management (HRIS)
# ---------------------------------------------------------------------------
class EmployeeDirectoryItemOut(BaseModel):
    """Sanitized employee summary safe for all roles (no salary or private PII)."""

    id: int
    employee_code: str
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: str | None
    department_id: int
    department_name: str
    position_id: int
    position_title: str
    manager_id: int | None
    manager_name: str | None
    status: str
    work_arrangement: str
    hire_date: date


class PaginatedEmployeesOut(BaseModel):
    items: list[EmployeeDirectoryItemOut]
    total: int
    limit: int
    offset: int


class EmploymentContractCreate(BaseModel):
    contract_type: Literal["FULL_TIME", "PART_TIME", "CONTRACTOR", "INTERN"] = "FULL_TIME"
    start_date: date
    end_date: date | None = None
    probation_end_date: date | None = None
    weekly_hours: float = Field(default=40.0, gt=0, le=80)
    annual_salary: float = Field(..., gt=0)
    status: Literal["ACTIVE", "EXPIRED", "TERMINATED", "RENEWED"] = "ACTIVE"
    notes: str | None = None


class EmploymentContractOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    contract_type: str
    start_date: date
    end_date: date | None
    probation_end_date: date | None
    weekly_hours: float
    annual_salary: float | None = None  # Redacted when viewer lacks comp access
    status: str
    notes: str | None
    created_at: datetime


class JobHistoryCreate(BaseModel):
    department_id: int
    position_id: int
    manager_id: int | None = None
    base_salary: float = Field(..., gt=0)
    change_type: Literal[
        "HIRE",
        "PROMOTION",
        "TRANSFER",
        "SALARY_ADJUSTMENT",
        "WORK_ARRANGEMENT",
        "TERMINATION",
        "REHIRE",
    ] = "PROMOTION"
    effective_date: date
    notes: str | None = None


class JobHistoryOut(BaseModel):
    id: int
    employee_id: int
    department_id: int
    department_name: str
    position_id: int
    position_title: str
    manager_id: int | None
    manager_name: str | None
    base_salary: float | None = None  # Redacted when viewer lacks comp access
    change_type: str
    effective_date: date
    notes: str | None
    created_at: datetime


class QualificationCreate(BaseModel):
    qualification_type: Literal["DEGREE", "CERTIFICATION", "LICENSE", "TRAINING"] = "DEGREE"
    title: str = Field(..., min_length=2, max_length=160)
    institution: str = Field(..., min_length=2, max_length=160)
    issued_date: date | None = None
    expiry_date: date | None = None
    credential_id: str | None = Field(default=None, max_length=80)
    notes: str | None = None


class QualificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    qualification_type: str
    title: str
    institution: str
    issued_date: date | None
    expiry_date: date | None
    credential_id: str | None
    notes: str | None


class EmployeeDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    category: str
    title: str
    file_name: str
    mime_type: str
    file_size_bytes: int
    is_confidential: bool
    uploaded_by_user_id: int | None = None
    uploaded_at: datetime


class EmployeeProfileOut(BaseModel):
    """360-degree employee profile with privacy-aware optional fields."""

    id: int
    employee_code: str
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: str | None
    department_id: int
    department_name: str
    position_id: int
    position_title: str
    manager_id: int | None
    manager_name: str | None
    status: str
    work_arrangement: str
    hire_date: date
    termination_date: date | None = None
    termination_reason: str | None = None
    last_promotion_date: date | None = None

    # Sensitive PII & Compensation — populated only for HR_ADMIN, self, or authorized manager
    can_view_sensitive: bool = False
    date_of_birth: date | None = None
    address: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    national_id_masked: str | None = None
    base_salary: float | None = None
    annual_leave_balance: float | None = None
    sick_leave_balance: float | None = None

    contracts: list[EmploymentContractOut] = Field(default_factory=list)
    job_history: list[JobHistoryOut] = Field(default_factory=list)
    qualifications: list[QualificationOut] = Field(default_factory=list)
    documents: list[EmployeeDocumentOut] = Field(default_factory=list)
    direct_reports: list[EmployeeDirectoryItemOut] = Field(default_factory=list)


class EmployeeCreate(BaseModel):
    employee_code: str | None = Field(default=None, max_length=32)
    first_name: str = Field(..., min_length=1, max_length=80)
    last_name: str = Field(..., min_length=1, max_length=80)
    email: str = Field(..., min_length=5, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=255)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)
    national_id_masked: str | None = Field(default=None, max_length=32)
    hire_date: date
    status: Literal["ONBOARDING", "ACTIVE", "ON_LEAVE", "TERMINATED"] = "ACTIVE"
    work_arrangement: Literal["ONSITE", "HYBRID", "REMOTE"] = "HYBRID"
    department_id: int
    position_id: int
    manager_id: int | None = None
    base_salary: float = Field(..., gt=0)
    annual_leave_balance: float = Field(default=20.0, ge=0)
    sick_leave_balance: float = Field(default=10.0, ge=0)
    contract_type: Literal["FULL_TIME", "PART_TIME", "CONTRACTOR", "INTERN"] = "FULL_TIME"
    weekly_hours: float = Field(default=40.0, gt=0, le=80)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or cleaned.startswith("@") or cleaned.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return cleaned


class EmployeeUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=80)
    last_name: str | None = Field(default=None, min_length=1, max_length=80)
    email: str | None = Field(default=None, min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if "@" not in cleaned or cleaned.startswith("@") or cleaned.endswith("@"):
            raise ValueError("Enter a valid email address.")
        return cleaned
    phone: str | None = Field(default=None, max_length=40)
    date_of_birth: date | None = None
    address: str | None = Field(default=None, max_length=255)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)
    national_id_masked: str | None = Field(default=None, max_length=32)
    status: Literal["ONBOARDING", "ACTIVE", "ON_LEAVE", "TERMINATED"] | None = None
    termination_date: date | None = None
    termination_reason: str | None = Field(default=None, max_length=120)
    work_arrangement: Literal["ONSITE", "HYBRID", "REMOTE"] | None = None
    department_id: int | None = None
    position_id: int | None = None
    manager_id: int | None = None
    base_salary: float | None = Field(default=None, gt=0)
    annual_leave_balance: float | None = Field(default=None, ge=0)
    sick_leave_balance: float | None = Field(default=None, ge=0)
    change_note: str | None = None


# ---------------------------------------------------------------------------
# 1.2.3 Time, Attendance & Leave Management
# ---------------------------------------------------------------------------
class AttendanceClockInRequest(BaseModel):
    work_arrangement: Literal["ONSITE", "HYBRID", "REMOTE"] | None = None
    notes: str | None = Field(default=None, max_length=255)


class AttendanceClockOutRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=255)


class AttendanceManualCreate(BaseModel):
    employee_id: int
    work_date: date
    hours_worked: float = Field(default=8.0, ge=0, le=24)
    overtime_hours: float = Field(default=0.0, ge=0, le=16)
    status: Literal["PRESENT", "ABSENT", "HALF_DAY", "REMOTE", "ON_LEAVE"] = "PRESENT"
    work_arrangement: Literal["ONSITE", "HYBRID", "REMOTE"] | None = None
    notes: str | None = Field(default=None, max_length=255)


class AttendanceLogOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    department_name: str
    work_date: date
    hours_worked: float
    overtime_hours: float
    status: str
    clock_in_at: datetime | None
    clock_out_at: datetime | None
    work_arrangement: str | None
    notes: str | None


class AttendanceSummaryOut(BaseModel):
    total_logs: int
    total_hours_worked: float
    total_overtime_hours: float
    present_count: int
    absent_count: int
    work_arrangement_breakdown: dict[str, int]
    today_status: AttendanceLogOut | None = None


class LeaveRequestCreate(BaseModel):
    employee_id: int | None = None  # Defaults to current_user.employee_id
    leave_type: Literal["ANNUAL", "SICK", "PARENTAL", "UNPAID"] = "ANNUAL"
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_dates(self) -> "LeaveRequestCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class LeaveDecisionRequest(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    comment: str | None = Field(default=None, max_length=500)


class LeaveRequestOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    department_name: str
    leave_type: str
    start_date: date
    end_date: date
    days: float
    reason: str | None
    status: str
    workflow_request_id: int | None
    reviewed_by_employee_id: int | None
    reviewed_by_name: str | None = None
    reviewed_at: datetime | None
    review_comment: str | None
    created_at: datetime


class LeaveBalanceOut(BaseModel):
    employee_id: int
    employee_name: str
    annual_leave_balance: float
    sick_leave_balance: float
    pending_annual_days: float
    approved_ytd_days: float


# ---------------------------------------------------------------------------
# 1.2.4 Payroll & Benefits Administration
# ---------------------------------------------------------------------------
class BenefitPlanCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=140)
    category: Literal["HEALTH", "DENTAL", "RETIREMENT", "WELLNESS", "LEARNING"] = "HEALTH"
    description: str | None = None
    employer_monthly_cost: float = Field(default=0.0, ge=0)
    employee_monthly_cost: float = Field(default=0.0, ge=0)
    is_active: bool = True


class BenefitPlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    category: str
    description: str | None
    employer_monthly_cost: float
    employee_monthly_cost: float
    is_active: bool
    enrolled_count: int = 0


class EmployeeBenefitCreate(BaseModel):
    employee_id: int
    benefit_plan_id: int
    coverage_tier: Literal["EMPLOYEE_ONLY", "EMPLOYEE_SPOUSE", "FAMILY"] = "EMPLOYEE_ONLY"
    enrolled_date: date | None = None


class EmployeeBenefitOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    benefit_plan_id: int
    plan_code: str
    plan_name: str
    category: str
    coverage_tier: str
    employer_monthly_cost: float
    employee_monthly_cost: float
    enrolled_date: date
    status: str


class PayrollRunRequest(BaseModel):
    pay_period: str = Field(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    paid_date: date | None = None
    bonus_by_employee: dict[int, float] = Field(default_factory=dict)
    default_bonus_pct: float = Field(default=0.0, ge=0.0, le=50.0)
    dry_run: bool = False
    finalize: bool = True


class PayrollRecordOut(BaseModel):
    id: int | None = None
    employee_id: int
    employee_code: str
    employee_name: str
    department_name: str
    position_title: str
    pay_period: str
    base_pay: float
    overtime_pay: float
    bonus: float
    gross_pay: float
    tax_withheld: float
    social_security: float
    benefit_deductions: float
    employer_benefit_cost: float
    deductions: float
    net_pay: float
    paid_date: date
    status: str


class PayrollRunResultOut(BaseModel):
    pay_period: str
    dry_run: bool
    employee_count: int
    total_gross_pay: float
    total_tax_withheld: float
    total_social_security: float
    total_benefit_deductions: float
    total_employer_benefit_cost: float
    total_net_pay: float
    records: list[PayrollRecordOut]


class DepartmentStatutoryBreakdown(BaseModel):
    department_id: int
    department_name: str
    employee_count: int
    total_gross: float
    total_tax: float
    total_social_security: float
    total_benefit_deductions: float
    total_employer_benefits: float
    total_net: float


class StatutoryReportOut(BaseModel):
    pay_period: str
    employee_count: int
    total_gross_payroll: float
    total_income_tax_withheld: float
    total_social_security: float
    total_employee_benefits: float
    total_employer_benefits: float
    total_net_disbursed: float
    departments: list[DepartmentStatutoryBreakdown]


# ---------------------------------------------------------------------------
# 1.2.5 Employee Self-Service (ESS) & Audit
# ---------------------------------------------------------------------------
class EssSelfProfileUpdate(BaseModel):
    phone: str | None = Field(default=None, max_length=40)
    address: str | None = Field(default=None, max_length=255)
    emergency_contact_name: str | None = Field(default=None, max_length=120)
    emergency_contact_phone: str | None = Field(default=None, max_length=40)


class EssRequestCreate(BaseModel):
    request_type: Literal[
        "WORK_ARRANGEMENT_CHANGE",
        "PROFILE_UPDATE",
        "EMPLOYMENT_CERTIFICATE",
        "BENEFIT_CHANGE",
        "OTHER",
    ]
    subject: str = Field(..., min_length=3, max_length=180)
    details: str = Field(..., min_length=5, max_length=1000)
    requested_value: str | None = Field(default=None, max_length=120)


class EssRequestDecision(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    comment: str | None = Field(default=None, max_length=500)


class EssRequestOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    department_name: str
    request_type: str
    subject: str
    details: str
    requested_value: str | None
    status: str
    workflow_request_id: int | None
    reviewed_by_employee_id: int | None
    reviewed_by_name: str | None = None
    review_comment: str | None
    created_at: datetime
    reviewed_at: datetime | None


class EssDashboardOut(BaseModel):
    profile: EmployeeProfileOut
    leave_balance: LeaveBalanceOut
    today_attendance: AttendanceLogOut | None
    recent_attendance: list[AttendanceLogOut]
    my_leaves: list[LeaveRequestOut]
    my_payslips: list[PayrollRecordOut]
    my_benefits: list[EmployeeBenefitOut]
    my_requests: list[EssRequestOut]
    direct_reports_count: int = 0
    pending_team_leave_approvals: int = 0
    pending_team_ess_approvals: int = 0


class CoreHrAuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int | None
    actor_email: str
    action: str
    entity_type: str
    entity_id: int | None
    summary: str
    created_at: datetime
