"""1.2.3 Time, Attendance & Leave Management Service Layer."""

from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import and_, case, func, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.enums import EmploymentStatus, LeaveStatus, LeaveType
from app.core.events import event_bus
from app.core.workflow_hook import workflow_hook
from app.modules.ai_automation.notification_service import record_leave_decision_notification
from app.modules.auth.models import User
from app.modules.core_hr.access import (
    can_approve_for_employee,
    get_direct_report_ids,
    is_hr_admin,
    is_manager,
    is_self,
    record_audit_log,
    require_linked_employee_id,
    sync_workflow_request_status,
)
from app.modules.core_hr.models import AttendanceLog, Employee, LeaveRequest
from app.modules.core_hr.schemas import (
    AttendanceClockInRequest,
    AttendanceClockOutRequest,
    AttendanceLogOut,
    AttendanceManualCreate,
    AttendanceSummaryOut,
    LeaveBalanceOut,
    LeaveDecisionRequest,
    LeaveRequestCreate,
    LeaveRequestOut,
)


def _count_business_days(start_dt: date, end_dt: date) -> float:
    days = 0
    cursor = start_dt
    while cursor <= end_dt:
        if cursor.weekday() < 5:  # Mon-Fri
            days += 1
        cursor += timedelta(days=1)
    return float(days)


def _attendance_to_out(log: AttendanceLog, emp: Employee) -> AttendanceLogOut:
    return AttendanceLogOut(
        id=log.id,
        employee_id=log.employee_id,
        employee_name=f"{emp.first_name} {emp.last_name}",
        employee_code=emp.employee_code,
        department_name=emp.department.name if emp.department else "Unknown",
        work_date=log.work_date,
        hours_worked=log.hours_worked,
        overtime_hours=log.overtime_hours,
        status=log.status,
        clock_in_at=log.clock_in_at,
        clock_out_at=log.clock_out_at,
        work_arrangement=log.work_arrangement or emp.work_arrangement,
        notes=log.notes,
    )


def _leave_to_out(
    leave: LeaveRequest, emp: Employee, reviewer_names: dict[int, str]
) -> LeaveRequestOut:
    return LeaveRequestOut(
        id=leave.id,
        employee_id=leave.employee_id,
        employee_name=f"{emp.first_name} {emp.last_name}",
        employee_code=emp.employee_code,
        department_name=emp.department.name if emp.department else "Unknown",
        leave_type=leave.leave_type,
        start_date=leave.start_date,
        end_date=leave.end_date,
        days=leave.days,
        reason=leave.reason,
        status=leave.status,
        workflow_request_id=leave.workflow_request_id,
        reviewed_by_employee_id=leave.reviewed_by_employee_id,
        reviewed_by_name=reviewer_names.get(leave.reviewed_by_employee_id)
        if leave.reviewed_by_employee_id
        else None,
        reviewed_at=leave.reviewed_at,
        review_comment=leave.review_comment,
        created_at=leave.created_at,
    )


def _visible_employee_ids(db: Session, current_user: User) -> set[int] | None:
    """Returns None for HR_ADMIN (all visible), or explicit set of visible employee IDs."""
    if is_hr_admin(current_user):
        return None
    visible: set[int] = set()
    if current_user.employee_id is not None:
        visible.add(current_user.employee_id)
    if is_manager(current_user):
        visible |= get_direct_report_ids(db, current_user.employee_id)
    return visible


