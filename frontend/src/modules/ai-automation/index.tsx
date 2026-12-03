/**
 * PERSON 4 WORKSPACE — Module 4: AI-Powered HR Experience & Process Automation
 *
 * Add your new sub-pages (HR Copilot Assistant, Approval Workflows & Notifications,
 * AI Decision Support Queue, Pulse Surveys & Sentiment) to `navItems` and `routes` below.
 */

import { Bot } from "lucide-react";
import { ALL_ROLES, type ModuleManifest } from "../../core/types";
import { AiAutomationStarterPage } from "./pages/AiAutomationStarterPage";

export const aiAutomationModule: ModuleManifest = {
  id: "ai-automation",
  moduleNumber: 4,
  groupLabel: "AI & Automation",
  cardTitle: "AI-Powered HR Experience & Automation",
  cardDescription:
    "Natural-language HR Copilot, multi-step approval workflows, human-in-the-loop AI recommendations, surveys, and sentiment insights.",
  basePath: "/ai",
  starterSummaryEndpoint: "/ai/starter-summary",
  icon: Bot,
  allowedRoles: ALL_ROLES,
  navItems: [
    {
      label: "AI & Workflows Overview",
      path: "/ai",
      icon: Bot,
      allowedRoles: ALL_ROLES,
    },
  ],
  routes: [
    {
      path: "/ai",
      element: <AiAutomationStarterPage />,
      allowedRoles: ALL_ROLES,
    },
  ],
};
