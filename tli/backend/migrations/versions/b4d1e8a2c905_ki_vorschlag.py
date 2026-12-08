"""ki_vorschlag: what the language model read in an owner's reply (stage 3)

Revision ID: b4d1e8a2c905
Revises: a7c2e9f4b118
"""

import sqlalchemy as sa
from alembic import op

revision = "b4d1e8a2c905"
down_revision = "a7c2e9f4b118"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ki_vorschlag",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("klaerfall_id", sa.Uuid(), sa.ForeignKey("klaerfall.id"), nullable=False, index=True),
        sa.Column("eingang_id", sa.Uuid(), sa.ForeignKey("eingang.id"), nullable=False, index=True),
        sa.Column("objekt_id", sa.Uuid(), sa.ForeignKey("objekt.id"), nullable=True, index=True),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("modell", sa.String(60), nullable=False),
        sa.Column("prompt_version", sa.String(20), nullable=False),
        sa.Column("absicht", sa.String(30), nullable=False, index=True),
        sa.Column("eindeutig", sa.Boolean(), nullable=False),
        sa.Column("ergebnis", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="offen", index=True),
        sa.Column("entschieden_am", sa.DateTime(timezone=True)),
        sa.Column("entschieden_von", sa.String(120)),
        sa.Column("entscheidung", sa.JSON()),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    # one open proposal per case: a second run replaces it (the old one becomes `veraltet`)
    op.create_index("ki_vorschlag_ein_offener", "ki_vorschlag", ["klaerfall_id"], unique=True,
                    postgresql_where=sa.text("status = 'offen'"))


def downgrade() -> None:
    op.drop_table("ki_vorschlag")
