"""candidate phone, cv file, and score source

Revision ID: d4e9b02f5c31
Revises: c3d8a91e4b20
Create Date: 2026-12-05 19:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4e9b02f5c31"
down_revision: Union[str, None] = "c3d8a91e4b20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("candidates", schema=None) as batch_op:
        batch_op.add_column(sa.Column("phone", sa.String(length=40), nullable=True))
        batch_op.add_column(sa.Column("cv_filename", sa.String(length=255), nullable=True))
        batch_op.add_column(sa.Column("cv_storage_path", sa.String(length=500), nullable=True))
        batch_op.add_column(sa.Column("cv_mime", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("score_source", sa.String(length=16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("candidates", schema=None) as batch_op:
        batch_op.drop_column("score_source")
        batch_op.drop_column("cv_mime")
        batch_op.drop_column("cv_storage_path")
        batch_op.drop_column("cv_filename")
        batch_op.drop_column("phone")
