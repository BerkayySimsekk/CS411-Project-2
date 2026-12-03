from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.core_hr.schemas import ModuleStarterSummaryOut
from app.modules.core_hr.service import get_core_hr_starter_summary

router = APIRouter(prefix="/core-hr", tags=["Module 1: Core HR (Person 1)"])


@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ModuleStarterSummaryOut:
    return get_core_hr_starter_summary(db, current_user)


# TODO (Person 1): Add routes for /employees, /departments, /positions, /attendance, /leaves, /payroll, /ess
