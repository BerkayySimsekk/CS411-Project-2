/**
 * PERSON 1 WORKSPACE — Module 1: Core HR & Workforce Administration
 *
 * Add your new sub-pages (Employee Directory, Org Chart, Attendance & Leave,
 * Payroll & Benefits, Employee Self-Service) to `navItems` and `routes` below.
 * `Sidebar.tsx` and `App.tsx` automatically pick them up with zero merge conflicts!
 */

import { Users } from "lucide-react";
import { ALL_ROLES, type ModuleManifest } from "../../core/types";
import { CoreHrStarterPage } from "./pages/CoreHrStarterPage";

export const coreHrModule: ModuleManifest = {
  id: "core-hr",
  moduleNumber: 1,
  groupLabel: "Core HR & Admin",
  cardTitle: "Core HR & Workforce Administration",
  cardDescription:
    "Centralized HRIS employee profiles, org hierarchy, attendance & leave balances, payroll runs, and Employee Self-Service.",
  basePath: "/core-hr",
  starterSummaryEndpoint: "/core-hr/starter-summary",
  icon: Users,
  allowedRoles: ALL_ROLES,
  navItems: [
    {
      label: "Core HR Overview",
      path: "/core-hr",
      icon: Users,
      allowedRoles: ALL_ROLES,
    },
  ],
  routes: [
    {
      path: "/core-hr",
      element: <CoreHrStarterPage />,
      allowedRoles: ALL_ROLES,
    },
  ],
};