def clock_in(
    db: Session, payload: AttendanceClockInRequest, current_user: User
) -> AttendanceLogOut:
    emp_id = require_linked_employee_id(current_user)
    emp = db.scalar(
        select(Employee)
        .options(joinedload(Employee.department))
        .where(Employee.id == emp_id)
    )
    if emp is None:
        raise HTTPException(status_code=404, detail="Linked employee not found.")

    today = date.today()
    existing = db.scalar(
        select(AttendanceLog).where(
            AttendanceLog.employee_id == emp_id,
            AttendanceLog.work_date == today,
        )
    )
    if existing is not None:
        if existing.clock_out_at is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You are already clocked in for today.",
            )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Today's attendance shift has already been completed.",
        )

    now = datetime.now(timezone.utc)
    log = AttendanceLog(
        employee_id=emp_id,
        work_date=today,
        hours_worked=0.0,
        overtime_hours=0.0,
        status="PRESENT",
        clock_in_at=now,
        clock_out_at=None,
        work_arrangement=payload.work_arrangement or emp.work_arrangement,
        notes=payload.notes,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return _attendance_to_out(log, emp)


def clock_out(
    db: Session, payload: AttendanceClockOutRequest, current_user: User
) -> AttendanceLogOut:
    emp_id = require_linked_employee_id(current_user)
    emp = db.scalar(
        select(Employee)
        .options(joinedload(Employee.department))
        .where(Employee.id == emp_id)
    )
    if emp is None:
        raise HTTPException(status_code=404, detail="Linked employee not found.")

    today = date.today()
    log = db.scalar(
        select(AttendanceLog).where(
            AttendanceLog.employee_id == emp_id,
            AttendanceLog.work_date == today,
        )
    )
    if log is None or log.clock_in_at is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No active clock-in found for today. Please clock in first.",
        )
    if log.clock_out_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already clocked out for today.",
        )

    now = datetime.now(timezone.utc)
    clock_in_utc = (
        log.clock_in_at.replace(tzinfo=timezone.utc)
        if log.clock_in_at.tzinfo is None
        else log.clock_in_at
    )
    elapsed_hours = max((now - clock_in_utc).total_seconds() / 3600.0, 0.25)
    hours_rounded = round(elapsed_hours, 2)
    overtime = round(max(hours_rounded - 8.0, 0.0), 2)

    log.clock_out_at = now
    log.hours_worked = hours_rounded
    log.overtime_hours = overtime
    if payload.notes:
        log.notes = payload.notes
    db.commit()
    db.refresh(log)
    return _attendance_to_out(log, emp)


def log_manual_attendance(
    db: Session, payload: AttendanceManualCreate, current_user: User
) -> AttendanceLogOut:
    emp = db.scalar(
        select(Employee)
        .options(joinedload(Employee.department))
        .where(Employee.id == payload.employee_id)
    )
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")

    if not is_hr_admin(current_user):
        direct_ids = get_direct_report_ids(db, current_user.employee_id)
        if emp.id not in direct_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers can only log manual attendance for their direct reports.",
            )

    existing = db.scalar(
        select(AttendanceLog).where(
            AttendanceLog.employee_id == payload.employee_id,
            AttendanceLog.work_date == payload.work_date,
        )
    )
    if existing is not None:
        existing.hours_worked = payload.hours_worked
        existing.overtime_hours = payload.overtime_hours
        existing.status = payload.status
        existing.work_arrangement = payload.work_arrangement or emp.work_arrangement
        existing.notes = payload.notes
        log = existing
    else:
        log = AttendanceLog(
            employee_id=payload.employee_id,
            work_date=payload.work_date,
            hours_worked=payload.hours_worked,
            overtime_hours=payload.overtime_hours,
            status=payload.status,
            work_arrangement=payload.work_arrangement or emp.work_arrangement,
            notes=payload.notes,
        )
        db.add(log)

    record_audit_log(
        db,
        user=current_user,
        action="ATTENDANCE_RECORDED",
        entity_type="AttendanceLog",
        entity_id=emp.id,
        summary=f"Recorded {payload.status} attendance ({payload.hours_worked}h, {payload.overtime_hours}h OT) for {emp.employee_code} on {payload.work_date}.",
    )
    db.commit()
    db.refresh(log)
    return _attendance_to_out(log, emp)


