"""Central registry importing all module SQLAlchemy models for metadata discovery."""

from app.modules.ai_automation import models as ai_automation_models  # noqa: F401
from app.modules.analytics import models as analytics_models  # noqa: F401
from app.modules.auth import models as auth_models  # noqa: F401
from app.modules.core_hr import models as core_hr_models  # noqa: F401
from app.modules.talent import models as talent_models  # noqa: F401
