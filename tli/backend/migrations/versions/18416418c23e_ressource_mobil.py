"""ressource_mobil

Revision ID: 18416418c23e
Revises: d7a2e9c4b836
Create Date: 2026-12-08 13:13:53.807360
"""
from alembic import op
import sqlalchemy as sa


revision = '18416418c23e'
down_revision = 'd7a2e9c4b836'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("ressource", sa.Column("mobil", sa.String(40), nullable=True))


def downgrade() -> None:
    op.drop_column("ressource", "mobil")
