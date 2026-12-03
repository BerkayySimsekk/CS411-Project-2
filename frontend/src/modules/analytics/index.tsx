/**
 * PERSON 3 WORKSPACE — Module 3: People Analytics & Workforce Intelligence
 *
 * Add your new sub-pages (Executive Dashboard, Workforce Forecasting, Attrition Risk,
 * Skills Intelligence Heatmap, What-If Simulator) to `navItems` and `routes` below.
 */

import { BarChart3 } from "lucide-react";
import type { ModuleManifest, Role } from "../../core/types";
import { AnalyticsStarterPage } from "./pages/AnalyticsStarterPage";

const ANALYTICS_ROLES: Role[] = ["HR_ADMIN"];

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
  allowedRoles: ANALYTICS_ROLES,
  navItems: [
    {
      label: "Analytics Overview",
      path: "/analytics",
      icon: BarChart3,
      allowedRoles: ANALYTICS_ROLES,
    },
  ],
  routes: [
    {
      path: "/analytics",
      element: <AnalyticsStarterPage />,
      allowedRoles: ANALYTICS_ROLES,
    },
  ],
};
