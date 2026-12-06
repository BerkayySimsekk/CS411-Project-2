"""Add onboarding and offboarding checklists for Talent."""

from alembic import op
import sqlalchemy as sa

revision = "e7a1c4b82d09"
down_revision = "43d19adae617"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "onboarding_checklists",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("workflow_request_id", sa.Integer(), sa.ForeignKey("workflow_requests.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("employee_id", name="uq_onboarding_checklists_employee_id"),
    )
    op.create_index("ix_onboarding_checklists_employee_id", "onboarding_checklists", ["employee_id"])
    op.create_index("ix_onboarding_checklists_status", "onboarding_checklists", ["status"])
    op.create_table(
        "onboarding_tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "checklist_id",
            sa.Integer(),
            sa.ForeignKey("onboarding_checklists.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("owner_group", sa.String(16), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("assignee_employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("completed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_onboarding_tasks_checklist_id", "onboarding_tasks", ["checklist_id"])
    op.create_index("ix_onboarding_tasks_assignee_employee_id", "onboarding_tasks", ["assignee_employee_id"])
    op.create_index("ix_onboarding_tasks_status", "onboarding_tasks", ["status"])
    op.create_table(
        "offboarding_checklists",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("workflow_request_id", sa.Integer(), sa.ForeignKey("workflow_requests.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("employee_id", name="uq_offboarding_checklists_employee_id"),
    )
    op.create_index("ix_offboarding_checklists_employee_id", "offboarding_checklists", ["employee_id"])
    op.create_index("ix_offboarding_checklists_status", "offboarding_checklists", ["status"])
    op.create_table(
        "offboarding_tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "checklist_id",
            sa.Integer(),
            sa.ForeignKey("offboarding_checklists.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("owner_group", sa.String(16), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("assignee_employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("completed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_offboarding_tasks_checklist_id", "offboarding_tasks", ["checklist_id"])
    op.create_index("ix_offboarding_tasks_assignee_employee_id", "offboarding_tasks", ["assignee_employee_id"])
    op.create_index("ix_offboarding_tasks_status", "offboarding_tasks", ["status"])


def downgrade() -> None:
    op.drop_table("offboarding_tasks")
    op.drop_table("offboarding_checklists")
    op.drop_table("onboarding_tasks")
    op.drop_table("onboarding_checklists")
