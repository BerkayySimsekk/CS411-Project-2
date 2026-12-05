"""2.2.2 Onboarding and offboarding checklists.

Talent opens a three-task list when someone is hired and another when Core HR
starts offboarding. Each task has fixed coordination sub-items. Employment
status, contracts, benefits, login access, and document review stay outside
this module.
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.events import event_bus
from app.core.workflow_hook import workflow_hook
from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_manager
from app.modules.core_hr.models import Department, Employee
from app.modules.talent.checklist_schemas import (
    ChecklistItemOut,
    ChecklistOut,
    ChecklistPage,
    ChecklistTaskOut,
)
from app.modules.talent.models import (
    OffboardingChecklist,
    OffboardingTask,
    OffboardingTaskItem,
    OnboardingChecklist,
    OnboardingTask,
    OnboardingTaskItem,
)

ONBOARDING_REQUEST = "ONBOARDING_CHECKLIST"
OFFBOARDING_REQUEST = "OFFBOARDING_CHECKLIST"
_OPEN = "OPEN"
_DONE = "DONE"
_COMPLETE = "COMPLETE"
_DEPARTMENT = "DEPARTMENT"

_ONBOARDING_TASKS = (
    ("HR", "Personnel file"),
    ("IT", "System access"),
    (_DEPARTMENT, "Department welcome and handover"),
)
_OFFBOARDING_TASKS = (
    ("HR", "Exit paperwork"),
    ("IT", "Confirm access is closed"),
    (_DEPARTMENT, "Work handover"),
)

_ONBOARDING_ITEMS: dict[str, tuple[str, ...]] = {
    "HR": ("Contract received", "ID check done", "Welcome pack given"),
    "IT": ("Email account created", "System access granted", "Device issued"),
    _DEPARTMENT: ("First-day welcome", "Team introduction", "Work handover"),
}
_OFFBOARDING_ITEMS: dict[str, tuple[str, ...]] = {
    "HR": ("Exit paperwork filed", "Final payslip noted", "Benefits end noted"),
    "IT": ("Login revoke confirmed", "Access groups removed", "Device returned"),
    _DEPARTMENT: ("Work handover complete", "Knowledge transfer done", "Team notice sent"),
}


def register_checklist_event_subscribers() -> None:
    event_bus.subscribe("candidate.hired", _handle_candidate_hired)
    event_bus.subscribe("employee.offboarding_started", _handle_offboarding_started)


def _handle_candidate_hired(payload: dict[str, Any], db: Session | None) -> None:
    employee_id = payload.get("employee_id")
    if db is None or not isinstance(employee_id, int):
        return
    hired_by = payload.get("hired_by_user_id")
    ensure_onboarding_checklist(
        db,
        employee_id,
        approver_user_id=hired_by if isinstance(hired_by, int) else None,
    )


def _handle_offboarding_started(payload: dict[str, Any], db: Session | None) -> None:
    employee_id = payload.get("employee_id")
    if db is None or not isinstance(employee_id, int):
        return
    ensure_offboarding_checklist(db, employee_id)


def ensure_onboarding_checklist(
    db: Session, employee_id: int, approver_user_id: int | None = None
) -> OnboardingChecklist | None:
    approver_employee_id = None
    if approver_user_id is not None:
        actor = db.get(User, approver_user_id)
        if actor is not None:
            approver_employee_id = actor.employee_id
    return _ensure_checklist(
        db,
        employee_id,
        checklist_model=OnboardingChecklist,
        task_model=OnboardingTask,
        item_model=OnboardingTaskItem,
        task_defs=_ONBOARDING_TASKS,
        item_defs=_ONBOARDING_ITEMS,
        request_type=ONBOARDING_REQUEST,
        title_prefix="Onboarding checklist",
        approver_employee_id=approver_employee_id,
    )


def ensure_offboarding_checklist(db: Session, employee_id: int) -> OffboardingChecklist | None:
    return _ensure_checklist(
        db,
        employee_id,
        checklist_model=OffboardingChecklist,
        task_model=OffboardingTask,
        item_model=OffboardingTaskItem,
        task_defs=_OFFBOARDING_TASKS,
        item_defs=_OFFBOARDING_ITEMS,
        request_type=OFFBOARDING_REQUEST,
        title_prefix="Offboarding checklist",
        approver_employee_id=None,
    )


def _ensure_checklist(
    db: Session,
    employee_id: int,
    *,
    checklist_model: type[OnboardingChecklist] | type[OffboardingChecklist],
    task_model: type[OnboardingTask] | type[OffboardingTask],
    item_model: type[OnboardingTaskItem] | type[OffboardingTaskItem],
    task_defs: tuple[tuple[str, str], ...],
    item_defs: dict[str, tuple[str, ...]],
    request_type: str,
    title_prefix: str,
    approver_employee_id: int | None,
) -> OnboardingChecklist | OffboardingChecklist | None:
    try:
        existing = db.scalar(
            select(checklist_model).where(checklist_model.employee_id == employee_id)
        )
        if existing is not None:
            _backfill_items(db, existing.id, task_model, item_model, item_defs)
            return existing
        employee = db.get(Employee, employee_id)
        if employee is None:
            return None
        checklist = checklist_model(employee_id=employee.id, status=_OPEN)
        db.add(checklist)
        db.flush()
        for owner_group, title in task_defs:
            task = task_model(
                checklist_id=checklist.id,
                owner_group=owner_group,
                title=title,
                assignee_employee_id=employee.manager_id if owner_group == _DEPARTMENT else None,
                status=_OPEN,
            )
            db.add(task)
            db.flush()
            _add_items(db, item_model, task.id, item_defs.get(owner_group, ()))
        name = f"{employee.first_name} {employee.last_name}".strip()
        checklist.workflow_request_id = workflow_hook.submit_request(
            db,
            request_type=request_type,
            requester_employee_id=employee.id,
            approver_employee_id=approver_employee_id,
            title=f"{title_prefix} for {name}"[:200],
            payload={"employee_id": employee.id, "checklist_id": checklist.id},
        )
        db.commit()
        db.refresh(checklist)
        return checklist
    except IntegrityError:
        db.rollback()
        return db.scalar(select(checklist_model).where(checklist_model.employee_id == employee_id))
    except Exception:
        if db.in_transaction():
            db.rollback()
        raise


def _add_items(
    db: Session,
    item_model: type[OnboardingTaskItem] | type[OffboardingTaskItem],
    task_id: int,
    titles: tuple[str, ...],
) -> None:
    for index, title in enumerate(titles):
        db.add(
            item_model(
                task_id=task_id,
                title=title,
                sort_order=index,
                status=_OPEN,
            )
        )


def _backfill_items(
    db: Session,
    checklist_id: int,
    task_model: type[OnboardingTask] | type[OffboardingTask],
    item_model: type[OnboardingTaskItem] | type[OffboardingTaskItem],
    item_defs: dict[str, tuple[str, ...]],
) -> None:
    tasks = db.scalars(select(task_model).where(task_model.checklist_id == checklist_id)).all()
    changed = False
    for task in tasks:
        existing = db.scalar(
            select(func.count()).select_from(item_model).where(item_model.task_id == task.id)
        )
        if existing:
            continue
        titles = item_defs.get(task.owner_group, ())
        _add_items(db, item_model, task.id, titles)
        if task.status == _DONE:
            for item in db.scalars(select(item_model).where(item_model.task_id == task.id)).all():
                item.status = _DONE
                item.completed_by_user_id = task.completed_by_user_id
                item.completed_at = task.completed_at
        changed = True
    if changed:
        db.commit()


def list_onboarding_checklists(
    db: Session,
    user: User,
    *,
    employee_id: int | None,
    limit: int,
    offset: int,
) -> ChecklistPage:
    return _list_checklists(
        db,
        user,
        kind="onboarding",
        checklist_model=OnboardingChecklist,
        task_model=OnboardingTask,
        item_model=OnboardingTaskItem,
        item_defs=_ONBOARDING_ITEMS,
        employee_id=employee_id,
        limit=limit,
        offset=offset,
    )


def list_offboarding_checklists(
    db: Session,
    user: User,
    *,
    employee_id: int | None,
    limit: int,
    offset: int,
) -> ChecklistPage:
    return _list_checklists(
        db,
        user,
        kind="offboarding",
        checklist_model=OffboardingChecklist,
        task_model=OffboardingTask,
        item_model=OffboardingTaskItem,
        item_defs=_OFFBOARDING_ITEMS,
        employee_id=employee_id,
        limit=limit,
        offset=offset,
    )


def complete_onboarding_task(db: Session, user: User, task_id: int) -> ChecklistOut:
    return _complete_task(
        db,
        user,
        task_id,
        kind="onboarding",
        checklist_model=OnboardingChecklist,
        task_model=OnboardingTask,
        item_model=OnboardingTaskItem,
        item_defs=_ONBOARDING_ITEMS,
    )


def complete_offboarding_task(db: Session, user: User, task_id: int) -> ChecklistOut:
    return _complete_task(
        db,
        user,
        task_id,
        kind="offboarding",
        checklist_model=OffboardingChecklist,
        task_model=OffboardingTask,
        item_model=OffboardingTaskItem,
        item_defs=_OFFBOARDING_ITEMS,
    )


def complete_onboarding_item(db: Session, user: User, item_id: int) -> ChecklistOut:
    return _complete_item(
        db,
        user,
        item_id,
        kind="onboarding",
        checklist_model=OnboardingChecklist,
        task_model=OnboardingTask,
        item_model=OnboardingTaskItem,
        item_defs=_ONBOARDING_ITEMS,
    )


def complete_offboarding_item(db: Session, user: User, item_id: int) -> ChecklistOut:
    return _complete_item(
        db,
        user,
        item_id,
        kind="offboarding",
        checklist_model=OffboardingChecklist,
        task_model=OffboardingTask,
        item_model=OffboardingTaskItem,
        item_defs=_OFFBOARDING_ITEMS,
    )


def _actor_employee(db: Session, user: User) -> Employee | None:
    if user.employee_id is None:
        return None
    return db.get(Employee, user.employee_id)


def _can_view(user: User, actor: Employee | None, employee: Employee, kind: str) -> bool:
    if is_hr_admin(user):
        return True
    if actor is None:
        return False
    if is_manager(user):
        return actor.department_id == employee.department_id
    if kind == "onboarding" and user.employee_id == employee.id:
        return True
    return False


def _require_view(user: User, actor: Employee | None, employee: Employee, kind: str) -> None:
    if not _can_view(user, actor, employee, kind):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot view this checklist.")


def _can_complete(user: User, actor: Employee | None, task: OnboardingTask | OffboardingTask) -> bool:
    if is_hr_admin(user):
        return True
    if actor is None or not is_manager(user):
        return False
    return task.owner_group == _DEPARTMENT and task.assignee_employee_id == actor.id


def _list_checklists(
    db: Session,
    user: User,
    *,
    kind: str,
    checklist_model: type[OnboardingChecklist] | type[OffboardingChecklist],
    task_model: type[OnboardingTask] | type[OffboardingTask],
    item_model: type[OnboardingTaskItem] | type[OffboardingTaskItem],
    item_defs: dict[str, tuple[str, ...]],
    employee_id: int | None,
    limit: int,
    offset: int,
) -> ChecklistPage:
    actor = _actor_employee(db, user)
    stmt_filter = None
    if employee_id is not None:
        employee = db.get(Employee, employee_id)
        if employee is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")
        _require_view(user, actor, employee, kind)
    elif not is_hr_admin(user):
        if actor is None:
            return ChecklistPage(items=[], total=0)
        if is_manager(user):
            employee_id_filter = select(Employee.id).where(Employee.department_id == actor.department_id)
        elif kind == "onboarding" and user.employee_id is not None:
            employee_id_filter = select(Employee.id).where(Employee.id == user.employee_id)
        else:
            return ChecklistPage(items=[], total=0)
        stmt_filter = checklist_model.employee_id.in_(employee_id_filter)

    filters = []
    if employee_id is not None:
        filters.append(checklist_model.employee_id == employee_id)
    elif stmt_filter is not None:
        filters.append(stmt_filter)

    total = db.scalar(select(func.count()).select_from(checklist_model).where(*filters)) or 0
    rank = case((checklist_model.status == _OPEN, 0), else_=1)
    rows = db.scalars(
        select(checklist_model)
        .where(*filters)
        .order_by(rank, checklist_model.employee_id)
        .limit(limit)
        .offset(offset)
    ).all()
    for row in rows:
        _backfill_items(db, row.id, task_model, item_model, item_defs)
    return ChecklistPage(
        items=_serialize_many(db, user, actor, kind, task_model, item_model, rows),
        total=total,
    )


def _serialize_many(
    db: Session,
    user: User,
    actor: Employee | None,
    kind: str,
    task_model: type[OnboardingTask] | type[OffboardingTask],
    item_model: type[OnboardingTaskItem] | type[OffboardingTaskItem],
    rows: list[OnboardingChecklist] | list[OffboardingChecklist],
) -> list[ChecklistOut]:
    if not rows:
        return []
    employee_ids = [row.employee_id for row in rows]
    employees = {
        employee.id: employee
        for employee in db.scalars(select(Employee).where(Employee.id.in_(employee_ids))).all()
    }
    department_ids = {employee.department_id for employee in employees.values()}
    departments = {
        department.id: department.name
        for department in db.scalars(select(Department).where(Department.id.in_(department_ids))).all()
    }
    checklist_ids = [row.id for row in rows]
    tasks = db.scalars(
        select(task_model).where(task_model.checklist_id.in_(checklist_ids)).order_by(task_model.id)
    ).all()
    assignee_ids = {task.assignee_employee_id for task in tasks if task.assignee_employee_id is not None}
    missing = assignee_ids - set(employees)
    if missing:
        for employee in db.scalars(select(Employee).where(Employee.id.in_(missing))).all():
            employees[employee.id] = employee
    grouped: dict[int, list] = {}
    for task in tasks:
        grouped.setdefault(task.checklist_id, []).append(task)
    task_ids = [task.id for task in tasks]
    item_rows = (
        db.scalars(
            select(item_model)
            .where(item_model.task_id.in_(task_ids))
            .order_by(item_model.sort_order, item_model.id)
        ).all()
        if task_ids
        else []
    )
    items_by_task: dict[int, list] = {}
    for item in item_rows:
        items_by_task.setdefault(item.task_id, []).append(item)

    out: list[ChecklistOut] = []
    for row in rows:
        employee = employees.get(row.employee_id)
        if employee is None:
            continue
        out.append(
            ChecklistOut(
                id=row.id,
                employee_id=employee.id,
                employee_name=f"{employee.first_name} {employee.last_name}",
                employee_code=employee.employee_code,
                department_name=departments.get(employee.department_id, ""),
                status=row.status,
                tasks=[
                    ChecklistTaskOut(
                        id=task.id,
                        owner_group=task.owner_group,
                        title=task.title,
                        status=task.status,
                        assignee_employee_id=task.assignee_employee_id,
                        assignee_name=_employee_name(employees.get(task.assignee_employee_id)),
                        can_complete=False,
                        items=[
                            ChecklistItemOut(
                                id=item.id,
                                title=item.title,
                                status=item.status,
                                sort_order=item.sort_order,
                                can_complete=item.status == _OPEN
                                and task.status == _OPEN
                                and _can_complete(user, actor, task),
                            )
                            for item in items_by_task.get(task.id, [])
                        ],
                    )
                    for task in grouped.get(row.id, [])
                ],
            )
        )
    return out


def _employee_name(employee: Employee | None) -> str | None:
    if employee is None:
        return None
    return f"{employee.first_name} {employee.last_name}"


def _complete_item(
    db: Session,
    user: User,
    item_id: int,
    *,
    kind: str,
    checklist_model: type[OnboardingChecklist] | type[OffboardingChecklist],
    task_model: type[OnboardingTask] | type[OffboardingTask],
    item_model: type[OnboardingTaskItem] | type[OffboardingTaskItem],
    item_defs: dict[str, tuple[str, ...]],
) -> ChecklistOut:
    item = db.get(item_model, item_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found.")
    task = db.get(task_model, item.task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found.")
    checklist = db.get(checklist_model, task.checklist_id)
    if checklist is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found.")
    employee = db.get(Employee, checklist.employee_id)
    if employee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")
    actor = _actor_employee(db, user)
    _require_view(user, actor, employee, kind)
    _backfill_items(db, checklist.id, task_model, item_model, item_defs)
    item = db.get(item_model, item_id)
    task = db.get(task_model, item.task_id) if item else None
    if item is None or task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found.")
    if item.status == _DONE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This item is already complete.")
    if not _can_complete(user, actor, task):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot complete this item.")
    now = datetime.now(timezone.utc)
    item.status = _DONE
    item.completed_by_user_id = user.id
    item.completed_at = now
    db.flush()
    open_items = db.scalar(
        select(func.count())
        .select_from(item_model)
        .where(item_model.task_id == task.id, item_model.status != _DONE)
    )
    if not open_items:
        task.status = _DONE
        task.completed_by_user_id = user.id
        task.completed_at = now
        db.flush()
        open_tasks = db.scalar(
            select(func.count())
            .select_from(task_model)
            .where(task_model.checklist_id == checklist.id, task_model.status != _DONE)
        )
        if not open_tasks:
            checklist.status = _COMPLETE
    db.commit()
    db.refresh(checklist)
    serialized = _serialize_many(db, user, actor, kind, task_model, item_model, [checklist])
    return serialized[0]


def _complete_task(
    db: Session,
    user: User,
    task_id: int,
    *,
    kind: str,
    checklist_model: type[OnboardingChecklist] | type[OffboardingChecklist],
    task_model: type[OnboardingTask] | type[OffboardingTask],
    item_model: type[OnboardingTaskItem] | type[OffboardingTaskItem],
    item_defs: dict[str, tuple[str, ...]],
) -> ChecklistOut:
    task = db.get(task_model, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist task not found.")
    checklist = db.get(checklist_model, task.checklist_id)
    if checklist is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist task not found.")
    employee = db.get(Employee, checklist.employee_id)
    if employee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found.")
    actor = _actor_employee(db, user)
    _require_view(user, actor, employee, kind)
    _backfill_items(db, checklist.id, task_model, item_model, item_defs)
    task = db.get(task_model, task_id)
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist task not found.")
    if task.status == _DONE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This task is already complete.")
    if not _can_complete(user, actor, task):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot complete this task.")
    now = datetime.now(timezone.utc)
    open_items = db.scalars(
        select(item_model).where(item_model.task_id == task.id, item_model.status != _DONE)
    ).all()
    for item in open_items:
        item.status = _DONE
        item.completed_by_user_id = user.id
        item.completed_at = now
    task.status = _DONE
    task.completed_by_user_id = user.id
    task.completed_at = now
    db.flush()
    open_tasks = db.scalar(
        select(func.count())
        .select_from(task_model)
        .where(task_model.checklist_id == checklist.id, task_model.status != _DONE)
    )
    if not open_tasks:
        checklist.status = _COMPLETE
    db.commit()
    db.refresh(checklist)
    serialized = _serialize_many(db, user, actor, kind, task_model, item_model, [checklist])
    return serialized[0]
