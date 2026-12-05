"""Add GoalOKR and Feedback360 tables; unique performance review per period."""

from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f6"
down_revision = "f3c8e1a70b22"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "goal_okrs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("review_period", sa.String(24), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("target_text", sa.Text(), nullable=False),
        sa.Column("progress_pct", sa.Float(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_goal_okrs_employee_id", "goal_okrs", ["employee_id"])
    op.create_index("ix_goal_okrs_review_period", "goal_okrs", ["review_period"])
    op.create_index("ix_goal_okrs_status", "goal_okrs", ["status"])

    op.create_table(
        "feedback_360",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("subject_employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("author_employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("review_period", sa.String(24), nullable=False),
        sa.Column("relationship", sa.String(16), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "subject_employee_id",
            "author_employee_id",
            "review_period",
            name="uq_feedback_360_subject_author_period",
        ),
    )
    op.create_index("ix_feedback_360_subject_employee_id", "feedback_360", ["subject_employee_id"])
    op.create_index("ix_feedback_360_author_employee_id", "feedback_360", ["author_employee_id"])
    op.create_index("ix_feedback_360_review_period", "feedback_360", ["review_period"])

    # Seed data already has one review per employee for 2026-H1; enforce going forward.
    with op.batch_alter_table("performance_reviews") as batch:
        batch.create_unique_constraint(
            "uq_performance_reviews_employee_period",
            ["employee_id", "review_period"],
        )


def downgrade() -> None:
    with op.batch_alter_table("performance_reviews") as batch:
        batch.drop_constraint("uq_performance_reviews_employee_period", type_="unique")
    op.drop_table("feedback_360")
    op.drop_table("goal_okrs")
