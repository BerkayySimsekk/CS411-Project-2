"""Add course assessment versions and attempts."""

import sqlalchemy as sa
from alembic import op

revision = "e6f708192a3b"
down_revision = "d5e6f708192a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_assessments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("course_id", sa.Integer, sa.ForeignKey("training_courses.id"), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("passing_score", sa.Integer, nullable=False),
        sa.Column("questions", sa.JSON, nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("course_id", "version", name="uq_course_assessment_version"),
    )
    op.create_table(
        "assessment_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("enrollment_id", sa.Integer, sa.ForeignKey("course_enrollments.id"), nullable=False),
        sa.Column("assessment_id", sa.Integer, sa.ForeignKey("course_assessments.id"), nullable=False),
        sa.Column("correct_count", sa.Integer, nullable=False),
        sa.Column("passed", sa.Boolean, nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_assessment_attempts_enrollment_id", "assessment_attempts", ["enrollment_id"])


def downgrade() -> None:
    op.drop_table("assessment_attempts")
    op.drop_table("course_assessments")