def list_attendance(
    db: Session,
    current_user: User,
    *,
    employee_id: int | None = None,
    department_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 100,
) -> list[AttendanceLogOut]:
    visible_ids = _visible_employee_ids(db, current_user)
    if visible_ids is not None and len(visible_ids) == 0:
        return []

    stmt = (
        select(AttendanceLog, Employee)
        .join(Employee, AttendanceLog.employee_id == Employee.id)
        .options(joinedload(Employee.department))
    )
    if visible_ids is not None:
        stmt = stmt.where(AttendanceLog.employee_id.in_(visible_ids))
    if employee_id is not None:
        if visible_ids is not None and employee_id not in visible_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view this employee's attendance.",
            )
        stmt = stmt.where(AttendanceLog.employee_id == employee_id)
    if department_id is not None:
        stmt = stmt.where(Employee.department_id == department_id)
    if date_from is not None:
        stmt = stmt.where(AttendanceLog.work_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(AttendanceLog.work_date <= date_to)

    rows = db.execute(
        stmt.order_by(AttendanceLog.work_date.desc(), AttendanceLog.id.desc()).limit(limit)
    ).all()
    return [_attendance_to_out(log, emp) for log, emp in rows]


def get_attendance_summary(db: Session, current_user: User) -> AttendanceSummaryOut:
    visible_ids = _visible_employee_ids(db, current_user)
    if visible_ids is not None and len(visible_ids) == 0:
        return AttendanceSummaryOut(
            total_logs=0,
            total_hours_worked=0.0,
            total_overtime_hours=0.0,
            present_count=0,
            absent_count=0,
            work_arrangement_breakdown={"ONSITE": 0, "HYBRID": 0, "REMOTE": 0},
            today_status=None,
        )

    agg_stmt = select(
        func.count(AttendanceLog.id).label("cnt"),
        func.coalesce(func.sum(AttendanceLog.hours_worked), 0.0).label("hours"),
        func.coalesce(func.sum(AttendanceLog.overtime_hours), 0.0).label("ot"),
        func.coalesce(
            func.sum(
                case(
                    (AttendanceLog.status.in_(["PRESENT", "REMOTE"]), 1),
                    else_=0,
                )
            ),
            0,
        ).label("present_cnt"),
        func.coalesce(
            func.sum(case((AttendanceLog.status == "ABSENT", 1), else_=0)),
            0,
        ).label("absent_cnt"),
    )
    if visible_ids is not None:
        agg_stmt = agg_stmt.where(AttendanceLog.employee_id.in_(visible_ids))

    agg_row = db.execute(agg_stmt).one()
    total_logs = int(agg_row.cnt or 0)
    total_hours = round(float(agg_row.hours or 0.0), 2)
    total_ot = round(float(agg_row.ot or 0.0), 2)
    present_cnt = int(agg_row.present_cnt or 0)
    absent_cnt = int(agg_row.absent_cnt or 0)

    # Flexible work arrangement breakdown across visible active employees
    emp_stmt = (
        select(Employee.work_arrangement, func.count(Employee.id).label("cnt"))
        .where(Employee.status != EmploymentStatus.TERMINATED.value)
        .group_by(Employee.work_arrangement)
    )
    if visible_ids is not None:
        emp_stmt = emp_stmt.where(Employee.id.in_(visible_ids))
    breakdown: dict[str, int] = {"ONSITE": 0, "HYBRID": 0, "REMOTE": 0}
    for arr_val, cnt_val in db.execute(emp_stmt).all():
        breakdown[arr_val] = int(cnt_val)

    today_status: AttendanceLogOut | None = None
    if current_user.employee_id is not None:
        today = date.today()
        row = db.execute(
            select(AttendanceLog, Employee)
            .join(Employee, AttendanceLog.employee_id == Employee.id)
            .options(joinedload(Employee.department))
            .where(
                AttendanceLog.employee_id == current_user.employee_id,
                AttendanceLog.work_date == today,
            )
        ).first()
        if row:
            today_status = _attendance_to_out(row[0], row[1])

    return AttendanceSummaryOut(
        total_logs=total_logs,
        total_hours_worked=total_hours,
        total_overtime_hours=total_ot,
        present_count=present_cnt,
        absent_count=absent_cnt,
        work_arrangement_breakdown=breakdown,
        today_status=today_status,
    )


def get_leave_balance(
    db: Session, employee_id: int, current_user: User
) -> LeaveBalanceOut:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")

    visible_ids = _visible_employee_ids(db, current_user)
    if visible_ids is not None and employee_id not in visible_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this employee's leave balance.",
        )

    pending_annual = sum(
        db.scalars(
            select(LeaveRequest.days).where(
                LeaveRequest.employee_id == employee_id,
                LeaveRequest.leave_type == LeaveType.ANNUAL.value,
                LeaveRequest.status == LeaveStatus.PENDING.value,
            )
        ).all()
    )
    year_start = date(date.today().year, 1, 1)
    approved_ytd = sum(
        db.scalars(
            select(LeaveRequest.days).where(
                LeaveRequest.employee_id == employee_id,
                LeaveRequest.status == LeaveStatus.APPROVED.value,
                LeaveRequest.start_date >= year_start,
            )
        ).all()
    )
    return LeaveBalanceOut(
        employee_id=emp.id,
        employee_name=f"{emp.first_name} {emp.last_name}",
        annual_leave_balance=round(emp.annual_leave_balance, 2),
        sick_leave_balance=round(emp.sick_leave_balance, 2),
        pending_annual_days=round(pending_annual, 2),
        approved_ytd_days=round(approved_ytd, 2),
    )


