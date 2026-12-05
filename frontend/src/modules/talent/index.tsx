/**
 * PERSON 2 WORKSPACE — Module 2: Talent Acquisition & Development
 *
 * 2.2.1 ATS pages live here. Later features (onboarding, OKRs, learning, succession)
 * are added to `navItems` and `routes` below.
 */

import { Briefcase, GraduationCap } from "lucide-react";
import { ALL_ROLES, type ModuleManifest, type Role } from "../../core/types";
import { PipelinePage } from "./pages/PipelinePage";
import { RequisitionsPage } from "./pages/RequisitionsPage";
import { TalentStarterPage } from "./pages/TalentStarterPage";

const ATS_ROLES: Role[] = ["MANAGER", "HR_ADMIN"];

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
      allowedRoles: ATS_ROLES,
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
      allowedRoles: ATS_ROLES,
    },
    {
      path: "/talent/requisitions/:requisitionId",
      element: <PipelinePage />,
      allowedRoles: ATS_ROLES,
    },
  ],
};
