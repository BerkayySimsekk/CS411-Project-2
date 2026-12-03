import type { ComponentType, ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

export type Role = "EMPLOYEE" | "MANAGER" | "HR_ADMIN";

export const ALL_ROLES: Role[] = ["EMPLOYEE", "MANAGER", "HR_ADMIN"];

export interface AuthUser {
  id: number;
  email: string;
  role: Role;
  employee_id: number | null;
  full_name: string;
  job_title: string | null;
  department_name: string | null;
  persona_label?: string | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface DemoPersona {
  user_id: number;
  email: string;
  role: Role;
  full_name: string;
  job_title: string | null;
  department_name: string | null;
  persona_label: string | null;
}

export interface StarterMetric {
  label: string;
  value: string;
  hint: string;
}

export interface RoadmapTaskItem {
  spec_id: string;
  title: string;
  summary: string;
}

export interface ModuleStarterSummary {
  module_id: string;
  module_name: string;
  owner_slot: string;
  api_prefix: string;
  metrics: StarterMetric[];
  roadmap: RoadmapTaskItem[];
}

export interface NavItemConfig {
  label: string;
  path: string;
  icon: LucideIcon;
  allowedRoles: Role[];
}

export interface ModuleRouteConfig {
  path: string;
  element: ReactNode;
  allowedRoles: Role[];
}

export interface ModuleManifest {
  id: string;
  moduleNumber: number;
  groupLabel: string;
  cardTitle: string;
  cardDescription: string;
  basePath: string;
  starterSummaryEndpoint: string;
  icon: LucideIcon;
  allowedRoles: Role[];
  navItems: NavItemConfig[];
  routes: ModuleRouteConfig[];
  /** Optional widget rendered on Workspace Home (`/`) in later stages */
  homeWidget?: ComponentType;
}
