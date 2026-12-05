"""Add measurable target fields to GoalOKR."""

from alembic import op
import sqlalchemy as sa

revision = "b2c3d4e5f607"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("goal_okrs") as batch:
        batch.add_column(sa.Column("metric_label", sa.String(80), nullable=True))
        batch.add_column(sa.Column("metric_target", sa.Float(), nullable=True))
        batch.add_column(sa.Column("metric_current", sa.Float(), nullable=True))
        batch.add_column(sa.Column("due_date", sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("goal_okrs") as batch:
        batch.drop_column("due_date")
        batch.drop_column("metric_current")
        batch.drop_column("metric_target")
        batch.drop_column("metric_label")
