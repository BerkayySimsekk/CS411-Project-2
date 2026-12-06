export interface Requisition {
  id: number;
  req_code: string;
  title: string;
  department_id: number;
  department_name: string;
  position_id: number;
  position_title: string;
  position_level: string;
  position_description: string | null;
  salary_min: number;
  salary_max: number;
  skills: { name: string; required_level: number }[];
  status: "OPEN" | "ON_HOLD" | "CLOSED";
  openings: number;
  hired_count: number;
  active_candidate_count: number;
  opened_date: string;
  closed_date: string | null;
}

export interface RequisitionPage {
  items: Requisition[];
  total: number;
  limit: number;
  offset: number;
}

export interface Scorecard {
  id: number;
  candidate_id: number;
  interviewer_employee_id: number;
  interviewer_name: string;
  score: number;
  notes: string | null;
  created_at: string;
}

export interface Candidate {
  id: number;
  requisition_id: number;
  full_name: string;
  email: string;
  phone: string | null;
  stage: string;
  match_score: number;
  matched_skills: string[];
  position_skill_names: string[];
  resume_summary: string | null;
  score_source: "FILE" | "MANUAL" | null;
  cv_filename: string | null;
  applied_date: string;
  hired_date: string | null;
  hired_employee_id: number | null;
  hired_employee_code: string | null;
  allowed_next_stages: string[];
  scorecards: Scorecard[];
}

export interface CandidatePage {
  items: Candidate[];
  total: number;
  limit: number;
  offset: number;
}

export interface HireResult {
  candidate: Candidate;
  employee_id: number;
  employee_code: string;
  already_hired: boolean;
}

export interface ChecklistItem {
  id: number;
  title: string;
  status: "OPEN" | "DONE";
  sort_order: number;
  can_complete: boolean;
}

export interface ChecklistTask {
  id: number;
  owner_group: "HR" | "IT" | "DEPARTMENT";
  title: string;
  status: "OPEN" | "DONE";
  assignee_employee_id: number | null;
  assignee_name: string | null;
  can_complete: boolean;
  items: ChecklistItem[];
}

export interface Checklist {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  department_name: string;
  status: "OPEN" | "COMPLETE";
  tasks: ChecklistTask[];
}

export interface ChecklistPage {
  items: Checklist[];
  total: number;
}

export const PIPELINE_STAGES = [
  "APPLIED",
  "SCREENING",
  "INTERVIEW",
  "OFFER",
  "HIRED",
  "REJECTED",
] as const;

export const DEFAULT_REVIEW_PERIOD = "2026-H1";

export interface PerformanceEmployee {
  id: number;
  full_name: string;
  employee_code: string;
  department_name: string;
  is_self: boolean;
  is_report: boolean;
}

export interface GoalOKR {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  department_name: string;
  review_period: string;
  title: string;
  target_text: string;
  metric_label: string | null;
  metric_target: number | null;
  metric_current: number | null;
  due_date: string | null;
  scope: "PERSONAL" | "TEAM" | "COMPANY";
  shared_group_id: string | null;
  progress_pct: number;
  status: "OPEN" | "DONE" | "MISSED";
  is_overdue: boolean;
  can_edit: boolean;
}

export interface GoalPage {
  items: GoalOKR[];
  total: number;
  review_period: string;
}

export interface GoalAssigneeReview {
  id: number;
  performance_score: number;
  potential_score: number;
  okr_completion_pct: number;
  summary: string | null;
  reviewer_name: string | null;
}

export interface GoalAssignee {
  goal_id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  department_name: string;
  progress_pct: number;
  status: string;
  metric_label: string | null;
  metric_target: number | null;
  metric_current: number | null;
  review: GoalAssigneeReview | null;
}

export interface GoalContext {
  goal: GoalOKR;
  assignees: GoalAssignee[];
}

export interface PerformanceReview {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  department_name: string;
  review_period: string;
  reviewer_id: number | null;
  reviewer_name: string | null;
  performance_score: number;
  potential_score: number;
  okr_completion_pct: number;
  summary: string | null;
  can_edit: boolean;
}

export interface ReviewPage {
  items: PerformanceReview[];
  total: number;
  review_period: string;
}

export interface Feedback360 {
  id: number;
  subject_employee_id: number;
  subject_name: string;
  author_employee_id: number;
  author_name: string;
  review_period: string;
  relationship: "MANAGER" | "PEER";
  score: number;
  comment: string | null;
}

export interface FeedbackPage {
  items: Feedback360[];
  total: number;
  review_period: string;
}

export interface LearningSkill {
  id: number;
  name: string;
}

export interface LearningCourse {
  id: number;
  code: string;
  title: string;
  skills: LearningSkill[];
  department_id: number | null;
  department_name: string | null;
  description: string | null;
  external_url: string | null;
  can_edit_assessment: boolean;
  certificate_issuer: string | null;
}

export interface EmployeeLearningProfile {
  position_title: string | null;
  requirements: {
    skill: LearningSkill;
    required_level: number;
    assessed_level: number | null;
    last_assessed_date: string | null;
    gap: number | null;
    course_ids: number[];
  }[];
}


export type CourseDetailsUpdate = Pick<LearningCourse, "department_id" | "description" | "external_url" | "certificate_issuer">;

export interface LearningEnrollment {
  id: number;
  course_id: number;
  course_title: string;
  enrolled_on: string;
  status: string;
}


export interface LearningCompletionReview {
  can_approve: boolean;
  approved_on: string | null;
  skills: LearningSkill[];
  levels: { skill_id: number; name: string; level: number }[];
  certificate: { reference: string; issuer: string; issued_on: string } | null;
}
