from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.core_hr.schemas import (
    ModuleStarterSummaryOut,
    RoadmapTaskItem,
    StarterMetric,
)

__all__ = [
    "ModuleStarterSummaryOut",
    "RoadmapTaskItem",
    "StarterMetric",
    "DashboardOut",
]


# ---------------------------------------------------------------------------
# 3.2.1 HR Analytics Dashboard
# Aggregates only: no employee names or ids leave this API (privacy requirement).
# ---------------------------------------------------------------------------


class DepartmentRef(BaseModel):
    id: int
    code: str
    name: str


class DashboardPeriod(BaseModel):
    months: int
    start: date
    end: date
    previous_start: date
    previous_end: date


class KpiOut(BaseModel):
    key: str
    label: str
    value: float | None
    unit: Literal["count", "percent", "currency", "score", "days"]
    previous: float | None
    comparison_label: str
    # Which direction is good news; decides green/red on the card.
    higher_is: Literal["good", "bad", "neutral"]
    hint: str | None = None


class MonthPoint(BaseModel):
    month: str  # YYYY-MM
    headcount: int
    hires: int
    exits: int
    labor_cost: float | None


class ExitReasonOut(BaseModel):
    reason: str
    category: Literal["voluntary", "involuntary", "unknown"]
    count: int


class FunnelStage(BaseModel):
    stage: str
    label: str
    count: int


class RecruitmentOut(BaseModel):
    open_requisitions: int
    applicants: int
    funnel: list[FunnelStage]
    hires_measured: int
    avg_time_to_hire_days: float | None
    requisitions_closed: int
    avg_time_to_fill_days: float | None


class DepartmentRow(BaseModel):
    department_id: int
    code: str
    name: str
    headcount: int
    hires: int
    exits: int
    turnover_pct: float | None
    absence_rate_pct: float | None
    monthly_labor_cost: float | None
    avg_rating: float | None


class DashboardOut(BaseModel):
    period: DashboardPeriod
    department: DepartmentRef | None
    departments: list[DepartmentRef]
    kpis: list[KpiOut]
    monthly: list[MonthPoint]
    exit_reasons: list[ExitReasonOut]
    recruitment: RecruitmentOut
    department_rows: list[DepartmentRow]
    # Same figures for the whole company (department_id 0): the table's total row
    # and the baseline its colors are judged against.
    company_row: DepartmentRow
    notes: list[str]


# ---------------------------------------------------------------------------
# 3.2.3 Employee Retention & Attrition Prediction
# Personal rows (names, scores) are HR_ADMIN only; managers get DepartmentRiskSummary.
# ---------------------------------------------------------------------------

RiskLevel = Literal["HIGH", "MEDIUM", "LOW"]


class ModelFeatureOut(BaseModel):
    key: str
    label: str
    weight: float  # standardised coefficient (log-odds per 1 std)
    effect: str  # plain-language direction, e.g. "Lower pay in role range -> higher risk"


class ThresholdMetric(BaseModel):
    threshold: float
    precision: float | None
    recall: float | None
    flagged: int


class ModelInfoOut(BaseModel):
    id: int
    trained_at: datetime
    trained_by: str
    n_samples: int
    n_leavers: int
    n_stayers: int
    n_excluded: int
    excluded_reason: str
    folds: int
    roc_auc: float | None
    roc_auc_folds: list[float]
    at_thresholds: list[ThresholdMetric]
    features: list[ModelFeatureOut]
    not_in_model: list[str]
    caveats: list[str]


class RiskReason(BaseModel):
    key: str
    label: str
    action: str
    impact: float  # log-odds contribution; larger = pushes risk up more


class WarningSignal(BaseModel):
    key: str
    label: str
    action: str


class LevelCounts(BaseModel):
    high: int
    medium: int
    low: int


class DepartmentRisk(BaseModel):
    department_id: int
    code: str
    name: str
    headcount: int
    counts: LevelCounts


