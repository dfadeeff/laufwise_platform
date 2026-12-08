"""Mail templates: render and check. Pure functions, no database.

Cockpit bugs this module prevents (docs/paritaet/05 §5):
- `{{objektliste}}` placed inside a sentence ("in der {{objektliste}} vereinbaren") broke the mail and
  doubled the booking link → a placeholder that renders a block must stand alone in its paragraph.
- `{{termin}}` used in a request mail, where no booking exists yet, rendered empty → placeholders that are
  empty in a template's context are errors.
- An unknown placeholder survived into the sent mail → error.
Errors block sending; warnings are shown to whoever approves the template.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

PLATZHALTER = {
    "kontaktname": "Ansprechpartner wörtlich aus der Liste (Person oder Firma)",
    "anrede": "Generische Anrede ohne Namen",
    "adresse": "Objektadresse; in einer Sammelmail eine Aufzählung",
    "wohneinheiten": "Anzahl Wohneinheiten",
    "termin": "Gebuchter Termin (nur wenn ein Termin feststeht)",
    "frist": "Bis wann gewählt werden kann (Link-Ablauf)",
    "referenz": "Referenz des Vorgangs, z. B. TLI-1A2B3C4D",
    "dauer": "Dauer: bei der Erkundung laut Terminart, bei mehrtägiger Installation die Arbeitstage",
    "zeitraum": "Tag(e) des gebuchten Termins, bei mehreren Tagen von–bis (nur wenn ein Termin feststeht)",
    "buchungslink": "Link auf die Buchungsseite",
    "terminvorschlag": "Vorgeschlagener Termin (nur in Anfragen)",
    "bestaetigungslink": "Ein-Klick-Bestätigung des Vorschlags (nur in Anfragen)",
    "objektliste": "Je Objekt ein Block mit Adresse, Vorschlag und Links; muss allein im Absatz stehen",
    "aufforderung": "Satz mit Frist, passend dazu, ob ein Termin vorgeschlagen ist (nur in Anfragen)",
}
BLOCK_PLATZHALTER = {"objektliste"}
BEISPIEL = {
    "kontaktname": "Ahornweg Hausverwaltung GmbH", "anrede": "Sehr geehrte Damen und Herren",
    "adresse": "Ahornweg 12, 47051 Duisburg", "wohneinheiten": "8", "termin": "Dienstag, 2. März 2027, 09:00–09:30 Uhr",
    "frist": "15.03.2027", "referenz": "TLI-1A2B3C4D", "dauer": "30 Minuten · 2 Arbeitstage",
    "zeitraum": "Dienstag, 2. März, bis Mittwoch, 3. März 2027", "buchungslink": "https://…/b/…",
    "terminvorschlag": "Dienstag, 2. März 2027, 09:00–09:30 Uhr", "bestaetigungslink": "Diesen Termin bestätigen: https://…",
    "objektliste": "je Objekt: Adresse, WE, Vorschlag, zwei Links",
    "aufforderung": "Bitte bestätigen Sie den Termin bis 15.03.2027 oder wählen Sie einen anderen.",
}

# Which placeholders have a value in which kind of mail.
ANFRAGE_ARTEN = {"erkundung_anfrage", "erkundung_erinnerung_1", "erkundung_erinnerung_2", "erkundung_ersatz",
                 "erkundung_zweite_runde", "erstanschreiben", "erinnerung_1", "erinnerung_2", "ersatz"}
TERMIN_ARTEN = {"erkundung_bestaetigung", "erkundung_storno", "bestaetigung", "storno", "link_umzug"}
NUR_ANFRAGE = {"terminvorschlag", "bestaetigungslink", "frist", "aufforderung"}
NUR_TERMIN = {"termin", "zeitraum"}

_PH = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


@dataclass
class Pruefung:
    fehler: list[str] = field(default_factory=list)
    warnungen: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.fehler


def pruefe(art: str, betreff: str, text: str, dauer_minuten: int | None = None) -> Pruefung:
    p = Pruefung()
    for teil, inhalt in (("Betreff", betreff), ("Text", text)):
        for name in _PH.findall(inhalt):
            if name not in PLATZHALTER:
                p.fehler.append(f"{teil}: unbekannter Platzhalter {{{{{name}}}}}.")
            elif art in ANFRAGE_ARTEN and name in NUR_TERMIN:
                p.fehler.append(f"{teil}: {{{{{name}}}}} ist in einer Anfrage leer — es gibt noch keinen Termin.")
            elif art in TERMIN_ARTEN and name in NUR_ANFRAGE:
                p.fehler.append(f"{teil}: {{{{{name}}}}} ist nach der Buchung leer — es gibt keinen Vorschlag mehr.")
    for name in BLOCK_PLATZHALTER:
        if f"{{{{{name}}}}}" in betreff:
            p.fehler.append(f"Betreff: {{{{{name}}}}} gehört nur in den Text.")
    for absatz in _absaetze(text):
        for name in BLOCK_PLATZHALTER:
            if f"{{{{{name}}}}}" in absatz and absatz.strip() != f"{{{{{name}}}}}":
                p.fehler.append(f"{{{{{name}}}}} steht mitten im Satz. Es braucht einen eigenen Absatz.")
    if "{{objektliste}}" in text and "{{buchungslink}}" in text:
        p.warnungen.append("Die Objektliste enthält schon die Links; {{buchungslink}} steht dann doppelt in der Mail.")
    if art in ANFRAGE_ARTEN and not any(x in text for x in ("{{buchungslink}}", "{{objektliste}}", "{{bestaetigungslink}}")):
        p.fehler.append("Die Anfrage enthält keinen Link zum Buchen.")
    if dauer_minuten and re.search(r"\b(eine|1)\s+Stunde\b", text) and dauer_minuten != 60:
        p.warnungen.append(f"Der Text nennt „eine Stunde“, der Termin dauert laut Terminart {dauer_minuten} Minuten.")
    return p


def _absaetze(text: str) -> list[str]:
    return re.split(r"\n\s*\n", text)


@dataclass(frozen=True)
class ObjektKontext:
    adresse: str
    strasse: str
    plz_ort: str
    we: int
    referenz: str
    buchungslink: str
    vorschlag_text: str | None = None
    bestaetigungslink: str | None = None


@dataclass(frozen=True)
class MailKontext:
    objekte: list[ObjektKontext]
    kontaktname: str
    anrede: str
    termin_text: str | None = None
    frist: datetime | None = None
    dauer_text: str | None = None
    zeitraum_text: str | None = None
    fallback: str = "Bitte wählen Sie selbst einen Termin aus:\n{{buchungslink}}"
    fusszeilen: tuple[str, ...] = ()


def _objektblock(o: ObjektKontext) -> str:
    zeilen = [f"{o.strasse}, {o.plz_ort}", f"{o.we} {'Wohneinheit' if o.we == 1 else 'Wohneinheiten'} · Referenz {o.referenz}"]
    if o.vorschlag_text:
        zeilen += ["Unser Terminvorschlag:", o.vorschlag_text, f"→ Diesen Termin bestätigen: {o.bestaetigungslink}"]
        zeilen.append(f"→ Anderen Termin wählen: {o.buchungslink}")
    else:
        zeilen.append(f"→ Termin auswählen: {o.buchungslink}")
    return "\n".join(zeilen)


def _aufforderung(k: MailKontext) -> str:
    bis = f" bis {k.frist.strftime('%d.%m.%Y')}" if k.frist else ""
    n = sum(1 for o in k.objekte if o.vorschlag_text)
    if n == 0:
        return f"Bitte wählen Sie{bis} über den Link einen Termin aus."
    if n == 1:
        return f"Bitte bestätigen Sie den Termin{bis} oder wählen Sie über den zweiten Link einen anderen."
    return f"Bitte bestätigen Sie die Termine{bis} oder wählen Sie über den zweiten Link andere."


def _adressen(objekte: list[ObjektKontext]) -> str:
    if len(objekte) == 1:
        return objekte[0].adresse
    strassen = [o.strasse for o in objekte]
    return f"{', '.join(strassen[:-1])} und {strassen[-1]}, {objekte[0].plz_ort}"


def render(betreff: str, text: str, k: MailKontext) -> tuple[str, str]:
    """Return (subject, body). Assumes `pruefe` passed; still never leaves a raw placeholder behind."""
    text, sub = vorbereiten(text, k)
    erstes = k.objekte[0]
    if len(k.objekte) > 1:
        betreff_adresse = f"{k.objekte[0].strasse} und {len(k.objekte) - 1} weitere, {erstes.plz_ort}"
        betreff = betreff.replace("{{adresse}}", betreff_adresse)
    body = sub(text).rstrip()
    for zeile in k.fusszeilen:
        if zeile and zeile not in body:
            body += f"\n\n{zeile}"
    return sub(betreff), body


def vorbereiten(text: str, k: MailKontext):
    """The template after the no-proposal fallback, and the placeholder substitution. Shared by the text and
    the HTML rendering (app/domain/mailhtml.py), so both always say the same."""
    erstes = k.objekte[0]
    hat_vorschlag = bool(erstes.vorschlag_text)
    if not hat_vorschlag:
        # Replace the first paragraph that offers the proposal by the fallback; drop later ones.
        neu, ersetzt = [], False
        for absatz in _absaetze(text):
            if "{{terminvorschlag}}" in absatz or "{{bestaetigungslink}}" in absatz:
                if not ersetzt:
                    neu.append(k.fallback)
                    ersetzt = True
                continue
            neu.append(absatz)
        text = "\n\n".join(neu)
    werte = {
        "kontaktname": k.kontaktname or k.anrede,
        "anrede": k.anrede,
        "adresse": _adressen(k.objekte),
        "wohneinheiten": str(sum(o.we for o in k.objekte)),
        "termin": k.termin_text or "",
        "frist": k.frist.strftime("%d.%m.%Y") if k.frist else "",
        "referenz": ", ".join(o.referenz for o in k.objekte),
        "dauer": k.dauer_text or "",
        "zeitraum": k.zeitraum_text or "",
        "buchungslink": erstes.buchungslink,
        "terminvorschlag": erstes.vorschlag_text or "",
        "bestaetigungslink": f"Diesen Termin bestätigen: {erstes.bestaetigungslink}" if erstes.bestaetigungslink else "",
        "objektliste": "\n\n".join(_objektblock(o) for o in k.objekte),
        "aufforderung": _aufforderung(k),
    }
    sub = lambda s: _PH.sub(lambda m: werte.get(m.group(1), ""), s)  # noqa: E731
    return text, sub
