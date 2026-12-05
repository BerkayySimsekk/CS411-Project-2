"""2.2.3 Performance and goal management.

Owns GoalOKR, Feedback360, and PerformanceReview writes. Anchor column names on
PerformanceReview stay unchanged for Module 3. Nine-box belongs to 2.2.5.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.enums import EmploymentStatus
from app.modules.auth.models import User
from app.modules.core_hr.access import get_direct_report_ids, is_hr_admin, is_manager, is_self
from app.modules.core_hr.models import Department, Employee
from app.modules.talent.models import Feedback360, GoalOKR, PerformanceReview
from app.modules.talent.performance_schemas import (
    DEFAULT_PERIOD,
    FeedbackCreate,
    FeedbackOut,
    FeedbackPage,
    GoalAssigneeOut,
    GoalAssigneeReviewOut,
    GoalContextOut,
    GoalCreate,
    GoalOut,
    GoalPage,
    GoalUpdate,
    PerformanceEmployeeOut,
    PerformanceEmployeePage,
    ReviewCreate,
    ReviewOut,
    ReviewPage,
    ReviewUpdate,
)

_PERIOD_RE = re.compile(r"^\d{4}-H[12]$")
_OPEN = "OPEN"
_DONE = "DONE"
_MISSED = "MISSED"
_SCOPE_PERSONAL = "PERSONAL"
_SCOPE_TEAM = "TEAM"
_SCOPE_COMPANY = "COMPANY"


def _next_review_period(period: str) -> str:
    year_text, half = period.split("-H")
    year = int(year_text)
    if half == "1":
        return f"{year}-H2"
    return f"{year + 1}-H1"


def _is_overdue(goal: GoalOKR) -> bool:
    if goal.status != _OPEN or goal.due_date is None:
        return False
    return goal.due_date < date.today()


def _bad(detail: str) -> None:
    raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def _forbid(detail: str) -> None:
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def _normalize_period(value: str) -> str:
    period = value.strip().upper()
    if not _PERIOD_RE.match(period):
        _bad("Review period must look like 2026-H1 or 2026-H2.")
    return period


def _actor(db: Session, user: User) -> Employee | None:
    if user.employee_id is None:
        return None
    return db.get(Employee, user.employee_id)


def _require_employee(db: Session, employee_id: int) -> Employee:
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")
    return employee


def _name(employee: Employee | None) -> str:
    if employee is None:
        return ""
    return f"{employee.first_name} {employee.last_name}".strip()


def _departments(db: Session, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    return {
        row.id: row.name
        for row in db.scalars(select(Department).where(Department.id.in_(ids))).all()
    }


def _visible_employee_ids(db: Session, user: User) -> set[int] | None:
    """None means all employees (HR)."""
    if is_hr_admin(user):
        return None
    if user.employee_id is None:
        return set()
    visible = {user.employee_id}
    if is_manager(user):
        visible |= get_direct_report_ids(db, user.employee_id)
    return visible


def _can_view_employee(db: Session, user: User, employee: Employee) -> bool:
    visible = _visible_employee_ids(db, user)
    return visible is None or employee.id in visible


def _can_edit_goal(user: User, goal: GoalOKR) -> bool:
    if is_hr_admin(user):
        return True
    return is_self(user, goal.employee_id)


def _can_write_review(db: Session, user: User, employee: Employee) -> bool:
    if is_hr_admin(user):
        return True
    if is_manager(user) and user.employee_id is not None:
        return employee.manager_id == user.employee_id and employee.id != user.employee_id
    return False


def _can_read_feedback_about(db: Session, user: User, subject: Employee) -> bool:
    if is_hr_admin(user) or is_self(user, subject.id):
        return True
    if is_manager(user) and user.employee_id is not None:
        return subject.manager_id == user.employee_id
    return False


def _can_write_feedback(db: Session, user: User, author: Employee, subject: Employee) -> bool:
    if author.id == subject.id:
        return False
    if is_hr_admin(user):
        return True
    if subject.manager_id == author.id:
        return True
    return (
        author.department_id == subject.department_id
        and author.status != EmploymentStatus.TERMINATED.value
        and subject.status != EmploymentStatus.TERMINATED.value
    )


def _goal_avg_progress(db: Session, employee_id: int, period: str) -> float:
    avg = db.scalar(
        select(func.avg(GoalOKR.progress_pct)).where(
            GoalOKR.employee_id == employee_id,
            GoalOKR.review_period == period,
        )
    )
    if avg is None:
        return 0.0
    return round(float(avg), 1)


def _sync_okr_pct(db: Session, employee_id: int, period: str) -> None:
    review = db.scalar(
        select(PerformanceReview).where(
            PerformanceReview.employee_id == employee_id,
            PerformanceReview.review_period == period,
        )
    )
    if review is None:
        return
    review.okr_completion_pct = _goal_avg_progress(db, employee_id, period)


def list_scope_employees(db: Session, user: User) -> PerformanceEmployeePage:
    visible = _visible_employee_ids(db, user)
    stmt = select(Employee).where(Employee.status != EmploymentStatus.TERMINATED.value)
    if visible is not None:
        if not visible:
            return PerformanceEmployeePage(items=[], total=0)
        stmt = stmt.where(Employee.id.in_(visible))
    rows = db.scalars(stmt.order_by(Employee.first_name, Employee.last_name).limit(200)).all()
    departments = _departments(db, {row.department_id for row in rows})
    reports = get_direct_report_ids(db, user.employee_id) if is_manager(user) else set()
    items = [
        PerformanceEmployeeOut(
            id=row.id,
            full_name=_name(row),
            employee_code=row.employee_code,
            department_name=departments.get(row.department_id, ""),
            is_self=is_self(user, row.id),
            is_report=row.id in reports,
        )
        for row in rows
    ]
    return PerformanceEmployeePage(items=items, total=len(items))


def _clamp_metric_current(metric_target: float | None, metric_current: float | None) -> float | None:
    if metric_current is None:
        return None
    value = max(0.0, float(metric_current))
    if metric_target is not None:
        value = min(value, float(metric_target))
    return value


def _progress_from_metric(metric_target: float | None, metric_current: float | None) -> float | None:
    if metric_target is None or metric_target <= 0 or metric_current is None:
        return None
    current = _clamp_metric_current(metric_target, metric_current)
    if current is None:
        return None
    return round(min(100.0, max(0.0, 100.0 * current / float(metric_target))), 1)


def _serialize_goal(
    db: Session, user: User, goal: GoalOKR, employee: Employee, department_name: str
) -> GoalOut:
    scope = goal.scope if goal.scope in {_SCOPE_PERSONAL, _SCOPE_TEAM, _SCOPE_COMPANY} else _SCOPE_PERSONAL
    return GoalOut(
        id=goal.id,
        employee_id=goal.employee_id,
        employee_name=_name(employee),
        employee_code=employee.employee_code,
        department_name=department_name,
        review_period=goal.review_period,
        title=goal.title,
        target_text=goal.target_text,
        metric_label=goal.metric_label,
        metric_target=goal.metric_target,
        metric_current=goal.metric_current,
        due_date=goal.due_date,
        scope=scope,  # type: ignore[arg-type]
        shared_group_id=goal.shared_group_id,
        progress_pct=goal.progress_pct,
        status=goal.status,
        is_overdue=_is_overdue(goal),
        can_edit=_can_edit_goal(user, goal),
    )


def _can_assign_goal_to(db: Session, user: User, employee: Employee) -> bool:
    if is_hr_admin(user):
        return True
    if is_self(user, employee.id):
        return True
    if is_manager(user) and user.employee_id is not None:
        return employee.manager_id == user.employee_id
    return False


def _resolve_goal_assignees(
    db: Session, user: User, payload: GoalCreate
) -> tuple[list[int], str, str | None]:
    audience = payload.audience
    if payload.employee_id is not None and audience == "SELF":
        audience = "EMPLOYEE"

    if audience == "EVERYONE":
        if not is_hr_admin(user):
            _forbid("Only HR can set a company-wide goal.")
        ids = list(
            db.scalars(
                select(Employee.id).where(Employee.status != EmploymentStatus.TERMINATED.value)
            ).all()
        )
        if not ids:
            _bad("No active employees to assign this goal to.")
        return ids, _SCOPE_COMPANY, str(uuid.uuid4())

    if audience == "TEAM":
        if not is_manager(user) or user.employee_id is None:
            _forbid("Only managers can set a shared team goal.")
        report_ids = sorted(get_direct_report_ids(db, user.employee_id))
        if not report_ids:
            _bad("You have no direct reports to assign a team goal.")
        return report_ids, _SCOPE_TEAM, str(uuid.uuid4())

    if audience == "EMPLOYEE":
        if payload.employee_id is None:
            _bad("Select an employee for this goal.")
        employee = _require_employee(db, payload.employee_id)
        if employee.status == EmploymentStatus.TERMINATED.value:
            _bad("Cannot assign a goal to a terminated employee.")
        if not _can_assign_goal_to(db, user, employee):
            _forbid("You cannot set a goal for this employee.")
        return [employee.id], _SCOPE_PERSONAL, None

    if user.employee_id is None:
        _bad("Your user account is not linked to an employee profile.")
    return [user.employee_id], _SCOPE_PERSONAL, None


def list_goals(
    db: Session,
    user: User,
    *,
    review_period: str,
    employee_id: int | None,
    limit: int,
    offset: int,
) -> GoalPage:
    period = _normalize_period(review_period)
    visible = _visible_employee_ids(db, user)
    filters = [GoalOKR.review_period == period]
    if employee_id is not None:
        employee = _require_employee(db, employee_id)
        if not _can_view_employee(db, user, employee):
            _forbid("You cannot view goals for this employee.")
        filters.append(GoalOKR.employee_id == employee_id)
    elif visible is not None:
        if not visible:
            return GoalPage(items=[], total=0, review_period=period)
        filters.append(GoalOKR.employee_id.in_(visible))

    total = db.scalar(select(func.count()).select_from(GoalOKR).where(*filters)) or 0
    goals = list(
        db.scalars(
            select(GoalOKR).where(*filters).order_by(GoalOKR.employee_id, GoalOKR.id).limit(limit).offset(offset)
        ).all()
    )
    healed = False
    for goal in goals:
        clamped = _clamp_metric_current(goal.metric_target, goal.metric_current)
        if clamped is not None and goal.metric_current != clamped:
            goal.metric_current = clamped
            derived = _progress_from_metric(goal.metric_target, goal.metric_current)
            if derived is not None:
                goal.progress_pct = derived
            healed = True
    if healed:
        db.commit()
        for goal in goals:
            db.refresh(goal)
    employees = {
        row.id: row
        for row in db.scalars(
            select(Employee).where(Employee.id.in_({goal.employee_id for goal in goals} or {-1}))
        ).all()
    }
    departments = _departments(db, {emp.department_id for emp in employees.values()})
    items = [
        _serialize_goal(db, user, goal, employee, departments.get(employee.department_id, ""))
        for goal in goals
        if (employee := employees.get(goal.employee_id)) is not None
    ]
    return GoalPage(items=items, total=total, review_period=period)


def create_goal(db: Session, user: User, payload: GoalCreate) -> GoalPage:
    period = _normalize_period(payload.review_period)
    assignee_ids, scope, shared_group_id = _resolve_goal_assignees(db, user, payload)
    metric_label = (payload.metric_label or "").strip() or None
    metric_target = payload.metric_target
    metric_current = _clamp_metric_current(metric_target, payload.metric_current)
    derived = _progress_from_metric(metric_target, metric_current)
    progress_pct = derived if derived is not None else payload.progress_pct
    title = payload.title.strip()
    target_text = payload.target_text.strip()

    goals: list[GoalOKR] = []
    for employee_id in assignee_ids:
        goal = GoalOKR(
            employee_id=employee_id,
            review_period=period,
            title=title,
            target_text=target_text,
            metric_label=metric_label,
            metric_target=metric_target,
            metric_current=metric_current,
            due_date=payload.due_date,
            scope=scope,
            shared_group_id=shared_group_id,
            progress_pct=progress_pct,
            status=_OPEN,
        )
        db.add(goal)
        goals.append(goal)
    db.flush()
    for employee_id in {goal.employee_id for goal in goals}:
        _sync_okr_pct(db, employee_id, period)
    db.commit()
    for goal in goals:
        db.refresh(goal)

    employees = {
        row.id: row
        for row in db.scalars(select(Employee).where(Employee.id.in_(assignee_ids))).all()
    }
    departments = _departments(db, {emp.department_id for emp in employees.values()})
    items = [
        _serialize_goal(db, user, goal, employee, departments.get(employee.department_id, ""))
        for goal in goals
        if (employee := employees.get(goal.employee_id)) is not None
    ]
    return GoalPage(items=items, total=len(items), review_period=period)


def update_goal(db: Session, user: User, goal_id: int, payload: GoalUpdate) -> GoalOut:
    goal = db.get(GoalOKR, goal_id)
    if goal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")
    if not _can_edit_goal(user, goal):
        _forbid("You cannot edit this goal.")
    data = payload.model_dump(exclude_unset=True)
    overdue_action = data.pop("overdue_action", None)
    extend_days = data.pop("extend_days", None)

    if overdue_action is not None:
        if goal.status != _OPEN:
            _bad("Overdue actions apply only to open goals.")
        if not _is_overdue(goal) and overdue_action != "mark_missed":
            _bad("Extend and carry apply only to overdue goals.")
        if overdue_action == "extend":
            days = int(extend_days or 0)
            if days < 1:
                _bad("Enter how many days to extend the due date.")
            base = goal.due_date or date.today()
            goal.due_date = base + timedelta(days=days)
        elif overdue_action == "mark_missed":
            goal.status = _MISSED
        elif overdue_action == "carry_next":
            next_period = _next_review_period(goal.review_period)
            carried = GoalOKR(
                employee_id=goal.employee_id,
                review_period=next_period,
                title=goal.title,
                target_text=goal.target_text,
                metric_label=goal.metric_label,
                metric_target=goal.metric_target,
                metric_current=goal.metric_current,
                due_date=(goal.due_date + timedelta(days=180)) if goal.due_date else None,
                scope=goal.scope,
                shared_group_id=None,
                progress_pct=goal.progress_pct,
                status=_OPEN,
            )
            db.add(carried)
            goal.status = _MISSED
            db.flush()
            _sync_okr_pct(db, carried.employee_id, next_period)

    if "title" in data and data["title"] is not None:
        goal.title = data["title"].strip()
    if "target_text" in data and data["target_text"] is not None:
        goal.target_text = data["target_text"].strip()
    if "metric_label" in data:
        goal.metric_label = (data["metric_label"] or "").strip() or None
    if "metric_target" in data:
        goal.metric_target = data["metric_target"]
    if "metric_current" in data:
        goal.metric_current = data["metric_current"]
    if "due_date" in data:
        goal.due_date = data["due_date"]
    if goal.metric_current is not None or goal.metric_target is not None:
        goal.metric_current = _clamp_metric_current(goal.metric_target, goal.metric_current)
    if "progress_pct" in data and data["progress_pct"] is not None:
        goal.progress_pct = data["progress_pct"]
    derived = _progress_from_metric(goal.metric_target, goal.metric_current)
    if derived is not None and (
        "metric_target" in data or "metric_current" in data or "progress_pct" not in data
    ):
        goal.progress_pct = derived
    if "status" in data and data["status"] is not None:
        goal.status = data["status"]
        if goal.status == _DONE and goal.progress_pct < 100:
            goal.progress_pct = 100.0
            if goal.metric_target is not None:
                goal.metric_current = goal.metric_target
    db.flush()
    _sync_okr_pct(db, goal.employee_id, goal.review_period)
    db.commit()
    db.refresh(goal)
    employee = _require_employee(db, goal.employee_id)
    departments = _departments(db, {employee.department_id})
    return _serialize_goal(db, user, goal, employee, departments.get(employee.department_id, ""))


def get_goal_context(db: Session, user: User, goal_id: int) -> GoalContextOut:
    goal = db.get(GoalOKR, goal_id)
    if goal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")
    owner = _require_employee(db, goal.employee_id)
    if not _can_view_employee(db, user, owner):
        _forbid("You cannot view this goal.")

    visible = _visible_employee_ids(db, user)
    if goal.shared_group_id:
        cohort = list(
            db.scalars(
                select(GoalOKR)
                .where(GoalOKR.shared_group_id == goal.shared_group_id)
                .order_by(GoalOKR.employee_id)
            ).all()
        )
    else:
        cohort = [goal]
    if visible is not None:
        cohort = [row for row in cohort if row.employee_id in visible]

    employee_ids = {row.employee_id for row in cohort}
    employees = {
        row.id: row
        for row in db.scalars(select(Employee).where(Employee.id.in_(employee_ids or {-1}))).all()
    }
    departments = _departments(db, {emp.department_id for emp in employees.values()})
    reviews = {
        row.employee_id: row
        for row in db.scalars(
            select(PerformanceReview).where(
                PerformanceReview.review_period == goal.review_period,
                PerformanceReview.employee_id.in_(employee_ids or {-1}),
            )
        ).all()
    }
    reviewer_ids = {row.reviewer_id for row in reviews.values() if row.reviewer_id is not None}
    reviewers = {
        row.id: row
        for row in db.scalars(select(Employee).where(Employee.id.in_(reviewer_ids or {-1}))).all()
    }

    assignees: list[GoalAssigneeOut] = []
    for row in cohort:
        employee = employees.get(row.employee_id)
        if employee is None:
            continue
        review = reviews.get(row.employee_id)
        review_out = None
        if review is not None:
            reviewer = reviewers.get(review.reviewer_id) if review.reviewer_id else None
            review_out = GoalAssigneeReviewOut(
                id=review.id,
                performance_score=review.performance_score,
                potential_score=review.potential_score,
                okr_completion_pct=review.okr_completion_pct,
                summary=review.summary,
                reviewer_name=_name(reviewer) if reviewer else None,
            )
        assignees.append(
            GoalAssigneeOut(
                goal_id=row.id,
                employee_id=row.employee_id,
                employee_name=_name(employee),
                employee_code=employee.employee_code,
                department_name=departments.get(employee.department_id, ""),
                progress_pct=row.progress_pct,
                status=row.status,
                metric_label=row.metric_label,
                metric_target=row.metric_target,
                metric_current=row.metric_current,
                review=review_out,
            )
        )

    return GoalContextOut(
        goal=_serialize_goal(db, user, goal, owner, departments.get(owner.department_id, "")),
        assignees=assignees,
    )


def list_reviews(
    db: Session,
    user: User,
    *,
    review_period: str,
    employee_id: int | None,
    limit: int,
    offset: int,
) -> ReviewPage:
    period = _normalize_period(review_period)
    visible = _visible_employee_ids(db, user)
    filters = [PerformanceReview.review_period == period]
    if employee_id is not None:
        employee = _require_employee(db, employee_id)
        if not _can_view_employee(db, user, employee):
            _forbid("You cannot view this review.")
        filters.append(PerformanceReview.employee_id == employee_id)
    elif visible is not None:
        if not visible:
            return ReviewPage(items=[], total=0, review_period=period)
        filters.append(PerformanceReview.employee_id.in_(visible))

    total = db.scalar(select(func.count()).select_from(PerformanceReview).where(*filters)) or 0
    reviews = db.scalars(
        select(PerformanceReview)
        .where(*filters)
        .order_by(PerformanceReview.employee_id)
        .limit(limit)
        .offset(offset)
    ).all()
    employee_ids = {row.employee_id for row in reviews} | {
        row.reviewer_id for row in reviews if row.reviewer_id is not None
    }
    employees = {
        row.id: row
        for row in db.scalars(select(Employee).where(Employee.id.in_(employee_ids or {-1}))).all()
    }
    departments = _departments(db, {emp.department_id for emp in employees.values()})
    items = []
    for review in reviews:
        employee = employees.get(review.employee_id)
        if employee is None:
            continue
        reviewer = employees.get(review.reviewer_id) if review.reviewer_id else None
        items.append(
            ReviewOut(
                id=review.id,
                employee_id=review.employee_id,
                employee_name=_name(employee),
                employee_code=employee.employee_code,
                department_name=departments.get(employee.department_id, ""),
                review_period=review.review_period,
                reviewer_id=review.reviewer_id,
                reviewer_name=_name(reviewer) if reviewer else None,
                performance_score=review.performance_score,
                potential_score=review.potential_score,
                okr_completion_pct=review.okr_completion_pct,
                summary=review.summary,
                can_edit=_can_write_review(db, user, employee),
            )
        )
    return ReviewPage(items=items, total=total, review_period=period)


def create_review(db: Session, user: User, payload: ReviewCreate) -> ReviewOut:
    period = _normalize_period(payload.review_period)
    employee = _require_employee(db, payload.employee_id)
    if not _can_write_review(db, user, employee):
        _forbid("You can only write reviews for your direct reports.")
    existing = db.scalar(
        select(PerformanceReview.id).where(
            PerformanceReview.employee_id == employee.id,
            PerformanceReview.review_period == period,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A review for this employee and period already exists.",
        )
    review = PerformanceReview(
        employee_id=employee.id,
        review_period=period,
        reviewer_id=user.employee_id,
        performance_score=payload.performance_score,
        potential_score=payload.potential_score,
        okr_completion_pct=_goal_avg_progress(db, employee.id, period),
        summary=(payload.summary or "").strip() or None,
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A review for this employee and period already exists.",
        ) from None
    db.refresh(review)
    return list_reviews(db, user, review_period=period, employee_id=employee.id, limit=1, offset=0).items[0]


def update_review(db: Session, user: User, review_id: int, payload: ReviewUpdate) -> ReviewOut:
    review = db.get(PerformanceReview, review_id)
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found.")
    employee = _require_employee(db, review.employee_id)
    if not _can_write_review(db, user, employee):
        _forbid("You cannot edit this review.")
    data = payload.model_dump(exclude_unset=True)
    if "performance_score" in data and data["performance_score"] is not None:
        review.performance_score = data["performance_score"]
    if "potential_score" in data and data["potential_score"] is not None:
        review.potential_score = data["potential_score"]
    if "summary" in data:
        review.summary = (data["summary"] or "").strip() or None
    review.okr_completion_pct = _goal_avg_progress(db, employee.id, review.review_period)
    if user.employee_id is not None:
        review.reviewer_id = user.employee_id
    db.commit()
    db.refresh(review)
    return list_reviews(
        db, user, review_period=review.review_period, employee_id=employee.id, limit=1, offset=0
    ).items[0]


def list_feedback(
    db: Session,
    user: User,
    *,
    review_period: str,
    subject_employee_id: int | None,
    limit: int,
    offset: int,
) -> FeedbackPage:
    period = _normalize_period(review_period)
    filters = [Feedback360.review_period == period]
    if subject_employee_id is not None:
        subject = _require_employee(db, subject_employee_id)
        if not _can_read_feedback_about(db, user, subject):
            _forbid("You cannot view 360 feedback for this employee.")
        filters.append(Feedback360.subject_employee_id == subject_employee_id)
    elif is_hr_admin(user):
        pass
    elif user.employee_id is not None:
        # Self as subject, or direct reports as subjects.
        allowed_subjects = {user.employee_id}
        if is_manager(user):
            allowed_subjects |= get_direct_report_ids(db, user.employee_id)
        filters.append(Feedback360.subject_employee_id.in_(allowed_subjects))
    else:
        return FeedbackPage(items=[], total=0, review_period=period)

    total = db.scalar(select(func.count()).select_from(Feedback360).where(*filters)) or 0
    rows = db.scalars(
        select(Feedback360).where(*filters).order_by(Feedback360.id).limit(limit).offset(offset)
    ).all()
    employee_ids = {row.subject_employee_id for row in rows} | {row.author_employee_id for row in rows}
    employees = {
        row.id: row
        for row in db.scalars(select(Employee).where(Employee.id.in_(employee_ids or {-1}))).all()
    }
    items = [
        FeedbackOut(
            id=row.id,
            subject_employee_id=row.subject_employee_id,
            subject_name=_name(employees.get(row.subject_employee_id)),
            author_employee_id=row.author_employee_id,
            author_name=_name(employees.get(row.author_employee_id)),
            review_period=row.review_period,
            relationship=row.relationship,
            score=row.score,
            comment=row.comment,
        )
        for row in rows
    ]
    return FeedbackPage(items=items, total=total, review_period=period)


def create_feedback(db: Session, user: User, payload: FeedbackCreate) -> FeedbackOut:
    period = _normalize_period(payload.review_period)
    if user.employee_id is None:
        _bad("Your user account is not linked to an employee profile.")
    author = _require_employee(db, user.employee_id)
    subject = _require_employee(db, payload.subject_employee_id)
    if not _can_write_feedback(db, user, author, subject):
        _forbid("You cannot write 360 feedback for this employee.")
    relationship = payload.relationship
    if subject.manager_id == author.id:
        relationship = "MANAGER"
    elif relationship == "MANAGER" and subject.manager_id != author.id and not is_hr_admin(user):
        _bad("Only the subject's manager can mark the relationship as MANAGER.")
    feedback = Feedback360(
        subject_employee_id=subject.id,
        author_employee_id=author.id,
        review_period=period,
        relationship=relationship,
        score=payload.score,
        comment=(payload.comment or "").strip() or None,
    )
    db.add(feedback)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already submitted 360 feedback for this employee in this period.",
        ) from None
    db.refresh(feedback)
    return list_feedback(
        db, user, review_period=period, subject_employee_id=subject.id, limit=200, offset=0
    ).items[-1]
