"""1.2.1 Employee Information Management (HRIS) Service Layer."""

from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
import re
import uuid
from zipfile import BadZipFile, ZipFile

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import BACKEND_DIR
from app.core.enums import EmploymentStatus
from app.core.events import event_bus
from app.modules.auth.models import User
from app.modules.core_hr.access import (
    can_view_sensitive_employee,
    can_view_strict_pii,
    is_hr_admin,
    is_self,
    record_audit_log,
)
from app.modules.core_hr.models import (
    BenefitPlan,
    Department,
    Employee,
    EmployeeBenefit,
    EmployeeDocument,
    EmployeeQualification,
    EmploymentContract,
    JobHistory,
    Position,
)
from app.modules.core_hr.schemas import (
    EmployeeCreate,
    EmployeeDirectoryItemOut,
    EmployeeDocumentOut,
    EmployeeProfileOut,
    EmployeeUpdate,
    EmploymentContractCreate,
    EmploymentContractOut,
    JobHistoryCreate,
    JobHistoryOut,
    PaginatedEmployeesOut,
    QualificationCreate,
    QualificationOut,
)

UPLOADS_ROOT = (BACKEND_DIR / "uploads" / "core_hr").resolve()
MAX_DOCUMENT_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".png", ".jpg", ".jpeg", ".doc", ".docx", ".csv"}
DOCUMENT_SIGNATURES = {
    ".pdf": b"%PDF-",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
    ".doc": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",
}
DOCUMENT_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
ALLOWED_CATEGORIES = {
    "CONTRACT",
    "IDENTIFICATION",
    "CERTIFICATE",
    "PAYSLIP",
    "POLICY_ACK",
    "OTHER",
}
# Benefit enrollments paused by offboarding; restored to ACTIVE if the employee is re-hired.
BENEFIT_SUSPENDED = "SUSPENDED"


def _restore_employment_on_rehire(db: Session, emp: Employee, today: date) -> None:
    """Re-issue an active contract and restore offboarding-suspended benefits for a re-hire."""
    has_active_contract = db.scalar(
        select(EmploymentContract.id).where(
            EmploymentContract.employee_id == emp.id,
            EmploymentContract.status == "ACTIVE",
        )
    )
    if has_active_contract is None:
        last_contract = db.scalars(
            select(EmploymentContract)
            .where(EmploymentContract.employee_id == emp.id)
            .order_by(EmploymentContract.start_date.desc(), EmploymentContract.id.desc())
        ).first()
        db.add(
            EmploymentContract(
                employee_id=emp.id,
                contract_type=last_contract.contract_type if last_contract else "FULL_TIME",
                start_date=today,
                weekly_hours=last_contract.weekly_hours if last_contract else 40.0,
                annual_salary=emp.base_salary,
                status="ACTIVE",
                notes="Employment contract re-issued on re-hire.",
            )
        )

    suspended = db.scalars(
        select(EmployeeBenefit).where(
            EmployeeBenefit.employee_id == emp.id,
            EmployeeBenefit.status == BENEFIT_SUSPENDED,
        )
    ).all()
    restored_plan_ids: set[int] = set()
    for enrollment in suspended:
        plan = db.get(BenefitPlan, enrollment.benefit_plan_id)
        already_active = enrollment.benefit_plan_id in restored_plan_ids or db.scalar(
            select(EmployeeBenefit.id).where(
                EmployeeBenefit.employee_id == emp.id,
                EmployeeBenefit.benefit_plan_id == enrollment.benefit_plan_id,
                EmployeeBenefit.status == "ACTIVE",
            )
        )
        if plan is not None and plan.is_active and not already_active:
            enrollment.status = "ACTIVE"
            restored_plan_ids.add(enrollment.benefit_plan_id)
        else:
            enrollment.status = "CANCELLED"


def _full_name(emp: Employee) -> str:
    return f"{emp.first_name} {emp.last_name}".strip()


