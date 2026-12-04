"""1.2.2 Organization & Position Management Service Layer."""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import EmploymentStatus
from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_manager, record_audit_log
from app.modules.core_hr.models import Department, Employee, Position
from app.modules.core_hr.schemas import (
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    OrgChartDepartmentNode,
    OrgChartEmployeeNode,
    OrgChartResponse,
    PositionCreate,
    PositionOut,
    PositionUpdate,
)


def _can_see_financials(user: User) -> bool:
    return is_hr_admin(user) or is_manager(user)


def _check_department_cycle(
    db: Session, department_id: int, new_parent_id: int | None
) -> None:
    if new_parent_id is None:
        return
    if new_parent_id == department_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A department cannot be its own parent.",
        )
    visited = {department_id}
    cursor = new_parent_id
    while cursor is not None:
        if cursor in visited:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Circular department hierarchy detected.",
            )
        visited.add(cursor)
        cursor = db.scalar(
            select(Department.parent_department_id).where(Department.id == cursor)
        )


def list_departments(db: Session, current_user: User) -> list[DepartmentOut]:
    show_fin = _can_see_financials(current_user)
    departments = db.scalars(select(Department).order_by(Department.name.asc())).all()
    dept_name_map = {d.id: d.name for d in departments}

    # Active employee count & salary spend grouped by department
    emp_stats_rows = db.execute(
        select(
            Employee.department_id,
            func.count(Employee.id).label("cnt"),
            func.coalesce(func.sum(Employee.base_salary), 0.0).label("spend"),
        )
        .where(Employee.status != EmploymentStatus.TERMINATED.value)
        .group_by(Employee.department_id)
    ).all()
    emp_count_map = {r.department_id: int(r.cnt) for r in emp_stats_rows}
    emp_spend_map = {r.department_id: float(r.spend) for r in emp_stats_rows}

    # Approved headcount grouped by department
    pos_hc_rows = db.execute(
        select(
            Position.department_id,
            func.coalesce(func.sum(Position.approved_headcount), 0).label("hc"),
        ).group_by(Position.department_id)
    ).all()
    approved_hc_map = {r.department_id: int(r.hc) for r in pos_hc_rows}

    head_ids = {d.head_employee_id for d in departments if d.head_employee_id is not None}
    head_name_map: dict[int, str] = {}
    if head_ids:
        for r in db.execute(
            select(Employee.id, Employee.first_name, Employee.last_name).where(
                Employee.id.in_(head_ids)
            )
        ).all():
            head_name_map[r.id] = f"{r.first_name} {r.last_name}"

    result: list[DepartmentOut] = []
    for d in departments:
        spend = round(emp_spend_map.get(d.id, 0.0), 2)
        util_pct = (
            round((spend / d.annual_budget) * 100.0, 1)
            if d.annual_budget > 0
            else 0.0
        )
        result.append(
            DepartmentOut(
                id=d.id,
                code=d.code,
                name=d.name,
                description=d.description,
                annual_budget=d.annual_budget if show_fin else None,
                parent_department_id=d.parent_department_id,
                parent_department_name=dept_name_map.get(d.parent_department_id)
                if d.parent_department_id
                else None,
                head_employee_id=d.head_employee_id,
                head_employee_name=head_name_map.get(d.head_employee_id)
                if d.head_employee_id
                else None,
                active_headcount=emp_count_map.get(d.id, 0),
                approved_headcount=approved_hc_map.get(d.id, 0),
                annual_salary_spend=spend if show_fin else None,
                budget_utilization_pct=util_pct if show_fin else None,
            )
        )
    return result


def create_department(
    db: Session, payload: DepartmentCreate, current_user: User
) -> DepartmentOut:
    code = payload.code.strip().upper()
    name = payload.name.strip()
    if db.scalar(select(Department.id).where(Department.code == code)) is not None:
        raise HTTPException(status_code=409, detail=f"Department code '{code}' already exists.")
    if db.scalar(select(Department.id).where(Department.name == name)) is not None:
        raise HTTPException(status_code=409, detail=f"Department name '{name}' already exists.")
    if payload.parent_department_id is not None and db.get(Department, payload.parent_department_id) is None:
        raise HTTPException(status_code=404, detail="Parent department not found.")
    if payload.head_employee_id is not None and db.get(Employee, payload.head_employee_id) is None:
        raise HTTPException(status_code=404, detail="Head employee not found.")

    dept = Department(
        code=code,
        name=name,
        description=payload.description,
        annual_budget=payload.annual_budget,
        parent_department_id=payload.parent_department_id,
        head_employee_id=payload.head_employee_id,
    )
    db.add(dept)
    db.flush()
    record_audit_log(
        db,
        user=current_user,
        action="DEPARTMENT_CREATED",
        entity_type="Department",
        entity_id=dept.id,
        summary=f"Created department {dept.code} ({dept.name}).",
    )
    db.commit()
    return next(d for d in list_departments(db, current_user) if d.id == dept.id)


