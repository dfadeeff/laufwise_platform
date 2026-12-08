"""template link_umzug: the one mail at cutover that replaces Cockpit's /booking/ links (audit 06 #1)

Arrives unapproved: TLI approves the text before anything goes out.

Revision ID: c3d8f1a2b947
Revises: b7c3e9a1d842
"""

import sqlalchemy as sa
from alembic import op

revision = "c3d8f1a2b947"
down_revision = "b7c3e9a1d842"
branch_labels = None
depends_on = None

BETREFF = "OXG Glasfaserausbau – Ihr Termin am {{termin}}: neuer Link"
TEXT = """{{anrede}},

für das Objekt {{adresse}} steht folgender Termin:

{{termin}}

Wir haben unser Terminsystem umgestellt. Der Link aus unseren früheren E-Mails funktioniert deshalb nicht mehr. Ihr Termin bleibt unverändert bestehen.

Über diesen neuen Link können Sie den Termin ansehen, verschieben oder absagen:
{{buchungslink}}

Referenz: {{referenz}}"""


def upgrade() -> None:
    op.execute(sa.text("insert into vorlage (art, betreff, text, version, freigegeben, geaendert_am) "
                       "values ('link_umzug', :b, :t, 1, false, now()) on conflict (art) do nothing").bindparams(b=BETREFF, t=TEXT))
    op.execute(sa.text("insert into vorlage_version (art, version, betreff, text, gespeichert_am, gespeichert_von) "
                       "values ('link_umzug', 1, :b, :t, now(), 'System') on conflict do nothing").bindparams(b=BETREFF, t=TEXT))


def downgrade() -> None:
    op.execute("delete from vorlage_version where art = 'link_umzug'")
    op.execute("delete from vorlage where art = 'link_umzug'")
