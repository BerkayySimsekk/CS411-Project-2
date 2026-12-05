from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import Role
from app.core.security import require_roles
from app.modules.analytics import attrition_service, scenario_service, skills_service, workforce_service
from app.modules.analytics.dashboard_service import ALLOWED_MONTHS, build_dashboard, dashboard_csv
from app.modules.analytics.schemas import (
    AttritionOverviewOut,
    BreakEvenIn,
    BreakEvenOut,
    CompareIn,
    CompareOut,
    DashboardOut,
    DepartmentRiskSummaryOut,
    ModelInfoOut,
    ModuleStarterSummaryOut,
    PersonSkillsOut,
    RoleMatchesOut,
    SavedScenarioOut,
    ScenarioIn,
    ScenarioParams,
    ScenarioResultOut,
    SkillsOverviewOut,
    RiskDetailOut,
    TargetIn,
    TargetOut,
    WorkforcePlanOut,
)
from app.modules.analytics.service import get_analytics_starter_summary
from app.modules.auth.models import User

router = APIRouter(
    prefix="/analytics",
    tags=["Module 3: People Analytics (Person 3)"],
)


@router.get("/starter-summary", response_model=ModuleStarterSummaryOut)
def read_starter_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN, Role.MANAGER, Role.EMPLOYEE)),
) -> ModuleStarterSummaryOut:
    summary = get_analytics_starter_summary(db)
    if current_user.role == Role.EMPLOYEE.value:
        # Employees use this module only for their own skills (3.2.4): no company figures.
        summary.metrics = []
    elif current_user.role != Role.HR_ADMIN.value:
        # Managers see their own department elsewhere; hide company payroll.
        summary.metrics = [m for m in summary.metrics if "Payroll" not in m.label]
    return summary


# ---------------------------------------------------------------------------
# 3.2.3 Attrition risk. Personal scores: HR_ADMIN only. Managers: department totals.
# Nothing here acts on a score automatically.
# ---------------------------------------------------------------------------


@router.get("/attrition", response_model=AttritionOverviewOut)
def read_attrition_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> AttritionOverviewOut:
    return attrition_service.overview(db, current_user)


@router.get("/attrition/employees/{employee_id}", response_model=RiskDetailOut)
def read_attrition_detail(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> RiskDetailOut:
    return attrition_service.employee_detail(db, current_user, employee_id)


@router.post("/attrition/retrain", response_model=ModelInfoOut)
def retrain_attrition_model(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> ModelInfoOut:
    run = attrition_service.train_model(db, current_user)
    return attrition_service.model_info(db, run)


@router.get("/attrition/my-department", response_model=DepartmentRiskSummaryOut)
def read_department_risk_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.MANAGER, Role.HR_ADMIN)),
) -> DepartmentRiskSummaryOut:
    return attrition_service.manager_summary(db, current_user)


@router.get("/dashboard", response_model=DashboardOut)
def read_dashboard(
    months: int = Query(12, description="Period length in months: 3, 6, 12 or 24"),
    department_id: int | None = Query(None, description="Limit every figure to one department"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> DashboardOut:
    _check_months(months)
    return build_dashboard(db, months=months, department_id=department_id)


@router.get("/dashboard/export.csv")
def export_dashboard_csv(
    months: int = Query(12),
    department_id: int | None = Query(None),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> Response:
    _check_months(months)
    dashboard = build_dashboard(db, months=months, department_id=department_id)
    scope = dashboard.department.code if dashboard.department else "all"
    filename = f"hr_dashboard_{scope}_{months}mo_{dashboard.period.end.isoformat()}.csv"
    return Response(
        content=dashboard_csv(dashboard),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _check_months(months: int) -> None:
    if months not in ALLOWED_MONTHS:
        allowed = ", ".join(str(m) for m in ALLOWED_MONTHS)
        raise HTTPException(status_code=400, detail=f"months must be one of {allowed}.")


# ---------------------------------------------------------------------------
# 3.2.2 Workforce planning. HR_ADMIN: all departments + targets. MANAGER: own department.
# ---------------------------------------------------------------------------


@router.get("/workforce-plan", response_model=WorkforcePlanOut)
def read_workforce_plan(
    months: int = Query(12, description="Forecast length: 6 or 12 months"),
    department_id: int | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN, Role.MANAGER)),
) -> WorkforcePlanOut:
    if months not in workforce_service.ALLOWED_HORIZONS:
        raise HTTPException(status_code=400, detail="months must be 6 or 12.")
    return workforce_service.build_plan(db, current_user, months=months, department_id=department_id)


@router.put("/workforce-plan/targets/{department_id}", response_model=TargetOut)
def save_workforce_target(
    department_id: int,
    payload: TargetIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> TargetOut:
    return workforce_service.save_target(db, current_user, department_id, payload)


@router.delete("/workforce-plan/targets/{department_id}", status_code=204)
def delete_workforce_target(
    department_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(Role.HR_ADMIN)),
) -> Response:
    workforce_service.delete_target(db, department_id)
    return Response(status_code=204)


# ---------------------------------------------------------------------------
# 3.2.4 Skills intelligence. HR: everything. MANAGER: own department.
# EMPLOYEE: /skills/me only (own best roles and missing skills).
# ---------------------------------------------------------------------------


@router.get("/skills", response_model=SkillsOverviewOut)
def read_skills_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN, Role.MANAGER)),
) -> SkillsOverviewOut:
    return skills_service.overview(db, current_user)


