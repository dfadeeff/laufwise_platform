"""Objects remember the import run that brought them in, to plan one list at a time (audit 06 #23).

Revision ID: d7a2e9c4b836
Revises: c3f9a7d2e514
"""

import sqlalchemy as sa
from alembic import op

revision = "d7a2e9c4b836"
down_revision = "c3f9a7d2e514"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("objekt", sa.Column("import_lauf_id", sa.Uuid()))
    op.create_index("ix_objekt_import_lauf_id", "objekt", ["import_lauf_id"])


def downgrade() -> None:
    op.drop_index("ix_objekt_import_lauf_id", "objekt")
    op.drop_column("objekt", "import_lauf_id")
