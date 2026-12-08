/**
 * PERSON 2 WORKSPACE — Module 2: Talent Acquisition & Development
 *
 * 2.2.1 ATS, 2.2.2 checklists, and 2.2.3 performance live here.
 */

import { Briefcase, Grid3X3, GraduationCap, Route, ListChecks, Target, Users } from "lucide-react";
import { ALL_ROLES, type ModuleManifest, type Role } from "../../core/types";
import { TalentHomeWidget } from "./components/TalentHomeWidget";
import { CareerPathsPage } from "./pages/CareerPathsPage";
import { ChecklistsPage } from "./pages/ChecklistsPage";
import { LearningPage } from "./pages/LearningPage";
import { NineBoxPage } from "./pages/NineBoxPage";
import { PerformancePage } from "./pages/PerformancePage";
import { PipelinePage } from "./pages/PipelinePage";
import { RequisitionsPage } from "./pages/RequisitionsPage";
import { SuccessionPage } from "./pages/SuccessionPage";
import { TalentStarterPage } from "./pages/TalentStarterPage";

const TALENT_MANAGER_ROLES: Role[] = ["MANAGER", "HR_ADMIN"];

export const talentModule: ModuleManifest = {
  id: "talent",
  moduleNumber: 2,
  groupLabel: "Talent & Growth",
  cardTitle: "Talent Acquisition & Development",
  cardDescription:
    "Applicant tracking (ATS), onboarding checklists, OKRs & 360 reviews, training catalog, and career succession planning.",
  basePath: "/talent",
  starterSummaryEndpoint: "/talent/starter-summary",
  icon: GraduationCap,
  allowedRoles: ALL_ROLES,
  homeWidget: TalentHomeWidget,
  navItems: [
    {
      label: "Talent Overview",
      path: "/talent",
      icon: GraduationCap,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Job Requisitions",
      path: "/talent/requisitions",
      icon: Briefcase,
      allowedRoles: TALENT_MANAGER_ROLES,
    },
    {
      label: "Onboarding & Offboarding",
      path: "/talent/checklists",
      icon: ListChecks,
      allowedRoles: TALENT_MANAGER_ROLES,
    },
    {
      label: "My Onboarding",
      path: "/talent/checklists",
      icon: ListChecks,
      allowedRoles: ["EMPLOYEE"],
    },
    {
      label: "Performance & Goals",
      path: "/talent/performance",
      icon: Target,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Learning & Development",
      path: "/talent/learning",
      icon: GraduationCap,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "My Career Paths",
      path: "/talent/career/paths",
      icon: Route,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "9-box Talent Review",
      path: "/talent/career/9-box",
      icon: Grid3X3,
      allowedRoles: TALENT_MANAGER_ROLES,
    },
    {
      label: "Succession Planning",
      path: "/talent/career/succession",
      icon: Users,
      allowedRoles: TALENT_MANAGER_ROLES,
    },
  ],
  routes: [
    {
      path: "/talent",
      element: <TalentStarterPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/talent/requisitions",
      element: <RequisitionsPage />,
      allowedRoles: TALENT_MANAGER_ROLES,
    },
    {
      path: "/talent/requisitions/:requisitionId",
      element: <PipelinePage />,
      allowedRoles: TALENT_MANAGER_ROLES,
    },
    {
      path: "/talent/checklists",
      element: <ChecklistsPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/talent/performance",
      element: <PerformancePage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/talent/learning",
      element: <LearningPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/talent/career/paths",
      element: <CareerPathsPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/talent/career/9-box",
      element: <NineBoxPage />,
      allowedRoles: TALENT_MANAGER_ROLES,
    },
    {
      path: "/talent/career/succession",
      element: <SuccessionPage />,
      allowedRoles: TALENT_MANAGER_ROLES,
    },
  ],
};
