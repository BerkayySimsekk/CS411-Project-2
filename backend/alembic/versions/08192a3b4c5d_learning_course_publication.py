"""Add course authoring and publication workflow."""

import sqlalchemy as sa
from alembic import op

revision = "08192a3b4c5d"
down_revision = "f708192a3b4c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_publications",
        sa.Column("course_id", sa.Integer, sa.ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("review_note", sa.Text, nullable=True),
    )


def downgrade() -> None:
    op.drop_table("course_publications")
