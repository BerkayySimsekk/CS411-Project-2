"""
Analytics Overview page -> a few numbers + list of the 5 features
(also used by the module card on the home page)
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
                hint="all exits / everyone ever hired",
            ),
            StarterMetric(
                label="Monthly Base Payroll",
                value=f"${monthly_payroll_run_rate:,.0f}",
                hint="current salaries / 12",
            ),
            StarterMetric(
                label="Avg Performance Rating",
                value=f"{avg_perf:.2f} / 5.0",
                hint="all reviews, scale 1-5",
            ),
            StarterMetric(
                label="Saved What-If Scenarios",
                value=str(saved_scenarios),
                hint="from Scenario Analysis",
            ),
        ],
        roadmap=[
            RoadmapTaskItem(
                spec_id="3.2.1",
                title="HR Analytics Dashboard",
                summary="Headcount, turnover, hires & exits, why people leave, recruitment funnel, labor cost.",
            ),
            RoadmapTaskItem(
                spec_id="3.2.2",
                title="Workforce Planning & Forecasting",
                summary="People, work hours and cost for the next 6-12 months, with HR targets and budget.",
            ),
            RoadmapTaskItem(
                spec_id="3.2.3",
                title="Employee Retention & Attrition Prediction",
                summary="Who may leave, the main reasons, and what HR can do about it.",
            ),
            RoadmapTaskItem(
                spec_id="3.2.4",
                title="Skills & Talent Intelligence",
                summary="Skills we have and miss, best internal people for each role, what to learn next.",
            ),
            RoadmapTaskItem(
                spec_id="3.2.5",
                title="Scenario Analysis & Decision Support",
                summary="Try hiring, pay and restructuring plans and compare them before deciding.",
            ),
        ],
    )
