"""
Bidirectional EventBus listener synchronizing Module 4 (AI Workflow Engine) decisions
back into Module 1's LeaveRequest and EssRequest domain records.
"""

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import LeaveStatus, LeaveType, WorkArrangement
from app.core.events import event_bus
from app.modules.core_hr.models import Employee, EssRequest, JobHistory, LeaveRequest


def _apply_workflow_decision(payload: dict[str, Any], db: Session | None) -> None:
    if db is None:
        return
    wf_id = payload.get("workflow_request_id")
    raw_status = str(payload.get("status") or payload.get("decision") or "").upper()
    if wf_id is None or raw_status not in {"APPROVED", "REJECTED"}:
        return

    reviewer_emp_id = payload.get("reviewer_employee_id") or payload.get("approver_employee_id")
    comment = payload.get("comment") or payload.get("review_comment")
    now = datetime.now(timezone.utc)

    # 1. Sync pending LeaveRequest linked to this workflow_request_id
    leave = db.scalar(
        select(LeaveRequest).where(
            LeaveRequest.workflow_request_id == int(wf_id),
            LeaveRequest.status == LeaveStatus.PENDING.value,
        )
    )
    if leave is not None:
        emp = db.get(Employee, leave.employee_id)
        if emp is not None and raw_status == LeaveStatus.APPROVED.value:
            if leave.leave_type == LeaveType.ANNUAL.value:
                emp.annual_leave_balance = round(
                    max(emp.annual_leave_balance - leave.days, 0.0), 2
                )
            elif leave.leave_type == LeaveType.SICK.value:
                emp.sick_leave_balance = round(
                    max(emp.sick_leave_balance - leave.days, 0.0), 2
                )
        leave.status = raw_status
        leave.reviewed_by_employee_id = reviewer_emp_id
        leave.reviewed_at = now
        if comment:
            leave.review_comment = str(comment)
        db.flush()

    # 2. Sync pending EssRequest linked to this workflow_request_id
    ess_req = db.scalar(
        select(EssRequest).where(
            EssRequest.workflow_request_id == int(wf_id),
            EssRequest.status == "PENDING",
        )
    )
    if ess_req is not None:
        ess_req.status = raw_status
        ess_req.reviewed_by_employee_id = reviewer_emp_id
        ess_req.reviewed_at = now
        if comment:
            ess_req.review_comment = str(comment)

        if (
            raw_status == "APPROVED"
            and ess_req.request_type == "WORK_ARRANGEMENT_CHANGE"
            and ess_req.requested_value in {w.value for w in WorkArrangement}
        ):
            emp = db.get(Employee, ess_req.employee_id)
            if emp is not None:
                emp.work_arrangement = ess_req.requested_value
                db.add(
                    JobHistory(
                        employee_id=emp.id,
                        department_id=emp.department_id,
                        position_id=emp.position_id,
                        manager_id=emp.manager_id,
                        base_salary=emp.base_salary,
                        change_type="WORK_ARRANGEMENT",
                        effective_date=date.today(),
                        notes=f"Workflow-approved ESS change to {ess_req.requested_value}.",
                    )
                )
        db.flush()


def register_core_hr_event_subscribers() -> None:
    for evt in ("workflow.decided", "workflow.approved", "workflow.rejected"):
        event_bus.subscribe(evt, _apply_workflow_decision)
