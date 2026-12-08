"""excel_ziel, excel_zelle, excel_konflikt: status written back into the customer's Excel lists (stage 4d)

Revision ID: a4e8d2f6c510
Revises: f7b2c4d9e331
"""

import sqlalchemy as sa
from alembic import op

revision = "a4e8d2f6c510"
down_revision = "f7b2c4d9e331"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "excel_ziel",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column("web_url", sa.Text(), nullable=False),
        sa.Column("drive_id", sa.String(200), nullable=False),
        sa.Column("item_id", sa.String(200), nullable=False),
        sa.Column("blatt", sa.String(200), nullable=False),
        sa.Column("anker_spalte", sa.String(200), nullable=False),
        sa.Column("regeln", sa.JSON(), nullable=False),
        sa.Column("farben", sa.JSON(), nullable=False),
        sa.Column("farben_aktiv", sa.Boolean(), nullable=False),
        sa.Column("aktiv", sa.Boolean(), nullable=False),
        sa.Column("regeln_stand", sa.Integer(), nullable=False),
        sa.Column("vorschau_stand", sa.Integer()),
        sa.Column("vorschau_am", sa.DateTime(timezone=True)),
        sa.Column("vorschau", sa.JSON()),
        sa.Column("gelesen_am", sa.DateTime(timezone=True)),
        sa.Column("geschrieben_am", sa.DateTime(timezone=True)),
        sa.Column("letzter_fehler", sa.Text()),
        sa.Column("fehler_am", sa.DateTime(timezone=True)),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.UniqueConstraint("item_id", "blatt", name="uq_excel_ziel_blatt"),
    )
    op.create_table(
        "excel_zelle",
        sa.Column("ziel_id", sa.Uuid(), sa.ForeignKey("excel_ziel.id"), primary_key=True),
        sa.Column("objekt_id", sa.Uuid(), sa.ForeignKey("objekt.id"), primary_key=True),
        sa.Column("feld", sa.String(40), primary_key=True),
        sa.Column("wert", sa.Text()),
        sa.Column("geschrieben_am", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "excel_konflikt",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("ziel_id", sa.Uuid(), sa.ForeignKey("excel_ziel.id"), nullable=False, index=True),
        sa.Column("objekt_id", sa.Uuid(), sa.ForeignKey("objekt.id"), nullable=False, index=True),
        sa.Column("feld", sa.String(40), nullable=False),
        sa.Column("spalte", sa.String(200), nullable=False),
        sa.Column("zelle", sa.String(200), nullable=False),
        sa.Column("ist", sa.Text()),
        sa.Column("soll", sa.Text()),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("entschieden_am", sa.DateTime(timezone=True)),
        sa.Column("entschieden_durch", sa.String(120)),
        sa.Column("version", sa.Integer(), nullable=False),
    )
    # one open question per cell: a second pass updates it instead of asking twice
    op.create_index("uq_excel_konflikt_offen", "excel_konflikt", ["ziel_id", "objekt_id", "feld"], unique=True,
                    postgresql_where=sa.text("status = 'offen'"))


def downgrade() -> None:
    op.drop_table("excel_konflikt")
    op.drop_table("excel_zelle")
    op.drop_table("excel_ziel")
