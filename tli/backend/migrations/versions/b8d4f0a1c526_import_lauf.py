"""block C: import runs and their findings (Korrekturliste)

Revision ID: b8d4f0a1c526
Revises: a7c3e9b2d415
"""
from alembic import op
import sqlalchemy as sa


revision = 'b8d4f0a1c526'
down_revision = 'a7c3e9b2d415'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'import_lauf',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('dateiname', sa.String(300), nullable=False),
        sa.Column('sha256', sa.String(64), nullable=False),
        sa.Column('blatt', sa.String(200), nullable=False),
        sa.Column('kopfzeile', sa.Integer(), nullable=False),
        sa.Column('projekt_id', sa.Uuid(), sa.ForeignKey('projekt.id'), nullable=True),
        sa.Column('zuordnung', sa.JSON(), nullable=False),
        sa.Column('gestartet_am', sa.DateTime(timezone=True), nullable=False),
        sa.Column('von', sa.String(200), nullable=False),
        sa.Column('gelesen', sa.Integer(), nullable=False),
        sa.Column('neu', sa.Integer(), nullable=False),
        sa.Column('ergaenzt', sa.Integer(), nullable=False),
        sa.Column('unveraendert', sa.Integer(), nullable=False),
        sa.Column('zur_korrektur', sa.Integer(), nullable=False),
        sa.Column('gesperrt', sa.Integer(), nullable=False),
        sa.Column('zusammenfassung', sa.JSON(), nullable=False),
    )
    op.create_table(
        'import_befund',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('lauf_id', sa.Uuid(), sa.ForeignKey('import_lauf.id', ondelete='CASCADE'), nullable=False, index=True),
        sa.Column('zeile', sa.Integer(), nullable=False),
        sa.Column('feld', sa.String(40), nullable=False),
        sa.Column('art', sa.String(10), nullable=False),  # fehler (row not imported) | hinweis (imported, remark)
        sa.Column('code', sa.String(40), nullable=False),
        sa.Column('meldung', sa.Text(), nullable=False),
        sa.Column('wert', sa.Text(), nullable=True),
        sa.Column('objekt_id', sa.Uuid(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table('import_befund')
    op.drop_table('import_lauf')
