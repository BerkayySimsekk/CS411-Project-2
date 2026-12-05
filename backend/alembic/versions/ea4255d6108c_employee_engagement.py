"""Publish pulse surveys and store peer recognition."""

from alembic import op
import sqlalchemy as sa

revision = "ea4255d6108c"
down_revision = "b8749a0c8e22"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pulse_surveys",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(140), nullable=False),
        sa.Column("question", sa.String(400), nullable=False),
        sa.Column("published_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        if_not_exists=True,
    )
    columns = sa.inspect(op.get_bind()).get_columns("pulse_survey_responses")
    if not any(column["name"] == "survey_id" for column in columns):
        with op.batch_alter_table("pulse_survey_responses") as batch:
            batch.add_column(sa.Column("survey_id", sa.Integer(), nullable=True))
            batch.create_foreign_key("fk_pulse_survey_response_survey", "pulse_surveys", ["survey_id"], ["id"])
            batch.create_unique_constraint("uq_pulse_response_survey_employee", ["survey_id", "employee_id"])
    op.create_table(
        "peer_recognitions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sender_employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("recipient_employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        if_not_exists=True,
    )
    op.create_index(
        "ix_peer_recognitions_recipient_employee_id",
        "peer_recognitions",
        ["recipient_employee_id"],
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_table("peer_recognitions")
    with op.batch_alter_table("pulse_survey_responses") as batch:
        batch.drop_constraint("uq_pulse_response_survey_employee", type_="unique")
        batch.drop_constraint("fk_pulse_survey_response_survey", type_="foreignkey")
        batch.drop_column("survey_id")
    op.drop_table("pulse_surveys")
