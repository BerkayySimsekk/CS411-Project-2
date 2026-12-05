// 3.2.1 HR Analytics Dashboard — mirrors backend/app/modules/analytics/schemas.py

export interface DepartmentRef {
  id: number;
  code: string;
  name: string;
}

export type KpiUnit = "count" | "percent" | "currency" | "score" | "days";

export interface Kpi {
  key: string;
  label: string;
  value: number | null;
  unit: KpiUnit;
  previous: number | null;
  comparison_label: string;
  higher_is: "good" | "bad" | "neutral";
  hint: string | null;
}

export interface MonthPoint {
  month: string; // YYYY-MM
  headcount: number;
  hires: number;
  exits: number;
  labor_cost: number | null;
}

export interface ExitReason {
  reason: string;
  category: "voluntary" | "involuntary" | "unknown";
  count: number;
}

export interface FunnelStage {
  stage: string;
  label: string;
  count: number;
}

export interface Recruitment {
  open_requisitions: number;
  applicants: number;
  funnel: FunnelStage[];
  hires_measured: number;
  avg_time_to_hire_days: number | null;
  requisitions_closed: number;
  avg_time_to_fill_days: number | null;
}

export interface DepartmentRow {
  department_id: number;
  code: string;
  name: string;
  headcount: number;
  hires: number;
  exits: number;
  turnover_pct: number | null;
  absence_rate_pct: number | null;
  monthly_labor_cost: number | null;
  avg_rating: number | null;
}

export interface Dashboard {
  period: {
    months: number;
    start: string;
    end: string;
    previous_start: string;
    previous_end: string;
  };
  department: DepartmentRef | null;
  departments: DepartmentRef[];
  kpis: Kpi[];
  monthly: MonthPoint[];
  exit_reasons: ExitReason[];
  recruitment: Recruitment;
  department_rows: DepartmentRow[];
  company_row: DepartmentRow;
  notes: string[];
}

// 3.2.3 Attrition Risk — mirrors the attrition schemas in backend/app/modules/analytics/schemas.py

export type RiskLevel = "HIGH" | "MEDIUM" | "LOW";

export interface ModelFeature {
  key: string;
  label: string;
  weight: number;
  effect: string;
}

export interface ThresholdMetric {
  threshold: number;
  precision: number | null;
  recall: number | null;
  flagged: number;
}

export interface ModelInfo {
  id: number;
  trained_at: string;
  trained_by: string;
  n_samples: number;
  n_leavers: number;
  n_stayers: number;
  n_excluded: number;
  excluded_reason: string;
  folds: number;
  roc_auc: number | null;
  roc_auc_folds: number[];
  at_thresholds: ThresholdMetric[];
  features: ModelFeature[];
  not_in_model: string[];
  caveats: string[];
}

export interface RiskReason {
  key: string;
  label: string;
  action: string;
  impact: number;
}

export interface WarningSignal {
  key: string;
  label: string;
  action: string;
}

export interface LevelCounts {
  high: number;
  medium: number;
  low: number;
}

export interface DepartmentRisk {
  department_id: number;
  code: string;
  name: string;
  headcount: number;
  counts: LevelCounts;
}

export interface RiskRow {
  employee_id: number;
  employee_code: string;
  full_name: string;
  department_id: number | null;
  department_name: string;
  position_title: string;
  score: number;
  level: RiskLevel;
  reasons: RiskReason[];
  signals: WarningSignal[];
}

export interface AttritionOverview {
  model: ModelInfo;
  counts: LevelCounts;
  departments: DepartmentRisk[];
  employees: RiskRow[];
  disclaimer: string;
}

export interface RiskDetail {
  employee: RiskRow;
  features: { label: string; value: string; company_average: string }[];
  model_trained_at: string;
  disclaimer: string;
}

export interface DepartmentRiskSummary {
  department: DepartmentRisk | null;
  model_trained_at: string;
  disclaimer: string;
}

