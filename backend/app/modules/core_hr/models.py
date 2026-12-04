"""
Module 1 (Person 1): Core HR & Workforce Administration — Domain Models.

TEAM CONTRACT:
- All Phase 0 anchor columns on Department, Position, Employee, LeaveRequest,
  AttendanceLog, and PayrollRecord remain intact for Modules 2, 3, and 4.
- Extended nullable/defaulted columns and domain sub-tables support features 1.2.1–1.2.5
  plus auditability for security & data privacy requirements.
"""

from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import (
    EmploymentStatus,
    LeaveStatus,
    LeaveType,
    WorkArrangement,
)


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    annual_budget: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    parent_department_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("departments.id"), nullable=True, index=True
    )
    head_employee_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey(
            "employees.id",
            name="fk_departments_head_employee_id",
            use_alter=True,
        ),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    parent_department: Mapped["Department | None"] = relationship(
        "Department",
        remote_side=[id],
        foreign_keys=[parent_department_id],
        back_populates="sub_departments",
    )
    sub_departments: Mapped[list["Department"]] = relationship(
        "Department",
        foreign_keys=[parent_department_id],
        back_populates="parent_department",
    )
    positions: Mapped[list["Position"]] = relationship(
        "Position", back_populates="department"
    )
    employees: Mapped[list["Employee"]] = relationship(
        "Employee",
        back_populates="department",
        foreign_keys="Employee.department_id",
    )


class Position(Base):
    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id"), nullable=False, index=True
    )
    level: Mapped[str] = mapped_column(String(32), default="MID", nullable=False)
    min_salary: Mapped[float] = mapped_column(Float, nullable=False)
    max_salary: Mapped[float] = mapped_column(Float, nullable=False)
    approved_headcount: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    is_critical_role: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    department: Mapped["Department"] = relationship(
        "Department", back_populates="positions"
    )
    employees: Mapped[list["Employee"]] = relationship(
        "Employee", back_populates="position"
    )


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_code: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)

    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    emergency_contact_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    national_id_masked: Mapped[str | None] = mapped_column(String(32), nullable=True)

    hire_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    termination_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    termination_reason: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_promotion_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    status: Mapped[str] = mapped_column(
        String(32), default=EmploymentStatus.ACTIVE.value, nullable=False, index=True
    )
    work_arrangement: Mapped[str] = mapped_column(
        String(32), default=WorkArrangement.HYBRID.value, nullable=False
    )

    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id"), nullable=False, index=True
    )
    position_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("positions.id"), nullable=False, index=True
    )
    manager_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True, index=True
    )

    base_salary: Mapped[float] = mapped_column(Float, nullable=False)
    annual_leave_balance: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)
    sick_leave_balance: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)

    department: Mapped["Department"] = relationship(
        "Department",
        back_populates="employees",
        foreign_keys=[department_id],
        lazy="joined",
    )
    position: Mapped["Position"] = relationship(
        "Position", back_populates="employees", lazy="joined"
    )
    manager: Mapped["Employee | None"] = relationship(
        "Employee", remote_side=[id], foreign_keys=[manager_id]
    )


