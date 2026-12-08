"""support reports with a message thread

Revision ID: e3a7c5d9f182
Revises: d1f6b2c4e748
"""

import sqlalchemy as sa
from alembic import op

revision = "e3a7c5d9f182"
down_revision = "d1f6b2c4e748"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "support_meldung",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("art", sa.String(20), nullable=False),
        sa.Column("bereich", sa.String(30), nullable=False),
        sa.Column("beschreibung", sa.Text, nullable=False),
        sa.Column("beispiel", sa.Text),
        sa.Column("seite", sa.String(200)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("eingegangen_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("frist_bis", sa.DateTime(timezone=True)),
        sa.Column("geloest_am", sa.DateTime(timezone=True)),
        sa.Column("gemeldet_von", sa.String(120), nullable=False),
        sa.Column("schluessel", sa.String(64), nullable=False, unique=True),
        sa.Column("version", sa.Integer, nullable=False),
    )
    op.create_table(
        "support_nachricht",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("meldung_id", sa.Uuid(), sa.ForeignKey("support_meldung.id"), nullable=False, index=True),
        sa.Column("zeit", sa.DateTime(timezone=True), nullable=False),
        sa.Column("von", sa.String(120), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("status_nachher", sa.String(20)),
    )


def downgrade() -> None:
    op.drop_table("support_nachricht")
    op.drop_table("support_meldung")
