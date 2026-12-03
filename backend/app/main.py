from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import ACTIVE_DATABASE_URL, Base, engine
import app.core.model_registry  # noqa: F401 - register all SQLAlchemy models
from app.modules.ai_automation.router import router as ai_automation_router
from app.modules.analytics.router import router as analytics_router
from app.modules.auth.router import router as auth_router
from app.modules.core_hr.router import router as core_hr_router
from app.modules.talent.router import router as talent_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Ensure Phase 0 anchor tables exist on startup for frictionless local dev.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description=(
        "Modular API-first Enterprise HRM Platform — Phase 0 Base Implementation. "
        "Pre-wires Core HR (Mod 1), Talent (Mod 2), People Analytics (Mod 3), "
        "and AI & Automation (Mod 4)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(f"{settings.API_V1_PREFIX}/health", tags=["System"])
def health_check() -> dict[str, object]:
    dialect = "sqlite" if ACTIVE_DATABASE_URL.startswith("sqlite") else "postgresql"
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "database_dialect": dialect,
        "demo_mode": settings.DEV_DEMO_MODE,
    }


# Mount isolated module routers — teammates work inside their own module folders!
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(core_hr_router, prefix=settings.API_V1_PREFIX)
app.include_router(talent_router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics_router, prefix=settings.API_V1_PREFIX)
app.include_router(ai_automation_router, prefix=settings.API_V1_PREFIX)
