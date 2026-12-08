"""HTML mails with logos (audit 06 #7): the HTML of each queued mail, and the two logos (left: network
operator, right: company) the office uploads in the settings.

Revision ID: e8b3f6a1d905
Revises: d4e7a2c5f118
"""

import sqlalchemy as sa
from alembic import op

revision = "e8b3f6a1d905"
down_revision = "d4e7a2c5f118"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("postausgang", sa.Column("html", sa.Text()))
    op.create_table(
        "logo",
        sa.Column("pos", sa.String(10), primary_key=True),  # links | rechts
        sa.Column("content_type", sa.String(40), nullable=False),
        sa.Column("daten", sa.LargeBinary(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("geaendert_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("geaendert_von", sa.String(120), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("logo")
    op.drop_column("postausgang", "html")