def update_department(
    db: Session, department_id: int, payload: DepartmentUpdate, current_user: User
) -> DepartmentOut:
    dept = db.get(Department, department_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "code" in updates and updates["code"] is not None:
        code = updates["code"].strip().upper()
        if db.scalar(select(Department.id).where(Department.code == code, Department.id != department_id)):
            raise HTTPException(status_code=409, detail=f"Department code '{code}' already exists.")
        updates["code"] = code
    if "name" in updates and updates["name"] is not None:
        name = updates["name"].strip()
        if db.scalar(select(Department.id).where(Department.name == name, Department.id != department_id)):
            raise HTTPException(status_code=409, detail=f"Department name '{name}' already exists.")
        updates["name"] = name
    if "parent_department_id" in updates:
        parent_id = updates["parent_department_id"]
        if parent_id is not None and db.get(Department, parent_id) is None:
            raise HTTPException(status_code=404, detail="Parent department not found.")
        _check_department_cycle(db, department_id, parent_id)
    if "head_employee_id" in updates and updates["head_employee_id"] is not None:
        if db.get(Employee, updates["head_employee_id"]) is None:
            raise HTTPException(status_code=404, detail="Head employee not found.")

    for field, val in updates.items():
        setattr(dept, field, val)

    record_audit_log(
        db,
        user=current_user,
        action="DEPARTMENT_UPDATED",
        entity_type="Department",
        entity_id=dept.id,
        summary=f"Updated department {dept.code} ({dept.name}).",
    )
    db.commit()
    return next(d for d in list_departments(db, current_user) if d.id == dept.id)


def delete_department(db: Session, department_id: int, current_user: User) -> None:
    dept = db.get(Department, department_id)
    if dept is None:
        raise HTTPException(status_code=404, detail="Department not found.")

    emp_cnt = (
        db.scalar(
            select(func.count(Employee.id)).where(Employee.department_id == department_id)
        )
        or 0
    )
    if emp_cnt > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a department that still has employee records.",
        )
    pos_cnt = (
        db.scalar(
            select(func.count(Position.id)).where(Position.department_id == department_id)
        )
        or 0
    )
    if pos_cnt > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a department that still has job positions.",
        )
    sub_cnt = (
        db.scalar(
            select(func.count(Department.id)).where(
                Department.parent_department_id == department_id
            )
        )
        or 0
    )
    if sub_cnt > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a department that has sub-departments.",
        )

    record_audit_log(
        db,
        user=current_user,
        action="DEPARTMENT_DELETED",
        entity_type="Department",
        entity_id=dept.id,
        summary=f"Deleted department {dept.code} ({dept.name}).",
    )
    db.delete(dept)
    db.commit()


def list_positions(
    db: Session, current_user: User, *, department_id: int | None = None
) -> list[PositionOut]:
    show_fin = _can_see_financials(current_user)
    stmt = select(Position).options(joinedload(Position.department))
    if department_id is not None:
        stmt = stmt.where(Position.department_id == department_id)
    positions = db.scalars(stmt.order_by(Position.code.asc())).all()

    filled_rows = db.execute(
        select(Employee.position_id, func.count(Employee.id).label("cnt"))
        .where(Employee.status != EmploymentStatus.TERMINATED.value)
        .group_by(Employee.position_id)
    ).all()
    filled_map = {r.position_id: int(r.cnt) for r in filled_rows}

    out: list[PositionOut] = []
    for p in positions:
        filled = filled_map.get(p.id, 0)
        out.append(
            PositionOut(
                id=p.id,
                code=p.code,
                title=p.title,
                department_id=p.department_id,
                department_name=p.department.name if p.department else "Unknown",
                level=p.level,
                min_salary=p.min_salary if show_fin else None,
                max_salary=p.max_salary if show_fin else None,
                approved_headcount=p.approved_headcount,
                filled_headcount=filled,
                open_headcount=max(p.approved_headcount - filled, 0),
                is_critical_role=p.is_critical_role,
                description=p.description,
                is_active=p.is_active,
            )
        )
    return out


def create_position(
    db: Session, payload: PositionCreate, current_user: User
) -> PositionOut:
    code = payload.code.strip().upper()
    if db.scalar(select(Position.id).where(Position.code == code)) is not None:
        raise HTTPException(status_code=409, detail=f"Position code '{code}' already exists.")
    if db.get(Department, payload.department_id) is None:
        raise HTTPException(status_code=404, detail="Department not found.")

    pos = Position(
        code=code,
        title=payload.title.strip(),
        department_id=payload.department_id,
        level=payload.level.strip().upper(),
        min_salary=payload.min_salary,
        max_salary=payload.max_salary,
        approved_headcount=payload.approved_headcount,
        is_critical_role=payload.is_critical_role,
        description=payload.description,
        is_active=payload.is_active,
    )
    db.add(pos)
    db.flush()
    record_audit_log(
        db,
        user=current_user,
        action="POSITION_CREATED",
        entity_type="Position",
        entity_id=pos.id,
        summary=f"Created position {pos.code} ({pos.title}).",
    )
    db.commit()
    return next(p for p in list_positions(db, current_user) if p.id == pos.id)


