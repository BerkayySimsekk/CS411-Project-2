/**
 * PERSON 2 WORKSPACE — Module 2: Talent Acquisition & Development
 *
 * Add your new sub-pages (ATS Pipeline, Onboarding/Offboarding, Performance & OKRs,
 * Learning & Development, 9-Box Succession) to `navItems` and `routes` below.
 */

import { GraduationCap } from "lucide-react";
import { ALL_ROLES, type ModuleManifest } from "../../core/types";
import { TalentStarterPage } from "./pages/TalentStarterPage";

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
  ],
  routes: [
    {
      path: "/talent",
      element: <TalentStarterPage />,
      allowedRoles: ALL_ROLES,
    },
  ],
};
