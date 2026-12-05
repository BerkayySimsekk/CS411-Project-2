"""talent ats scorecards and hired employee link

Revision ID: c3d8a91e4b20
Revises: 9c4a2e71b801
Create Date: 2026-12-05 18:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3d8a91e4b20"
down_revision: Union[str, None] = "9c4a2e71b801"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("candidates", schema=None) as batch_op:
        batch_op.add_column(sa.Column("hired_employee_id", sa.Integer(), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_candidates_hired_employee_id"),
            ["hired_employee_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_candidates_hired_employee_id",
            "employees",
            ["hired_employee_id"],
            ["id"],
        )

    op.create_table(
        "interview_scorecards",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("candidate_id", sa.Integer(), nullable=False),
        sa.Column("interviewer_employee_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["candidate_id"], ["candidates.id"]),
        sa.ForeignKeyConstraint(["interviewer_employee_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_interview_scorecards_id"), "interview_scorecards", ["id"], unique=False
    )
    op.create_index(
        op.f("ix_interview_scorecards_candidate_id"),
        "interview_scorecards",
        ["candidate_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_interview_scorecards_interviewer_employee_id"),
        "interview_scorecards",
        ["interviewer_employee_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_interview_scorecards_interviewer_employee_id"), table_name="interview_scorecards")
    op.drop_index(op.f("ix_interview_scorecards_candidate_id"), table_name="interview_scorecards")
    op.drop_index(op.f("ix_interview_scorecards_id"), table_name="interview_scorecards")
    op.drop_table("interview_scorecards")
    with op.batch_alter_table("candidates", schema=None) as batch_op:
        batch_op.drop_constraint("fk_candidates_hired_employee_id", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_candidates_hired_employee_id"))
        batch_op.drop_column("hired_employee_id")
