"""1.2.5 Employee Self-Service (ESS) & Core HR Audit Log Service Layer."""

from datetime import date, datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import LeaveStatus, WorkArrangement
from app.core.events import event_bus
from app.core.workflow_hook import workflow_hook
from app.modules.auth.models import User
from app.modules.core_hr.access import (
    can_approve_for_employee,
    get_direct_report_ids,
    is_hr_admin,
    is_manager,
    record_audit_log,
    require_linked_employee_id,
    sync_workflow_request_status,
)
from app.modules.core_hr.hris_service import get_employee_profile
from app.modules.core_hr.models import (
    CoreHrAuditLog,
    Employee,
    EssRequest,
    JobHistory,
    LeaveRequest,
)
from app.modules.core_hr.payroll_service import (
    list_employee_benefits,
    list_payroll_records,
)
from app.modules.core_hr.schemas import (
    CoreHrAuditLogOut,
    EmployeeProfileOut,
    EssDashboardOut,
    EssRequestCreate,
    EssRequestDecision,
    EssRequestOut,
    EssSelfProfileUpdate,
)
from app.modules.core_hr.time_leave_service import (
    get_attendance_summary,
    get_leave_balance,
    list_attendance,
    list_leave_requests,
)


def _ess_request_to_out(
    req: EssRequest, emp: Employee, reviewer_names: dict[int, str]
) -> EssRequestOut:
    return EssRequestOut(
        id=req.id,
        employee_id=req.employee_id,
        employee_name=f"{emp.first_name} {emp.last_name}",
        employee_code=emp.employee_code,
        department_name=emp.department.name if emp.department else "Unknown",
        request_type=req.request_type,
        subject=req.subject,
        details=req.details,
        requested_value=req.requested_value,
        status=req.status,
        workflow_request_id=req.workflow_request_id,
        reviewed_by_employee_id=req.reviewed_by_employee_id,
        reviewed_by_name=reviewer_names.get(req.reviewed_by_employee_id)
        if req.reviewed_by_employee_id
        else None,
        review_comment=req.review_comment,
        created_at=req.created_at,
        reviewed_at=req.reviewed_at,
    )


def get_ess_dashboard(db: Session, current_user: User) -> EssDashboardOut:
    emp_id = require_linked_employee_id(current_user)
    profile = get_employee_profile(db, emp_id, current_user)
    leave_bal = get_leave_balance(db, emp_id, current_user)
    att_summary = get_attendance_summary(db, current_user)
    recent_att = list_attendance(db, current_user, employee_id=emp_id, limit=14)
    my_leaves = list_leave_requests(db, current_user, scope="mine")
    my_payslips = list_payroll_records(db, current_user, employee_id=emp_id, limit=12)
    my_benefits = list_employee_benefits(db, current_user, employee_id=emp_id)
    my_requests = list_ess_requests(db, current_user, scope="mine")

    direct_ids = get_direct_report_ids(db, emp_id)
    pending_team_leaves = 0
    pending_team_ess = 0
    if is_hr_admin(current_user):
        pending_team_leaves = (
            db.scalar(
                select(func.count(LeaveRequest.id)).where(
                    LeaveRequest.status == LeaveStatus.PENDING.value
                )
            )
            or 0
        )
        pending_team_ess = (
            db.scalar(
                select(func.count(EssRequest.id)).where(EssRequest.status == "PENDING")
            )
            or 0
        )
    elif is_manager(current_user) and direct_ids:
        pending_team_leaves = (
            db.scalar(
                select(func.count(LeaveRequest.id)).where(
                    LeaveRequest.employee_id.in_(direct_ids),
                    LeaveRequest.status == LeaveStatus.PENDING.value,
                )
            )
            or 0
        )
        pending_team_ess = (
            db.scalar(
                select(func.count(EssRequest.id)).where(
                    EssRequest.employee_id.in_(direct_ids),
                    EssRequest.status == "PENDING",
                )
            )
            or 0
        )

    return EssDashboardOut(
        profile=profile,
        leave_balance=leave_bal,
        today_attendance=att_summary.today_status,
        recent_attendance=recent_att,
        my_leaves=my_leaves,
        my_payslips=my_payslips,
        my_benefits=my_benefits,
        my_requests=my_requests,
        direct_reports_count=len(direct_ids),
        pending_team_leave_approvals=pending_team_leaves,
        pending_team_ess_approvals=pending_team_ess,
    )


