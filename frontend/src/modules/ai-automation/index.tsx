/**
 * PERSON 4 WORKSPACE — Module 4: AI-Powered HR Experience & Process Automation
 *
 * Add your new sub-pages (HR Copilot Assistant, Approval Workflows & Notifications,
 * AI Decision Support Queue, Pulse Surveys & Sentiment) to `navItems` and `routes` below.
 */

import { Bell, Bot, ClipboardList, GraduationCap, ListChecks, MessageSquare, UsersRound } from "lucide-react";
import { ALL_ROLES, type ModuleManifest, type Role } from "../../core/types";
import { AiHomeWidget } from "./components/AiHomeWidget";
import { AiAutomationStarterPage } from "./pages/AiAutomationStarterPage";
import { HrCopilotPage } from "./pages/HrCopilotPage";
import { EmployeeEngagementPage } from "./pages/EmployeeEngagementPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { TrainingRecommendationsPage } from "./pages/TrainingRecommendationsPage";
import { WorkflowsPage } from "./pages/WorkflowsPage";
import { DecisionSupportPage } from "./pages/DecisionSupportPage";

const WORKFLOW_ROLES: Role[] = ["MANAGER", "HR_ADMIN"];
const DECISION_ROLES: Role[] = ["HR_ADMIN"];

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
  homeWidget: AiHomeWidget,
  navItems: [
    {
      label: "AI & Workflows Overview",
      path: "/ai",
      icon: Bot,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "HR Copilot",
      path: "/ai/copilot",
      icon: MessageSquare,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Workflows",
      path: "/ai/workflows",
      icon: ListChecks,
      allowedRoles: WORKFLOW_ROLES,
    },
    {
      label: "Notifications",
      path: "/ai/notifications",
      icon: Bell,
      allowedRoles: ALL_ROLES,
    },
    {
      label: "Training Recommendations",
      path: "/ai/training-recommendations",
      icon: GraduationCap,
      allowedRoles: DECISION_ROLES,
    },
    {
      label: "Decision Support",
      path: "/ai/decision-support",
      icon: ClipboardList,
      allowedRoles: DECISION_ROLES,
    },
    {
      label: "Employee Engagement",
      path: "/ai/engagement",
      icon: UsersRound,
      allowedRoles: ALL_ROLES,
    },
  ],
  routes: [
    {
      path: "/ai",
      element: <AiAutomationStarterPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/ai/copilot",
      element: <HrCopilotPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/ai/workflows",
      element: <WorkflowsPage />,
      allowedRoles: WORKFLOW_ROLES,
    },
    {
      path: "/ai/notifications",
      element: <NotificationsPage />,
      allowedRoles: ALL_ROLES,
    },
    {
      path: "/ai/training-recommendations",
      element: <TrainingRecommendationsPage />,
      allowedRoles: DECISION_ROLES,
    },
    {
      path: "/ai/decision-support",
      element: <DecisionSupportPage />,
      allowedRoles: DECISION_ROLES,
    },
    {
      path: "/ai/engagement",
      element: <EmployeeEngagementPage />,
      allowedRoles: ALL_ROLES,
    },
  ],
};
