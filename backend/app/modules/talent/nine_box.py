from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import EmploymentStatus
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin, is_manager
from app.modules.core_hr.models import Department, Employee
from app.modules.talent.models import PerformanceReview
from app.modules.talent.performance_schemas import DEFAULT_PERIOD
from app.modules.talent.performance_service import _normalize_period

router = APIRouter(prefix="/career")
Band = Literal["LOW", "MEDIUM", "HIGH"]
BANDS: tuple[Band, ...] = ("LOW", "MEDIUM", "HIGH")
MEDIUM_MIN = 2.5
HIGH_MIN = 4.0


class NineBoxCell(BaseModel):
    performance: Band
    potential: Band
    count: int


class NineBoxGrid(BaseModel):
    period: str
    cells: list[NineBoxCell]
    reviewed: int
    unreviewed: int
    medium_min: float
    high_min: float


class NineBoxEmployee(BaseModel):
    employee_id: int
    employee_name: str
    department_name: str
    performance_score: float | None
    potential_score: float | None


class NineBoxPage(BaseModel):
    items: list[NineBoxEmployee]
    has_more: bool


def _band(score):
    return case(
        (score.is_(None), None),
        (score < MEDIUM_MIN, "LOW"),
        (score < HIGH_MIN, "MEDIUM"),
        else_="HIGH",
    )


def _scoped_reviews(user: User, period: str, department_id: int | None):
    query = select(
        Employee.id.label("employee_id"),
        Employee.first_name,
        Employee.last_name,
        Employee.department_id,
        PerformanceReview.performance_score,
        PerformanceReview.potential_score,
        _band(PerformanceReview.performance_score).label("performance_band"),
        _band(PerformanceReview.potential_score).label("potential_band"),
    ).outerjoin(
        PerformanceReview,
        and_(PerformanceReview.employee_id == Employee.id, PerformanceReview.review_period == period),
    ).where(Employee.status != EmploymentStatus.TERMINATED.value)
    if is_hr_admin(user):
        if department_id is not None:
            query = query.where(Employee.department_id == department_id)
    elif is_manager(user) and user.employee_id is not None:
        if department_id is not None:
            raise HTTPException(403, "Department filters are available to HR only.")
        query = query.where(Employee.manager_id == user.employee_id, Employee.id != user.employee_id)
    else:
        raise HTTPException(403, "Only HR and managers can view the 9-box grid.")
    return query.subquery()


@router.get("/9-box", response_model=NineBoxGrid)
def read_grid(
    period: str = Query(default=DEFAULT_PERIOD, max_length=24),
    department_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> NineBoxGrid:
    period = _normalize_period(period)
    scoped = _scoped_reviews(user, period, department_id)
    counts = {
        (performance, potential): count
        for performance, potential, count in db.execute(
            select(scoped.c.performance_band, scoped.c.potential_band, func.count())
            .group_by(scoped.c.performance_band, scoped.c.potential_band)
        )
    }
    cells = [
        NineBoxCell(performance=performance, potential=potential, count=counts.get((performance, potential), 0))
        for potential in reversed(BANDS)
        for performance in BANDS
    ]
    return NineBoxGrid(
        period=period,
        cells=cells,
        reviewed=sum(cell.count for cell in cells),
        unreviewed=counts.get((None, None), 0),
        medium_min=MEDIUM_MIN,
        high_min=HIGH_MIN,
    )


@router.get("/9-box/employees", response_model=NineBoxPage)
def read_cell_employees(
    period: str = Query(default=DEFAULT_PERIOD, max_length=24),
    department_id: int | None = Query(default=None, gt=0),
    performance: Band | None = None,
    potential: Band | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> NineBoxPage:
    scoped = _scoped_reviews(user, _normalize_period(period), department_id)
    if (performance is None) != (potential is None):
        raise HTTPException(422, "Provide both bands to read a cell, or omit both for unreviewed employees.")
    rows = db.execute(
        select(scoped, Department.name.label("department_name"))
        .join(Department, Department.id == scoped.c.department_id)
        .where(scoped.c.performance_band == performance, scoped.c.potential_band == potential)
        .order_by(scoped.c.first_name, scoped.c.last_name, scoped.c.employee_id)
        .offset(offset)
        .limit(limit + 1)
    ).all()
    return NineBoxPage(
        items=[
            NineBoxEmployee(
                employee_id=row.employee_id,
                employee_name=f"{row.first_name} {row.last_name}",
                department_name=row.department_name,
                performance_score=row.performance_score,
                potential_score=row.potential_score,
            )
            for row in rows[:limit]
        ],
        has_more=len(rows) > limit,
    )
