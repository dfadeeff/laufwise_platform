"""vorlage_version: history of every saved template text

Revision ID: d1f6b2c4e748
Revises: c9e5a1b3d637
"""

import sqlalchemy as sa
from alembic import op

revision = "d1f6b2c4e748"
down_revision = "c9e5a1b3d637"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "vorlage_version",
        sa.Column("art", sa.String(40), primary_key=True),
        sa.Column("version", sa.Integer, primary_key=True),
        sa.Column("betreff", sa.Text, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("gespeichert_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("gespeichert_von", sa.String(120), nullable=False),
        sa.Column("freigegeben_am", sa.DateTime(timezone=True)),
        sa.Column("freigegeben_von", sa.String(120)),
    )
    # the text in use today is the first known version; earlier Cockpit texts are not in the archive
    op.execute("""insert into vorlage_version (art, version, betreff, text, gespeichert_am, gespeichert_von, freigegeben_am, freigegeben_von)
                  select art, version, betreff, text, geaendert_am, 'Cockpit-Übernahme',
                         case when freigegeben then geaendert_am end, case when freigegeben then coalesce(freigegeben_von, 'Cockpit') end
                  from vorlage""")


def downgrade() -> None:
    op.drop_table("vorlage_version")
