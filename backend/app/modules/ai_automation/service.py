"""
Module 4 (Person 4) Service Layer — Rule-Based AI Copilot & Workflow Automation.

TODO (Person 4): Implement AI & automation services here:
  - 4.2.1 AI HR Assistant / Copilot (Intent router + Policy Markdown keyword RAG + live DB facts)
  - 4.2.2 Intelligent Workflow Automation (Multi-step approval rules, workflow_hook.register_engine, notifications)
  - 4.2.3 AI-Powered HR Decision Support (Explainable rule-scored recommendations + human Approve/Dismiss audit)
  - 4.2.4 Employee Experience & Engagement (Pulse surveys, peer recognition, lexicon sentiment analyzer)
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import WorkflowStatus
from app.modules.ai_automation.models import (
    PolicyDocument,
    PulseSurveyResponse,
    WorkflowRequest,
)
from app.modules.ai_automation.schemas import (
    ModuleStarterSummaryOut,
    RoadmapTaskItem,
    StarterMetric,
)


def get_ai_automation_starter_summary(db: Session) -> ModuleStarterSummaryOut:
    policy_count = db.scalar(select(func.count(PolicyDocument.id))) or 0
    pending_workflows = (
        db.scalar(
            select(func.count(WorkflowRequest.id)).where(
                WorkflowRequest.status == WorkflowStatus.PENDING.value
            )
        )
        or 0
    )
    survey_count = db.scalar(select(func.count(PulseSurveyResponse.id))) or 0

    return ModuleStarterSummaryOut(
        module_id="ai-automation",
        module_name="AI-Powered HR Experience & Process Automation",
        owner_slot="Person 4",
        api_prefix="/api/v1/ai",
        metrics=[
            StarterMetric(
                label="Indexed Policy Docs",
                value=str(policy_count),
                hint="Markdown knowledge base ready for HR Copilot",
            ),
            StarterMetric(
                label="Pending Workflows",
                value=str(pending_workflows),
                hint="Queued approval requests via workflow_hook",
            ),
            StarterMetric(
                label="Survey Feedback Items",
                value=str(survey_count),
                hint="Seeded comments ready for sentiment analysis",
            ),
            StarterMetric(
                label="Engine Mode",
                value="Rule & Intent AI",
                hint="Zero external API keys required",
            ),
        ],
        roadmap=[
            RoadmapTaskItem(
                spec_id="4.2.1",
                title="AI HR Assistant (HR Copilot)",
                summary="Natural-language policy Q&A with citations + live RBAC-scoped payroll/leave queries.",
            ),
            RoadmapTaskItem(
                spec_id="4.2.2",
                title="Intelligent Workflow Automation",
                summary="Multi-step HR approval routing, onboarding task triggers, and notification center.",
            ),
            RoadmapTaskItem(
                spec_id="4.2.3",
                title="AI-Powered HR Decision Support",
                summary="Explainable recruitment, L&D, and mobility recommendations with human oversight.",
            ),
            RoadmapTaskItem(
                spec_id="4.2.4",
                title="Employee Experience & Engagement",
                summary="Pulse surveys, peer recognition kudos, and automated feedback sentiment analysis.",
            ),
        ],
    )
