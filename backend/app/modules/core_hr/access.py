"""RBAC, row-level authorization, workflow sync, and audit logging helpers for Module 1."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import Role, WorkflowStatus
from app.modules.ai_automation.models import WorkflowRequest
from app.modules.auth.models import User
from app.modules.core_hr.models import CoreHrAuditLog, Employee


def is_hr_admin(user: User) -> bool:
    return Role(user.role) == Role.HR_ADMIN


def is_manager(user: User) -> bool:
    return Role(user.role) == Role.MANAGER


def is_self(user: User, employee_id: int) -> bool:
    return user.employee_id is not None and user.employee_id == employee_id


def get_direct_report_ids(db: Session, manager_employee_id: int | None) -> set[int]:
    if manager_employee_id is None:
        return set()
    rows = db.scalars(
        select(Employee.id).where(Employee.manager_id == manager_employee_id)
    ).all()
    return set(rows)


def can_view_strict_pii(user: User, target_employee: Employee) -> bool:
    """
    Data-minimization policy for strict personal identifiers (DOB, National ID, home address):
    accessible ONLY to HR_ADMIN and the employee themselves (excluded from line managers).
    """
    return is_hr_admin(user) or is_self(user, target_employee.id)


def can_view_sensitive_employee(
    db: Session, user: User, target_employee: Employee
) -> bool:
    """
    Privacy policy:
    - HR_ADMIN: full visibility across all employees
    - EMPLOYEE / MANAGER: full visibility on own record
    - MANAGER: visibility on direct reports' operational & profile data
    """
    if is_hr_admin(user):
        return True
    if is_self(user, target_employee.id):
        return True
    if is_manager(user) and user.employee_id is not None:
        return target_employee.manager_id == user.employee_id
    return False


def can_approve_for_employee(
    db: Session, user: User, target_employee: Employee
) -> bool:
    """HR_ADMIN can approve any request; MANAGER can approve only their direct reports (not themselves)."""
    if is_hr_admin(user):
        return True
    if is_manager(user) and user.employee_id is not None:
        return (
            target_employee.manager_id == user.employee_id
            and target_employee.id != user.employee_id
        )
    return False


def require_linked_employee_id(user: User) -> int:
    if user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your user account is not linked to an employee profile.",
        )
    return user.employee_id


def record_audit_log(
    db: Session,
    *,
    user: User,
    action: str,
    entity_type: str,
    entity_id: int | None,
    summary: str,
) -> CoreHrAuditLog:
    entry = CoreHrAuditLog(
        actor_user_id=user.id,
        actor_email=user.email,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        summary=summary,
    )
    db.add(entry)
    return entry


def sync_workflow_request_status(
    db: Session, workflow_request_id: int | None, decision: str
) -> None:
    """Keep Module 4's WorkflowRequest synchronized when Core HR approves/rejects a request."""
    if workflow_request_id is None:
        return
    wf = db.get(WorkflowRequest, workflow_request_id)
    if wf is None:
        return
    if decision == "APPROVED":
        wf.status = WorkflowStatus.APPROVED.value
    elif decision == "REJECTED":
        wf.status = WorkflowStatus.REJECTED.value
    elif decision == "CANCELLED":
        wf.status = WorkflowStatus.CANCELLED.value