def list_leave_requests(
    db: Session,
    current_user: User,
    *,
    scope: str = "visible",  # "mine", "team", "visible"
    status_filter: str | None = None,
) -> list[LeaveRequestOut]:
    stmt = (
        select(LeaveRequest, Employee)
        .join(Employee, LeaveRequest.employee_id == Employee.id)
        .options(joinedload(Employee.department))
    )

    if scope == "mine":
        emp_id = require_linked_employee_id(current_user)
        stmt = stmt.where(LeaveRequest.employee_id == emp_id)
    elif scope == "team":
        if is_hr_admin(current_user):
            pass
        elif is_manager(current_user):
            direct_ids = get_direct_report_ids(db, current_user.employee_id)
            if not direct_ids:
                return []
            stmt = stmt.where(LeaveRequest.employee_id.in_(direct_ids))
        else:
            return []
    else:
        visible_ids = _visible_employee_ids(db, current_user)
        if visible_ids is not None:
            if not visible_ids:
                return []
            stmt = stmt.where(LeaveRequest.employee_id.in_(visible_ids))

    if status_filter:
        stmt = stmt.where(LeaveRequest.status == status_filter)

    rows = db.execute(
        stmt.order_by(LeaveRequest.created_at.desc(), LeaveRequest.id.desc())
    ).all()

    reviewer_ids = {
        lr.reviewed_by_employee_id
        for lr, _ in rows
        if lr.reviewed_by_employee_id is not None
    }
    reviewer_names: dict[int, str] = {}
    if reviewer_ids:
        for r in db.execute(
            select(Employee.id, Employee.first_name, Employee.last_name).where(
                Employee.id.in_(reviewer_ids)
            )
        ).all():
            reviewer_names[r.id] = f"{r.first_name} {r.last_name}"

    return [_leave_to_out(lr, emp, reviewer_names) for lr, emp in rows]


