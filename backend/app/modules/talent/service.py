"""
Module 2 (Person 2) Service Layer.

TODO (Person 2): Implement domain services here:
  - 2.2.1 Recruitment & ATS (Kanban pipeline, CV keyword matching, Hire -> event_bus.publish("candidate.hired"))
  - 2.2.2 Onboarding & Offboarding (Automated departmental task checklists & access tracking)
  - 2.2.3 Performance & Goal Management (OKRs, KPIs, 360-degree feedback, appraisal cycles)
  - 2.2.4 Learning & Development (Training catalog, enrollments, skill assessments)
  - 2.2.5 Career & Succession Planning (9-Box grid, career paths, critical role successors)
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import CandidateStage, RequisitionStatus
from app.modules.talent.models import (
    Candidate,
    JobRequisition,
    PerformanceReview,
    Skill,
)
from app.modules.talent.schemas import (
    ModuleStarterSummaryOut,
    RoadmapTaskItem,
    StarterMetric,
)


def get_talent_starter_summary(db: Session) -> ModuleStarterSummaryOut:
    open_reqs = (
        db.scalar(
            select(func.count(JobRequisition.id)).where(
                JobRequisition.status == RequisitionStatus.OPEN.value
            )
        )
        or 0
    )
    active_candidates = (
        db.scalar(
            select(func.count(Candidate.id)).where(
                Candidate.stage.notin_(
                    [CandidateStage.HIRED.value, CandidateStage.REJECTED.value]
                )
            )
        )
        or 0
    )
    tracked_skills = db.scalar(select(func.count(Skill.id))) or 0
    reviews_logged = db.scalar(select(func.count(PerformanceReview.id))) or 0

    return ModuleStarterSummaryOut(
        module_id="talent",
        module_name="Talent Acquisition & Development",
        owner_slot="Person 2",
        api_prefix="/api/v1/talent",
        metrics=[
            StarterMetric(
                label="Open Requisitions",
                value=str(open_reqs),
                hint="Seeded ATS job openings",
            ),
            StarterMetric(
                label="Active Candidates",
                value=str(active_candidates),
                hint="Candidates currently in pipeline stages",
            ),
            StarterMetric(
                label="Competency Skills",
                value=str(tracked_skills),
                hint="Shared skills catalog mapped to roles",
            ),
            StarterMetric(
                label="Performance Reviews",
                value=str(reviews_logged),
                hint="Historical review & 9-box potential records",
            ),
        ],
        roadmap=[
            RoadmapTaskItem(
                spec_id="2.2.1",
                title="Recruitment & Applicant Tracking (ATS)",
                summary="Requisitions, CV skill screening, interviews, Kanban stages, and hire conversion.",
            ),
            RoadmapTaskItem(
                spec_id="2.2.2",
                title="Onboarding & Offboarding",
                summary="Automated entry/exit checklists, IT/HR coordination, and access provisioning.",
            ),
            RoadmapTaskItem(
                spec_id="2.2.3",
                title="Performance & Goal Management",
                summary="KPIs, OKRs, appraisal cycles, and 360-degree peer/manager feedback.",
            ),
            RoadmapTaskItem(
                spec_id="2.2.4",
                title="Learning & Development",
                summary="Training courses, competency assessments, skill gaps, and certifications.",
            ),
            RoadmapTaskItem(
                spec_id="2.2.5",
                title="Career & Succession Planning",
                summary="9-box high-potential matrix, career paths, internal mobility, and critical successors.",
            ),
        ],
    )
