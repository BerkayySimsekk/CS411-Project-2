"""Add course certificate policy and completion approvals."""

import sqlalchemy as sa
from alembic import op

revision = "f708192a3b4c"
down_revision = "e6f708192a3b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_certificate_policies",
        sa.Column("course_id", sa.Integer, sa.ForeignKey("training_courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("issuer", sa.String(160), nullable=False),
    )
    op.create_table(
        "completion_approvals",
        sa.Column("enrollment_id", sa.Integer, sa.ForeignKey("course_enrollments.id"), primary_key=True),
        sa.Column("approved_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("approved_on", sa.Date, nullable=False),
        sa.Column("levels", sa.JSON, nullable=False),
        sa.Column("certificate_reference", sa.String(40), nullable=True),
        sa.Column("certificate_issuer", sa.String(160), nullable=True),
        sa.Column("recipient_name", sa.String(255), nullable=False),
        sa.Column("course_title", sa.String(160), nullable=False),
        sa.UniqueConstraint("certificate_reference", name="uq_completion_certificate_reference"),
    )


def downgrade() -> None:
    op.drop_table("completion_approvals")
    op.drop_table("course_certificate_policies")
