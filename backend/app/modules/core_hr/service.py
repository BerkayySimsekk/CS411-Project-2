"""
Module 1 (Core HR & Workforce Administration) Summary Service.

Domain implementations live in cohesive sub-services:
  - hris_service.py       (1.2.1 Employee Information Management & Digital Records)
  - org_service.py        (1.2.2 Organization & Position Management)
  - time_leave_service.py (1.2.3 Time, Attendance & Leave Management)
  - payroll_service.py    (1.2.4 Payroll & Benefits Administration)
  - ess_service.py        (1.2.5 Employee Self-Service & Security Audit Trail)
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import EmploymentStatus, LeaveStatus
from app.modules.auth.models import User
from app.modules.core_hr.models import Department, Employee, LeaveRequest
from app.modules.core_hr.schemas import (
    ModuleStarterSummaryOut,
    RoadmapTaskItem,
    StarterMetric,
)


def get_core_hr_starter_summary(
    db: Session, current_user: User
) -> ModuleStarterSummaryOut:
    active_employees = (
        db.scalar(
            select(func.count(Employee.id)).where(
                Employee.status == EmploymentStatus.ACTIVE.value
            )
        )
        or 0
    )
    department_count = db.scalar(select(func.count(Department.id))) or 0
    pending_leaves = (
        db.scalar(
            select(func.count(LeaveRequest.id)).where(
                LeaveRequest.status == LeaveStatus.PENDING.value
            )
        )
        or 0
    )

    my_leave_balance = (
        f"{current_user.employee.annual_leave_balance:.1f} days"
        if current_user.employee
        else "N/A"
    )

    return ModuleStarterSummaryOut(
        module_id="core-hr",
        module_name="Core HR & Workforce Administration",
        owner_slot="Person 1",
        api_prefix="/api/v1/core-hr",
        metrics=[
            StarterMetric(
                label="Active Employees",
                value=str(active_employees),
                hint="Live count from seeded HRIS employees table",
            ),
            StarterMetric(
                label="Departments",
                value=str(department_count),
                hint="Organizational hierarchy units",
            ),
            StarterMetric(
                label="My Leave Balance",
                value=my_leave_balance,
                hint="Scoped to currently authenticated persona",
            ),
            StarterMetric(
                label="Pending Leave Requests",
                value=str(pending_leaves),
                hint="Connected via workflow_hook contract",
            ),
        ],
        roadmap=[
            RoadmapTaskItem(
                spec_id="1.2.1",
                title="Employee Information Management (HRIS)",
                summary="Employee directory, 360 profile, contracts, job history, and digital records.",
            ),
            RoadmapTaskItem(
                spec_id="1.2.2",
                title="Organization & Position Management",
                summary="Interactive reporting org chart, department/position CRUD, and headcount tracking.",
            ),
            RoadmapTaskItem(
                spec_id="1.2.3",
                title="Time, Attendance & Leave Management",
                summary="Attendance logs, overtime, work arrangements, and leave request balance tracking.",
            ),
            RoadmapTaskItem(
                spec_id="1.2.4",
                title="Payroll & Benefits Administration",
                summary="Salary/bonus/deduction rules, benefit enrollments, monthly payroll runs, and payslips.",
            ),
            RoadmapTaskItem(
                spec_id="1.2.5",
                title="Employee Self-Service (ESS)",
                summary="Personal employee & manager portal for profile updates, payslips, and requests.",
            ),
        ],
    )
