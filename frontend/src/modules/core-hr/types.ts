export interface DepartmentItem {
  id: number;
  code: string;
  name: string;
  description: string | null;
  annual_budget: number | null;
  parent_department_id: number | null;
  parent_department_name: string | null;
  head_employee_id: number | null;
  head_employee_name: string | null;
  active_headcount: number;
  approved_headcount: number;
  annual_salary_spend: number | null;
  budget_utilization_pct: number | null;
}

export interface PositionItem {
  id: number;
  code: string;
  title: string;
  department_id: number;
  department_name: string;
  level: string;
  min_salary: number | null;
  max_salary: number | null;
  approved_headcount: number;
  filled_headcount: number;
  open_headcount: number;
  is_critical_role: boolean;
  description: string | null;
  is_active: boolean;
}

export interface OrgChartEmployeeNode {
  id: number;
  employee_code: string;
  full_name: string;
  email: string;
  position_title: string;
  department_id: number;
  department_name: string;
  work_arrangement: string;
  status: string;
  direct_report_count: number;
  children: OrgChartEmployeeNode[];
}

export interface OrgChartDepartmentNode {
  id: number;
  code: string;
  name: string;
  head_employee_name: string | null;
  active_headcount: number;
  approved_headcount: number;
  annual_budget: number | null;
  children: OrgChartDepartmentNode[];
}

export interface OrgChartResponse {
  reporting_tree: OrgChartEmployeeNode[];
  department_tree: OrgChartDepartmentNode[];
  total_active_employees: number;
  total_approved_headcount: number;
  total_departments: number;
}

export interface EmployeeDirectoryItem {
  id: number;
  employee_code: string;
  first_name: string;
  last_name: string;
  full_name: string;
  email: string;
  phone: string | null;
  department_id: number;
  department_name: string;
  position_id: number;
  position_title: string;
  manager_id: number | null;
  manager_name: string | null;
  status: string;
  work_arrangement: string;
  hire_date: string;
}

