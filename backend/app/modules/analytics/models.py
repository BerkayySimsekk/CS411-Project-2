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

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text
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

    @property
    def is_workforce_allocation(self) -> bool:
        return "allocation" in (self.parameters_json or {})


class AttritionModelRun(Base):
    """3.2.3: one trained attrition model. The newest row is the one in use.

    model_json holds everything needed to score without retraining: feature names,
    standardisation means/stds, imputation values, weights and intercept.
    """

    __tablename__ = "attrition_model_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    trained_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    trained_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    n_samples: Mapped[int] = mapped_column(Integer, nullable=False)
    n_leavers: Mapped[int] = mapped_column(Integer, nullable=False)
    n_excluded: Mapped[int] = mapped_column(Integer, nullable=False)
    roc_auc: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)


class WorkforceTarget(Base):
    """3.2.2: HR's objective for one department (one active row per department)."""

    __tablename__ = "workforce_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    department_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("departments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    target_headcount: Mapped[int] = mapped_column(Integer, nullable=False)
    target_month: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM
    monthly_budget: Mapped[float | None] = mapped_column(Float, nullable=True)
    raise_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    updated_by_user_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
