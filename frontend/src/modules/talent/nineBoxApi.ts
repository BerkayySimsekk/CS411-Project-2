import { apiFetch } from "../../core/api/client";

export type Band = "LOW" | "MEDIUM" | "HIGH";
export interface BoxCell {
  performance: Band;
  potential: Band;
  count: number;
}

interface NineBoxGrid {
  period: string;
  cells: BoxCell[];
  reviewed: number;
  unreviewed: number;
  medium_min: number;
  high_min: number;
}

interface BoxEmployee {
  employee_id: number;
  employee_name: string;
  department_name: string;
  performance_score: number | null;
  potential_score: number | null;
}

interface Scope {
  period: string;
  departmentId: string;
}

const path = "/talent/career/9-box";
function scopeParams({ period, departmentId }: Scope) {
  const params = new URLSearchParams({ period });
  if (departmentId) params.set("department_id", departmentId);
  return params;
}

export const nineBoxApi = {
  grid: (scope: Scope) => apiFetch<NineBoxGrid>(`${path}?${scopeParams(scope)}`),
  employees: (scope: Scope, cell: Pick<BoxCell, "performance" | "potential"> | null, offset: number, limit: number) => {
    const params = scopeParams(scope);
    if (cell) {
      params.set("performance", cell.performance);
      params.set("potential", cell.potential);
    }
    params.set("offset", String(offset));
    params.set("limit", String(limit));
    return apiFetch<{ items: BoxEmployee[]; has_more: boolean }>(`${path}/employees?${params}`);
  },
};
