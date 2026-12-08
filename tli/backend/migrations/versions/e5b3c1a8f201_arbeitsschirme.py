"""block B: posteingang (eingang), call log (anruf), Klärfall version/snooze/reply

Revision ID: e5b3c1a8f201
Revises: d41a7e2b9c10
"""
from alembic import op
import sqlalchemy as sa


revision = 'e5b3c1a8f201'
down_revision = 'd41a7e2b9c10'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'eingang',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('empfangen_am', sa.DateTime(timezone=True), nullable=False),
        sa.Column('absender', sa.String(320)),
        sa.Column('betreff', sa.Text()),
        sa.Column('klassifikation', sa.String(20), nullable=False),
        sa.Column('zuordnung', sa.String(20), nullable=False),
        sa.Column('objekt_id', sa.Uuid(), sa.ForeignKey('objekt.id')),
        sa.Column('sichtung', sa.String(20)),
        sa.Column('gesichtet_am', sa.DateTime(timezone=True)),
        sa.Column('gesichtet_durch', sa.String(120)),
        sa.Column('quarantaene_grund', sa.Text()),
        sa.Column('text', sa.Text()),
        sa.Column('zitat', sa.Text()),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('quelle', sa.String(20), nullable=False),
    )
    op.create_index('ix_eingang_empfangen_am', 'eingang', ['empfangen_am'])
    op.create_index('ix_eingang_klassifikation', 'eingang', ['klassifikation'])
    op.create_index('ix_eingang_objekt_id', 'eingang', ['objekt_id'])
    op.create_table(
        'anruf',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('objekt_id', sa.Uuid(), sa.ForeignKey('objekt.id'), nullable=False),
        sa.Column('zeit', sa.DateTime(timezone=True), nullable=False),
        sa.Column('telefon', sa.String(60)),
        sa.Column('ergebnis', sa.String(20), nullable=False),
        sa.Column('notiz', sa.Text()),
        sa.Column('akteur', sa.String(120), nullable=False),
    )
    op.create_index('ix_anruf_objekt_id', 'anruf', ['objekt_id'])
    op.create_index('ix_anruf_zeit', 'anruf', ['zeit'])
    op.add_column('klaerfall', sa.Column('version', sa.Integer(), nullable=False, server_default='1'))
    op.add_column('klaerfall', sa.Column('zurueck_bis', sa.DateTime(timezone=True)))
    op.add_column('klaerfall', sa.Column('nachricht_id', sa.Uuid(), sa.ForeignKey('eingang.id')))
    op.create_index('ix_klaerfall_nachricht_id', 'klaerfall', ['nachricht_id'])


def downgrade() -> None:
    op.drop_index('ix_klaerfall_nachricht_id', 'klaerfall')
    op.drop_column('klaerfall', 'nachricht_id')
    op.drop_column('klaerfall', 'zurueck_bis')
    op.drop_column('klaerfall', 'version')
    op.drop_table('anruf')
    op.drop_table('eingang')