def submit_leave_request(
    db: Session, payload: LeaveRequestCreate, current_user: User
) -> LeaveRequestOut:
    target_emp_id = (
        payload.employee_id
        if payload.employee_id is not None and is_hr_admin(current_user)
        else require_linked_employee_id(current_user)
    )
    if (
        payload.employee_id is not None
        and payload.employee_id != current_user.employee_id
        and not is_hr_admin(current_user)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only submit leave requests for yourself.",
        )

    emp = db.scalar(
        select(Employee)
        .options(joinedload(Employee.department))
        .where(Employee.id == target_emp_id)
    )
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")

    days = _count_business_days(payload.start_date, payload.end_date)
    if days <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected leave date range contains no working days (Mon–Fri).",
        )

    # Check overlapping PENDING or APPROVED leave
    overlap = db.scalar(
        select(LeaveRequest.id).where(
            and_(
                LeaveRequest.employee_id == target_emp_id,
                LeaveRequest.status.in_(
                    [LeaveStatus.PENDING.value, LeaveStatus.APPROVED.value]
                ),
                LeaveRequest.start_date <= payload.end_date,
                LeaveRequest.end_date >= payload.start_date,
            )
        )
    )
    if overlap is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a pending or approved leave request overlapping those dates.",
        )

    # Check leave balance availability
    if payload.leave_type == LeaveType.ANNUAL.value:
        pending_days = sum(
            db.scalars(
                select(LeaveRequest.days).where(
                    LeaveRequest.employee_id == target_emp_id,
                    LeaveRequest.leave_type == LeaveType.ANNUAL.value,
                    LeaveRequest.status == LeaveStatus.PENDING.value,
                )
            ).all()
        )
        available = emp.annual_leave_balance - pending_days
        if days > available:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient annual leave balance. Requested {days:.1f}d, available {max(available, 0.0):.1f}d.",
            )
    elif payload.leave_type == LeaveType.SICK.value:
        pending_sick = sum(
            db.scalars(
                select(LeaveRequest.days).where(
                    LeaveRequest.employee_id == target_emp_id,
                    LeaveRequest.leave_type == LeaveType.SICK.value,
                    LeaveRequest.status == LeaveStatus.PENDING.value,
                )
            ).all()
        )
        available_sick = emp.sick_leave_balance - pending_sick
        if days > available_sick:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient sick leave balance. Requested {days:.1f}d, available {max(available_sick, 0.0):.1f}d.",
            )

    wf_id = workflow_hook.submit_request(
        db,
        request_type="LEAVE_REQUEST",
        requester_employee_id=emp.id,
        approver_employee_id=emp.manager_id,
        title=f"{payload.leave_type.title()} Leave ({emp.first_name} {emp.last_name} — {days:g} days)",
        payload={
            "leave_type": payload.leave_type,
            "start_date": payload.start_date.isoformat(),
            "end_date": payload.end_date.isoformat(),
            "days": days,
            "reason": payload.reason,
        },
    )

    leave = LeaveRequest(
        employee_id=emp.id,
        leave_type=payload.leave_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        days=days,
        reason=payload.reason,
        status=LeaveStatus.PENDING.value,
        workflow_request_id=wf_id,
    )
    db.add(leave)
    record_audit_log(
        db,
        user=current_user,
        action="LEAVE_SUBMITTED",
        entity_type="LeaveRequest",
        entity_id=emp.id,
        summary=f"Submitted {payload.leave_type} leave ({days:g}d, {payload.start_date}..{payload.end_date}) for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(leave)

    event_bus.publish(
        "leave.submitted",
        {
            "leave_request_id": leave.id,
            "workflow_request_id": wf_id,
            "employee_id": emp.id,
            "leave_type": leave.leave_type,
            "days": days,
        },
        db=db,
    )
    return _leave_to_out(leave, emp, {})


def _transition_pending_leave(db: Session, leave: LeaveRequest, decision: str) -> None:
    # Claim the pending request before changing its balance or workflow.
    result = db.execute(
        update(LeaveRequest)
        .where(LeaveRequest.id == leave.id, LeaveRequest.status == LeaveStatus.PENDING.value)
        .values(status=decision)
    )
    if result.rowcount != 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Leave request is no longer pending.",
        )


