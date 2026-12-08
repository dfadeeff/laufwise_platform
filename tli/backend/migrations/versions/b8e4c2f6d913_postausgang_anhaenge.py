"""PDF attachments on queued mails: Aushang and Info-Blatt with the confirmation (audit 06 #19).

Revision ID: b8e4c2f6d913
Revises: a5d1e8c3b207
"""

import sqlalchemy as sa
from alembic import op

revision = "b8e4c2f6d913"
down_revision = "a5d1e8c3b207"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("postausgang", sa.Column("anhaenge", sa.JSON()))


def downgrade() -> None:
    op.drop_column("postausgang", "anhaenge")
