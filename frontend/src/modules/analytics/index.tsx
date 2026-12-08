/**
 * PERSON 3 WORKSPACE — Module 3: People Analytics & Workforce Intelligence
 *
 * Add your new sub-pages (Executive Dashboard, Workforce Forecasting, Attrition Risk,
 * Skills Intelligence Heatmap, What-If Simulator) to `navItems` and `routes` below.
 */

import { BarChart3, FlaskConical, LayoutDashboard, Puzzle, TrendingUp, UserMinus } from "lucide-react";
import { ALL_ROLES, type ModuleManifest, type Role } from "../../core/types";
import { AnalyticsHomeWidget } from "./components/AnalyticsHomeWidget";
import { AnalyticsStarterPage } from "./pages/AnalyticsStarterPage";
import { AttritionRiskPage } from "./pages/AttritionRiskPage";
import { HrDashboardPage } from "./pages/HrDashboardPage";
import { ScenarioAnalysisPage } from "./pages/ScenarioAnalysisPage";
import { SkillsIntelligencePage } from "./pages/SkillsIntelligencePage";
import { WorkforcePlanningPage } from "./pages/WorkforcePlanningPage";

const HR_ONLY: Role[] = ["HR_ADMIN"];
// Managers enter the module for their own department only (planning, attrition totals, skills).
const HR_AND_MANAGERS: Role[] = ["HR_ADMIN", "MANAGER"];
// Employees enter only for their own skills page (3.2.4 "My skills").

export const analyticsModule: ModuleManifest = {
  id: "analytics",
  moduleNumber: 3,
  groupLabel: "People Analytics",
  cardTitle: "People Analytics & Workforce Intelligence",
  cardDescription:
    "Executive workforce KPIs, headcount & budget forecasting, explainable attrition risk scoring, skill heatmaps, and What-If scenarios.",
  basePath: "/analytics",
  starterSummaryEndpoint: "/analytics/starter-summary",
  icon: BarChart3,
  allowedRoles: ALL_ROLES,
  homeWidget: AnalyticsHomeWidget,
  navItems: [
    {
      label: "Analytics Overview",
      path: "/analytics",
      icon: BarChart3,
      allowedRoles: HR_ONLY,
    },
    {
      label: "HR Dashboard",
      path: "/analytics/dashboard",
      icon: LayoutDashboard,
      allowedRoles: HR_ONLY,
    },
    {
      label: "Workforce Planning",
      path: "/analytics/planning",
      icon: TrendingUp,
      allowedRoles: HR_AND_MANAGERS,
    },
    {
      label: "Attrition Risk",
      path: "/analytics/attrition",
      icon: UserMinus,
      allowedRoles: HR_AND_MANAGERS,
    },
    {
      label: "Skills Intelligence",
      path: "/analytics/skills",
      icon: Puzzle,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Scenario Analysis",
      path: "/analytics/scenarios",
      icon: FlaskConical,
      allowedRoles: HR_ONLY,
    },
  ],
  routes: [
    {
      // Home-page module card links here; employees see no company figures (backend strips them).
      path: "/analytics",
      element: <AnalyticsStarterPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/analytics/dashboard",
      element: <HrDashboardPage />,
      allowedRoles: HR_ONLY,
    },
    {
      path: "/analytics/planning",
      element: <WorkforcePlanningPage />,
      allowedRoles: HR_AND_MANAGERS,
    },
    {
      path: "/analytics/attrition",
      element: <AttritionRiskPage />,
      allowedRoles: HR_AND_MANAGERS,
    },
    {
      path: "/analytics/skills",
      element: <SkillsIntelligencePage />,
      allowedRoles: ALL_ROLES,
    },
    {
      // HR only: scenarios can contain cuts and pay changes.
      path: "/analytics/scenarios",
      element: <ScenarioAnalysisPage />,
      allowedRoles: HR_ONLY,
    },
  ],
};
