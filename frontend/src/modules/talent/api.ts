import { apiFetch, getStoredToken } from "../../core/api/client";
import type { Candidate, CandidatePage, HireResult, Requisition, RequisitionPage } from "./types";

function toQuery(params: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      sp.set(key, String(value));
    }
  }
  const text = sp.toString();
  return text ? `?${text}` : "";
}

export const talentApi = {
  listRequisitions(status?: string): Promise<RequisitionPage> {
    return apiFetch<RequisitionPage>(`/talent/requisitions${toQuery({ status })}`);
  },
  createRequisition(body: {
    title: string;
    department_id: number;
    position_id: number;
    openings: number;
  }): Promise<Requisition> {
    return apiFetch<Requisition>("/talent/requisitions", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  updateRequisitionStatus(id: number, status: string): Promise<Requisition> {
    return apiFetch<Requisition>(`/talent/requisitions/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
  },
  getRequisition(id: number): Promise<Requisition> {
    return apiFetch<Requisition>(`/talent/requisitions/${id}`);
  },
  listCandidates(requisitionId: number): Promise<CandidatePage> {
    return apiFetch<CandidatePage>(`/talent/requisitions/${requisitionId}/candidates?limit=200`);
  },
  createCandidate(body: {
    requisition_id: number;
    full_name: string;
    email: string;
    resume_summary?: string;
  }): Promise<Candidate> {
    return apiFetch<Candidate>("/talent/candidates", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  updateCandidate(
    id: number,
    body: { stage?: string; resume_summary?: string }
  ): Promise<Candidate> {
    return apiFetch<Candidate>(`/talent/candidates/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },
  addScorecard(
    id: number,
    body: { interviewer_employee_id: number; score: number; notes?: string }
  ): Promise<Candidate> {
    return apiFetch<Candidate>(`/talent/candidates/${id}/scorecards`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  uploadCandidate(fields: {
    requisition_id: number;
    full_name: string;
    email: string;
    phone?: string;
    applied_date?: string;
    cv: File;
  }): Promise<Candidate> {
    const body = new FormData();
    body.set("requisition_id", String(fields.requisition_id));
    body.set("full_name", fields.full_name);
    body.set("email", fields.email);
    if (fields.phone) body.set("phone", fields.phone);
    if (fields.applied_date) body.set("applied_date", fields.applied_date);
    body.set("cv", fields.cv);
    return apiFetch<Candidate>("/talent/candidates/upload", { method: "POST", body });
  },
  replaceCv(id: number, cv: File): Promise<Candidate> {
    const body = new FormData();
    body.set("cv", cv);
    return apiFetch<Candidate>(`/talent/candidates/${id}/cv`, { method: "POST", body });
  },
  saveSkillTicks(id: number, skillNames: string[]): Promise<Candidate> {
    return apiFetch<Candidate>(`/talent/candidates/${id}/skill-ticks`, {
      method: "PUT",
      body: JSON.stringify({ skill_names: skillNames }),
    });
  },
  hire(
    id: number,
    body: {
      first_name: string;
      last_name: string;
      base_salary: number;
      work_arrangement: string;
      manager_id?: number | null;
    }
  ): Promise<HireResult> {
    return apiFetch<HireResult>(`/talent/candidates/${id}/hire`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
};

export async function fetchCandidateCv(id: number): Promise<Blob> {
  const token = getStoredToken();
  const response = await fetch(`/api/v1/talent/candidates/${id}/cv`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    throw new Error("CV could not be opened.");
  }
  return response.blob();
}

export async function downloadCandidateCv(id: number, filename: string): Promise<void> {
  const blob = await fetchCandidateCv(id);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