def _to_directory_item(
    emp: Employee, manager_names: dict[int, str]
) -> EmployeeDirectoryItemOut:
    return EmployeeDirectoryItemOut(
        id=emp.id,
        employee_code=emp.employee_code,
        first_name=emp.first_name,
        last_name=emp.last_name,
        full_name=_full_name(emp),
        email=emp.email,
        phone=emp.phone,
        department_id=emp.department_id,
        department_name=emp.department.name if emp.department else "Unknown",
        position_id=emp.position_id,
        position_title=emp.position.title if emp.position else "Unknown",
        manager_id=emp.manager_id,
        manager_name=manager_names.get(emp.manager_id) if emp.manager_id else None,
        status=emp.status,
        work_arrangement=emp.work_arrangement,
        hire_date=emp.hire_date,
    )


def _next_employee_code(db: Session) -> str:
    max_id = db.scalar(select(func.max(Employee.id))) or 0
    candidate_num = max_id + 1
    while True:
        code = f"EMP-{candidate_num:04d}"
        exists = db.scalar(select(Employee.id).where(Employee.employee_code == code))
        if exists is None:
            return code
        candidate_num += 1


def _check_manager_cycle(db: Session, employee_id: int, new_manager_id: int | None) -> None:
    if new_manager_id is None:
        return
    if new_manager_id == employee_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An employee cannot be their own manager.",
        )
    visited = {employee_id}
    cursor = new_manager_id
    while cursor is not None:
        if cursor in visited:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Circular reporting relationship detected in manager hierarchy.",
            )
        visited.add(cursor)
        cursor = db.scalar(select(Employee.manager_id).where(Employee.id == cursor))


def list_employees(
    db: Session,
    *,
    search: str | None = None,
    department_id: int | None = None,
    status_filter: str | None = None,
    work_arrangement: str | None = None,
    manager_id: int | None = None,
    limit: int = 25,
    offset: int = 0,
) -> PaginatedEmployeesOut:
    stmt = select(Employee).options(
        joinedload(Employee.department),
        joinedload(Employee.position),
    )

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.join(Position, Employee.position_id == Position.id).where(
            or_(
                Employee.first_name.ilike(pattern),
                Employee.last_name.ilike(pattern),
                Employee.email.ilike(pattern),
                Employee.employee_code.ilike(pattern),
                Position.title.ilike(pattern),
            )
        )
    if department_id is not None:
        stmt = stmt.where(Employee.department_id == department_id)
    if status_filter:
        stmt = stmt.where(Employee.status == status_filter)
    if work_arrangement:
        stmt = stmt.where(Employee.work_arrangement == work_arrangement)
    if manager_id is not None:
        stmt = stmt.where(Employee.manager_id == manager_id)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    employees = db.scalars(
        stmt.order_by(Employee.employee_code.asc()).offset(offset).limit(limit)
    ).all()

    mgr_ids = {e.manager_id for e in employees if e.manager_id is not None}
    manager_names: dict[int, str] = {}
    if mgr_ids:
        mgr_rows = db.execute(
            select(Employee.id, Employee.first_name, Employee.last_name).where(
                Employee.id.in_(mgr_ids)
            )
        ).all()
        manager_names = {r.id: f"{r.first_name} {r.last_name}" for r in mgr_rows}

    return PaginatedEmployeesOut(
        items=[_to_directory_item(e, manager_names) for e in employees],
        total=total,
        limit=limit,
        offset=offset,
    )