def decide_leave_request(
    db: Session,
    leave_id: int,
    payload: LeaveDecisionRequest,
    current_user: User,
) -> LeaveRequestOut:
    leave = db.get(LeaveRequest, leave_id)
    if leave is None:
        raise HTTPException(status_code=404, detail="Leave request not found.")

    emp = db.scalar(
        select(Employee)
        .options(joinedload(Employee.department))
        .where(Employee.id == leave.employee_id)
    )
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")

    if not can_approve_for_employee(db, current_user, emp):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR Admins or the employee's direct manager can approve/reject this leave request.",
        )

    if leave.status != LeaveStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Leave request is already {leave.status} and cannot be decided again.",
        )

    _transition_pending_leave(db, leave, payload.decision)
    if payload.decision == LeaveStatus.APPROVED.value:
        # Independent approvals for the same employee must use the latest balance.
        db.refresh(emp, ["annual_leave_balance", "sick_leave_balance"], with_for_update=True)
        if leave.leave_type == LeaveType.ANNUAL.value:
            if leave.days > emp.annual_leave_balance:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Employee no longer has sufficient annual leave balance.",
                )
            emp.annual_leave_balance = round(emp.annual_leave_balance - leave.days, 2)
        elif leave.leave_type == LeaveType.SICK.value:
            if leave.days > emp.sick_leave_balance:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Employee no longer has sufficient sick leave balance.",
                )
            emp.sick_leave_balance = round(emp.sick_leave_balance - leave.days, 2)

    leave.reviewed_by_employee_id = current_user.employee_id
    leave.reviewed_at = datetime.now(timezone.utc)
    leave.review_comment = payload.comment

    sync_workflow_request_status(db, leave.workflow_request_id, payload.decision)

    record_audit_log(
        db,
        user=current_user,
        action=f"LEAVE_{payload.decision}",
        entity_type="LeaveRequest",
        entity_id=leave.id,
        summary=f"{payload.decision} {leave.leave_type} leave ({leave.days:g}d) for {emp.employee_code}.",
    )
    record_leave_decision_notification(db, leave)
    db.commit()
    db.refresh(leave)

    event_name = (
        "leave.approved"
        if payload.decision == LeaveStatus.APPROVED.value
        else "leave.rejected"
    )
    event_bus.publish(
        event_name,
        {
            "leave_request_id": leave.id,
            "workflow_request_id": leave.workflow_request_id,
            "employee_id": emp.id,
            "days": leave.days,
            "status": leave.status,
        },
        db=db,
    )

    reviewer_names: dict[int, str] = {}
    if leave.reviewed_by_employee_id:
        rev = db.get(Employee, leave.reviewed_by_employee_id)
        if rev:
            reviewer_names[rev.id] = f"{rev.first_name} {rev.last_name}"

    return _leave_to_out(leave, emp, reviewer_names)


def cancel_leave_request(db: Session, leave_id: int, current_user: User) -> None:
    leave = db.get(LeaveRequest, leave_id)
    if leave is None:
        raise HTTPException(status_code=404, detail="Leave request not found.")
    if not is_hr_admin(current_user) and not is_self(current_user, leave.employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only cancel your own pending leave requests.",
        )
    if leave.status != LeaveStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel a leave request that is already {leave.status}.",
        )

    # Keep the record (soft-cancel) so the leave history and Module 4 workflow stay traceable.
    _transition_pending_leave(db, leave, LeaveStatus.CANCELLED.value)
    sync_workflow_request_status(db, leave.workflow_request_id, LeaveStatus.CANCELLED.value)
    emp = db.get(Employee, leave.employee_id)
    emp_code = emp.employee_code if emp else f"employee #{leave.employee_id}"
    record_audit_log(
        db,
        user=current_user,
        action="LEAVE_CANCELLED",
        entity_type="LeaveRequest",
        entity_id=leave.id,
        summary=f"Cancelled pending {leave.leave_type} leave request ({leave.days:g}d) for {emp_code}.",
    )
    wf_id = leave.workflow_request_id
    emp_id = leave.employee_id
    db.commit()

    event_bus.publish(
        "leave.cancelled",
        {"leave_request_id": leave_id, "workflow_request_id": wf_id, "employee_id": emp_id},
        db=db,
    )

