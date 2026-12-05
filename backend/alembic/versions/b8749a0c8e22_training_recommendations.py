"""Add a Talent course catalog and HR-reviewed training recommendations."""

from alembic import op
import sqlalchemy as sa

revision = "b8749a0c8e22"
down_revision = "f12e58a6bb31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "training_courses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        if_not_exists=True,
    )
    op.create_table(
        "training_course_skills",
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("skill_id", sa.Integer(), sa.ForeignKey("skills.id"), primary_key=True),
        if_not_exists=True,
    )
    op.create_table(
        "training_recommendations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("training_courses.id"), nullable=False),
        sa.Column("course_title", sa.String(160), nullable=False),
        sa.Column("skill_gaps", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("employee_id", "course_id", name="uq_training_recommendation_employee_course"),
        if_not_exists=True,
    )
    op.create_index(
        "ix_training_recommendations_employee_id",
        "training_recommendations",
        ["employee_id"],
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_table("training_recommendations")
    op.drop_table("training_course_skills")
    op.drop_table("training_courses")
