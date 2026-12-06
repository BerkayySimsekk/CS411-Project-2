"""Add plans and candidates for critical positions."""

import sqlalchemy as sa
from alembic import op

revision = "2a3b4c5d6e7f"
down_revision = "192a3b4c5d6e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "succession_plans",
        sa.Column("position_id", sa.Integer, sa.ForeignKey("positions.id"), primary_key=True),
        sa.Column("created_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    )
    op.create_table(
        "succession_candidates",
        sa.Column("position_id", sa.Integer, sa.ForeignKey("succession_plans.position_id", ondelete="CASCADE"), primary_key=True),
        sa.Column("employee_id", sa.Integer, sa.ForeignKey("employees.id"), primary_key=True),
        sa.Column("priority", sa.Integer, nullable=False),
        sa.Column("readiness", sa.String(20), nullable=False),
        sa.Column("notes", sa.Text),
        sa.UniqueConstraint("position_id", "priority", name="uq_succession_position_priority"),
    )


def downgrade() -> None:
    op.drop_table("succession_candidates")
    op.drop_table("succession_plans")
