"""Store in-app notifications for leave decisions."""

from alembic import op
import sqlalchemy as sa

revision = "c62f5e0a2184"
down_revision = "9c4a2e71b801"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Local app startup can already have created this table from metadata.
    op.create_table(
        "leave_decision_notifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("recipient_employee_id", sa.Integer(), nullable=False),
        sa.Column("leave_request_id", sa.Integer(), nullable=False),
        sa.Column("message", sa.String(250), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["recipient_employee_id"], ["employees.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["leave_request_id"], ["leave_requests.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("leave_request_id", name="uq_leave_decision_notifications_leave_request_id"),
        if_not_exists=True,
    )
    op.create_index(
        "ix_leave_decision_notifications_recipient_employee_id",
        "leave_decision_notifications",
        ["recipient_employee_id"],
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_table("leave_decision_notifications")