class EmploymentContract(Base):
    __tablename__ = "employment_contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    contract_type: Mapped[str] = mapped_column(
        String(32), default="FULL_TIME", nullable=False
    )  # FULL_TIME, PART_TIME, CONTRACTOR, INTERN
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    probation_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    weekly_hours: Mapped[float] = mapped_column(Float, default=40.0, nullable=False)
    annual_salary: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="ACTIVE", nullable=False, index=True
    )  # ACTIVE, EXPIRED, TERMINATED, RENEWED
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class JobHistory(Base):
    __tablename__ = "job_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id"), nullable=False
    )
    position_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("positions.id"), nullable=False
    )
    manager_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True
    )
    base_salary: Mapped[float] = mapped_column(Float, nullable=False)
    change_type: Mapped[str] = mapped_column(
        String(32), default="HIRE", nullable=False
    )  # HIRE, PROMOTION, TRANSFER, SALARY_ADJUSTMENT, WORK_ARRANGEMENT, TERMINATION, REHIRE
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class EmployeeQualification(Base):
    __tablename__ = "employee_qualifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    qualification_type: Mapped[str] = mapped_column(
        String(32), default="DEGREE", nullable=False
    )  # DEGREE, CERTIFICATION, LICENSE, TRAINING
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    institution: Mapped[str] = mapped_column(String(160), nullable=False)
    issued_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    credential_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class EmployeeDocument(Base):
    __tablename__ = "employee_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(
        String(32), default="OTHER", nullable=False, index=True
    )  # CONTRACT, IDENTIFICATION, CERTIFICATE, PAYSLIP, POLICY_ACK, OTHER
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_confidential: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class LeaveRequest(Base):
    __tablename__ = "leave_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    leave_type: Mapped[str] = mapped_column(
        String(32), default=LeaveType.ANNUAL.value, nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    days: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default=LeaveStatus.PENDING.value, nullable=False, index=True
    )
    workflow_request_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewed_by_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class AttendanceLog(Base):
    __tablename__ = "attendance_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    hours_worked: Mapped[float] = mapped_column(Float, default=8.0, nullable=False)
    overtime_hours: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PRESENT", nullable=False)
    clock_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    clock_out_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    work_arrangement: Mapped[str | None] = mapped_column(String(32), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)


class PayrollRecord(Base):
    __tablename__ = "payroll_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    pay_period: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # YYYY-MM
    base_pay: Mapped[float] = mapped_column(Float, nullable=False)
    overtime_pay: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    bonus: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    deductions: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_pay: Mapped[float] = mapped_column(Float, nullable=False)
    paid_date: Mapped[date] = mapped_column(Date, nullable=False)

    gross_pay: Mapped[float | None] = mapped_column(Float, nullable=True)
    tax_withheld: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    social_security: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    benefit_deductions: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    employer_benefit_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="PAID", nullable=False, index=True
    )  # DRAFT, FINALIZED, PAID


class BenefitPlan(Base):
    __tablename__ = "benefit_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(140), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(
        String(32), default="HEALTH", nullable=False
    )  # HEALTH, DENTAL, RETIREMENT, WELLNESS, LEARNING
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    employer_monthly_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    employee_monthly_cost: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class EmployeeBenefit(Base):
    __tablename__ = "employee_benefits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    benefit_plan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("benefit_plans.id"), nullable=False, index=True
    )
    coverage_tier: Mapped[str] = mapped_column(
        String(32), default="EMPLOYEE_ONLY", nullable=False
    )  # EMPLOYEE_ONLY, EMPLOYEE_SPOUSE, FAMILY
    enrolled_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default="ACTIVE", nullable=False, index=True
    )  # ACTIVE, CANCELLED, SUSPENDED (paused by offboarding; restored on re-hire)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    benefit_plan: Mapped["BenefitPlan"] = relationship("BenefitPlan", lazy="joined")


class EssRequest(Base):
    __tablename__ = "ess_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=False, index=True
    )
    request_type: Mapped[str] = mapped_column(
        String(48), nullable=False, index=True
    )  # WORK_ARRANGEMENT_CHANGE, PROFILE_UPDATE, EMPLOYMENT_CERTIFICATE, BENEFIT_CHANGE, OTHER
    subject: Mapped[str] = mapped_column(String(180), nullable=False)
    details: Mapped[str] = mapped_column(Text, nullable=False)
    requested_value: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), default="PENDING", nullable=False, index=True
    )  # PENDING, APPROVED, REJECTED
    workflow_request_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewed_by_employee_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("employees.id"), nullable=True
    )
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CoreHrAuditLog(Base):
    __tablename__ = "core_hr_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