// 3.2.2 Workforce Planning — mirrors the planning schemas in backend/app/modules/analytics/schemas.py

export interface TargetInput {
  target_headcount: number;
  target_month: string; // YYYY-MM
  monthly_budget: number | null;
  raise_pct: number;
}

export interface Target extends TargetInput {
  department_id: number;
  updated_at: string;
  updated_by: string | null;
}

export interface HistoryPoint {
  month: string;
  headcount: number;
  hires: number;
  exits: number;
  turnover_pct: number | null;
}

export interface ForecastPoint {
  month: string;
  headcount: number;
  low: number;
  high: number;
  trend: number;
  hires: number;
  exits: number;
  capacity_hours: number;
  capacity_low: number;
  capacity_high: number;
  cost: number;
  cost_low: number;
  cost_high: number;
  budget: number | null;
}

export interface DepartmentPlan {
  department_id: number;
  code: string;
  name: string;
  current: number;
  forecast_end: number;
  forecast_low: number;
  forecast_high: number;
  expected_exits: number;
  risk_multiplier: number;
  hires_per_month_baseline: number;
  target: Target | null;
  months_to_target: number | null;
  growth_hires: number | null;
  replacement_hires: number | null;
  hires_needed: number | null;
  hires_per_month_needed: number | null;
  shortfall_vs_baseline: number | null;
  start_recruiting_by: string | null;
  cost_now: number;
  cost_end: number;
  budget: number | null;
  budget_source: "target" | "core_hr" | "none";
  over_budget: boolean | null;
}

export interface WorkforcePlan {
  months: number;
  as_of: string;
  department: DepartmentRef | null;
  departments: DepartmentRef[];
  can_edit_targets: boolean;
  cards: {
    current_headcount: number;
    forecast_headcount: number;
    forecast_low: number;
    forecast_high: number;
    expected_exits: number;
    hires_needed: number | null;
    targets_set: number;
    cost_end: number;
    budget_end: number | null;
    over_budget: boolean | null;
  };
  history: HistoryPoint[];
  forecast: ForecastPoint[];
  department_rows: DepartmentPlan[];
  assumptions: {
    lookback_months: number;
    monthly_turnover_pct: number;
    annual_turnover_pct: number;
    hires_per_month: number;
    uncertainty_pct: number;
    raise_pct: number;
    standard_hours_per_month: number;
    leave_hours_per_month: number;
    avg_monthly_cost_per_employee: number;
    payroll_months_available: number;
    time_to_hire_days: number;
    time_to_hire_source: string;
    notes: string[];
  };
  backtest: {
    months: number;
    cutoff_month: string;
    points: { month: string; actual: number; forecast: number; low: number; high: number; trend: number }[];
    mape_pct: number;
    final_error_pct: number;
    trend_mape_pct: number;
    months_within_band: number;
    note: string;
  } | null;
}

// 3.2.4 Skills Intelligence — mirrors the skills schemas in backend/app/modules/analytics/schemas.py

export interface SkillGap {
  skill: string;
  category: string;
  demand: number;
  supply: number;
  gap: number;
  holders: number;
  experts: number;
  open_jobs: number;
}

export interface MissingSkill {
  skill: string;
  kind: "required" | "nice";
  have_level: number;
  need_level: number;
}

export interface SkillMatch {
  score: number;
  missing: MissingSkill[];
}

export interface PersonRef {
  employee_id: number;
  full_name: string;
  employee_code: string;
  department: string;
  position: string;
}

export interface RoleRef {
  position_id: number;
  title: string;
  department: string;
  required: string[];
  nice_to_have: string[];
}

export interface RoleMatchRow {
  person: PersonRef;
  match: SkillMatch;
}

export interface RoleMatches {
  role: RoleRef;
  matches: RoleMatchRow[];
  strong_matches: number;
}