class RiskRow(BaseModel):
    employee_id: int
    employee_code: str
    full_name: str
    department_id: int | None
    department_name: str
    position_title: str
    score: float
    level: RiskLevel
    reasons: list[RiskReason]
    signals: list[WarningSignal]


class AttritionOverviewOut(BaseModel):
    model: ModelInfoOut
    counts: LevelCounts
    departments: list[DepartmentRisk]
    employees: list[RiskRow]
    disclaimer: str


class FeatureValue(BaseModel):
    label: str
    value: str
    company_average: str


class RiskDetailOut(BaseModel):
    employee: RiskRow
    features: list[FeatureValue]
    model_trained_at: datetime
    disclaimer: str


class DepartmentRiskSummaryOut(BaseModel):
    """Manager view: totals for their own department, no names or scores."""

    department: DepartmentRisk | None
    model_trained_at: datetime
    disclaimer: str


# ---------------------------------------------------------------------------
# 3.2.2 Workforce Planning & Forecasting
# Aggregates only. HR_ADMIN: all departments + targets. MANAGER: own department, read-only.
# ---------------------------------------------------------------------------


class TargetIn(BaseModel):
    target_headcount: int = Field(ge=0, le=100_000)
    target_month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    monthly_budget: float | None = Field(default=None, ge=0)
    raise_pct: float = Field(default=0.0, ge=-20, le=50)


class TargetOut(TargetIn):
    department_id: int
    updated_at: datetime
    updated_by: str | None


class HistoryPoint(BaseModel):
    month: str
    headcount: int
    hires: int
    exits: int
    turnover_pct: float | None


class ForecastPoint(BaseModel):
    month: str
    headcount: float
    low: float
    high: float
    trend: float
    hires: float
    exits: float
    capacity_hours: float
    capacity_low: float
    capacity_high: float
    cost: float
    cost_low: float
    cost_high: float
    budget: float | None


class PlanAssumptions(BaseModel):
    lookback_months: int
    monthly_turnover_pct: float
    annual_turnover_pct: float
    hires_per_month: float
    uncertainty_pct: float  # applied to both the exit rate and the hiring rate
    raise_pct: float
    standard_hours_per_month: float
    leave_hours_per_month: float
    avg_monthly_cost_per_employee: float
    payroll_months_available: int
    time_to_hire_days: float
    time_to_hire_source: str
    notes: list[str]


class DepartmentPlan(BaseModel):
    department_id: int
    code: str
    name: str
    current: int
    forecast_end: float
    forecast_low: float
    forecast_high: float
    expected_exits: float
    risk_multiplier: float  # dept exit rate vs company, from the attrition model
    hires_per_month_baseline: float
    target: TargetOut | None
    months_to_target: int | None
    growth_hires: int | None
    replacement_hires: int | None
    hires_needed: int | None
    hires_per_month_needed: float | None
    shortfall_vs_baseline: float | None  # target - baseline forecast at target month
    start_recruiting_by: date | None
    cost_now: float
    cost_end: float
    budget: float | None
    budget_source: Literal["target", "core_hr", "none"]
    over_budget: bool | None


class BacktestPoint(BaseModel):
    month: str
    actual: int
    forecast: float
    low: float
    high: float
    trend: float


class BacktestOut(BaseModel):
    months: int
    cutoff_month: str
    points: list[BacktestPoint]
    mape_pct: float
    final_error_pct: float
    trend_mape_pct: float
    months_within_band: int
    note: str


class PlanCards(BaseModel):
    current_headcount: int
    forecast_headcount: float
    forecast_low: float
    forecast_high: float
    expected_exits: float
    hires_needed: int | None
    targets_set: int
    cost_end: float
    budget_end: float | None
    over_budget: bool | None


class WorkforcePlanOut(BaseModel):
    months: int
    as_of: date  # end of the last complete month = start of the forecast
    department: DepartmentRef | None
    departments: list[DepartmentRef]
    can_edit_targets: bool
    cards: PlanCards
    history: list[HistoryPoint]
    forecast: list[ForecastPoint]
    department_rows: list[DepartmentPlan]
    assumptions: PlanAssumptions
    backtest: BacktestOut | None


