import { apiFetch, ApiError, getStoredToken } from "../../core/api/client";
import type {
  AttritionOverview,
  Dashboard,
  DepartmentRiskSummary,
  ModelInfo,
  PersonSkills,
  RiskDetail,
  RoleMatches,
  SkillsOverview,
  Target,
  TargetInput,
  WorkforcePlan,
  BreakEven,
  SavedScenario,
  ScenarioComparison,
  ScenarioParams,
  ScenarioResult,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

export interface DashboardFilters {
  months: number;
  departmentId: number | null;
}

function dashboardQuery({ months, departmentId }: DashboardFilters): string {
  const sp = new URLSearchParams({ months: String(months) });
  if (departmentId !== null) sp.set("department_id", String(departmentId));
  return `?${sp.toString()}`;
}

export const analyticsApi = {
  getDashboard(filters: DashboardFilters): Promise<Dashboard> {
    return apiFetch<Dashboard>(`/analytics/dashboard${dashboardQuery(filters)}`);
  },

  // 3.2.3 Attrition risk
  getAttritionOverview(): Promise<AttritionOverview> {
    return apiFetch<AttritionOverview>("/analytics/attrition");
  },

  getAttritionDetail(employeeId: number): Promise<RiskDetail> {
    return apiFetch<RiskDetail>(`/analytics/attrition/employees/${employeeId}`);
  },

  retrainAttritionModel(): Promise<ModelInfo> {
    return apiFetch<ModelInfo>("/analytics/attrition/retrain", { method: "POST" });
  },

  getMyDepartmentRisk(): Promise<DepartmentRiskSummary> {
    return apiFetch<DepartmentRiskSummary>("/analytics/attrition/my-department");
  },

  // 3.2.4 Skills intelligence
  getSkillsOverview(): Promise<SkillsOverview> {
    return apiFetch<SkillsOverview>("/analytics/skills");
  },

  getRoleMatches(positionId: number): Promise<RoleMatches> {
    return apiFetch<RoleMatches>(`/analytics/skills/roles/${positionId}`);
  },

  getPersonSkills(employeeId: number): Promise<PersonSkills> {
    return apiFetch<PersonSkills>(`/analytics/skills/people/${employeeId}`);
  },

  getMySkills(): Promise<PersonSkills> {
    return apiFetch<PersonSkills>("/analytics/skills/me");
  },

  // 3.2.5 Scenario analysis (HR only; simulation never changes real data)
  runScenario(params: Partial<ScenarioParams>): Promise<ScenarioResult> {
    return apiFetch<ScenarioResult>("/analytics/scenarios/run", { method: "POST", body: JSON.stringify(params) });
  },

  listScenarios(): Promise<SavedScenario[]> {
    return apiFetch<SavedScenario[]>("/analytics/scenarios");
  },

  saveScenario(body: { name: string; description: string | null; params: ScenarioParams }, id?: number): Promise<SavedScenario> {
    return apiFetch<SavedScenario>(id ? `/analytics/scenarios/${id}` : "/analytics/scenarios", {
      method: id ? "PUT" : "POST",
      body: JSON.stringify(body),
    });
  },

  duplicateScenario(id: number): Promise<SavedScenario> {
    return apiFetch<SavedScenario>(`/analytics/scenarios/${id}/duplicate`, { method: "POST" });
  },

  async deleteScenario(id: number): Promise<void> {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/analytics/scenarios/${id}`, {
      method: "DELETE",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new ApiError(res.status, `Delete failed (${res.status})`);
  },

  compareScenarios(ids: number[]): Promise<ScenarioComparison> {
    return apiFetch<ScenarioComparison>("/analytics/scenarios/compare", { method: "POST", body: JSON.stringify({ ids }) });
  },

  findBreakEven(departmentId: number, target: "underpaid" | "all"): Promise<BreakEven> {
    return apiFetch<BreakEven>("/analytics/scenarios/break-even", {
      method: "POST",
      body: JSON.stringify({ department_id: departmentId, target }),
    });
  },

  // 3.2.2 Workforce planning
  getWorkforcePlan(months: number, departmentId: number | null): Promise<WorkforcePlan> {
    const sp = new URLSearchParams({ months: String(months) });
    if (departmentId !== null) sp.set("department_id", String(departmentId));
    return apiFetch<WorkforcePlan>(`/analytics/workforce-plan?${sp.toString()}`);
  },

  saveWorkforceTarget(departmentId: number, body: TargetInput): Promise<Target> {
    return apiFetch<Target>(`/analytics/workforce-plan/targets/${departmentId}`, {
      method: "PUT",
      body: JSON.stringify(body),
    });
  },

  async deleteWorkforceTarget(departmentId: number): Promise<void> {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/analytics/workforce-plan/targets/${departmentId}`, {
      method: "DELETE",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new ApiError(res.status, `Delete failed (${res.status})`);
  },

  async downloadDashboardCsv(filters: DashboardFilters): Promise<void> {
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/analytics/dashboard/export.csv${dashboardQuery(filters)}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) throw new ApiError(res.status, `Export failed (${res.status})`);
    const disposition = res.headers.get("Content-Disposition") ?? "";
    const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? "hr_dashboard.csv";
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};