def get_employee_profile(
    db: Session, employee_id: int, current_user: User
) -> EmployeeProfileOut:
    emp = db.scalar(
        select(Employee)
        .options(joinedload(Employee.department), joinedload(Employee.position))
        .where(Employee.id == employee_id)
    )
    if emp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee not found.",
        )

    sensitive_allowed = can_view_sensitive_employee(db, current_user, emp)
    strict_pii_allowed = can_view_strict_pii(current_user, emp)
    mgr_name: str | None = None
    if emp.manager_id:
        mgr = db.get(Employee, emp.manager_id)
        if mgr:
            mgr_name = _full_name(mgr)

    # Direct reports (sanitized directory entries)
    reports = db.scalars(
        select(Employee)
        .options(joinedload(Employee.department), joinedload(Employee.position))
        .where(
            Employee.manager_id == emp.id,
            Employee.status != EmploymentStatus.TERMINATED.value,
        )
        .order_by(Employee.first_name.asc())
    ).all()
    direct_reports_out = [_to_directory_item(r, {emp.id: _full_name(emp)}) for r in reports]

    # Qualifications are professional credentials visible on profile
    quals = db.scalars(
        select(EmployeeQualification)
        .where(EmployeeQualification.employee_id == emp.id)
        .order_by(EmployeeQualification.issued_date.desc())
    ).all()
    quals_out = [QualificationOut.model_validate(q) for q in quals]

    contracts_out: list[EmploymentContractOut] = []
    history_out: list[JobHistoryOut] = []
    documents_out: list[EmployeeDocumentOut] = []

    if sensitive_allowed:
        contracts = db.scalars(
            select(EmploymentContract)
            .where(EmploymentContract.employee_id == emp.id)
            .order_by(EmploymentContract.start_date.desc())
        ).all()
        contracts_out = [EmploymentContractOut.model_validate(c) for c in contracts]

        history_rows = db.scalars(
            select(JobHistory)
            .where(JobHistory.employee_id == emp.id)
            .order_by(JobHistory.effective_date.desc(), JobHistory.id.desc())
        ).all()
        dept_map = {d.id: d.name for d in db.scalars(select(Department)).all()}
        pos_map = {p.id: p.title for p in db.scalars(select(Position)).all()}
        hist_mgr_ids = {h.manager_id for h in history_rows if h.manager_id is not None}
        hist_mgr_map: dict[int, str] = {}
        if hist_mgr_ids:
            for r in db.execute(
                select(Employee.id, Employee.first_name, Employee.last_name).where(
                    Employee.id.in_(hist_mgr_ids)
                )
            ).all():
                hist_mgr_map[r.id] = f"{r.first_name} {r.last_name}"

        history_out = [
            JobHistoryOut(
                id=h.id,
                employee_id=h.employee_id,
                department_id=h.department_id,
                department_name=dept_map.get(h.department_id, "Unknown"),
                position_id=h.position_id,
                position_title=pos_map.get(h.position_id, "Unknown"),
                manager_id=h.manager_id,
                manager_name=hist_mgr_map.get(h.manager_id) if h.manager_id else None,
                base_salary=h.base_salary,
                change_type=h.change_type,
                effective_date=h.effective_date,
                notes=h.notes,
                created_at=h.created_at,
            )
            for h in history_rows
        ]

        doc_stmt = select(EmployeeDocument).where(EmployeeDocument.employee_id == emp.id)
        if not is_hr_admin(current_user) and not is_self(current_user, emp.id):
            doc_stmt = doc_stmt.where(EmployeeDocument.is_confidential.is_(False))
        docs = db.scalars(doc_stmt.order_by(EmployeeDocument.uploaded_at.desc())).all()
        documents_out = [EmployeeDocumentOut.model_validate(d) for d in docs]

    return EmployeeProfileOut(
        id=emp.id,
        employee_code=emp.employee_code,
        first_name=emp.first_name,
        last_name=emp.last_name,
        full_name=_full_name(emp),
        email=emp.email,
        phone=emp.phone,
        department_id=emp.department_id,
        department_name=emp.department.name if emp.department else "Unknown",
        position_id=emp.position_id,
        position_title=emp.position.title if emp.position else "Unknown",
        manager_id=emp.manager_id,
        manager_name=mgr_name,
        status=emp.status,
        work_arrangement=emp.work_arrangement,
        hire_date=emp.hire_date,
        termination_date=emp.termination_date if sensitive_allowed else None,
        termination_reason=emp.termination_reason if sensitive_allowed else None,
        last_promotion_date=emp.last_promotion_date,
        can_view_sensitive=sensitive_allowed,
        date_of_birth=emp.date_of_birth if strict_pii_allowed else None,
        address=emp.address if strict_pii_allowed else None,
        emergency_contact_name=emp.emergency_contact_name if sensitive_allowed else None,
        emergency_contact_phone=emp.emergency_contact_phone if sensitive_allowed else None,
        national_id_masked=emp.national_id_masked if strict_pii_allowed else None,
        base_salary=emp.base_salary if sensitive_allowed else None,
        annual_leave_balance=emp.annual_leave_balance if sensitive_allowed else None,
        sick_leave_balance=emp.sick_leave_balance if sensitive_allowed else None,
        contracts=contracts_out,
        job_history=history_out,
        qualifications=quals_out,
        documents=documents_out,
        direct_reports=direct_reports_out,
    )