# ---------------------------------------------------------------------------
# 3.2.4 Skills & Talent Intelligence
# HR: everything. MANAGER: own department. EMPLOYEE: only /skills/me (own roles & gaps).
# ---------------------------------------------------------------------------


class SkillGapOut(BaseModel):
    skill: str
    category: str
    demand: int  # approved seats in roles that require the skill
    supply: int  # current people at or above the required level
    gap: int  # demand - supply
    holders: int  # current people with the skill at any level
    experts: int  # level 4-5
    open_jobs: int  # open requisition openings that require it


class MissingSkill(BaseModel):
    skill: str
    kind: Literal["required", "nice"]
    have_level: int  # 0 = not held
    need_level: int


class MatchOut(BaseModel):
    score: float  # 0-100
    missing: list[MissingSkill]


class PersonRef(BaseModel):
    employee_id: int
    full_name: str
    employee_code: str
    department: str
    position: str


class RoleMatchRow(BaseModel):
    person: PersonRef
    match: MatchOut


class RoleRef(BaseModel):
    position_id: int
    title: str
    department: str
    required: list[str]
    nice_to_have: list[str]


class RoleMatchesOut(BaseModel):
    role: RoleRef
    matches: list[RoleMatchRow]
    strong_matches: int  # >= 80%


class SingleExpertOut(BaseModel):
    skill: str
    holder: PersonRef
    level: int
    risk_level: Literal["HIGH", "MEDIUM", "LOW"] | None  # HR only
    critical: bool


class ExpertiseRiskOut(BaseModel):
    skill: str
    experts: int
    high_risk_experts: int
    experts_left_if_they_leave: int
    critical: bool


class HeatCell(BaseModel):
    skill: str
    count: int
    share: float  # 0-1 of the department's people
    avg_level: float | None


class HeatRow(BaseModel):
    department_id: int
    department: str
    headcount: int
    coverage_pct: float | None  # avg match of people to their own role's required skills
    cells: list[HeatCell]


class OpenJobMatch(BaseModel):
    requisition_title: str
    role: RoleRef
    openings: int
    strong_internal: int
    top: list[RoleMatchRow]


class SkillsOverviewOut(BaseModel):
    scope: DepartmentRef | None
    is_hr: bool
    skills_tracked: int
    categories: list[str]
    gaps: list[SkillGapOut]
    single_experts: list[SingleExpertOut]
    expertise_risk: list[ExpertiseRiskOut]  # HR only (uses attrition risk)
    critical_warnings: int
    heatmap: list[HeatRow]
    roles: list[RoleRef]
    people: list[PersonRef]
    open_jobs: list[OpenJobMatch]
    notes: list[str]


class LearnItem(BaseModel):
    skill: str
    from_level: int
    to_level: int
    for_roles: list[str]
    course: str | None  # filled when the Learning module (2.2.4) exists


class PersonSkill(BaseModel):
    skill: str
    category: str
    level: int


class RoleFit(BaseModel):
    role: RoleRef
    match: MatchOut


class PersonSkillsOut(BaseModel):
    person: PersonRef
    skills: list[PersonSkill]
    current_role: MatchOut | None
    best_roles: list[RoleFit]
    learn_next: list[LearnItem]
    similar: list[PersonRef]  # HR/manager only; empty for self-view


# ---------------------------------------------------------------------------
# 3.2.5 Scenario Analysis & Decision Support (HR_ADMIN only)
# Parameters are validated in scenario_service with plain-language 400 messages.
# ---------------------------------------------------------------------------


class TurnoverChange(BaseModel):
    department_id: int | None = None  # None = every department
    change_pct: float  # -20 = turnover drops 20%


