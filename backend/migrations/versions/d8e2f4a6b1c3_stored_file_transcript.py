"""a stored file keeps the word-for-word copy of a scan

A scanned lease has no text, so nothing an assessment quoted from it could be checked: NK-05, the
first real case, failed on that. A vision model copies such a file out once; the copy is kept with
the file and quotes are checked against it.

Revision ID: d8e2f4a6b1c3
Revises: b2d3e4f5a6c7
Create Date: 2026-11-29 00:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d8e2f4a6b1c3"
down_revision: Union[str, None] = "b2d3e4f5a6c7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("stored_file", sa.Column("transcript", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("stored_file", "transcript")
