"""Day links remember what the Erkunder was told, to report later changes (audit 06 #21).

Revision ID: c3f9a7d2e514
Revises: b8e4c2f6d913
"""

import sqlalchemy as sa
from alembic import op

revision = "c3f9a7d2e514"
down_revision = "b8e4c2f6d913"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tageslink", sa.Column("gesendeter_stand", sa.JSON()))
    op.add_column("tageslink", sa.Column("aenderungen", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("tageslink", "aenderungen")
    op.drop_column("tageslink", "gesendeter_stand")
