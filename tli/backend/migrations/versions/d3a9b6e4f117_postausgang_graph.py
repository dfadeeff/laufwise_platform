"""postausgang: draft id, Internet-Message-ID and attempts for sending through Microsoft Graph (stage 4)

Revision ID: d3a9b6e4f117
Revises: c8e2f1a7d406
"""

import sqlalchemy as sa
from alembic import op

revision = "d3a9b6e4f117"
down_revision = "c8e2f1a7d406"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("postausgang", sa.Column("graph_entwurf_id", sa.Text()))
    op.add_column("postausgang", sa.Column("internet_message_id", sa.Text()))
    op.add_column("postausgang", sa.Column("sendeversuche", sa.Integer(), nullable=False, server_default="0"))
    op.create_unique_constraint("postausgang_internet_message_id_key", "postausgang", ["internet_message_id"])


def downgrade() -> None:
    op.drop_constraint("postausgang_internet_message_id_key", "postausgang")
    for c in ("sendeversuche", "internet_message_id", "graph_entwurf_id"):
        op.drop_column("postausgang", c)
