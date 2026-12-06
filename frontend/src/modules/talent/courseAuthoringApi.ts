import { apiFetch } from "../../core/api/client";
import type { LearningCourse, LearningSkill } from "./types";

export interface CourseDraftInput {
  code: string;
  title: string;
  skill_ids: number[];
  department_id: number | null;
  description: string | null;
  external_url: string | null;
  certificate_issuer?: string | null;
}

export interface AuthoredCourse extends LearningCourse {
  status: "DRAFT" | "PENDING_REVIEW" | "RETURNED" | "PUBLISHED";
  revision: number;
  review_note: string | null;
}

export type CourseAction = "SUBMIT" | "PUBLISH" | "RETURN";
const base = "/talent/learning/authoring";

export const courseAuthoringApi = {
  listSkills: () => apiFetch<LearningSkill[]>(`${base}/skills`),
  listCourses: () => apiFetch<AuthoredCourse[]>(`${base}/courses`),
  save: (draft: CourseDraftInput, existing?: AuthoredCourse) =>
    apiFetch<AuthoredCourse>(existing ? `${base}/courses/${existing.id}` : `${base}/courses`, {
      method: existing ? "PUT" : "POST",
      body: JSON.stringify(existing ? { ...draft, revision: existing.revision } : draft),
    }),
  decide: (course: AuthoredCourse, action: CourseAction, note?: string) =>
    apiFetch<AuthoredCourse>(`${base}/courses/${course.id}/decision`, {
      method: "POST",
      body: JSON.stringify({ revision: course.revision, action, note }),
    }),
};
