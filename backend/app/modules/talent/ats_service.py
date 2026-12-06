"""2.2.1 Recruitment and applicant tracking.

Owns requisitions, candidates, keyword match scores, and interview scorecards.
Hiring calls Module 1's create_employee so the personnel record, contract, and
audit log stay in Core HR. This module then links the candidate and publishes
candidate.hired.
"""

from datetime import date
from pathlib import Path

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.enums import CandidateStage, EmploymentStatus, RequisitionStatus, Role
from app.core.events import event_bus
from app.modules.ai_automation.onboarding_service import ensure_onboarding_review
from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_manager
from app.modules.core_hr.hris_service import create_employee
from app.modules.core_hr.models import Department, Employee, Position
from app.modules.core_hr.schemas import EmployeeCreate
from app.modules.talent.ats_schemas import (
    CandidateCreate,
    CandidateOut,
    CandidatePage,
    CandidateUpdate,
    HireManagerOut,
    HireManagerPage,
    HireRequest,
    HireResult,
    RequisitionCreate,
    RequisitionOut,
    RequisitionPage,
    RequisitionStatusUpdate,
    ScorecardCreate,
    ScorecardOut,
    SkillRequirement,
    SkillTickUpdate,
)
from app.modules.talent.cv_text import (
    extract_cv_text,
    is_readable_cv,
    read_cv_upload,
    resolve_stored_cv,
    store_cv_bytes,
)
from app.modules.talent.models import (
    Candidate,
    InterviewScorecard,
    JobRequisition,
    PositionSkill,
    Skill,
)

_FORWARD: dict[str, set[str]] = {
    CandidateStage.APPLIED.value: {CandidateStage.SCREENING.value, CandidateStage.REJECTED.value},
    CandidateStage.SCREENING.value: {CandidateStage.INTERVIEW.value, CandidateStage.REJECTED.value},
    CandidateStage.INTERVIEW.value: {CandidateStage.OFFER.value, CandidateStage.REJECTED.value},
    CandidateStage.OFFER.value: {CandidateStage.REJECTED.value},
    CandidateStage.HIRED.value: set(),
    CandidateStage.REJECTED.value: set(),
}
_SCORECARD_STAGES = {CandidateStage.INTERVIEW.value, CandidateStage.OFFER.value}
_TERMINAL = {CandidateStage.HIRED.value, CandidateStage.REJECTED.value}


def _forbid(detail: str) -> None:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def _actor_department_id(db: Session, user: User) -> int | None:
    if user.employee_id is None:
        return None
    return db.scalar(select(Employee.department_id).where(Employee.id == user.employee_id))


def _require_reader(db: Session, user: User, requisition: JobRequisition) -> None:
    if is_hr_admin(user):
        return
    if is_manager(user):
        department_id = _actor_department_id(db, user)
        if department_id is not None and department_id == requisition.department_id:
            return
        _forbid("Managers can open applicant pipelines only for their own department.")
    _forbid("Applicant tracking is available to HR admins and hiring managers.")


def _require_hr(user: User) -> None:
    if not is_hr_admin(user):
        _forbid("Only an HR admin can do this.")


def _get_requisition(db: Session, requisition_id: int) -> JobRequisition:
    requisition = db.get(JobRequisition, requisition_id)
    if requisition is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requisition not found.")
    return requisition


def _get_candidate(db: Session, candidate_id: int) -> Candidate:
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Candidate not found.")
    return candidate


def _position_skills(db: Session, position_id: int) -> list[SkillRequirement]:
    rows = db.execute(
        select(Skill.name, PositionSkill.required_level)
        .join(PositionSkill, PositionSkill.skill_id == Skill.id)
        .where(PositionSkill.position_id == position_id)
        .order_by(Skill.name.asc())
    ).all()
    return [SkillRequirement(name=name, required_level=level) for name, level in rows]


def _position_skill_names(db: Session, position_id: int) -> list[str]:
    return [item.name for item in _position_skills(db, position_id)]


def _match(skill_names: list[str], resume_summary: str | None) -> tuple[float, list[str]]:
    if not skill_names:
        return 0.0, []
    text = (resume_summary or "").lower()
    matched = [name for name in skill_names if name.lower() in text]
    score = round(100.0 * len(matched) / len(skill_names), 1)
    return score, matched


