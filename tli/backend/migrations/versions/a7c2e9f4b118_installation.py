"""stage 2: installation phase per object, multi-day bookings, access check, Aushang tick, link kind

Revision ID: a7c2e9f4b118
Revises: e3a7c5d9f182
"""

import sqlalchemy as sa
from alembic import op

revision = "a7c2e9f4b118"
down_revision = "e3a7c5d9f182"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # gesperrt (wartet auf Freigabe) | offen | in_terminierung | terminiert | erledigt | zugang_gescheitert
    op.add_column("objekt", sa.Column("installation_status", sa.String(20), nullable=False, server_default="gesperrt"))
    op.add_column("objekt", sa.Column("installation_freigegeben_am", sa.DateTime(timezone=True)))
    op.create_index("ix_objekt_installation_status", "objekt", ["installation_status"])
    op.add_column("buchung", sa.Column("tage", sa.JSON()))  # installation: the working days it covers
    op.add_column("buchung", sa.Column("personenstunden", sa.Float()))
    op.add_column("buchung", sa.Column("zugang_bestaetigt_am", sa.DateTime(timezone=True)))
    op.add_column("buchung", sa.Column("zugang_bestaetigt_von", sa.String(120)))
    op.add_column("buchung", sa.Column("rueckmeldung", sa.JSON()))
    op.add_column("buchung", sa.Column("ausgehaengt_am", sa.DateTime(timezone=True)))
    op.add_column("buchungslink", sa.Column("art", sa.String(20), nullable=False, server_default="erkundung"))


def downgrade() -> None:
    op.drop_column("buchungslink", "art")
    for c in ("ausgehaengt_am", "rueckmeldung", "zugang_bestaetigt_von", "zugang_bestaetigt_am", "personenstunden", "tage"):
        op.drop_column("buchung", c)
    op.drop_index("ix_objekt_installation_status", table_name="objekt")
    op.drop_column("objekt", "installation_freigegeben_am")
    op.drop_column("objekt", "installation_status")
