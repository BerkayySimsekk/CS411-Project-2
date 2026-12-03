from typing import Any, Callable

from sqlalchemy.orm import Session

from app.core.enums import WorkflowStatus
from app.core.events import event_bus

WorkflowEngineHandler = Callable[
    [Session, str, int, str, dict[str, Any], int | None], int
]


class WorkflowHook:
    """
    Bridge connecting domain request producers (Module 1 Leave/HRIS, Module 2 Onboarding/Talent)
    to Module 4's Intelligent Workflow & Approval Engine without tight coupling.

    - Phase 0 Default: Inserts a baseline `WorkflowRequest` record (status=PENDING)
      and emits `"workflow.submitted"` on `event_bus`.
    - Stage 1+ (Person 4): Calls `workflow_hook.register_engine(...)` inside
      `app/modules/ai_automation/` to apply multi-step routing rules & notifications.
    """

    def __init__(self) -> None:
        self._custom_engine: WorkflowEngineHandler | None = None

    def register_engine(self, handler: WorkflowEngineHandler) -> None:
        self._custom_engine = handler

    def submit_request(
        self,
        db: Session,
        *,
        request_type: str,
        requester_employee_id: int,
        title: str,
        payload: dict[str, Any],
        approver_employee_id: int | None = None,
    ) -> int:
        if self._custom_engine is not None:
            return self._custom_engine(
                db,
                request_type,
                requester_employee_id,
                title,
                payload,
                approver_employee_id,
            )

        from app.modules.ai_automation.models import WorkflowRequest

        wf = WorkflowRequest(
            request_type=request_type,
            requester_employee_id=requester_employee_id,
            approver_employee_id=approver_employee_id,
            title=title,
            status=WorkflowStatus.PENDING.value,
            payload_json=payload,
        )
        db.add(wf)
        db.flush()

        event_bus.publish(
            "workflow.submitted",
            {
                "workflow_request_id": wf.id,
                "request_type": request_type,
                "requester_employee_id": requester_employee_id,
                "approver_employee_id": approver_employee_id,
                "title": title,
            },
            db=db,
        )
        return wf.id


workflow_hook = WorkflowHook()
