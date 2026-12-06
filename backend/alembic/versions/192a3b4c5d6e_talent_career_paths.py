"""Add Talent career paths between Core HR positions."""

import sqlalchemy as sa
from alembic import op

revision = "192a3b4c5d6e"
down_revision = "08192a3b4c5d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "career_paths",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source_position_id", sa.Integer, sa.ForeignKey("positions.id"), nullable=False),
        sa.Column("target_position_id", sa.Integer, sa.ForeignKey("positions.id"), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.UniqueConstraint("source_position_id", "target_position_id", name="uq_career_path_positions"),
        sa.CheckConstraint("source_position_id <> target_position_id", name="ck_career_path_distinct_positions"),
    )


def downgrade() -> None:
    op.drop_table("career_paths")
