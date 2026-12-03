from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.modules.ai_automation.schemas import ModuleStarterSummaryOut
from app.modules.ai_automation.service import get_ai_automation_starter_summary
from app.modules.auth.models import User

router = APIRouter(
    prefix="/ai",
    tags=["Module 4: AI & Process Automation (Person 4)"],
)


@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> ModuleStarterSummaryOut:
    return get_ai_automation_starter_summary(db)


# TODO (Person 4): Add routes for /copilot/chat, /policies, /workflows, /notifications, /recommendations, /surveys, /recognitions
