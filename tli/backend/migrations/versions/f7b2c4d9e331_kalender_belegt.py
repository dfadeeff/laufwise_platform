"""kalender_belegt: busy time read from the resources' Outlook calendars (stage 4c)

Revision ID: f7b2c4d9e331
Revises: e5c1d8a3b229
"""

import sqlalchemy as sa
from alembic import op

revision = "f7b2c4d9e331"
down_revision = "e5c1d8a3b229"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kalender_belegt",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("ressource_id", sa.Uuid(), sa.ForeignKey("ressource.id"), nullable=False, index=True),
        sa.Column("beginnt", sa.DateTime(timezone=True), nullable=False),
        sa.Column("endet", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("kalender_belegt")