export interface PaginatedEmployees {
  items: EmployeeDirectoryItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface EmploymentContract {
  id: number;
  employee_id: number;
  contract_type: string;
  start_date: string;
  end_date: string | null;
  probation_end_date: string | null;
  weekly_hours: number;
  annual_salary: number | null;
  status: string;
  notes: string | null;
  created_at: string;
}

export interface JobHistoryItem {
  id: number;
  employee_id: number;
  department_id: number;
  department_name: string;
  position_id: number;
  position_title: string;
  manager_id: number | null;
  manager_name: string | null;
  base_salary: number | null;
  change_type: string;
  effective_date: string;
  notes: string | null;
  created_at: string;
}

export interface QualificationItem {
  id: number;
  employee_id: number;
  qualification_type: string;
  title: string;
  institution: string;
  issued_date: string | null;
  expiry_date: string | null;
  credential_id: string | null;
  notes: string | null;
}

export interface EmployeeDocumentItem {
  id: number;
  employee_id: number;
  category: string;
  title: string;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  is_confidential: boolean;
  uploaded_by_user_id: number | null;
  uploaded_at: string;
}

export interface EmployeeProfile {
  id: number;
  employee_code: string;
  first_name: string;
  last_name: string;
  full_name: string;
  email: string;
  phone: string | null;
  department_id: number;
  department_name: string;
  position_id: number;
  position_title: string;
  manager_id: number | null;
  manager_name: string | null;
  status: string;
  work_arrangement: string;
  hire_date: string;
  termination_date: string | null;
  termination_reason: string | null;
  last_promotion_date: string | null;
  can_view_sensitive: boolean;
  date_of_birth: string | null;
  address: string | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
  national_id_masked: string | null;
  base_salary: number | null;
  annual_leave_balance: number | null;
  sick_leave_balance: number | null;
  contracts: EmploymentContract[];
  job_history: JobHistoryItem[];
  qualifications: QualificationItem[];
  documents: EmployeeDocumentItem[];
  direct_reports: EmployeeDirectoryItem[];
}

export interface AttendanceLogItem {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  department_name: string;
  work_date: string;
  hours_worked: number;
  overtime_hours: number;
  status: string;
  clock_in_at: string | null;
  clock_out_at: string | null;
  work_arrangement: string | null;
  notes: string | null;
}

export interface AttendanceSummary {
  total_logs: number;
  total_hours_worked: number;
  total_overtime_hours: number;
  present_count: number;
  absent_count: number;
  work_arrangement_breakdown: Record<string, number>;
  today_status: AttendanceLogItem | null;
}

export interface LeaveRequestItem {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  department_name: string;
  leave_type: string;
  start_date: string;
  end_date: string;
  days: number;
  reason: string | null;
  status: string;
  workflow_request_id: number | null;
  reviewed_by_employee_id: number | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  review_comment: string | null;
  created_at: string;
}

export interface LeaveBalance {
  employee_id: number;
  employee_name: string;
  annual_leave_balance: number;
  sick_leave_balance: number;
  pending_annual_days: number;
  approved_ytd_days: number;
}

export interface BenefitPlanItem {
  id: number;
  code: string;
  name: string;
  category: string;
  description: string | null;
  employer_monthly_cost: number;
  employee_monthly_cost: number;
  is_active: boolean;
  enrolled_count: number;
}

export interface EmployeeBenefitItem {
  id: number;
  employee_id: number;
  employee_name: string;
  benefit_plan_id: number;
  plan_code: string;
  plan_name: string;
  category: string;
  coverage_tier: string;
  employer_monthly_cost: number;
  employee_monthly_cost: number;
  enrolled_date: string;
  status: string;
}

export interface PayrollRecordItem {
  id: number | null;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  department_name: string;
  position_title: string;
  pay_period: string;
  base_pay: number;
  overtime_pay: number;
  bonus: number;
  gross_pay: number;
  tax_withheld: number;
  social_security: number;
  benefit_deductions: number;
  employer_benefit_cost: number;
  deductions: number;
  net_pay: number;
  paid_date: string;
  status: string;
}

export interface PayrollRunResult {
  pay_period: string;
  dry_run: boolean;
  employee_count: number;
  total_gross_pay: number;
  total_tax_withheld: number;
  total_social_security: number;
  total_benefit_deductions: number;
  total_employer_benefit_cost: number;
  total_net_pay: number;
  records: PayrollRecordItem[];
}

export interface DepartmentStatutoryBreakdown {
  department_id: number;
  department_name: string;
  employee_count: number;
  total_gross: number;
  total_tax: number;
  total_social_security: number;
  total_benefit_deductions: number;
  total_employer_benefits: number;
  total_net: number;
}

export interface StatutoryReport {
  pay_period: string;
  employee_count: number;
  total_gross_payroll: number;
  total_income_tax_withheld: number;
  total_social_security: number;
  total_employee_benefits: number;
  total_employer_benefits: number;
  total_net_disbursed: number;
  departments: DepartmentStatutoryBreakdown[];
}

export interface EssRequestItem {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  department_name: string;
  request_type: string;
  subject: string;
  details: string;
  requested_value: string | null;
  status: string;
  workflow_request_id: number | null;
  reviewed_by_employee_id: number | null;
  reviewed_by_name: string | null;
  review_comment: string | null;
  created_at: string;
  reviewed_at: string | null;
}

export interface EssDashboard {
  profile: EmployeeProfile;
  leave_balance: LeaveBalance;
  today_attendance: AttendanceLogItem | null;
  recent_attendance: AttendanceLogItem[];
  my_leaves: LeaveRequestItem[];
  my_payslips: PayrollRecordItem[];
  my_benefits: EmployeeBenefitItem[];
  my_requests: EssRequestItem[];
  direct_reports_count: number;
  pending_team_leave_approvals: number;
  pending_team_ess_approvals: number;
}

export interface AuditLogItem {
  id: number;
  actor_user_id: number | null;
  actor_email: string;
  action: string;
  entity_type: string;
  entity_id: number | null;
  summary: string;
  created_at: string;
}
