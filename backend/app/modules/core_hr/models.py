"""
Module 1 (Person 1): Core HR & Workforce Administration — Anchor Models.

TEAM CONTRACT:
- Anchor columns below are read by Module 3 (Analytics) and Module 4 (AI Copilot).
  Keep existing column names/types intact; add new nullable/defaulted columns freely.
- TODO (Person 1 - Stage 1): Add domain sub-tables here as you build features 1.2.1–1.2.5:
    * EmploymentContract (1.2.1)
    * JobHistory / CompensationHistory (1.2.1)
    * EmployeeDocument (1.2.1 / 1.2.5)
    * BenefitPlan & EmployeeBenefit (1.2.4)
"""

from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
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
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    positions: Mapped[list["Position"]] = relationship(
        "Position", back_populates="department"
    )
    employees: Mapped[list["Employee"]] = relationship(
        "Employee", back_populates="department"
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

    department: Mapped["Department"] = relationship(
        "Department", back_populates="positions"
    )
    employees: Mapped[list["Employee"]] = relationship(
        "Employee", back_populates="position"
    )


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True)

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

    department: Mapped["Department"] = relationship(
        "Department", back_populates="employees", lazy="joined"
    )
    position: Mapped["Position"] = relationship(
        "Position", back_populates="employees", lazy="joined"
    )
    manager: Mapped["Employee | None"] = relationship(
        "Employee", remote_side=[id], foreign_keys=[manager_id]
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