def _hired_count(db: Session, requisition_id: int) -> int:
    return (
        db.scalar(
            select(func.count(Candidate.id)).where(
                Candidate.requisition_id == requisition_id,
                Candidate.stage == CandidateStage.HIRED.value,
            )
        )
        or 0
    )


def _active_count(db: Session, requisition_id: int) -> int:
    return (
        db.scalar(
            select(func.count(Candidate.id)).where(
                Candidate.requisition_id == requisition_id,
                Candidate.stage.notin_(list(_TERMINAL)),
            )
        )
        or 0
    )


def _next_req_code(db: Session, opened_on: date) -> str:
    prefix = f"REQ-{opened_on.year}-"
    codes = db.scalars(
        select(JobRequisition.req_code).where(JobRequisition.req_code.like(f"{prefix}%"))
    ).all()
    highest = 0
    for code in codes:
        tail = code.removeprefix(prefix)
        if tail.isdigit():
            highest = max(highest, int(tail))
    return f"{prefix}{highest + 1:02d}"


def _employee_name(db: Session, employee_id: int) -> str:
    employee = db.get(Employee, employee_id)
    if employee is None:
        return f"Employee #{employee_id}"
    return f"{employee.first_name} {employee.last_name}"


def _scorecards_out(db: Session, candidate_id: int) -> list[ScorecardOut]:
    rows = db.scalars(
        select(InterviewScorecard)
        .where(InterviewScorecard.candidate_id == candidate_id)
        .order_by(InterviewScorecard.created_at.asc(), InterviewScorecard.id.asc())
    ).all()
    return [
        ScorecardOut(
            id=row.id,
            candidate_id=row.candidate_id,
            interviewer_employee_id=row.interviewer_employee_id,
            interviewer_name=_employee_name(db, row.interviewer_employee_id),
            score=row.score,
            notes=row.notes,
            created_at=row.created_at,
        )
        for row in rows
    ]


def _candidate_out(db: Session, candidate: Candidate, skill_names: list[str] | None = None) -> CandidateOut:
    requisition = _get_requisition(db, candidate.requisition_id)
    names = skill_names if skill_names is not None else _position_skill_names(db, requisition.position_id)
    score, matched = _match(names, candidate.resume_summary)
    hired_code = None
    if candidate.hired_employee_id is not None:
        hired = db.get(Employee, candidate.hired_employee_id)
        hired_code = hired.employee_code if hired else None
    source = candidate.score_source if candidate.score_source in {"FILE", "MANUAL"} else None
    return CandidateOut(
        id=candidate.id,
        requisition_id=candidate.requisition_id,
        full_name=candidate.full_name,
        email=candidate.email,
        phone=candidate.phone,
        stage=candidate.stage,
        match_score=score,
        matched_skills=matched,
        position_skill_names=names,
        resume_summary=candidate.resume_summary,
        score_source=source,
        cv_filename=candidate.cv_filename,
        applied_date=candidate.applied_date,
        hired_date=candidate.hired_date,
        hired_employee_id=candidate.hired_employee_id,
        hired_employee_code=hired_code,
        allowed_next_stages=sorted(_FORWARD.get(candidate.stage, set())),
        scorecards=_scorecards_out(db, candidate.id),
    )


def _requisition_out(db: Session, requisition: JobRequisition) -> RequisitionOut:
    department = db.get(Department, requisition.department_id)
    position = db.get(Position, requisition.position_id)
    return RequisitionOut(
        id=requisition.id,
        req_code=requisition.req_code,
        title=requisition.title,
        department_id=requisition.department_id,
        department_name=department.name if department else "",
        position_id=requisition.position_id,
        position_title=position.title if position else "",
        position_level=position.level if position else "",
        position_description=(position.description or None) if position else None,
        salary_min=position.min_salary if position else 0.0,
        salary_max=position.max_salary if position else 0.0,
        skills=_position_skills(db, requisition.position_id),
        status=requisition.status,
        openings=requisition.openings,
        hired_count=_hired_count(db, requisition.id),
        active_candidate_count=_active_count(db, requisition.id),
        opened_date=requisition.opened_date,
        closed_date=requisition.closed_date,
    )


