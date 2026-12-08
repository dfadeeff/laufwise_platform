"""buchung kalender_uid

Revision ID: 57f8726f5594
Revises: 05ea9a63c740
Create Date: 2026-12-08 16:15:47.025159
"""
from alembic import op
import sqlalchemy as sa


revision = '57f8726f5594'
down_revision = '05ea9a63c740'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("buchung", sa.Column("kalender_uid", sa.String(80), nullable=True))


def downgrade() -> None:
    op.drop_column("buchung", "kalender_uid")
