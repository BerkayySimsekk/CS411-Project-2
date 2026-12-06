import { apiFetch } from "../../core/api/client";

export type Readiness = "READY_NOW" | "DEVELOPING" | "LONG_TERM";

export interface CriticalPosition {
  id: number;
  title: string;
  department: string;
  has_plan: boolean;
}

export interface SuccessorInput {
  priority: number;
  readiness: Readiness;
  notes: string | null;
}

export interface Successor extends SuccessorInput {
  employee_id: number;
  employee_name: string;
  current_position: string;
  eligible: boolean;
}

interface SuccessionPlan {
  position: CriticalPosition;
  candidates: Successor[];
}

interface SkillMatch {
  employee_id: number;
  employee_name: string;
  current_position: string;
  matched: number;
  required: number;
  below_required: string[];
  not_assessed: string[];
}

const base = "/talent/career/succession/positions";
const json = (method: string, body: object) => ({ method, body: JSON.stringify(body) });

export const successionApi = {
  positions: () => apiFetch<CriticalPosition[]>(base),
  plan: (id: number) => apiFetch<SuccessionPlan>(`${base}/${id}`),
  create: (id: number) => apiFetch<SuccessionPlan>(`${base}/${id}`, { method: "PUT" }),
  suggestions: (id: number, search: string, limit: number, offset: number) => {
    const params = new URLSearchParams({ search, limit: String(limit), offset: String(offset) });
    return apiFetch<{ items: SkillMatch[]; has_more: boolean }>(`${base}/${id}/eligible-employees?${params}`);
  },
  add: (id: number, employeeId: number, input: SuccessorInput) =>
    apiFetch<SuccessionPlan>(`${base}/${id}/candidates`, json("POST", { ...input, employee_id: employeeId })),
  update: (id: number, employeeId: number, input: SuccessorInput) =>
    apiFetch<SuccessionPlan>(`${base}/${id}/candidates/${employeeId}`, json("PUT", input)),
  remove: (id: number, employeeId: number) =>
    apiFetch<SuccessionPlan>(`${base}/${id}/candidates/${employeeId}`, { method: "DELETE" }),
};
