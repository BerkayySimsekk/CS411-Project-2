"""Link candidate onboarding reviews to workflows and Core HR documents."""

from alembic import op
import sqlalchemy as sa

revision = "f12e58a6bb31"
down_revision = ("d4e9b02f5c31", "c62f5e0a2184")
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "onboarding_reviews",
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidates.id"), primary_key=True),
        sa.Column(
            "workflow_request_id",
            sa.Integer(),
            sa.ForeignKey("workflow_requests.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("assignee_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "document_id",
            sa.Integer(),
            sa.ForeignKey("employee_documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        if_not_exists=True,
    )
    op.create_index(
        "ix_onboarding_reviews_assignee_user_id",
        "onboarding_reviews",
        ["assignee_user_id"],
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_table("onboarding_reviews")