def list_requisitions(
    db: Session,
    user: User,
    *,
    limit: int,
    offset: int,
    status_filter: str | None,
) -> RequisitionPage:
    if Role(user.role) == Role.EMPLOYEE:
        _forbid("Applicant tracking is available to HR admins and hiring managers.")
    stmt = select(JobRequisition)
    if is_manager(user) and not is_hr_admin(user):
        department_id = _actor_department_id(db, user)
        if department_id is None:
            _forbid("Your account is not linked to a department.")
        stmt = stmt.where(JobRequisition.department_id == department_id)
    elif not is_hr_admin(user):
        _forbid("Applicant tracking is available to HR admins and hiring managers.")
    if status_filter:
        if status_filter not in {item.value for item in RequisitionStatus}:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unknown requisition status.")
        stmt = stmt.where(JobRequisition.status == status_filter)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(JobRequisition.opened_date.desc(), JobRequisition.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return RequisitionPage(
        items=[_requisition_out(db, row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_requisition(db: Session, user: User, payload: RequisitionCreate) -> RequisitionOut:
    _require_hr(user)
    department = db.get(Department, payload.department_id)
    if department is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")
    position = db.get(Position, payload.position_id)
    if position is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Position not found.")
    if position.department_id != department.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="That position belongs to a different department.",
        )
    opened_on = date.today()
    requisition = JobRequisition(
        req_code=_next_req_code(db, opened_on),
        title=payload.title.strip(),
        department_id=department.id,
        position_id=position.id,
        status=RequisitionStatus.OPEN.value,
        openings=payload.openings,
        opened_date=opened_on,
    )
    db.add(requisition)
    db.commit()
    db.refresh(requisition)
    return _requisition_out(db, requisition)


def update_requisition_status(
    db: Session, user: User, requisition_id: int, payload: RequisitionStatusUpdate
) -> RequisitionOut:
    _require_hr(user)
    requisition = _get_requisition(db, requisition_id)
    requisition.status = payload.status
    if payload.status == RequisitionStatus.CLOSED.value:
        requisition.closed_date = requisition.closed_date or date.today()
    else:
        requisition.closed_date = None
    db.commit()
    db.refresh(requisition)
    return _requisition_out(db, requisition)


def get_requisition(db: Session, user: User, requisition_id: int) -> RequisitionOut:
    requisition = _get_requisition(db, requisition_id)
    _require_reader(db, user, requisition)
    return _requisition_out(db, requisition)


def list_candidates(
    db: Session,
    user: User,
    requisition_id: int,
    *,
    limit: int,
    offset: int,
) -> CandidatePage:
    requisition = _get_requisition(db, requisition_id)
    _require_reader(db, user, requisition)
    skill_names = _position_skill_names(db, requisition.position_id)
    total = (
        db.scalar(select(func.count(Candidate.id)).where(Candidate.requisition_id == requisition_id))
        or 0
    )
    stage_rank = case(
        (Candidate.stage == CandidateStage.APPLIED.value, 0),
        (Candidate.stage == CandidateStage.SCREENING.value, 1),
        (Candidate.stage == CandidateStage.INTERVIEW.value, 2),
        (Candidate.stage == CandidateStage.OFFER.value, 3),
        (Candidate.stage == CandidateStage.HIRED.value, 4),
        (Candidate.stage == CandidateStage.REJECTED.value, 5),
        else_=9,
    )
    rows = db.scalars(
        select(Candidate)
        .where(Candidate.requisition_id == requisition_id)
        .order_by(stage_rank, Candidate.match_score.desc(), Candidate.full_name.asc())
        .offset(offset)
        .limit(limit)
    ).all()
    return CandidatePage(
        items=[_candidate_out(db, row, skill_names) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


def create_candidate(db: Session, user: User, payload: CandidateCreate) -> CandidateOut:
    requisition = _get_requisition(db, payload.requisition_id)
    _require_reader(db, user, requisition)
    if requisition.status != RequisitionStatus.OPEN.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Candidates can be added only while the requisition is open.",
        )
    existing = db.scalar(
        select(Candidate.id).where(
            Candidate.requisition_id == requisition.id,
            Candidate.email == payload.email,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already on the requisition.",
        )
    skill_names = _position_skill_names(db, requisition.position_id)
    score, _matched = _match(skill_names, payload.resume_summary)
    candidate = Candidate(
        requisition_id=requisition.id,
        full_name=payload.full_name.strip(),
        email=payload.email,
        stage=CandidateStage.APPLIED.value,
        match_score=score,
        resume_summary=payload.resume_summary,
        applied_date=payload.applied_date or date.today(),
    )
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return _candidate_out(db, candidate, skill_names)


def _prepare_new_candidate(
    db: Session,
    user: User,
    *,
    requisition_id: int,
    full_name: str,
    email: str,
    phone: str | None,
    applied_date: date | None,
) -> tuple[JobRequisition, Candidate, list[str]]:
    payload = CandidateCreate(
        requisition_id=requisition_id,
        full_name=full_name,
        email=email,
        applied_date=applied_date,
    )
    requisition = _get_requisition(db, payload.requisition_id)
    _require_reader(db, user, requisition)
    if requisition.status != RequisitionStatus.OPEN.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Candidates can be added only while the requisition is open.",
        )
    existing = db.scalar(
        select(Candidate.id).where(
            Candidate.requisition_id == requisition.id,
            Candidate.email == payload.email,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already on the requisition.",
        )
    cleaned_phone = (phone or "").strip() or None
    if cleaned_phone and len(cleaned_phone) > 40:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Phone is too long.")
    skill_names = _position_skill_names(db, requisition.position_id)
    candidate = Candidate(
        requisition_id=requisition.id,
        full_name=payload.full_name.strip(),
        email=payload.email,
        phone=cleaned_phone,
        stage=CandidateStage.APPLIED.value,
        match_score=0.0,
        applied_date=payload.applied_date or date.today(),
    )
    return requisition, candidate, skill_names


def _write_cv(candidate: Candidate, filename: str, data: bytes, mime: str, skill_names: list[str]) -> None:
    if candidate.id is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Candidate was not saved.")
    try:
        text = extract_cv_text(filename, data)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This CV could not be read. Upload a .txt, .docx, or a text PDF.",
        ) from exc
    previous = candidate.cv_storage_path
    relative = store_cv_bytes(candidate.id, filename, data)
    if previous and previous != relative:
        try:
            resolve_stored_cv(previous).unlink(missing_ok=True)
        except HTTPException:
            old = Path(previous)
            if old.is_file():
                old.unlink(missing_ok=True)
    candidate.cv_filename = filename
    candidate.cv_storage_path = relative
    candidate.cv_mime = mime
    if is_readable_cv(text):
        candidate.resume_summary = text.strip()
        candidate.score_source = "FILE"
    else:
        candidate.resume_summary = None
        candidate.score_source = "MANUAL"
    score, _matched = _match(skill_names, candidate.resume_summary)
    candidate.match_score = score


def create_candidate_with_cv(
    db: Session,
    user: User,
    *,
    requisition_id: int,
    full_name: str,
    email: str,
    phone: str | None,
    applied_date: date | None,
    upload: UploadFile,
) -> CandidateOut:
    filename, data, mime = read_cv_upload(upload)
    _requisition, candidate, skill_names = _prepare_new_candidate(
        db,
        user,
        requisition_id=requisition_id,
        full_name=full_name,
        email=email,
        phone=phone,
        applied_date=applied_date,
    )
    db.add(candidate)
    db.flush()
    _write_cv(candidate, filename, data, mime, skill_names)
    db.commit()
    db.refresh(candidate)
    return _candidate_out(db, candidate, skill_names)


def replace_candidate_cv(db: Session, user: User, candidate_id: int, upload: UploadFile) -> CandidateOut:
    filename, data, mime = read_cv_upload(upload)
    candidate = _get_candidate(db, candidate_id)
    requisition = _get_requisition(db, candidate.requisition_id)
    _require_reader(db, user, requisition)
    skill_names = _position_skill_names(db, requisition.position_id)
    _write_cv(candidate, filename, data, mime, skill_names)
    db.commit()
    db.refresh(candidate)
    return _candidate_out(db, candidate, skill_names)


def set_skill_ticks(db: Session, user: User, candidate_id: int, payload: SkillTickUpdate) -> CandidateOut:
    candidate = _get_candidate(db, candidate_id)
    requisition = _get_requisition(db, candidate.requisition_id)
    _require_reader(db, user, requisition)
    if candidate.score_source != "MANUAL":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Skill marks are used when the CV has no readable text.",
        )
    skill_names = _position_skill_names(db, requisition.position_id)
    allowed = {name.lower(): name for name in skill_names}
    chosen: list[str] = []
    for raw in payload.skill_names:
        canonical = allowed.get(raw.strip().lower())
        if canonical is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{raw} is not a skill on this position.",
            )
        if canonical not in chosen:
            chosen.append(canonical)
    candidate.resume_summary = "\n".join(chosen) if chosen else None
    candidate.score_source = "MANUAL"
    score, _matched = _match(skill_names, candidate.resume_summary)
    candidate.match_score = score
    db.commit()
    db.refresh(candidate)
    return _candidate_out(db, candidate, skill_names)


def open_candidate_cv(db: Session, user: User, candidate_id: int):
    candidate = _get_candidate(db, candidate_id)
    requisition = _get_requisition(db, candidate.requisition_id)
    _require_reader(db, user, requisition)
    if not candidate.cv_storage_path or not candidate.cv_filename:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This candidate has no CV file.")
    path = resolve_stored_cv(candidate.cv_storage_path)
    return path, candidate.cv_filename, candidate.cv_mime or "application/octet-stream"


def update_candidate(
    db: Session, user: User, candidate_id: int, payload: CandidateUpdate
) -> CandidateOut:
    candidate = _get_candidate(db, candidate_id)
    requisition = _get_requisition(db, candidate.requisition_id)
    _require_reader(db, user, requisition)
    if payload.stage is None and payload.resume_summary is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nothing to update.")
    if payload.stage is not None:
        if payload.stage == CandidateStage.HIRED.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Hiring uses the hire action so a personnel record is created.",
            )
        allowed = _FORWARD.get(candidate.stage, set())
        if payload.stage not in allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot move a candidate from {candidate.stage} to {payload.stage}.",
            )
        if requisition.status != RequisitionStatus.OPEN.value and payload.stage != CandidateStage.REJECTED.value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This requisition is not open. The only remaining move is rejection.",
            )
        candidate.stage = payload.stage
    if payload.resume_summary is not None:
        candidate.resume_summary = payload.resume_summary
    skill_names = _position_skill_names(db, requisition.position_id)
    score, _matched = _match(skill_names, candidate.resume_summary)
    candidate.match_score = score
    db.commit()
    db.refresh(candidate)
    return _candidate_out(db, candidate, skill_names)