def create_employee(
    db: Session, payload: EmployeeCreate, current_user: User
) -> EmployeeProfileOut:
    dept = db.get(Department, payload.department_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found.")
    pos = db.get(Position, payload.position_id)
    if pos is None:
        raise HTTPException(status_code=404, detail="Position not found.")
    if pos.department_id != dept.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Position '{pos.title}' belongs to a different department than '{dept.name}'.",
        )
    if payload.manager_id is not None and db.get(Employee, payload.manager_id) is None:
        raise HTTPException(status_code=404, detail="Manager employee not found.")

    email_norm = payload.email.strip().lower()
    if db.scalar(select(Employee.id).where(Employee.email == email_norm)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An employee with this email already exists.",
        )

    emp_code = (
        payload.employee_code.strip().upper()
        if payload.employee_code and payload.employee_code.strip()
        else _next_employee_code(db)
    )
    if db.scalar(select(Employee.id).where(Employee.employee_code == emp_code)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Employee code '{emp_code}' is already in use.",
        )

    emp = Employee(
        employee_code=emp_code,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        email=email_norm,
        phone=payload.phone,
        date_of_birth=payload.date_of_birth,
        address=payload.address,
        emergency_contact_name=payload.emergency_contact_name,
        emergency_contact_phone=payload.emergency_contact_phone,
        national_id_masked=payload.national_id_masked,
        hire_date=payload.hire_date,
        status=payload.status,
        work_arrangement=payload.work_arrangement,
        department_id=payload.department_id,
        position_id=payload.position_id,
        manager_id=payload.manager_id,
        base_salary=payload.base_salary,
        annual_leave_balance=payload.annual_leave_balance,
        sick_leave_balance=payload.sick_leave_balance,
    )
    db.add(emp)
    db.flush()

    db.add(
        EmploymentContract(
            employee_id=emp.id,
            contract_type=payload.contract_type,
            start_date=payload.hire_date,
            probation_end_date=payload.hire_date + timedelta(days=90),
            weekly_hours=payload.weekly_hours,
            annual_salary=payload.base_salary,
            status="ACTIVE",
            notes="Initial employment contract created at hire.",
        )
    )
    db.add(
        JobHistory(
            employee_id=emp.id,
            department_id=emp.department_id,
            position_id=emp.position_id,
            manager_id=emp.manager_id,
            base_salary=emp.base_salary,
            change_type="HIRE",
            effective_date=emp.hire_date,
            notes="Initial hire record.",
        )
    )
    record_audit_log(
        db,
        user=current_user,
        action="EMPLOYEE_CREATED",
        entity_type="Employee",
        entity_id=emp.id,
        summary=f"Created employee {emp.employee_code} ({_full_name(emp)}) in {dept.name} as {pos.title}.",
    )
    db.commit()

    event_bus.publish(
        "employee.created",
        {
            "employee_id": emp.id,
            "employee_code": emp.employee_code,
            "department_id": emp.department_id,
            "position_id": emp.position_id,
        },
        db=db,
    )
    return get_employee_profile(db, emp.id, current_user)