def update_position(
    db: Session, position_id: int, payload: PositionUpdate, current_user: User
) -> PositionOut:
    pos = db.get(Position, position_id)
    if pos is None:
        raise HTTPException(status_code=404, detail="Position not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "code" in updates and updates["code"] is not None:
        code = updates["code"].strip().upper()
        if db.scalar(select(Position.id).where(Position.code == code, Position.id != position_id)):
            raise HTTPException(status_code=409, detail=f"Position code '{code}' already exists.")
        updates["code"] = code
    if "department_id" in updates and updates["department_id"] is not None:
        if db.get(Department, updates["department_id"]) is None:
            raise HTTPException(status_code=404, detail="Department not found.")

    new_min = updates.get("min_salary", pos.min_salary)
    new_max = updates.get("max_salary", pos.max_salary)
    if new_min > new_max:
        raise HTTPException(status_code=400, detail="min_salary cannot exceed max_salary.")

    for field, val in updates.items():
        setattr(pos, field, val)

    record_audit_log(
        db,
        user=current_user,
        action="POSITION_UPDATED",
        entity_type="Position",
        entity_id=pos.id,
        summary=f"Updated position {pos.code} ({pos.title}).",
    )
    db.commit()
    return next(p for p in list_positions(db, current_user) if p.id == pos.id)


def delete_position(db: Session, position_id: int, current_user: User) -> None:
    pos = db.get(Position, position_id)
    if pos is None:
        raise HTTPException(status_code=404, detail="Position not found.")

    emp_cnt = (
        db.scalar(
            select(func.count(Employee.id)).where(Employee.position_id == position_id)
        )
        or 0
    )
    if emp_cnt > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete a position currently assigned to employee records.",
        )

    record_audit_log(
        db,
        user=current_user,
        action="POSITION_DELETED",
        entity_type="Position",
        entity_id=pos.id,
        summary=f"Deleted position {pos.code} ({pos.title}).",
    )
    db.delete(pos)
    db.commit()


def get_org_chart(db: Session, current_user: User) -> OrgChartResponse:
    show_fin = _can_see_financials(current_user)
    active_employees = db.scalars(
        select(Employee)
        .options(joinedload(Employee.department), joinedload(Employee.position))
        .where(Employee.status != EmploymentStatus.TERMINATED.value)
        .order_by(Employee.employee_code.asc())
    ).all()

    nodes: dict[int, OrgChartEmployeeNode] = {}
    for emp in active_employees:
        nodes[emp.id] = OrgChartEmployeeNode(
            id=emp.id,
            employee_code=emp.employee_code,
            full_name=f"{emp.first_name} {emp.last_name}",
            email=emp.email,
            position_title=emp.position.title if emp.position else "Unknown",
            department_id=emp.department_id,
            department_name=emp.department.name if emp.department else "Unknown",
            work_arrangement=emp.work_arrangement,
            status=emp.status,
            direct_report_count=0,
            children=[],
        )

    roots: list[OrgChartEmployeeNode] = []
    for emp in active_employees:
        node = nodes[emp.id]
        if emp.manager_id is not None and emp.manager_id in nodes and emp.manager_id != emp.id:
            parent_node = nodes[emp.manager_id]
            parent_node.children.append(node)
            parent_node.direct_report_count += 1
        else:
            roots.append(node)

    # Department hierarchy tree
    dept_list = list_departments(db, current_user)
    dept_nodes: dict[int, OrgChartDepartmentNode] = {
        d.id: OrgChartDepartmentNode(
            id=d.id,
            code=d.code,
            name=d.name,
            head_employee_name=d.head_employee_name,
            active_headcount=d.active_headcount,
            approved_headcount=d.approved_headcount,
            annual_budget=d.annual_budget if show_fin else None,
            children=[],
        )
        for d in dept_list
    }
    dept_roots: list[OrgChartDepartmentNode] = []
    for d in dept_list:
        d_node = dept_nodes[d.id]
        if d.parent_department_id and d.parent_department_id in dept_nodes:
            dept_nodes[d.parent_department_id].children.append(d_node)
        else:
            dept_roots.append(d_node)

    total_approved = sum(d.approved_headcount for d in dept_list)
    return OrgChartResponse(
        reporting_tree=roots,
        department_tree=dept_roots,
        total_active_employees=len(active_employees),
        total_approved_headcount=total_approved,
        total_departments=len(dept_list),
    )
