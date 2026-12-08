"""Working time per weekday with breaks (audit 06 #16).

Revision ID: f2c7d9e4a610
Revises: e8b3f6a1d905
"""

import sqlalchemy as sa
from alembic import op

revision = "f2c7d9e4a610"
down_revision = "e8b3f6a1d905"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ressource", sa.Column("zeitplan", sa.JSON()))


def downgrade() -> None:
    op.drop_column("ressource", "zeitplan")
