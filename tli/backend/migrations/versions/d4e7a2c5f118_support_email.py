"""support report: the reporter's address, so an answer can reach them by mail (audit 06 #8)

Revision ID: d4e7a2c5f118
Revises: c3d8f1a2b947
"""

import sqlalchemy as sa
from alembic import op

revision = "d4e7a2c5f118"
down_revision = "c3d8f1a2b947"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("support_meldung", sa.Column("gemeldet_email", sa.String(320)))


def downgrade() -> None:
    op.drop_column("support_meldung", "gemeldet_email")
