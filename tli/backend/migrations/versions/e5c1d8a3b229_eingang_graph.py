"""eingang: Internet-Message-ID for reading termin@; sync_stand for delta links (stage 4b)

Revision ID: e5c1d8a3b229
Revises: d3a9b6e4f117
"""

import sqlalchemy as sa
from alembic import op

revision = "e5c1d8a3b229"
down_revision = "d3a9b6e4f117"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("eingang", sa.Column("internet_message_id", sa.Text()))
    op.create_unique_constraint("eingang_internet_message_id_key", "eingang", ["internet_message_id"])
    op.create_table(
        "sync_stand",
        sa.Column("name", sa.String(120), primary_key=True),
        sa.Column("wert", sa.Text(), nullable=False),
        sa.Column("aktualisiert_am", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("sync_stand")
    op.drop_constraint("eingang_internet_message_id_key", "eingang")
    op.drop_column("eingang", "internet_message_id")