def add_scorecard(
    db: Session, user: User, candidate_id: int, payload: ScorecardCreate
) -> CandidateOut:
    candidate = _get_candidate(db, candidate_id)
    requisition = _get_requisition(db, candidate.requisition_id)
    _require_reader(db, user, requisition)
    if candidate.stage not in _SCORECARD_STAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Scorecards are recorded during interview or offer.",
        )
    interviewer = db.get(Employee, payload.interviewer_employee_id)
    if interviewer is None or interviewer.status == EmploymentStatus.TERMINATED.value:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interviewer not found.")
    db.add(
        InterviewScorecard(
            candidate_id=candidate.id,
            interviewer_employee_id=interviewer.id,
            score=payload.score,
            notes=(payload.notes or "").strip() or None,
        )
    )
    db.commit()
    db.refresh(candidate)
    return _candidate_out(db, candidate)


def _link_existing_hire(
    db: Session, candidate: Candidate, employee: Employee, requisition: JobRequisition, user: User
) -> None:
    candidate.stage = CandidateStage.HIRED.value
    candidate.hired_date = candidate.hired_date or employee.hire_date
    candidate.hired_employee_id = employee.id
    db.flush()
    if _hired_count(db, requisition.id) >= requisition.openings:
        requisition.status = RequisitionStatus.CLOSED.value
        requisition.closed_date = requisition.closed_date or date.today()
    ensure_onboarding_review(db, candidate.id, employee.id, user)
    db.commit()
    event_bus.publish(
        "candidate.hired",
        {
            "candidate_id": candidate.id,
            "requisition_id": requisition.id,
            "employee_id": employee.id,
            "department_id": requisition.department_id,
            "position_id": requisition.position_id,
            "hired_by_user_id": user.id,
        },
        db=db,
    )


