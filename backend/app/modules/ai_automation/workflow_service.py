from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import LeaveStatus, WorkflowStatus
from app.modules.ai_automation.models import WorkflowRequest
from app.modules.ai_automation.schemas import LeaveWorkflowTaskOut
from app.modules.auth.models import User
from app.modules.core_hr.models import Employee, LeaveRequest
from app.modules.core_hr.schemas import LeaveDecisionRequest, LeaveRequestOut
from app.modules.core_hr.time_leave_service import decide_leave_request


def _assigned_leave_tasks(current_user: User):
    if current_user.employee_id is None:
        raise HTTPException(status_code=403, detail="Your account is not linked to an employee.")

    return (
        select(WorkflowRequest, LeaveRequest, Employee)
        .join(LeaveRequest, LeaveRequest.workflow_request_id == WorkflowRequest.id)
        .join(Employee, Employee.id == LeaveRequest.employee_id)
        .where(
            WorkflowRequest.request_type == "LEAVE_REQUEST",
            WorkflowRequest.approver_employee_id == current_user.employee_id,
            WorkflowRequest.requester_employee_id == LeaveRequest.employee_id,
            Employee.manager_id == current_user.employee_id,
            Employee.id != current_user.employee_id,
        )
    )


def list_pending_leave_tasks(db: Session, current_user: User) -> list[LeaveWorkflowTaskOut]:
    rows = db.execute(
        _assigned_leave_tasks(current_user)
        .where(
            WorkflowRequest.status == WorkflowStatus.PENDING.value,
            LeaveRequest.status == LeaveStatus.PENDING.value,
        )
        .order_by(WorkflowRequest.created_at.desc(), WorkflowRequest.id.desc())
    )
    return [
        LeaveWorkflowTaskOut(
            id=workflow.id,
            employee_name=f"{employee.first_name} {employee.last_name}",
            leave_type=leave.leave_type,
            start_date=leave.start_date,
            end_date=leave.end_date,
            days=leave.days,
            reason=leave.reason,
        )
        for workflow, leave, employee in rows
    ]


def decide_leave_task(
    db: Session, workflow_id: int, payload: LeaveDecisionRequest, current_user: User
) -> LeaveRequestOut:
    row = db.execute(
        _assigned_leave_tasks(current_user).where(WorkflowRequest.id == workflow_id)
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Assigned leave task not found.")

    workflow, leave, _ = row
    if workflow.status != WorkflowStatus.PENDING.value:
        raise HTTPException(status_code=409, detail="This leave task is no longer pending.")
    return decide_leave_request(db, leave.id, payload, current_user)
