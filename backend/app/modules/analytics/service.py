"""
Module 3 (Person 3) Service Layer — Lightweight Statistical & Rule-Based Analytics.

TODO (Person 3): Implement analytics & intelligence engines here:
  - 3.2.1 HR Analytics Dashboard (Headcount, turnover, absenteeism, recruitment funnel, labor cost)
  - 3.2.2 Workforce Planning & Forecasting (Growth % + historical attrition projections)
  - 3.2.3 Employee Retention & Attrition Prediction (Weighted rule-based risk score + top drivers)
  - 3.2.4 Skills & Talent Intelligence (Org competency heatmap, skill gap matrix, role-fit ranking)
  - 3.2.5 Scenario Analysis & Decision Support ("What-If" headcount/compensation/restructure simulator)
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import EmploymentStatus
from app.modules.analytics.models import SavedScenario
from app.modules.analytics.schemas import (
    ModuleStarterSummaryOut,
    RoadmapTaskItem,
    StarterMetric,
)
from app.modules.core_hr.models import Employee
from app.modules.talent.models import PerformanceReview


def get_analytics_starter_summary(db: Session) -> ModuleStarterSummaryOut:
    active_count = (
        db.scalar(
            select(func.count(Employee.id)).where(
                Employee.status == EmploymentStatus.ACTIVE.value
            )
        )
        or 0
    )
    terminated_count = (
        db.scalar(
            select(func.count(Employee.id)).where(
                Employee.status == EmploymentStatus.TERMINATED.value
            )
        )
        or 0
    )
    total_ever = active_count + terminated_count
    turnover_pct = (terminated_count / total_ever * 100.0) if total_ever > 0 else 0.0

    monthly_payroll_run_rate = (
        db.scalar(
            select(func.sum(Employee.base_salary)).where(
                Employee.status == EmploymentStatus.ACTIVE.value
            )
        )
        or 0.0
    ) / 12.0

    avg_perf = db.scalar(select(func.avg(PerformanceReview.performance_score))) or 0.0
    saved_scenarios = db.scalar(select(func.count(SavedScenario.id))) or 0

    return ModuleStarterSummaryOut(
        module_id="analytics",
        module_name="People Analytics & Workforce Intelligence",
        owner_slot="Person 3",
        api_prefix="/api/v1/analytics",
        metrics=[
            StarterMetric(
                label="Historical Turnover",
                value=f"{turnover_pct:.1f}% ({terminated_count} exits)",
                hint="24-month seeded cohort ready for attrition modeling",
            ),
            StarterMetric(
                label="Monthly Base Payroll",
                value=f"${monthly_payroll_run_rate:,.0f}",
                hint="Baseline labor cost for forecasting & simulations",
            ),
            StarterMetric(
                label="Avg Performance Rating",
                value=f"{avg_perf:.2f} / 5.0",
                hint="Aggregated across seeded appraisal records",
            ),
            StarterMetric(
                label="Saved What-If Scenarios",
                value=str(saved_scenarios),
                hint="Stored in saved_scenarios table",
            ),
        ],
        roadmap=[
            RoadmapTaskItem(
                spec_id="3.2.1",
                title="HR Analytics Dashboard",
                summary="KPIs & Recharts trends for headcount, turnover, absenteeism, ATS velocity, and labor costs.",
            ),
            RoadmapTaskItem(
                spec_id="3.2.2",
                title="Workforce Planning & Forecasting",
                summary="Statistical staffing, capacity, and budget projections from growth targets & historical data.",
            ),
            RoadmapTaskItem(
                spec_id="3.2.3",
                title="Employee Retention & Attrition Prediction",
                summary="Explainable weighted risk scoring engine surfacing high-risk employees and key drivers.",
            ),
            RoadmapTaskItem(
                spec_id="3.2.4",
                title="Skills & Talent Intelligence",
                summary="Organization competency heatmaps, skill gap matrices, and internal role-fit matching.",
            ),
            RoadmapTaskItem(
                spec_id="3.2.5",
                title="Scenario Analysis & Decision Support",
                summary="Interactive What-If simulator comparing baseline vs restructuring/hiring/pay scenarios.",
            ),
        ],
    )
