import { apiFetch, getStoredToken } from "../../core/api/client";
import type {
  Candidate,
  CandidatePage,
  Checklist,
  ChecklistPage,
  Feedback360,
  FeedbackPage,
  GoalContext,
  GoalOKR,
  GoalPage,
  HireResult,
  EmployeeLearningProfile,
  LearningCourse,
  CourseDetailsUpdate,
  LearningEnrollment,
  LearningCompletionReview,
  PerformanceEmployee,
  PerformanceReview,
  Requisition,
  RequisitionPage,
  ReviewPage,
} from "./types";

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
  updateLearningCourse(courseId: number, body: CourseDetailsUpdate): Promise<LearningCourse> {
    return apiFetch(`/talent/learning/courses/${courseId}/details`, {
      method: "PUT",
      body: JSON.stringify(body),
    });
  },
  listLearningEnrollments(employeeId: number): Promise<LearningEnrollment[]> {
    return apiFetch(`/talent/learning/employees/${employeeId}/enrollments`);
  },
  enrollInCourse(employeeId: number, courseId: number): Promise<LearningEnrollment> {
    return apiFetch(`/talent/learning/employees/${employeeId}/enrollments`, {
      method: "POST",
      body: JSON.stringify({ course_id: courseId }),
    });
  },
  getCompletionReview(employeeId: number, enrollmentId: number): Promise<LearningCompletionReview> {
    return apiFetch(`/talent/learning/employees/${employeeId}/enrollments/${enrollmentId}/completion-review`);
  },
  approveCompletion(employeeId: number, enrollmentId: number, levels: { skill_id: number; level: number }[]): Promise<LearningCompletionReview> {
    return apiFetch(`/talent/learning/employees/${employeeId}/enrollments/${enrollmentId}/completion-review`, {
      method: "POST", body: JSON.stringify({ levels }),
    });
  },
  listLearningCourses(): Promise<LearningCourse[]> {
    return apiFetch("/talent/learning/courses");
  },
  getEmployeeSkillGaps(employeeId: number): Promise<EmployeeLearningProfile> {
    return apiFetch(`/talent/learning/employees/${employeeId}/skill-gaps`);
  },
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
  listHireManagers(requisitionId: number): Promise<{ items: { id: number; full_name: string; position_title: string }[]; total: number }> {
    return apiFetch(`/talent/requisitions/${requisitionId}/hire-managers`);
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
  listOnboarding(employeeId?: number): Promise<ChecklistPage> {
    return apiFetch<ChecklistPage>(`/talent/onboarding-checklists${toQuery({ employee_id: employeeId })}`);
  },
  listOffboarding(employeeId?: number): Promise<ChecklistPage> {
    return apiFetch<ChecklistPage>(`/talent/offboarding-checklists${toQuery({ employee_id: employeeId })}`);
  },
  completeOnboardingTask(taskId: number): Promise<Checklist> {
    return apiFetch<Checklist>(`/talent/onboarding-tasks/${taskId}/complete`, { method: "POST" });
  },
  completeOffboardingTask(taskId: number): Promise<Checklist> {
    return apiFetch<Checklist>(`/talent/offboarding-tasks/${taskId}/complete`, { method: "POST" });
  },
  completeOnboardingItem(itemId: number): Promise<Checklist> {
    return apiFetch<Checklist>(`/talent/onboarding-items/${itemId}/complete`, { method: "POST" });
  },
  completeOffboardingItem(itemId: number): Promise<Checklist> {
    return apiFetch<Checklist>(`/talent/offboarding-items/${itemId}/complete`, { method: "POST" });
  },
  listPerformanceEmployees(): Promise<{ items: PerformanceEmployee[]; total: number }> {
    return apiFetch("/talent/performance/employees");
  },
  listGoals(period: string, employeeId?: number): Promise<GoalPage> {
    return apiFetch<GoalPage>(
      `/talent/performance/goals${toQuery({
        review_period: period,
        employee_id: employeeId,
        limit: 200,
      })}`
    );
  },
  createGoal(body: {
    employee_id?: number;
    audience?: "SELF" | "EMPLOYEE" | "TEAM" | "EVERYONE";
    review_period: string;
    title: string;
    target_text: string;
    metric_label?: string;
    metric_target?: number;
    metric_current?: number;
    due_date?: string;
    progress_pct?: number;
  }): Promise<GoalPage> {
    return apiFetch<GoalPage>("/talent/performance/goals", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  updateGoal(
    id: number,
    body: {
      title?: string;
      target_text?: string;
      metric_label?: string;
      metric_target?: number;
      metric_current?: number;
      due_date?: string;
      progress_pct?: number;
      status?: string;
      overdue_action?: "extend" | "carry_next" | "mark_missed";
      extend_days?: number;
    }
  ): Promise<GoalOKR> {
    return apiFetch<GoalOKR>(`/talent/performance/goals/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },
  getGoalContext(goalId: number): Promise<GoalContext> {
    return apiFetch<GoalContext>(`/talent/performance/goals/${goalId}/context`);
  },
  listReviews(period: string, employeeId?: number): Promise<ReviewPage> {
    return apiFetch<ReviewPage>(
      `/talent/performance/reviews${toQuery({
        review_period: period,
        employee_id: employeeId,
        limit: 200,
      })}`
    );
  },
  createReview(body: {
    employee_id: number;
    review_period: string;
    performance_score: number;
    potential_score: number;
    summary?: string;
  }): Promise<PerformanceReview> {
    return apiFetch<PerformanceReview>("/talent/performance/reviews", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  updateReview(
    id: number,
    body: { performance_score?: number; potential_score?: number; summary?: string }
  ): Promise<PerformanceReview> {
    return apiFetch<PerformanceReview>(`/talent/performance/reviews/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },
  listFeedback360(period: string, subjectEmployeeId?: number): Promise<FeedbackPage> {
    return apiFetch<FeedbackPage>(
      `/talent/performance/feedback-360${toQuery({
        review_period: period,
        subject_employee_id: subjectEmployeeId,
      })}`
    );
  },
  createFeedback360(body: {
    subject_employee_id: number;
    review_period: string;
    relationship: "MANAGER" | "PEER";
    score: number;
    comment?: string;
  }): Promise<Feedback360> {
    return apiFetch<Feedback360>("/talent/performance/feedback-360", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
};

async function fetchTalentFile(path: string, errorMessage: string): Promise<Blob> {
  const token = getStoredToken();
  const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api/v1";
  const response = await fetch(`${apiBase}/talent/${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    throw new Error(errorMessage);
  }
  return response.blob();
}

export function fetchCandidateCv(id: number): Promise<Blob> {
  return fetchTalentFile(`candidates/${id}/cv`, "CV could not be opened.");
}

export async function downloadCandidateCv(id: number, filename: string): Promise<void> {
  saveFile(await fetchCandidateCv(id), filename);
}

export async function downloadLearningCertificate(employeeId: number, enrollmentId: number, reference: string): Promise<void> {
  const blob = await fetchTalentFile(
    `learning/employees/${employeeId}/enrollments/${enrollmentId}/certificate`, "Certificate could not be downloaded.",
  );
  saveFile(blob, `${reference}.pdf`);
}

function saveFile(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