class RecruitmentChange(BaseModel):
    department_id: int | None = None
    hires_per_month: float | None = None  # replaces the baseline hiring rate
    freeze_months: int = 0  # no hiring in the first N months
    extra_hires: int = 0  # one-off push on top
    extra_hires_months: int = 3  # spread over this many months (after any freeze)


class MoveChange(BaseModel):
    from_department_id: int
    to_department_id: int
    count: int


class MergeChange(BaseModel):
    from_department_id: int
    into_department_id: int


class CutChange(BaseModel):
    department_id: int
    count: int
    rule: Literal["lowest_rating", "most_recent", "highest_cost"] = "lowest_rating"


class RaiseChange(BaseModel):
    department_id: int | None = None
    pct: float
    target: Literal["all", "underpaid"] = "all"
    # A general raise is assumed to keep pace with the market (role pay ranges move too),
    # so relative pay - and attrition risk - stays the same. Tick to model an above-market raise.
    above_market: bool = False


class BonusChange(BaseModel):
    department_id: int | None = None
    pct_of_annual_salary: float


class ScenarioParams(BaseModel):
    months: int = 12
    turnover: list[TurnoverChange] = []
    recruitment: list[RecruitmentChange] = []
    moves: list[MoveChange] = []
    merges: list[MergeChange] = []
    cuts: list[CutChange] = []
    raises: list[RaiseChange] = []
    bonuses: list[BonusChange] = []


class ScenarioSeriesPoint(BaseModel):
    month: str
    headcount: float
    low: float
    high: float
    cost: float
    capacity_hours: float
    exits: float


class ScenarioDeptRow(BaseModel):
    department_id: int
    name: str
    start_headcount: float
    end_headcount: float
    period_cost: float
    period_budget: float | None
    high_risk: int


class ScenarioMetrics(BaseModel):
    end_headcount: float
    period_cost: float
    salary_cost: float
    benefits_cost: float
    bonus_cost: float
    period_budget: float | None
    over_budget: bool | None
    capacity_hours_end: float
    expected_exits: float
    high_risk: int
    avg_risk: float
    series: list[ScenarioSeriesPoint]
    departments: list[ScenarioDeptRow]


class SkillImpactOut(BaseModel):
    skill: str
    holders_before: int
    holders_after: int
    experts_before: int
    experts_after: int
    lost_entirely: bool
    last_expert_lost: bool


class ScenarioWarning(BaseModel):
    level: Literal["critical", "warning", "info"]
    text: str


class ScenarioResultOut(BaseModel):
    months: int
    baseline: ScenarioMetrics
    scenario: ScenarioMetrics
    risk_lower: int  # people whose risk score went down
    risk_higher: int
    replacement_cost_per_exit: float
    exits_avoided: float
    money_from_exits: float
    cost_delta: float
    net_effect: float  # money_from_exits - cost_delta (positive = net saving)
    skills: list[SkillImpactOut]
    warnings: list[ScenarioWarning]
    summary: str
    assumptions: list[str]


class ScenarioIn(BaseModel):
    name: str
    description: str | None = None
    params: ScenarioParams


class SavedScenarioOut(BaseModel):
    id: int
    name: str
    description: str | None
    params: ScenarioParams
    created_by: str | None
    created_at: datetime
    headline: dict | None
    converted_from_legacy: bool


class CompareIn(BaseModel):
    ids: list[int]


class CompareItem(BaseModel):
    id: int
    name: str
    result: ScenarioResultOut


class CompareOut(BaseModel):
    months: int
    baseline: ScenarioMetrics
    scenarios: list[CompareItem]


class BreakEvenIn(BaseModel):
    department_id: int
    target: Literal["underpaid", "all"] = "underpaid"
    max_pct: int = 30


class BreakEvenStep(BaseModel):
    pct: int
    high_risk: int


class BreakEvenOut(BaseModel):
    department: str
    target: str
    high_risk_now: int
    smallest_pct: int | None
    steps: list[BreakEvenStep]
    message: str
