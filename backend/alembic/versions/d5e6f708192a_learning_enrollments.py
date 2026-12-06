"""Add training course details and employee enrollments."""

import sqlalchemy as sa
from alembic import op

revision = "d5e6f708192a"
down_revision = "c4d5e6f70819"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "training_course_details",
        sa.Column("course_id", sa.Integer, sa.ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("department_id", sa.Integer, sa.ForeignKey("departments.id", ondelete="SET NULL")),
        sa.Column("description", sa.Text),
        sa.Column("external_url", sa.String(2048)),
    )
    op.create_index("ix_training_course_details_department_id", "training_course_details", ["department_id"])
    op.create_table(
        "course_enrollments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("employee_id", sa.Integer, sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("course_id", sa.Integer, sa.ForeignKey("training_courses.id"), nullable=False),
        sa.Column("enrolled_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("enrolled_on", sa.Date, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.UniqueConstraint("employee_id", "course_id", name="uq_course_enrollment_employee_course"),
    )


def downgrade() -> None:
    op.drop_table("course_enrollments")
    op.drop_index("ix_training_course_details_department_id", table_name="training_course_details")
    op.drop_table("training_course_details")
