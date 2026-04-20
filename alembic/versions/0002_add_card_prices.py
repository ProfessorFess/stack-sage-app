"""add card price columns

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-16 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("cards", sa.Column("prices_usd", sa.String(length=20), nullable=True))
    op.add_column("cards", sa.Column("prices_usd_foil", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("cards", "prices_usd_foil")
    op.drop_column("cards", "prices_usd")
