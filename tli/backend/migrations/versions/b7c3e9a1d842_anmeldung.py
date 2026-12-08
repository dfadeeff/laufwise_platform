"""benutzer, sitzung, anmeldung: sign-in with Entra ID (stage 4e, ADR-0003)

Revision ID: b7c3e9a1d842
Revises: a4e8d2f6c510
"""

import sqlalchemy as sa
from alembic import op

revision = "b7c3e9a1d842"
down_revision = "a4e8d2f6c510"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "benutzer",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("oid", sa.String(64), unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("rolle", sa.String(20), nullable=False),
        sa.Column("aktiv", sa.Boolean(), nullable=False),
        sa.Column("angelegt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("angelegt_von", sa.String(200), nullable=False),
        sa.Column("zuletzt_am", sa.DateTime(timezone=True)),
        sa.Column("version", sa.Integer(), nullable=False),
    )
    op.create_table(
        "sitzung",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("benutzer_id", sa.Uuid(), sa.ForeignKey("benutzer.id"), nullable=False, index=True),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("zuletzt_am", sa.DateTime(timezone=True), nullable=False),
        sa.Column("geraet", sa.String(300)),
    )
    op.create_table(
        "anmeldung",
        sa.Column("state", sa.String(64), primary_key=True),
        sa.Column("nonce", sa.String(64), nullable=False),
        sa.Column("verifier", sa.String(128), nullable=False),
        sa.Column("ziel", sa.String(500), nullable=False),
        sa.Column("erstellt_am", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("anmeldung")
    op.drop_table("sitzung")
    op.drop_table("benutzer")
