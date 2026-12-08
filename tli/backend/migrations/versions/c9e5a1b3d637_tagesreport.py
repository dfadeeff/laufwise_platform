"""block C: daily report snapshots (versioned per day; rows stored compressed)

Revision ID: c9e5a1b3d637
Revises: b8d4f0a1c526
"""
from alembic import op
import sqlalchemy as sa


revision = 'c9e5a1b3d637'
down_revision = 'b8d4f0a1c526'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'tagesreport',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('datum', sa.Date(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('erzeugt_am', sa.DateTime(timezone=True), nullable=False),
        sa.Column('erzeugt_von', sa.String(200), nullable=False),
        sa.Column('kopf', sa.JSON(), nullable=False),
        sa.Column('zeilen', sa.LargeBinary(), nullable=False),  # zlib(JSON list), one row per object
        sa.UniqueConstraint('datum', 'version', name='uq_tagesreport_datum_version'),
    )


def downgrade() -> None:
    op.drop_table('tagesreport')
