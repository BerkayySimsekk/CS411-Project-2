from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import Role
from app.core.security import require_roles
from app.modules.analytics.schemas import ModuleStarterSummaryOut
from app.modules.analytics.service import get_analytics_starter_summary
from app.modules.auth.models import User

router = APIRouter(
    prefix="/analytics",
    tags=["Module 3: People Analytics (Person 3)"],
)


@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> ModuleStarterSummaryOut:
    return get_analytics_starter_summary(db)


# TODO (Person 3): Add routes for /dashboard, /forecasting, /attrition-risk, /skills-intelligence, /scenarios
