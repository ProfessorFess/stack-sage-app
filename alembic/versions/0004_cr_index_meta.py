"""CR index: allow glossary ids in cr_embeddings, add app_meta

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-29 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("cr_embeddings", "rule_number", type_=sa.String(length=160), existing_nullable=False)
    op.create_table(
        "app_meta",
        sa.Column("key", sa.String(length=64), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("app_meta")
    op.execute("DELETE FROM cr_embeddings WHERE length(rule_number) > 20")
    op.alter_column("cr_embeddings", "rule_number", type_=sa.String(length=20), existing_nullable=False)
