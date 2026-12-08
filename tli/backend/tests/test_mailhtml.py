"""Audit 06 #7: every mail also goes out as HTML, built by Cockpit's layout rules (spec 05 R27) from the same
template, so text and HTML never say different things."""

from __future__ import annotations

from app.domain.mailhtml import render_html
from app.domain.vorlagen import MailKontext, ObjektKontext, render

O = ObjektKontext(adresse="Ahornweg 3, 47000 Teststadt", strasse="Ahornweg 3", plz_ort="47000 Teststadt", we=6,
                  referenz="TLI-1A2B3C4D", buchungslink="https://termin.example/b/abc",
                  vorschlag_text="Dienstag, 15.12.2026, 10:00–10:30 Uhr", bestaetigungslink="https://termin.example/b/abc?ok=1")
K = MailKontext(objekte=[O], kontaktname="Frau <Test>", anrede="Sehr geehrte Damen und Herren",
                fusszeilen=("Ihr Ansprechpartner: Max Muster, Tel. 0203 123",))
TEXT = """## OXG Glasfaserausbau
# Ihr Termin zur Auskundung

Guten Tag {{kontaktname}},

für {{adresse}} schlagen wir vor:

{{terminvorschlag}}

{{bestaetigungslink}}

Oder selbst wählen:
{{buchungslink}}

Mit freundlichen Grüßen

TLI-Technik GmbH
Terminierung"""


def test_bausteine():
    h = render_html("Betreff", TEXT, K, logos=["links"])
    assert '<img src="cid:logo_links"' in h
    assert "<h1" in h and "Ihr Termin zur Auskundung" in h and "OXG Glasfaserausbau" in h
    assert "Frau &lt;Test&gt;" in h  # escaped, never raw HTML from the list
    assert 'class="terminbox"' in h and "Unser Terminvorschlag" in h and "Dienstag, 15.12.2026" in h
    assert 'href="https://termin.example/b/abc?ok=1"' in h and "Diesen Termin bestätigen" in h
    assert 'href="https://termin.example/b/abc"' in h
    assert 'class="signatur"' in h and "TLI-Technik GmbH" in h
    assert "Ihr Ansprechpartner: Max Muster" in h


def test_gleicher_inhalt_wie_text():
    _, text = render("Betreff", TEXT, K)
    h = render_html("Betreff", TEXT, K, logos=[])
    for zeile in ("Dienstag, 15.12.2026, 10:00–10:30 Uhr", "Ahornweg 3, 47000 Teststadt", "Terminierung"):
        assert zeile in text and zeile in h
    assert "<img" not in h  # no logo, no empty frame
