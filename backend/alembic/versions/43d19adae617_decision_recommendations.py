"""Store HR decision-support evidence and review decisions."""

from alembic import op
import sqlalchemy as sa

revision = "43d19adae617"
down_revision = "ea4255d6108c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "decision_recommendations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("findings", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("kind", "subject_id", "fingerprint", name="uq_decision_recommendation_snapshot"),
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_table("decision_recommendations")
