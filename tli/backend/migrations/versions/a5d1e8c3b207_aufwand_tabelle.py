"""Experience tables for person-hours (audit 06 #18).

Revision ID: a5d1e8c3b207
Revises: f2c7d9e4a610
"""

import sqlalchemy as sa
from alembic import op

revision = "a5d1e8c3b207"
down_revision = "f2c7d9e4a610"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "aufwand_tabelle",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("nummer", sa.Integer(), nullable=False, unique=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("zeilen_gelesen", sa.Integer(), nullable=False),
        sa.Column("tatsaechlich", sa.Integer(), nullable=False),
        sa.Column("geschaetzt", sa.Integer(), nullable=False),
        sa.Column("zellen", sa.JSON(), nullable=False),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("erstellt_von", sa.String(120), nullable=False),
        sa.Column("entschieden_am", sa.DateTime(timezone=True)),
        sa.Column("entschieden_von", sa.String(120)),
    )
    # at most one released table at a time
    op.create_index("ein_freigegebene_tabelle", "aufwand_tabelle", ["status"], unique=True,
                    postgresql_where=sa.text("status = 'freigegeben'"))


def downgrade() -> None:
    op.drop_table("aufwand_tabelle")
