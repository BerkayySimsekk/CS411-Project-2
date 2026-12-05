"""Add scope and shared_group_id to GoalOKR."""

from alembic import op
import sqlalchemy as sa

revision = "c4d5e6f70819"
down_revision = "b2c3d4e5f607"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("goal_okrs") as batch:
        batch.add_column(
            sa.Column("scope", sa.String(16), nullable=False, server_default="PERSONAL")
        )
        batch.add_column(sa.Column("shared_group_id", sa.String(36), nullable=True))
        batch.create_index("ix_goal_okrs_scope", ["scope"])
        batch.create_index("ix_goal_okrs_shared_group_id", ["shared_group_id"])


def downgrade() -> None:
    with op.batch_alter_table("goal_okrs") as batch:
        batch.drop_index("ix_goal_okrs_shared_group_id")
        batch.drop_index("ix_goal_okrs_scope")
        batch.drop_column("shared_group_id")
        batch.drop_column("scope")