@router.get("/skills/roles/{position_id}", response_model=RoleMatchesOut)
def read_role_matches(
    position_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN, Role.MANAGER)),
) -> RoleMatchesOut:
    return skills_service.role_matches(db, current_user, position_id)


@router.get("/skills/people/{employee_id}", response_model=PersonSkillsOut)
def read_person_skills(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN, Role.MANAGER)),
) -> PersonSkillsOut:
    return skills_service.person_skills(db, current_user, employee_id)


@router.get("/skills/me", response_model=PersonSkillsOut)
def read_my_skills(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.HR_ADMIN, Role.MANAGER, Role.EMPLOYEE)),
) -> PersonSkillsOut:
    return skills_service.my_skills(db, current_user)


# ---------------------------------------------------------------------------
# 3.2.5 Scenario analysis. HR_ADMIN only: plans can include cuts and pay changes.
# Simulation only: these routes never change employee, payroll or department data.
# ---------------------------------------------------------------------------

_HR = Depends(require_roles(Role.HR_ADMIN))


@router.post("/scenarios/run", response_model=ScenarioResultOut)
def run_scenario(params: ScenarioParams, db: Session = Depends(get_db), _user: User = _HR) -> ScenarioResultOut:
    return scenario_service.run(db, params)


@router.get("/scenarios", response_model=list[SavedScenarioOut])
def list_scenarios(db: Session = Depends(get_db), _user: User = _HR) -> list[SavedScenarioOut]:
    return scenario_service.list_saved(db)


@router.post("/scenarios", response_model=SavedScenarioOut, status_code=201)
def create_scenario(payload: ScenarioIn, db: Session = Depends(get_db), user: User = _HR) -> SavedScenarioOut:
    return scenario_service.save(db, user, payload)


@router.post("/scenarios/compare", response_model=CompareOut)
def compare_scenarios(payload: CompareIn, db: Session = Depends(get_db), _user: User = _HR) -> CompareOut:
    return scenario_service.compare(db, payload.ids)


@router.post("/scenarios/break-even", response_model=BreakEvenOut)
def find_break_even(payload: BreakEvenIn, db: Session = Depends(get_db), _user: User = _HR) -> BreakEvenOut:
    return scenario_service.break_even(db, payload)


@router.get("/scenarios/{scenario_id}", response_model=SavedScenarioOut)
def read_scenario(scenario_id: int, db: Session = Depends(get_db), _user: User = _HR) -> SavedScenarioOut:
    return scenario_service.get_saved(db, scenario_id)


@router.put("/scenarios/{scenario_id}", response_model=SavedScenarioOut)
def update_scenario(
    scenario_id: int, payload: ScenarioIn, db: Session = Depends(get_db), user: User = _HR
) -> SavedScenarioOut:
    return scenario_service.save(db, user, payload, scenario_id=scenario_id)


@router.post("/scenarios/{scenario_id}/duplicate", response_model=SavedScenarioOut, status_code=201)
def duplicate_scenario(scenario_id: int, db: Session = Depends(get_db), user: User = _HR) -> SavedScenarioOut:
    return scenario_service.duplicate(db, user, scenario_id)


@router.delete("/scenarios/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: int, db: Session = Depends(get_db), _user: User = _HR) -> Response:
    scenario_service.delete(db, scenario_id)
    return Response(status_code=204)
