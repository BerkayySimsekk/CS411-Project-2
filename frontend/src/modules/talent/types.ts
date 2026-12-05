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

export const PIPELINE_STAGES = [
  "APPLIED",
  "SCREENING",
  "INTERVIEW",
  "OFFER",
  "HIRED",
  "REJECTED",
] as const;
