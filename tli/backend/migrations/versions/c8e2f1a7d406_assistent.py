"""assistant: conversations, messages, proposals awaiting approval, approved rules (stage 3b)

Revision ID: c8e2f1a7d406
Revises: b4d1e8a2c905
"""

import sqlalchemy as sa
from alembic import op

revision = "c8e2f1a7d406"
down_revision = "b4d1e8a2c905"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistent_unterhaltung",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("titel", sa.String(120), nullable=False),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("aktualisiert_am", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("erstellt_von", sa.String(120), nullable=False),
        sa.Column("verlauf", sa.JSON(), nullable=False),
        sa.Column("bekannte_ids", sa.JSON(), nullable=False),
        sa.Column("laeuft_seit", sa.DateTime(timezone=True)),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_table(
        "assistent_nachricht",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("unterhaltung_id", sa.Uuid(), sa.ForeignKey("assistent_unterhaltung.id"), nullable=False, index=True),
        sa.Column("rolle", sa.String(20), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("werkzeuge", sa.JSON(), nullable=False),
        sa.Column("modell", sa.String(60)),
    )
    op.create_table(
        "assistent_freigabe",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("unterhaltung_id", sa.Uuid(), sa.ForeignKey("assistent_unterhaltung.id"), nullable=False, index=True),
        sa.Column("nachricht_id", sa.Uuid(), sa.ForeignKey("assistent_nachricht.id"), index=True),
        sa.Column("art", sa.String(40), nullable=False),
        sa.Column("parameter", sa.JSON(), nullable=False),
        sa.Column("titel", sa.Text(), nullable=False),
        sa.Column("zeilen", sa.JSON(), nullable=False),
        sa.Column("wirkung", sa.Text(), nullable=False),
        sa.Column("stand", sa.String(80)),
        sa.Column("status", sa.String(20), nullable=False, server_default="offen", index=True),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("gilt_bis", sa.DateTime(timezone=True), nullable=False),
        sa.Column("entschieden_am", sa.DateTime(timezone=True)),
        sa.Column("entschieden_von", sa.String(120)),
        sa.Column("ergebnis", sa.Text()),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_table(
        "assistent_regel",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("projekt_id", sa.Uuid(), sa.ForeignKey("projekt.id")),
        sa.Column("aktiv", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("freigegeben_von", sa.String(120), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )


def downgrade() -> None:
    for t in ("assistent_regel", "assistent_freigabe", "assistent_nachricht", "assistent_unterhaltung"):
        op.drop_table(t)
