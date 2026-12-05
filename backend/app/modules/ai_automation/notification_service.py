from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.ai_automation.models import LeaveDecisionNotification
from app.modules.auth.models import User
from app.modules.core_hr.models import LeaveRequest


def record_leave_decision_notification(db: Session, leave: LeaveRequest) -> None:
    db.add(
        LeaveDecisionNotification(
            recipient_employee_id=leave.employee_id,
            leave_request_id=leave.id,
            message=(
                f"Your {leave.leave_type.lower()} leave request for "
                f"{leave.start_date} to {leave.end_date} was {leave.status.lower()}."
            ),
        )
    )


def list_notifications(db: Session, current_user: User) -> list[LeaveDecisionNotification]:
    return list(
        db.scalars(
            select(LeaveDecisionNotification)
            .where(LeaveDecisionNotification.recipient_employee_id == current_user.employee_id)
            .order_by(LeaveDecisionNotification.created_at.desc(), LeaveDecisionNotification.id.desc())
        )
    )


def mark_notification_read(
    db: Session, notification_id: int, current_user: User
) -> LeaveDecisionNotification:
    owned_notification = (
        LeaveDecisionNotification.id == notification_id,
        LeaveDecisionNotification.recipient_employee_id == current_user.employee_id,
    )
    db.execute(
        update(LeaveDecisionNotification)
        .where(*owned_notification, LeaveDecisionNotification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    notification = db.scalar(select(LeaveDecisionNotification).where(*owned_notification))
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    db.commit()
    return notification