export interface SkillsOverview {
  scope: DepartmentRef | null;
  is_hr: boolean;
  skills_tracked: number;
  categories: string[];
  gaps: SkillGap[];
  single_experts: {
    skill: string;
    holder: PersonRef;
    level: number;
    risk_level: RiskLevel | null;
    critical: boolean;
  }[];
  expertise_risk: {
    skill: string;
    experts: number;
    high_risk_experts: number;
    experts_left_if_they_leave: number;
    critical: boolean;
  }[];
  critical_warnings: number;
  heatmap: {
    department_id: number;
    department: string;
    headcount: number;
    coverage_pct: number | null;
    cells: { skill: string; count: number; share: number; avg_level: number | null }[];
  }[];
  roles: RoleRef[];
  people: PersonRef[];
  open_jobs: {
    requisition_title: string;
    role: RoleRef;
    openings: number;
    strong_internal: number;
    top: RoleMatchRow[];
  }[];
  notes: string[];
}

export interface PersonSkills {
  person: PersonRef;
  skills: { skill: string; category: string; level: number }[];
  current_role: SkillMatch | null;
  best_roles: { role: RoleRef; match: SkillMatch }[];
  learn_next: { skill: string; from_level: number; to_level: number; for_roles: string[]; course: string | null }[];
  similar: PersonRef[];
}

// 3.2.5 Scenario Analysis — mirrors the scenario schemas in backend/app/modules/analytics/schemas.py

export interface ScenarioParams {
  months: number;
  turnover: { department_id: number | null; change_pct: number }[];
  recruitment: {
    department_id: number | null;
    hires_per_month: number | null;
    freeze_months: number;
    extra_hires: number;
    extra_hires_months: number;
  }[];
  moves: { from_department_id: number; to_department_id: number; count: number }[];
  merges: { from_department_id: number; into_department_id: number }[];
  cuts: { department_id: number; count: number; rule: "lowest_rating" | "most_recent" | "highest_cost" }[];
  raises: { department_id: number | null; pct: number; target: "all" | "underpaid"; above_market: boolean }[];
  bonuses: { department_id: number | null; pct_of_annual_salary: number }[];
}

export interface ScenarioMetrics {
  end_headcount: number;
  period_cost: number;
  salary_cost: number;
  benefits_cost: number;
  bonus_cost: number;
  period_budget: number | null;
  over_budget: boolean | null;
  capacity_hours_end: number;
  expected_exits: number;
  high_risk: number;
  avg_risk: number;
  series: { month: string; headcount: number; low: number; high: number; cost: number; capacity_hours: number; exits: number }[];
  departments: {
    department_id: number;
    name: string;
    start_headcount: number;
    end_headcount: number;
    period_cost: number;
    period_budget: number | null;
    high_risk: number;
  }[];
}

export interface ScenarioResult {
  months: number;
  baseline: ScenarioMetrics;
  scenario: ScenarioMetrics;
  risk_lower: number;
  risk_higher: number;
  replacement_cost_per_exit: number;
  exits_avoided: number;
  money_from_exits: number;
  cost_delta: number;
  net_effect: number;
  skills: {
    skill: string;
    holders_before: number;
    holders_after: number;
    experts_before: number;
    experts_after: number;
    lost_entirely: boolean;
    last_expert_lost: boolean;
  }[];
  warnings: { level: "critical" | "warning" | "info"; text: string }[];
  summary: string;
  assumptions: string[];
}

export interface SavedScenario {
  id: number;
  name: string;
  description: string | null;
  params: ScenarioParams;
  created_by: string | null;
  created_at: string;
  headline: { end_headcount: number; period_cost: number; cost_delta: number; net_effect: number; months: number } | null;
  converted_from_legacy: boolean;
}

export interface ScenarioComparison {
  months: number;
  baseline: ScenarioMetrics;
  scenarios: { id: number; name: string; result: ScenarioResult }[];
}

export interface BreakEven {
  department: string;
  target: string;
  high_risk_now: number;
  smallest_pct: number | null;
  steps: { pct: number; high_risk: number }[];
  message: string;
}
