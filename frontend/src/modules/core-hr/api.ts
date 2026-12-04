import { apiFetch, ApiError, getStoredToken } from "../../core/api/client";
import type {
  AttendanceLogItem,
  AttendanceSummary,
  AuditLogItem,
  BenefitPlanItem,
  DepartmentItem,
  EmployeeBenefitItem,
  EmployeeDocumentItem,
  EmployeeProfile,
  EmploymentContract,
  EssDashboard,
  EssRequestItem,
  JobHistoryItem,
  LeaveRequestItem,
  OrgChartResponse,
  PaginatedEmployees,
  PayrollRecordItem,
  PayrollRunResult,
  PositionItem,
  QualificationItem,
  StatutoryReport,
} from "./types";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";

function toQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      sp.set(k, String(v));
    }
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

export const coreHrApi = {
  // 1.2.1 HRIS
  listEmployees(params: {
    search?: string;
    department_id?: number;
    status?: string;
    work_arrangement?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<PaginatedEmployees> {
    return apiFetch<PaginatedEmployees>(`/core-hr/employees${toQuery(params)}`);
  },

  getEmployeeProfile(id: number): Promise<EmployeeProfile> {
    return apiFetch<EmployeeProfile>(`/core-hr/employees/${id}`);
  },

  createEmployee(body: Record<string, unknown>): Promise<EmployeeProfile> {
    return apiFetch<EmployeeProfile>("/core-hr/employees", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  updateEmployee(id: number, body: Record<string, unknown>): Promise<EmployeeProfile> {
    return apiFetch<EmployeeProfile>(`/core-hr/employees/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },

  addContract(employeeId: number, body: Record<string, unknown>): Promise<EmploymentContract> {
    return apiFetch<EmploymentContract>(`/core-hr/employees/${employeeId}/contracts`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  addJobHistory(employeeId: number, body: Record<string, unknown>): Promise<JobHistoryItem> {
    return apiFetch<JobHistoryItem>(`/core-hr/employees/${employeeId}/job-history`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  addQualification(employeeId: number, body: Record<string, unknown>): Promise<QualificationItem> {
    return apiFetch<QualificationItem>(`/core-hr/employees/${employeeId}/qualifications`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  deleteQualification(employeeId: number, qualId: number): Promise<void> {
    return fetchVoid(`/core-hr/employees/${employeeId}/qualifications/${qualId}`, "DELETE");
  },

  async uploadDocument(
    employeeId: number,
    data: { title: string; category: string; is_confidential: boolean; file: File }
  ): Promise<EmployeeDocumentItem> {
    const fd = new FormData();
    fd.append("title", data.title);
    fd.append("category", data.category);
    fd.append("is_confidential", String(data.is_confidential));
    fd.append("file", data.file);

    const token = getStoredToken();
    const headers: Record<string, string> = {};
    if (token) headers.Authorization = `Bearer ${token}`;

    const res = await fetch(`${API_BASE}/core-hr/employees/${employeeId}/documents`, {
      method: "POST",
      headers,
      body: fd,
    });
    if (!res.ok) {
      let detail = `Upload failed (${res.status})`;
      try {
        const j = (await res.json()) as { detail?: string };
        if (j?.detail) detail = j.detail;
      } catch {
        // ignore
      }
      throw new ApiError(res.status, detail);
    }
    return (await res.json()) as EmployeeDocumentItem;
  },

  async downloadDocument(docId: number, fileName: string): Promise<void> {
    await downloadAuthenticatedBlob(`/core-hr/documents/${docId}/download`, fileName);
  },

  deleteDocument(docId: number): Promise<void> {
    return fetchVoid(`/core-hr/documents/${docId}`, "DELETE");
  },

  // 1.2.2 Organization & Positions
  listDepartments(): Promise<DepartmentItem[]> {
    return apiFetch<DepartmentItem[]>("/core-hr/departments");
  },

  createDepartment(body: Record<string, unknown>): Promise<DepartmentItem> {
    return apiFetch<DepartmentItem>("/core-hr/departments", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  updateDepartment(id: number, body: Record<string, unknown>): Promise<DepartmentItem> {
    return apiFetch<DepartmentItem>(`/core-hr/departments/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },

  deleteDepartment(id: number): Promise<void> {
    return fetchVoid(`/core-hr/departments/${id}`, "DELETE");
  },

  listPositions(departmentId?: number): Promise<PositionItem[]> {
    return apiFetch<PositionItem[]>(
      `/core-hr/positions${toQuery({ department_id: departmentId })}`
    );
  },

  createPosition(body: Record<string, unknown>): Promise<PositionItem> {
    return apiFetch<PositionItem>("/core-hr/positions", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  updatePosition(id: number, body: Record<string, unknown>): Promise<PositionItem> {
    return apiFetch<PositionItem>(`/core-hr/positions/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },

  deletePosition(id: number): Promise<void> {
    return fetchVoid(`/core-hr/positions/${id}`, "DELETE");
  },

  getOrgChart(): Promise<OrgChartResponse> {
    return apiFetch<OrgChartResponse>("/core-hr/org-chart");
  },

  // 1.2.3 Time, Attendance & Leave
  clockIn(body: { work_arrangement?: string; notes?: string } = {}): Promise<AttendanceLogItem> {
    return apiFetch<AttendanceLogItem>("/core-hr/attendance/clock-in", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  clockOut(body: { notes?: string } = {}): Promise<AttendanceLogItem> {
    return apiFetch<AttendanceLogItem>("/core-hr/attendance/clock-out", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  logManualAttendance(body: Record<string, unknown>): Promise<AttendanceLogItem> {
    return apiFetch<AttendanceLogItem>("/core-hr/attendance", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  listAttendance(params: {
    employee_id?: number;
    department_id?: number;
    limit?: number;
  } = {}): Promise<AttendanceLogItem[]> {
    return apiFetch<AttendanceLogItem[]>(`/core-hr/attendance${toQuery(params)}`);
  },

  getAttendanceSummary(): Promise<AttendanceSummary> {
    return apiFetch<AttendanceSummary>("/core-hr/attendance/summary");
  },

  listLeaves(params: { scope?: "mine" | "team" | "visible"; status?: string } = {}): Promise<LeaveRequestItem[]> {
    return apiFetch<LeaveRequestItem[]>(`/core-hr/leaves${toQuery(params)}`);
  },

  submitLeave(body: {
    leave_type: string;
    start_date: string;
    end_date: string;
    reason?: string;
  }): Promise<LeaveRequestItem> {
    return apiFetch<LeaveRequestItem>("/core-hr/leaves", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  decideLeave(
    leaveId: number,
    body: { decision: "APPROVED" | "REJECTED"; comment?: string }
  ): Promise<LeaveRequestItem> {
    return apiFetch<LeaveRequestItem>(`/core-hr/leaves/${leaveId}/decide`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  cancelLeave(leaveId: number): Promise<void> {
    return fetchVoid(`/core-hr/leaves/${leaveId}`, "DELETE");
  },

  // 1.2.4 Payroll & Benefits
  listBenefitPlans(activeOnly = false): Promise<BenefitPlanItem[]> {
    return apiFetch<BenefitPlanItem[]>(
      `/core-hr/benefits/plans${toQuery({ active_only: activeOnly })}`
    );
  },

  createBenefitPlan(body: Record<string, unknown>): Promise<BenefitPlanItem> {
    return apiFetch<BenefitPlanItem>("/core-hr/benefits/plans", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  listBenefitEnrollments(employeeId?: number): Promise<EmployeeBenefitItem[]> {
    return apiFetch<EmployeeBenefitItem[]>(
      `/core-hr/benefits/enrollments${toQuery({ employee_id: employeeId })}`
    );
  },

  enrollBenefit(body: {
    employee_id: number;
    benefit_plan_id: number;
    coverage_tier: string;
  }): Promise<EmployeeBenefitItem> {
    return apiFetch<EmployeeBenefitItem>("/core-hr/benefits/enrollments", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  cancelBenefit(enrollmentId: number): Promise<void> {
    return fetchVoid(`/core-hr/benefits/enrollments/${enrollmentId}`, "DELETE");
  },

  listPayrollPeriods(): Promise<string[]> {
    return apiFetch<string[]>("/core-hr/payroll/periods");
  },

  listPayrollRecords(params: { pay_period?: string; employee_id?: number } = {}): Promise<PayrollRecordItem[]> {
    return apiFetch<PayrollRecordItem[]>(`/core-hr/payroll/records${toQuery(params)}`);
  },

  runPayroll(body: {
    pay_period: string;
    default_bonus_pct?: number;
    dry_run: boolean;
    finalize: boolean;
  }): Promise<PayrollRunResult> {
    return apiFetch<PayrollRunResult>("/core-hr/payroll/run", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  getStatutoryReport(payPeriod: string): Promise<StatutoryReport> {
    return apiFetch<StatutoryReport>(
      `/core-hr/payroll/statutory-report${toQuery({ pay_period: payPeriod })}`
    );
  },

  async downloadStatutoryCsv(payPeriod: string): Promise<void> {
    await downloadAuthenticatedBlob(
      `/core-hr/payroll/statutory-report/csv${toQuery({ pay_period: payPeriod })}`,
      `statutory_payroll_${payPeriod}.csv`
    );
  },

  // 1.2.5 ESS & Audit
  getEssDashboard(): Promise<EssDashboard> {
    return apiFetch<EssDashboard>("/core-hr/ess/dashboard");
  },

  updateMyProfile(body: {
    phone?: string | null;
    address?: string | null;
    emergency_contact_name?: string | null;
    emergency_contact_phone?: string | null;
  }): Promise<EmployeeProfile> {
    return apiFetch<EmployeeProfile>("/core-hr/ess/profile", {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },

  listEssRequests(scope: "mine" | "team" | "all" = "mine"): Promise<EssRequestItem[]> {
    return apiFetch<EssRequestItem[]>(`/core-hr/ess/requests${toQuery({ scope })}`);
  },

  submitEssRequest(body: {
    request_type: string;
    subject: string;
    details: string;
    requested_value?: string | null;
  }): Promise<EssRequestItem> {
    return apiFetch<EssRequestItem>("/core-hr/ess/requests", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  decideEssRequest(
    requestId: number,
    body: { decision: "APPROVED" | "REJECTED"; comment?: string }
  ): Promise<EssRequestItem> {
    return apiFetch<EssRequestItem>(`/core-hr/ess/requests/${requestId}/decide`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  listAuditLogs(limit = 30): Promise<AuditLogItem[]> {
    return apiFetch<AuditLogItem[]>(`/core-hr/audit-logs${toQuery({ limit })}`);
  },
};

async function fetchVoid(path: string, method: "DELETE" | "POST"): Promise<void> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { method, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const j = (await res.json()) as { detail?: string };
      if (j?.detail) detail = j.detail;
    } catch {
      // ignore
    }
    throw new ApiError(res.status, detail);
  }
}

async function downloadAuthenticatedBlob(path: string, filename: string): Promise<void> {
  const token = getStoredToken();
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${API_BASE}${path}`, { headers });
  if (!res.ok) {
    let detail = `Download failed (${res.status})`;
    try {
      const j = (await res.json()) as { detail?: string };
      if (j?.detail) detail = j.detail;
    } catch {
      // ignore
    }
    throw new ApiError(res.status, detail);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
