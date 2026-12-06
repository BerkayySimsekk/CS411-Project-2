from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.talent import succession_service as service
from app.modules.talent.succession_schemas import (
    CriticalPosition, SkillMatchPage, SuccessionPlanOut, SuccessorCreate, SuccessorInput,
)

router = APIRouter(prefix="/career/succession")


@router.get("/positions", response_model=list[CriticalPosition])
def list_positions(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.list_critical_positions(db, user)


@router.get("/positions/{position_id}", response_model=SuccessionPlanOut)
def read_plan(position_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.read_plan(db, user, position_id)


@router.put("/positions/{position_id}", response_model=SuccessionPlanOut)
def create_plan(position_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.create_plan(db, user, position_id)


@router.get("/positions/{position_id}/eligible-employees", response_model=SkillMatchPage)
def eligible_employees(
    position_id: int, search: str = Query(default="", max_length=160),
    limit: int = Query(default=15, ge=1, le=50), offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    return service.find_candidates(db, user, position_id, search, limit, offset)


@router.post("/positions/{position_id}/candidates", response_model=SuccessionPlanOut, status_code=201)
def add_candidate(position_id: int, payload: SuccessorCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return service.save_candidate(db, user, position_id, payload.employee_id, payload, create=True)


@router.put("/positions/{position_id}/candidates/{employee_id}", response_model=SuccessionPlanOut)
def edit_candidate(
    position_id: int, employee_id: int, payload: SuccessorInput,
    db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    return service.save_candidate(db, user, position_id, employee_id, payload, create=False)


@router.delete("/positions/{position_id}/candidates/{employee_id}", response_model=SuccessionPlanOut)
def remove_candidate(
    position_id: int, employee_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user),
):
    return service.remove_candidate(db, user, position_id, employee_id)