def update_employee(
    db: Session, employee_id: int, payload: EmployeeUpdate, current_user: User
) -> EmployeeProfileOut:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")

    update_data = payload.model_dump(exclude_unset=True)
    change_note = update_data.pop("change_note", None)

    if "email" in update_data and update_data["email"] is not None:
        email_norm = update_data["email"].strip().lower()
        existing = db.scalar(
            select(Employee.id).where(
                Employee.email == email_norm, Employee.id != employee_id
            )
        )
        if existing is not None:
            raise HTTPException(status_code=409, detail="Email is already in use.")
        update_data["email"] = email_norm

    if "department_id" in update_data and update_data["department_id"] is not None:
        if db.get(Department, update_data["department_id"]) is None:
            raise HTTPException(status_code=404, detail="Department not found.")
    if "position_id" in update_data and update_data["position_id"] is not None:
        if db.get(Position, update_data["position_id"]) is None:
            raise HTTPException(status_code=404, detail="Position not found.")

    target_dept_id = update_data.get("department_id") or emp.department_id
    target_pos_id = update_data.get("position_id") or emp.position_id
    target_pos = db.get(Position, target_pos_id)
    if target_pos is not None and target_pos.department_id != target_dept_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Position '{target_pos.title}' does not belong to the selected department.",
        )

    if (
        update_data.get("status") == EmploymentStatus.TERMINATED.value
        and current_user.employee_id == employee_id
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot terminate your own active HR Admin account.",
        )

    if update_data.get("termination_date") is not None and update_data["termination_date"] < emp.hire_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Termination date cannot be before the hire date.",
        )

    if "manager_id" in update_data:
        new_mgr = update_data["manager_id"]
        if new_mgr is not None and db.get(Employee, new_mgr) is None:
            raise HTTPException(status_code=404, detail="Manager employee not found.")
        _check_manager_cycle(db, employee_id, new_mgr)

    old_dept = emp.department_id
    old_pos = emp.position_id
    old_salary = emp.base_salary
    old_status = emp.status
    old_arrangement = emp.work_arrangement
    old_email = emp.email

    for field, value in update_data.items():
        setattr(emp, field, value)

    # Keep linked auth User email synchronized if employee email changed
    if emp.email != old_email:
        linked_users = db.scalars(
            select(User).where(User.employee_id == emp.id)
        ).all()
        for u in linked_users:
            email_conflict = db.scalar(
                select(User.id).where(User.email == emp.email, User.id != u.id)
            )
            if email_conflict is None:
                u.email = emp.email

    today = date.today()
    change_type: str | None = None
    if emp.status == EmploymentStatus.TERMINATED.value and old_status != EmploymentStatus.TERMINATED.value:
        if emp.termination_date is None:
            emp.termination_date = today
        active_contracts = db.scalars(
            select(EmploymentContract).where(
                EmploymentContract.employee_id == emp.id,
                EmploymentContract.status == "ACTIVE",
            )
        ).all()
        for c in active_contracts:
            c.status = "TERMINATED"
            c.end_date = emp.termination_date
        # Cancel active benefit enrollments & revoke User login access on offboarding
        active_benefits = db.scalars(
            select(EmployeeBenefit).where(
                EmployeeBenefit.employee_id == emp.id,
                EmployeeBenefit.status == "ACTIVE",
            )
        ).all()
        for b in active_benefits:
            # SUSPENDED (not CANCELLED) so the enrollments can be restored on re-hire.
            b.status = BENEFIT_SUSPENDED
        linked_users = db.scalars(
            select(User).where(User.employee_id == emp.id)
        ).all()
        for u in linked_users:
            u.is_active = False
        change_type = "TERMINATION"
    elif emp.status != EmploymentStatus.TERMINATED.value and old_status == EmploymentStatus.TERMINATED.value:
        emp.termination_date = None
        emp.termination_reason = None
        for u in db.scalars(select(User).where(User.employee_id == emp.id)).all():
            u.is_active = True
        _restore_employment_on_rehire(db, emp, today)
        change_type = "REHIRE"
    elif emp.position_id != old_pos and emp.base_salary > old_salary:
        # New position with a pay increase (in any department) is a promotion.
        change_type = "PROMOTION"
        emp.last_promotion_date = today
    elif emp.position_id != old_pos or emp.department_id != old_dept:
        # Lateral move (new position and/or department without a raise).
        change_type = "TRANSFER"
    elif emp.base_salary != old_salary:
        change_type = "SALARY_ADJUSTMENT"
    elif emp.work_arrangement != old_arrangement:
        change_type = "WORK_ARRANGEMENT"

    # Keep active employment contract salary synchronized on raises/promotions
    if emp.base_salary != old_salary and emp.status != EmploymentStatus.TERMINATED.value:
        active_contracts = db.scalars(
            select(EmploymentContract).where(
                EmploymentContract.employee_id == emp.id,
                EmploymentContract.status == "ACTIVE",
            )
        ).all()
        for c in active_contracts:
            c.annual_salary = emp.base_salary

    if change_type is not None:
        db.add(
            JobHistory(
                employee_id=emp.id,
                department_id=emp.department_id,
                position_id=emp.position_id,
                manager_id=emp.manager_id,
                base_salary=emp.base_salary,
                change_type=change_type,
                effective_date=emp.termination_date if change_type == "TERMINATION" and emp.termination_date else today,
                notes=change_note or f"Automated history record ({change_type}).",
            )
        )

    record_audit_log(
        db,
        user=current_user,
        action=f"EMPLOYEE_{change_type or 'UPDATED'}",
        entity_type="Employee",
        entity_id=emp.id,
        summary=change_note or f"Updated HRIS profile for {emp.employee_code} ({_full_name(emp)}).",
    )
    db.commit()

    if change_type == "TERMINATION":
        event_bus.publish(
            "employee.offboarding_started",
            {
                "employee_id": emp.id,
                "employee_code": emp.employee_code,
                "termination_date": emp.termination_date.isoformat() if emp.termination_date else None,
                "termination_reason": emp.termination_reason,
            },
            db=db,
        )
    else:
        event_bus.publish(
            "employee.updated",
            {"employee_id": emp.id, "change_type": change_type or "PROFILE"},
            db=db,
        )

    return get_employee_profile(db, emp.id, current_user)


