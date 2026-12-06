from fastapi import HTTPException
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import EmploymentStatus
from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_manager
from app.modules.core_hr.models import Department, Employee, Position
from app.modules.talent.models import EmployeeSkill, PositionSkill, Skill, SuccessionCandidate, SuccessionPlan
from app.modules.talent.succession_schemas import (
    CriticalPosition, SkillMatch, SkillMatchPage, SuccessorInput, SuccessorOut, SuccessionPlanOut,
)


def _critical_positions(user: User):
    query = (
        select(Position, Department.name, SuccessionPlan.position_id)
        .join(Department, Department.id == Position.department_id)
        .outerjoin(SuccessionPlan, SuccessionPlan.position_id == Position.id)
        .where(Position.is_active.is_(True), Position.is_critical_role.is_(True))
    )
    if is_hr_admin(user):
        return query
    if is_manager(user) and user.employee_id is not None:
        return query.where(Department.head_employee_id == user.employee_id)
    raise HTTPException(403, "Only HR and department heads can view succession plans.")


def _position_out(position: Position, department: str, plan_id: int | None) -> CriticalPosition:
    return CriticalPosition(id=position.id, title=position.title, department=department, has_plan=plan_id is not None)


def list_critical_positions(db: Session, user: User) -> list[CriticalPosition]:
    return [_position_out(*row) for row in db.execute(_critical_positions(user).order_by(Position.title, Position.id))]


def _read_position(db: Session, user: User, position_id: int) -> CriticalPosition:
    row = db.execute(_critical_positions(user).where(Position.id == position_id)).one_or_none()
    if row is None:
        raise HTTPException(404, "Critical position not found in your scope.")
    return _position_out(*row)


def _require_hr(user: User) -> None:
    if not is_hr_admin(user):
        raise HTTPException(403, "Only HR can manage succession plans.")


def read_plan(db: Session, user: User, position_id: int) -> SuccessionPlanOut:
    position = _read_position(db, user, position_id)
    rows = db.execute(
        select(SuccessionCandidate, Employee, Position.title)
        .join(Employee, Employee.id == SuccessionCandidate.employee_id)
        .join(Position, Position.id == Employee.position_id)
        .where(SuccessionCandidate.position_id == position_id)
        .order_by(SuccessionCandidate.priority)
    )
    return SuccessionPlanOut(position=position, candidates=[
        SuccessorOut(
            employee_id=employee.id,
            employee_name=f"{employee.first_name} {employee.last_name}",
            current_position=title,
            priority=candidate.priority,
            readiness=candidate.readiness,
            notes=candidate.notes,
            eligible=employee.status == EmploymentStatus.ACTIVE.value and employee.position_id != position_id,
        )
        for candidate, employee, title in rows
    ])


