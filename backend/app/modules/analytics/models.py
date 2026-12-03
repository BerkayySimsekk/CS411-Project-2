"""
Module 3 (Person 3): People Analytics & Workforce Intelligence — Owned Models.

TEAM CONTRACT:
- Person 3 queries `core_hr` and `talent` anchor models in READ-ONLY mode
  (already populated with 24-month historical data via `scripts/seed.py`).
- Person 3 owns simulation & snapshot tables below.
- TODO (Person 3 - Stage 1): Add additional analytics tables if needed:
    * WorkforceForecastTarget (3.2.2)
    * AttritionRiskSnapshot (3.2.3)
"""

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SavedScenario(Base):
    __tablename__ = "saved_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    parameters_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    results_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
