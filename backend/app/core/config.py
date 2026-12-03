from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "Enterprise HRM Platform"
    API_V1_PREFIX: str = "/api/v1"

    # Optional explicit DB URL; if None, database.py checks localhost:5432 Postgres
    # (verifying HRM credentials) and falls back to SQLITE_PATH when AUTO_FALLBACK_SQLITE is True.
    DATABASE_URL: str | None = None
    DEFAULT_POSTGRES_URL: str = (
        "postgresql+psycopg://hrm_user:hrm_pass@localhost:5432/hrm_db"
    )
    AUTO_FALLBACK_SQLITE: bool = True
    SQLITE_PATH: str = "./hrm_dev.db"

    JWT_SECRET_KEY: str = "change-me-in-production-hrm-secret-key-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    DEV_DEMO_MODE: bool = True

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_sqlite_path(self) -> Path:
        raw_path = Path(self.SQLITE_PATH)
        if raw_path.is_absolute():
            return raw_path
        return (BACKEND_DIR / raw_path).resolve()

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