def create_plan(db: Session, user: User, position_id: int) -> SuccessionPlanOut:
    _require_hr(user)
    position = _read_position(db, user, position_id)
    if not position.has_plan:
        db.add(SuccessionPlan(position_id=position_id, created_by_user_id=user.id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.get(SuccessionPlan, position_id) is None:
                raise
    return read_plan(db, user, position_id)


def save_candidate(
    db: Session, user: User, position_id: int, employee_id: int, payload: SuccessorInput, *, create: bool
) -> SuccessionPlanOut:
    _require_hr(user)
    if not _read_position(db, user, position_id).has_plan:
        raise HTTPException(409, "Create the succession plan first.")
    candidate = db.get(SuccessionCandidate, (position_id, employee_id))
    if create:
        if candidate:
            raise HTTPException(409, "This employee is already on the plan.")
        employee = db.get(Employee, employee_id)
        if employee is None or employee.status != EmploymentStatus.ACTIVE.value or employee.position_id == position_id:
            raise HTTPException(422, "Choose an active employee who does not currently hold this position.")
        candidate = SuccessionCandidate(position_id=position_id, employee_id=employee_id)
        db.add(candidate)
    elif candidate is None:
        raise HTTPException(404, "Candidate not found.")
    candidate.priority = payload.priority
    candidate.readiness = payload.readiness
    candidate.notes = (payload.notes or "").strip() or None
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "This employee or priority is already on the plan.") from exc
    return read_plan(db, user, position_id)


def remove_candidate(db: Session, user: User, position_id: int, employee_id: int) -> SuccessionPlanOut:
    _require_hr(user)
    _read_position(db, user, position_id)
    candidate = db.get(SuccessionCandidate, (position_id, employee_id))
    if candidate is None:
        raise HTTPException(404, "Candidate not found.")
    db.delete(candidate)
    db.commit()
    return read_plan(db, user, position_id)


def find_candidates(
    db: Session, user: User, position_id: int, search: str, limit: int, offset: int,
) -> SkillMatchPage:
    _require_hr(user)
    _read_position(db, user, position_id)
    requirements = db.execute(
        select(Skill.id, Skill.name, func.max(PositionSkill.required_level))
        .join(PositionSkill, PositionSkill.skill_id == Skill.id)
        .where(PositionSkill.position_id == position_id)
        .group_by(Skill.id, Skill.name)
        .order_by(Skill.name)
    ).all()
    requirement_ids = [skill_id for skill_id, _, _ in requirements]

    latest = select(
        EmployeeSkill.employee_id, EmployeeSkill.skill_id, EmployeeSkill.proficiency_level,
        func.row_number().over(
            partition_by=(EmployeeSkill.employee_id, EmployeeSkill.skill_id),
            order_by=(EmployeeSkill.last_assessed_date.desc(), EmployeeSkill.id.desc()),
        ).label("rank"),
    ).where(EmployeeSkill.skill_id.in_(requirement_ids)).subquery()

    eligible = (
        select(Employee.id, Employee.first_name, Employee.last_name, Position.title.label("current_position"))
        .join(Position, Position.id == Employee.position_id)
        .where(Employee.status == EmploymentStatus.ACTIVE.value, Employee.position_id != position_id)
        .where(~select(SuccessionCandidate.employee_id).where(
            SuccessionCandidate.position_id == position_id, SuccessionCandidate.employee_id == Employee.id
        ).exists())
    )
    if search.strip():
        term = search.strip()
        eligible = eligible.where(or_(
            (Employee.first_name + " " + Employee.last_name).icontains(term, autoescape=True),
            Employee.employee_code.icontains(term, autoescape=True),
        ))
    pool = eligible.subquery()

    # A position can contain repeated skill mappings. Use the highest requirement per skill.
    thresholds = (
        select(PositionSkill.skill_id, func.max(PositionSkill.required_level).label("required_level"))
        .where(PositionSkill.position_id == position_id)
        .group_by(PositionSkill.skill_id)
        .subquery()
    )
    counts = (
        select(pool.c.id, func.sum(case((latest.c.proficiency_level >= thresholds.c.required_level, 1), else_=0)).label("matched"))
        .outerjoin(latest, and_(latest.c.employee_id == pool.c.id, latest.c.rank == 1))
        .outerjoin(thresholds, thresholds.c.skill_id == latest.c.skill_id)
        .group_by(pool.c.id)
        .subquery()
    )
    page = db.execute(
        select(pool, counts.c.matched).join(counts, counts.c.id == pool.c.id)
        .order_by(counts.c.matched.desc(), pool.c.first_name, pool.c.last_name, pool.c.id)
        .offset(offset).limit(limit + 1)
    ).all()
    page_ids = [row.id for row in page[:limit]]
    levels = {(employee_id, skill_id): level for employee_id, skill_id, level in db.execute(
        select(latest.c.employee_id, latest.c.skill_id, latest.c.proficiency_level)
        .where(latest.c.rank == 1, latest.c.employee_id.in_(page_ids))
    )}
    items = []
    for row in page[:limit]:
        missing, unassessed = [], []
        for skill_id, name, required in requirements:
            level = levels.get((row.id, skill_id))
            if level is None:
                unassessed.append(name)
            elif level < required:
                missing.append(name)
        items.append(SkillMatch(
            employee_id=row.id, employee_name=f"{row.first_name} {row.last_name}",
            current_position=row.current_position, matched=row.matched, required=len(requirements),
            below_required=missing, not_assessed=unassessed,
        ))
    return SkillMatchPage(items=items, has_more=len(page) > limit)
