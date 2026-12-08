"""terminplan: projekt.frist, buchung.status_vor_konflikt, leiter.lauf

Revision ID: d41a7e2b9c10
Revises: c0979cc2f698
"""
from alembic import op
import sqlalchemy as sa


revision = 'd41a7e2b9c10'
down_revision = 'c0979cc2f698'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # "Terminiert bis": after this day the booking page and the Terminplan offer nothing (Cockpit R50).
    # Lives on the project until block C brings import lists.
    op.add_column('projekt', sa.Column('frist', sa.Date(), nullable=True))
    # What an inherited double booking was before it became `konflikt` (to keep it when the other one goes).
    op.add_column('buchung', sa.Column('status_vor_konflikt', sa.String(20), nullable=True))
    # Which Terminplan run started the ladder ("Terminplan stoppen" works per run).
    op.add_column('leiter', sa.Column('lauf', sa.String(40), nullable=True))
    op.create_index('ix_leiter_lauf', 'leiter', ['lauf'])


def downgrade() -> None:
    op.drop_index('ix_leiter_lauf', 'leiter')
    op.drop_column('leiter', 'lauf')
    op.drop_column('buchung', 'status_vor_konflikt')
    op.drop_column('projekt', 'frist')