def list_hire_managers(db: Session, user: User, requisition_id: int) -> HireManagerPage:
    """Managers who can open and finish the department onboarding task for this hire."""
    _require_hr(user)
    requisition = _get_requisition(db, requisition_id)
    items = _department_managers(db, requisition.department_id)
    return HireManagerPage(items=items, total=len(items))


def _department_managers(db: Session, department_id: int) -> list[HireManagerOut]:
    rows = db.execute(
        select(Employee, Position.title)
        .join(User, User.employee_id == Employee.id)
        .outerjoin(Position, Position.id == Employee.position_id)
        .where(
            Employee.department_id == department_id,
            Employee.status == EmploymentStatus.ACTIVE.value,
            User.role == Role.MANAGER.value,
            User.is_active.is_(True),
        )
        .order_by(Employee.first_name, Employee.last_name)
    ).all()
    return [
        HireManagerOut(
            id=employee.id,
            full_name=f"{employee.first_name} {employee.last_name}",
            position_title=title or "",
        )
        for employee, title in rows
    ]


def _require_hire_manager(db: Session, department_id: int, manager_id: int | None) -> int | None:
    if manager_id is None:
        return None
    allowed = {item.id for item in _department_managers(db, department_id)}
    if manager_id not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Pick a manager from this requisition's department, or leave manager empty.",
        )
    return manager_id


