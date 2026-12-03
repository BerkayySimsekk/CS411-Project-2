from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.auth.models import User
from app.modules.talent.schemas import ModuleStarterSummaryOut
from app.modules.talent.service import get_talent_starter_summary

router = APIRouter(prefix="/talent", tags=["Module 2: Talent & Development (Person 2)"])


@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> ModuleStarterSummaryOut:
    return get_talent_starter_summary(db)


# TODO (Person 2): Add routes for /requisitions, /candidates, /onboarding, /performance, /learning, /succession
