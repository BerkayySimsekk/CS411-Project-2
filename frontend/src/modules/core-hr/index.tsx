/**
 * Module 1: Core HR & Workforce Administration — Frontend Module Manifest.
 */

import {
  Building2,
  CalendarClock,
  CreditCard,
  LayoutDashboard,
  UserCheck,
  Users,
} from "lucide-react";
import { ALL_ROLES, type ModuleManifest } from "../../core/types";
import { CoreHrHomeWidget } from "./components/CoreHrHomeWidget";
import { CoreHrOverviewPage } from "./pages/CoreHrOverviewPage";
import { EmployeeProfilePage } from "./pages/EmployeeProfilePage";
import { EmployeesDirectoryPage } from "./pages/EmployeesDirectoryPage";
import { EssPortalPage } from "./pages/EssPortalPage";
import { OrganizationPage } from "./pages/OrganizationPage";
import { PayrollBenefitsPage } from "./pages/PayrollBenefitsPage";
import { TimeLeavePage } from "./pages/TimeLeavePage";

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
  homeWidget: CoreHrHomeWidget,
  navItems: [
    {
      label: "Overview",
      path: "/core-hr",
      icon: LayoutDashboard,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "My Self-Service",
      path: "/core-hr/ess",
      icon: UserCheck,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Employees (HRIS)",
      path: "/core-hr/employees",
      icon: Users,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Organization & Positions",
      path: "/core-hr/organization",
      icon: Building2,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Time & Leave",
      path: "/core-hr/time-leave",
      icon: CalendarClock,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Payroll & Benefits",
      path: "/core-hr/payroll",
      icon: CreditCard,
      allowedRoles: ["HR_ADMIN"],
    },
  ],
  routes: [
    {
      path: "/core-hr",
      element: <CoreHrOverviewPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/core-hr/ess",
      element: <EssPortalPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/core-hr/employees",
      element: <EmployeesDirectoryPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/core-hr/employees/:id",
      element: <EmployeeProfilePage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/core-hr/organization",
      element: <OrganizationPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/core-hr/time-leave",
      element: <TimeLeavePage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/core-hr/payroll",
      element: <PayrollBenefitsPage />,
      allowedRoles: ["HR_ADMIN"],
    },
  ],
};