def add_contract(
    db: Session,
    employee_id: int,
    payload: EmploymentContractCreate,
    current_user: User,
) -> EmploymentContractOut:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")

    if payload.status == "ACTIVE":
        existing_active = db.scalars(
            select(EmploymentContract).where(
                EmploymentContract.employee_id == employee_id,
                EmploymentContract.status == "ACTIVE",
            )
        ).all()
        for prev in existing_active:
            prev.status = "RENEWED"

    contract = EmploymentContract(
        employee_id=employee_id,
        contract_type=payload.contract_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        probation_end_date=payload.probation_end_date,
        weekly_hours=payload.weekly_hours,
        annual_salary=payload.annual_salary,
        status=payload.status,
        notes=payload.notes,
    )
    db.add(contract)
    record_audit_log(
        db,
        user=current_user,
        action="CONTRACT_CREATED",
        entity_type="EmploymentContract",
        entity_id=employee_id,
        summary=f"Added {payload.contract_type} contract for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(contract)
    return EmploymentContractOut.model_validate(contract)


def add_job_history(
    db: Session,
    employee_id: int,
    payload: JobHistoryCreate,
    current_user: User,
) -> JobHistoryOut:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    dept = db.get(Department, payload.department_id)
    pos = db.get(Position, payload.position_id)
    if dept is None or pos is None:
        raise HTTPException(status_code=404, detail="Department or Position not found.")

    entry = JobHistory(
        employee_id=employee_id,
        department_id=payload.department_id,
        position_id=payload.position_id,
        manager_id=payload.manager_id,
        base_salary=payload.base_salary,
        change_type=payload.change_type,
        effective_date=payload.effective_date,
        notes=payload.notes,
    )
    db.add(entry)
    record_audit_log(
        db,
        user=current_user,
        action="JOB_HISTORY_ADDED",
        entity_type="JobHistory",
        entity_id=employee_id,
        summary=f"Logged {payload.change_type} history entry for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(entry)

    mgr_name = None
    if entry.manager_id:
        mgr = db.get(Employee, entry.manager_id)
        if mgr:
            mgr_name = _full_name(mgr)

    return JobHistoryOut(
        id=entry.id,
        employee_id=entry.employee_id,
        department_id=entry.department_id,
        department_name=dept.name,
        position_id=entry.position_id,
        position_title=pos.title,
        manager_id=entry.manager_id,
        manager_name=mgr_name,
        base_salary=entry.base_salary,
        change_type=entry.change_type,
        effective_date=entry.effective_date,
        notes=entry.notes,
        created_at=entry.created_at,
    )


def add_qualification(
    db: Session,
    employee_id: int,
    payload: QualificationCreate,
    current_user: User,
) -> QualificationOut:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")
    if not is_hr_admin(current_user) and not is_self(current_user, employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR Admins or the employee themselves can add qualifications.",
        )

    qual = EmployeeQualification(
        employee_id=employee_id,
        qualification_type=payload.qualification_type,
        title=payload.title.strip(),
        institution=payload.institution.strip(),
        issued_date=payload.issued_date,
        expiry_date=payload.expiry_date,
        credential_id=payload.credential_id,
        notes=payload.notes,
    )
    db.add(qual)
    record_audit_log(
        db,
        user=current_user,
        action="QUALIFICATION_ADDED",
        entity_type="EmployeeQualification",
        entity_id=employee_id,
        summary=f"Added {qual.qualification_type} '{qual.title}' ({qual.institution}) for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(qual)
    return QualificationOut.model_validate(qual)


def delete_qualification(
    db: Session, employee_id: int, qualification_id: int, current_user: User
) -> None:
    if not is_hr_admin(current_user) and not is_self(current_user, employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to remove this qualification.",
        )
    qual = db.get(EmployeeQualification, qualification_id)
    if qual is None or qual.employee_id != employee_id:
        raise HTTPException(status_code=404, detail="Qualification not found.")
    emp = db.get(Employee, employee_id)
    emp_code = emp.employee_code if emp else f"employee #{employee_id}"
    record_audit_log(
        db,
        user=current_user,
        action="QUALIFICATION_REMOVED",
        entity_type="EmployeeQualification",
        entity_id=employee_id,
        summary=f"Removed {qual.qualification_type} '{qual.title}' for {emp_code}.",
    )
    db.delete(qual)
    db.commit()


def _sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned or "document.bin"


def valid_document_content(extension: str, data: bytes) -> bool:
    signature = DOCUMENT_SIGNATURES.get(extension)
    if signature is not None:
        return data.startswith(signature)
    if extension == ".docx":
        try:
            with ZipFile(BytesIO(data)) as archive:
                return (
                    {"[Content_Types].xml", "word/document.xml"} <= set(archive.namelist())
                    and sum(file.file_size for file in archive.infolist()) <= 4 * MAX_DOCUMENT_BYTES
                )
        except BadZipFile:
            return False
    if extension in {".txt", ".csv"}:
        try:
            return all(character.isprintable() or character in "\r\n\t" for character in data.decode("utf-8-sig"))
        except UnicodeDecodeError:
            return False
    return False


def upload_employee_document(
    db: Session,
    *,
    employee_id: int,
    title: str,
    category: str,
    is_confidential: bool,
    upload_file: UploadFile,
    current_user: User,
) -> EmployeeDocumentOut:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="Employee not found.")

    if not is_hr_admin(current_user) and not is_self(current_user, employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR Admins or the employee themselves can upload personnel documents.",
        )

    cat_upper = category.strip().upper()
    if cat_upper not in ALLOWED_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid document category. Allowed: {', '.join(sorted(ALLOWED_CATEGORIES))}.",
        )

    original_name = _sanitize_filename(upload_file.filename or "document.txt")
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    raw_bytes = upload_file.file.read(MAX_DOCUMENT_BYTES + 1)
    if len(raw_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw_bytes) > MAX_DOCUMENT_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the maximum allowed size of 5 MB.",
        )
    if not valid_document_content(ext, raw_bytes):
        raise HTTPException(status_code=400, detail="Document content does not match its file type.")

    UPLOADS_ROOT.mkdir(parents=True, exist_ok=True)
    disk_name = f"emp{employee_id}_{uuid.uuid4().hex[:10]}_{original_name}"
    dest_path = (UPLOADS_ROOT / disk_name).resolve()
    if not str(dest_path).startswith(str(UPLOADS_ROOT)):
        raise HTTPException(status_code=400, detail="Invalid file path.")
    dest_path.write_bytes(raw_bytes)

    rel_path = str(Path("uploads") / "core_hr" / disk_name)
    doc = EmployeeDocument(
        employee_id=employee_id,
        category=cat_upper,
        title=title.strip() or original_name,
        file_name=original_name,
        stored_path=rel_path,
        mime_type=DOCUMENT_MIME_TYPES[ext],
        file_size_bytes=len(raw_bytes),
        is_confidential=is_confidential if is_hr_admin(current_user) else False,
        uploaded_by_user_id=current_user.id,
    )
    db.add(doc)
    record_audit_log(
        db,
        user=current_user,
        action="DOCUMENT_UPLOADED",
        entity_type="EmployeeDocument",
        entity_id=employee_id,
        summary=f"Uploaded document '{doc.title}' ({original_name}) for {emp.employee_code}.",
    )
    db.commit()
    db.refresh(doc)
    return EmployeeDocumentOut.model_validate(doc)


