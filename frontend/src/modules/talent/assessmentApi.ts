import { apiFetch } from "../../core/api/client";

interface AssessmentQuestion {
  prompt: string;
  options: string[];
}

export interface DraftQuestion extends AssessmentQuestion {
  correct_option: number;
}

export interface AssessmentDraftInput {
  passing_score: number;
  questions: DraftQuestion[];
  version: number | null;
  revision: number | null;
}

interface AssessmentEditor {
  draft: (AssessmentDraftInput & { version: number; revision: number }) | null;
  published_version: number | null;
}

export interface PublishedAssessment {
  id: number;
  version: number;
  passing_score: number;
  questions: AssessmentQuestion[];
}

interface AssessmentResult {
  id: string;
  version: number;
  correct_count: number;
  question_count: number;
  passing_score: number;
  passed: boolean;
  submitted_at: string;
}

const prefix = "/talent/learning";

export const assessmentApi = {
  getEditor: (courseId: number) =>
    apiFetch<AssessmentEditor>(`${prefix}/courses/${courseId}/assessment/editor`),
  saveDraft: (courseId: number, draft: AssessmentDraftInput) =>
    apiFetch<AssessmentEditor>(`${prefix}/courses/${courseId}/assessment/editor`, {
      method: "PUT", body: JSON.stringify(draft),
    }),
  publish: (courseId: number, version: number, revision: number) =>
    apiFetch<AssessmentEditor>(`${prefix}/courses/${courseId}/assessment/publish`, {
      method: "POST", body: JSON.stringify({ version, revision }),
    }),
  getAssessment: (enrollmentId: number) =>
    apiFetch<PublishedAssessment | null>(`${prefix}/enrollments/${enrollmentId}/assessment`),
  submit: (enrollmentId: number, assessmentId: number, submissionId: string, answers: number[]) =>
    apiFetch<AssessmentResult>(`${prefix}/enrollments/${enrollmentId}/assessment`, {
      method: "POST",
      body: JSON.stringify({ assessment_id: assessmentId, submission_id: submissionId, answers }),
    }),
  listResults: (employeeId: number, enrollmentId: number) =>
    apiFetch<AssessmentResult[]>(`${prefix}/employees/${employeeId}/enrollments/${enrollmentId}/assessment-results`),
};
