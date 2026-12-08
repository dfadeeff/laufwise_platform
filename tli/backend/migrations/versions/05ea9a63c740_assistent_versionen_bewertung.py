"""assistent_versionen_bewertung

Revision ID: 05ea9a63c740
Revises: 18416418c23e
Create Date: 2026-12-08 13:32:21.887336
"""
from alembic import op
import sqlalchemy as sa


revision = '05ea9a63c740'
down_revision = '18416418c23e'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("assistent_regel", sa.Column("versionen", sa.JSON(), server_default="[]", nullable=False))
    op.add_column("assistent_nachricht", sa.Column("bewertung", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("assistent_nachricht", "bewertung")
    op.drop_column("assistent_regel", "versionen")
