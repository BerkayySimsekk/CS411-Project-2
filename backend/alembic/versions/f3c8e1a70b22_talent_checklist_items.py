"""Add checklist task sub-items for Talent onboarding and offboarding."""

from alembic import op
import sqlalchemy as sa

revision = "f3c8e1a70b22"
down_revision = "e7a1c4b82d09"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "onboarding_task_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "task_id",
            sa.Integer(),
            sa.ForeignKey("onboarding_tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("completed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_onboarding_task_items_task_id", "onboarding_task_items", ["task_id"])
    op.create_index("ix_onboarding_task_items_status", "onboarding_task_items", ["status"])
    op.create_table(
        "offboarding_task_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "task_id",
            sa.Integer(),
            sa.ForeignKey("offboarding_tasks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("completed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_offboarding_task_items_task_id", "offboarding_task_items", ["task_id"])
    op.create_index("ix_offboarding_task_items_status", "offboarding_task_items", ["status"])


def downgrade() -> None:
    op.drop_table("offboarding_task_items")
    op.drop_table("onboarding_task_items")
