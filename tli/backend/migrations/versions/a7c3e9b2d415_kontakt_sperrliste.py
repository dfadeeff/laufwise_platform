"""block C: contact block list (name, company, e-mail or @domain; for all projects and future imports)

Revision ID: a7c3e9b2d415
Revises: f2a9d4c7e310
"""
from alembic import op
import sqlalchemy as sa


revision = 'a7c3e9b2d415'
down_revision = 'f2a9d4c7e310'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'kontakt_sperrliste',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('eintrag', sa.String(320), nullable=False),
        sa.Column('art', sa.String(10), nullable=False),  # name | email | domain
        sa.Column('notiz', sa.Text(), nullable=True),
        sa.Column('angelegt_am', sa.DateTime(timezone=True), nullable=False),
        sa.Column('angelegt_von', sa.String(200), nullable=False),
    )
    op.create_index('ix_kontakt_sperrliste_eintrag', 'kontakt_sperrliste', [sa.text('lower(eintrag)')], unique=True)


def downgrade() -> None:
    op.drop_table('kontakt_sperrliste')