def hire_candidate(db: Session, user: User, candidate_id: int, payload: HireRequest) -> HireResult:
    _require_hr(user)
    candidate = _get_candidate(db, candidate_id)
    requisition = _get_requisition(db, candidate.requisition_id)
    if candidate.hired_employee_id is not None and candidate.stage == CandidateStage.HIRED.value:
        employee = db.get(Employee, candidate.hired_employee_id)
        code = employee.employee_code if employee else ""
        return HireResult(
            candidate=_candidate_out(db, candidate),
            employee_id=candidate.hired_employee_id,
            employee_code=code,
            already_hired=True,
        )
    if candidate.stage != CandidateStage.OFFER.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A candidate can be hired only from the offer stage.",
        )
    if requisition.status != RequisitionStatus.OPEN.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Hiring is available only while the requisition is open.",
        )
    if _hired_count(db, requisition.id) >= requisition.openings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Every opening on this requisition is already filled.",
        )

    manager_id = _require_hire_manager(db, requisition.department_id, payload.manager_id)

    email = candidate.email.strip().lower()
    existing = db.scalar(select(Employee).where(Employee.email == email))
    if existing is not None and (
        existing.department_id != requisition.department_id
        or existing.position_id != requisition.position_id
        or existing.status != EmploymentStatus.ONBOARDING.value
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An employee with this email already exists.",
        )

    if existing is None:
        profile = create_employee(
            db,
            EmployeeCreate(
                first_name=payload.first_name,
                last_name=payload.last_name,
                email=email,
                phone=payload.phone,
                hire_date=payload.hire_date or date.today(),
                status="ONBOARDING",
                work_arrangement=payload.work_arrangement,
                department_id=requisition.department_id,
                position_id=requisition.position_id,
                manager_id=manager_id,
                base_salary=payload.base_salary,
            ),
            user,
        )
        employee = db.get(Employee, profile.id)
        if employee is None:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Hire did not persist.")
    else:
        employee = existing

    _link_existing_hire(db, candidate, employee, requisition, user)
    db.refresh(candidate)
    db.refresh(requisition)
    return HireResult(
        candidate=_candidate_out(db, candidate),
        employee_id=employee.id,
        employee_code=employee.employee_code,
        already_hired=False,
    )
