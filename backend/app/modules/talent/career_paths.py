from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.core_hr.access import is_hr_admin
from app.modules.core_hr.models import Department, Employee, Position
from app.modules.talent.learning_schemas import SkillRequirementProgress
from app.modules.talent.learning_service import get_position_learning_profile
from app.modules.talent.models import CareerPath

router = APIRouter(prefix="/career")


class PathInput(BaseModel):
    source_position_id: int = Field(gt=0)
    target_position_id: int = Field(gt=0)
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None


class CareerPosition(BaseModel):
    id: int
    title: str
    department: str


class CareerPathOut(BaseModel):
    id: int
    source: CareerPosition
    target: CareerPosition
    description: str | None


class MyCareerPaths(BaseModel):
    position: CareerPosition | None
    paths: list[CareerPathOut]


def _paths(db: Session, source_id: int | None = None, path_id: int | None = None) -> list[CareerPathOut]:
    source = aliased(Position)
    target = aliased(Position)
    source_department = aliased(Department)
    target_department = aliased(Department)
    query = (
        select(CareerPath, source, target, source_department.name, target_department.name)
        .join(source, source.id == CareerPath.source_position_id)
        .join(target, target.id == CareerPath.target_position_id)
        .join(source_department, source_department.id == source.department_id)
        .join(target_department, target_department.id == target.department_id)
        .order_by(source.title, target.title, CareerPath.id)
    )
    if source_id is not None:
        query = query.where(CareerPath.source_position_id == source_id, target.is_active.is_(True))
    if path_id is not None:
        query = query.where(CareerPath.id == path_id)
    return [
        CareerPathOut(
            id=path.id,
            source=CareerPosition(id=origin.id, title=origin.title, department=origin_department),
            target=CareerPosition(id=destination.id, title=destination.title, department=destination_department),
            description=path.description,
        )
        for path, origin, destination, origin_department, destination_department in db.execute(query)
    ]


def _require_hr(user: User) -> None:
    if not is_hr_admin(user):
        raise HTTPException(403, "Only HR can manage career paths.")


@router.get("/paths", response_model=list[CareerPathOut])
def list_career_paths(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_hr(user)
    return _paths(db)


@router.post("/paths", response_model=CareerPathOut, status_code=201)
def create_career_path(payload: PathInput, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_hr(user)
    if payload.source_position_id == payload.target_position_id:
        raise HTTPException(422, "Choose two different positions.")
    positions = {payload.source_position_id, payload.target_position_id}
    if set(db.scalars(select(Position.id).where(Position.id.in_(positions), Position.is_active.is_(True)))) != positions:
        raise HTTPException(422, "Choose active source and target positions.")
    path = CareerPath(
        source_position_id=payload.source_position_id,
        target_position_id=payload.target_position_id,
        description=payload.description or None,
    )
    db.add(path)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "This career path already exists.") from exc
    return _paths(db, path_id=path.id)[0]


@router.get("/my-paths", response_model=MyCareerPaths)
def list_my_paths(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.execute(
        select(Position, Department.name)
        .join(Department, Department.id == Position.department_id)
        .join(Employee, Employee.position_id == Position.id)
        .where(Employee.id == user.employee_id)
    ).one_or_none()
    if row is None:
        return MyCareerPaths(position=None, paths=[])
    position, department = row
    return MyCareerPaths(
        position=CareerPosition(id=position.id, title=position.title, department=department),
        paths=_paths(db, source_id=position.id),
    )


@router.get("/my-paths/{path_id}/requirements", response_model=list[SkillRequirementProgress])
def read_my_path_requirements(path_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    employee = db.get(Employee, user.employee_id) if user.employee_id is not None else None
    path = db.get(CareerPath, path_id)
    if employee is None or path is None or employee.position_id != path.source_position_id:
        raise HTTPException(404, "Career path not found for your current position.")
    target = db.get(Position, path.target_position_id)
    if target is None or not target.is_active:
        raise HTTPException(404, "The target position is not available.")
    return get_position_learning_profile(db, employee.id, target).requirements
