"""block C: project lifecycle (status, resting since, version)

Revision ID: f2a9d4c7e310
Revises: e5b3c1a8f201
"""
from alembic import op
import sqlalchemy as sa


revision = 'f2a9d4c7e310'
down_revision = 'e5b3c1a8f201'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('projekt', sa.Column('status', sa.String(20), nullable=False, server_default='aktiv'))
    op.add_column('projekt', sa.Column('ruht_seit', sa.DateTime(timezone=True), nullable=True))
    op.add_column('projekt', sa.Column('version', sa.Integer(), nullable=False, server_default='1'))
    op.create_index('ix_projekt_name_lower', 'projekt', [sa.text('lower(name)')], unique=True)


def downgrade() -> None:
    op.drop_index('ix_projekt_name_lower', 'projekt')
    op.drop_column('projekt', 'version')
    op.drop_column('projekt', 'ruht_seit')
    op.drop_column('projekt', 'status')