def get_document_for_download(
    db: Session, document_id: int, current_user: User
) -> tuple[EmployeeDocument, Path]:
    doc = db.get(EmployeeDocument, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    emp = db.get(Employee, doc.employee_id)
    if emp is None:
        raise HTTPException(status_code=404, detail="Document owner not found.")

    if not is_hr_admin(current_user):
        if doc.is_confidential and not is_self(current_user, emp.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Confidential document access denied.",
            )
        if not can_view_sensitive_employee(db, current_user, emp):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this employee's documents.",
            )

    abs_path = (BACKEND_DIR / doc.stored_path).resolve()
    if not str(abs_path).startswith(str(UPLOADS_ROOT)) or not abs_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Stored document file is missing from server storage.",
        )

    return doc, abs_path


def delete_employee_document(
    db: Session, document_id: int, current_user: User
) -> None:
    doc = db.get(EmployeeDocument, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    if not is_hr_admin(current_user):
        # Employees may only remove non-confidential files they uploaded themselves;
        # HR-issued records (contracts, confidential files) stay under HR control.
        if (
            not is_self(current_user, doc.employee_id)
            or doc.is_confidential
            or doc.uploaded_by_user_id != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete non-confidential documents you uploaded yourself.",
            )
    abs_path = (BACKEND_DIR / doc.stored_path).resolve()
    if str(abs_path).startswith(str(UPLOADS_ROOT)) and abs_path.is_file():
        try:
            abs_path.unlink()
        except OSError:
            pass
    record_audit_log(
        db,
        user=current_user,
        action="DOCUMENT_DELETED",
        entity_type="EmployeeDocument",
        entity_id=doc.employee_id,
        summary=f"Deleted document '{doc.title}' ({doc.file_name}).",
    )
    db.delete(doc)
    db.commit()