def update_my_profile(
    db: Session, payload: EssSelfProfileUpdate, current_user: User
) -> EmployeeProfileOut:
    """Employees can safely self-update contact and emergency info only (no salary/role/status)."""
    emp_id = require_linked_employee_id(current_user)
    emp = db.get(Employee, emp_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="Linked employee profile not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, val in updates.items():
        setattr(emp, field, val)

    record_audit_log(
        db,
        user=current_user,
        action="ESS_PROFILE_UPDATED",
        entity_type="Employee",
        entity_id=emp.id,
        summary=f"Employee {emp.employee_code} updated self-service contact/emergency details.",
    )
    db.commit()
    return get_employee_profile(db, emp.id, current_user)


def list_ess_requests(
    db: Session,
    current_user: User,
    *,
    scope: str = "mine",  # "mine", "team", "all"
) -> list[EssRequestOut]:
    stmt = (
        select(EssRequest, Employee)
        .join(Employee, EssRequest.employee_id == Employee.id)
        .options(joinedload(Employee.department))
    )
    if scope == "mine":
        emp_id = require_linked_employee_id(current_user)
        stmt = stmt.where(EssRequest.employee_id == emp_id)
    elif scope == "team":
        if is_hr_admin(current_user):
            pass
        elif is_manager(current_user):
            direct_ids = get_direct_report_ids(db, current_user.employee_id)
            if not direct_ids:
                return []
            stmt = stmt.where(EssRequest.employee_id.in_(direct_ids))
        else:
            return []
    else:
        if not is_hr_admin(current_user):
            emp_id = require_linked_employee_id(current_user)
            visible = {emp_id}
            if is_manager(current_user):
                visible |= get_direct_report_ids(db, emp_id)
            stmt = stmt.where(EssRequest.employee_id.in_(visible))

    rows = db.execute(
        stmt.order_by(EssRequest.created_at.desc(), EssRequest.id.desc())
    ).all()

    rev_ids = {
        r.reviewed_by_employee_id for r, _ in rows if r.reviewed_by_employee_id is not None
    }
    rev_names: dict[int, str] = {}
    if rev_ids:
        for row in db.execute(
            select(Employee.id, Employee.first_name, Employee.last_name).where(
                Employee.id.in_(rev_ids)
            )
        ).all():
            rev_names[row.id] = f"{row.first_name} {row.last_name}"

    return [_ess_request_to_out(req, emp, rev_names) for req, emp in rows]


def submit_ess_request(
    db: Session, payload: EssRequestCreate, current_user: User
) -> EssRequestOut:
    emp_id = require_linked_employee_id(current_user)
    emp = db.scalar(
        select(Employee)
        .options(joinedload(Employee.department))
        .where(Employee.id == emp_id)
    )
    if emp is None:
        raise HTTPException(status_code=404, detail="Linked employee not found.")

    if payload.request_type == "WORK_ARRANGEMENT_CHANGE":
        valid_arr = {w.value for w in WorkArrangement}
        if not payload.requested_value or payload.requested_value.upper() not in valid_arr:
            raise HTTPException(
                status_code=400,
                detail=f"requested_value must be one of: {', '.join(sorted(valid_arr))}.",
            )
        requested_val = payload.requested_value.upper()
        if requested_val == emp.work_arrangement:
            raise HTTPException(
                status_code=400,
                detail=f"You are already on a {requested_val} work arrangement.",
            )
    else:
        requested_val = payload.requested_value

    wf_id = workflow_hook.submit_request(
        db,
        request_type="ESS_REQUEST",
        requester_employee_id=emp.id,
        approver_employee_id=emp.manager_id,
        title=f"{payload.subject} — {emp.first_name} {emp.last_name}",
        payload={
            "request_type": payload.request_type,
            "requested_value": requested_val,
            "details": payload.details,
        },
    )

    req = EssRequest(
        employee_id=emp.id,
        request_type=payload.request_type,
        subject=payload.subject.strip(),
        details=payload.details.strip(),
        requested_value=requested_val,
        status="PENDING",
        workflow_request_id=wf_id,
    )
    db.add(req)
    record_audit_log(
        db,
        user=current_user,
        action="ESS_REQUEST_SUBMITTED",
        entity_type="EssRequest",
        entity_id=emp.id,
        summary=f"Submitted ESS request ({payload.request_type}): {payload.subject}.",
    )
    db.commit()
    db.refresh(req)

    event_bus.publish(
        "ess.request_submitted",
        {
            "ess_request_id": req.id,
            "workflow_request_id": wf_id,
            "employee_id": emp.id,
            "request_type": req.request_type,
        },
        db=db,
    )
    return _ess_request_to_out(req, emp, {})


def decide_ess_request(
    db: Session,
    request_id: int,
    payload: EssRequestDecision,
    current_user: User,
) -> EssRequestOut:
    req = db.get(EssRequest, request_id)
    if req is None:
        raise HTTPException(status_code=404, detail="ESS request not found.")

    emp = db.scalar(
        select(Employee)
        .options(joinedload(Employee.department))
        .where(Employee.id == req.employee_id)
    )
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")

    if not can_approve_for_employee(db, current_user, emp):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR Admins or the employee's direct manager can decide this request.",
        )

    if req.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"ESS request is already {req.status}.",
        )

    req.status = payload.decision
    req.reviewed_by_employee_id = current_user.employee_id
    req.reviewed_at = datetime.now(timezone.utc)
    req.review_comment = payload.comment

    # Automatically apply approved work-arrangement changes
    if (
        payload.decision == "APPROVED"
        and req.request_type == "WORK_ARRANGEMENT_CHANGE"
        and req.requested_value in {w.value for w in WorkArrangement}
    ):
        emp.work_arrangement = req.requested_value
        db.add(
            JobHistory(
                employee_id=emp.id,
                department_id=emp.department_id,
                position_id=emp.position_id,
                manager_id=emp.manager_id,
                base_salary=emp.base_salary,
                change_type="WORK_ARRANGEMENT",
                effective_date=date.today(),
                notes=f"Approved ESS work arrangement change to {req.requested_value}.",
            )
        )

    sync_workflow_request_status(db, req.workflow_request_id, payload.decision)
    record_audit_log(
        db,
        user=current_user,
        action=f"ESS_REQUEST_{payload.decision}",
        entity_type="EssRequest",
        entity_id=req.id,
        summary=f"{payload.decision} ESS request '{req.subject}' for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(req)

    rev_names: dict[int, str] = {}
    if req.reviewed_by_employee_id:
        rev = db.get(Employee, req.reviewed_by_employee_id)
        if rev:
            rev_names[rev.id] = f"{rev.first_name} {rev.last_name}"

    return _ess_request_to_out(req, emp, rev_names)


def list_audit_logs(db: Session, *, limit: int = 100) -> list[CoreHrAuditLogOut]:
    rows = db.scalars(
        select(CoreHrAuditLog)
        .order_by(CoreHrAuditLog.created_at.desc(), CoreHrAuditLog.id.desc())
        .limit(limit)
    ).all()
    return [CoreHrAuditLogOut.model_validate(r) for r in rows]
