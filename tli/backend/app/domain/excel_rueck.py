"""Writing status back into the customer's Excel list (stage 4d) — the pure part: what a cell should say,
and whether we may write it. No I/O.

One rule for every cell, instead of Cockpit's three modes: we write where the cell is empty or still holds
what we wrote last; anything else a person typed is a conflict for the office, never overwritten. Columns
that belong to the assistant („… (Assistent)“) are ours by Cockpit's own contract and are always kept current.

Row colours follow TLI's legend with a rank (keine < erkundet < Installation terminiert < installiert): a row
is never painted "down" (Cockpit turned 28 green rows orange on 03.12.2026). A colour nobody in the legend
knows is a person's marking: a conflict, not ours to change.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

FELDER = {
    "erkundung_status": ("Begehungsstatus", ("text",)),
    "erkundung_termin": ("Begehungstermin", ("datum_uhrzeit", "datum", "kw", "text")),
    "terminstatus": ("Terminstatus", ("text",)),
    "installation_termin": ("Installationstermin", ("datum_uhrzeit", "datum", "kw", "text")),
}
FORMATE = {"datum_uhrzeit": "Datum mit Uhrzeit", "datum": "Datum (TT.MM.JJJJ)", "kw": "Kalenderwoche (KW 42)", "text": "Text"}
# the assistant's own columns, as Cockpit created them in all three lists
STANDARD = [
    {"spalte": "Terminstatus (Assistent)", "feld": "terminstatus", "format": "text", "eigen": True},
    {"spalte": "Termin (Assistent)", "feld": "installation_termin", "format": "datum_uhrzeit", "eigen": True},
    {"spalte": "Erkundung (Assistent)", "feld": "erkundung_status", "format": "text", "eigen": True},
    {"spalte": "Erkundungstermin (Assistent)", "feld": "erkundung_termin", "format": "datum_uhrzeit", "eigen": True},
]
BEDEUTUNGEN = {  # TLI's legend (22.10.2026); rank: a row is never painted lower
    "erkundet": ("erkundet", "#FFC000", 1),
    "installation_terminiert": ("Installation terminiert", "#FFFF00", 2),
    "installiert": ("installiert und abgemeldet", "#92D050", 3),
    "nicht_gebaut": ("beim Bau nicht möglich", "#FF0000", 3),
    "klaerung": ("Klärung", "#7030A0", 0.5),  # open question: below every real status, cleared when it is resolved
}
STANDARD_FARBEN = {k: v[1] for k, v in BEDEUTUNGEN.items()}
ERKUNDUNG_TEXT = {"in_terminierung": "in Terminierung", "terminiert": "terminiert", "erkundet": "erkundet"}
FARBE_FELD = "zeilenfarbe"


@dataclass(frozen=True)
class Fakten:
    erkundung_status: str
    installation_status: str
    vorgang_status: str
    mail_unzustellbar: bool
    hat_telefon: bool
    erkundung_beginnt: datetime | None  # confirmed survey
    installation_beginnt: datetime | None  # confirmed installation, first day
    klaerfall_offen: bool = False


def _zeit(t: datetime | None, fmt: str, tz: ZoneInfo) -> str:
    if t is None:
        return ""
    t = t.astimezone(tz)
    if fmt == "datum_uhrzeit":
        return f"{t:%d.%m.%Y %H:%M}"
    if fmt == "datum":
        return f"{t:%d.%m.%Y}"
    if fmt == "kw":
        return f"KW {t.isocalendar().week}"
    return f"{t:%d.%m.%Y %H:%M}"


def terminstatus(f: Fakten) -> str:
    if f.installation_status == "erledigt":
        return "installiert"
    if f.installation_status == "terminiert":
        return "Installation terminiert"
    if f.installation_status == "zugang_gescheitert":
        return "Installation: kein Zugang"
    if f.vorgang_status == "abgelehnt":
        return "abgelehnt"
    if f.mail_unzustellbar and not f.hat_telefon:
        return "Kontakt ungültig"
    if f.klaerfall_offen:
        return "in Klärung"
    return ""


def soll(f: Fakten, feld: str, fmt: str, tz: ZoneInfo) -> str:
    if feld == "erkundung_status":
        return ERKUNDUNG_TEXT.get(f.erkundung_status, "")
    if feld == "erkundung_termin":
        return _zeit(f.erkundung_beginnt if f.erkundung_status == "terminiert" else None, fmt, tz)
    if feld == "installation_termin":
        return _zeit(f.installation_beginnt if f.installation_status == "terminiert" else None, fmt, tz)
    if feld == "terminstatus":
        return terminstatus(f)
    raise ValueError(feld)


def soll_bedeutung(f: Fakten) -> str | None:
    if f.installation_status == "erledigt":
        return "installiert"
    if f.installation_status == "zugang_gescheitert":
        return "nicht_gebaut"
    if f.installation_status == "terminiert":
        return "installation_terminiert"
    if f.erkundung_status == "erkundet":
        return "erkundet"
    if f.klaerfall_offen:
        return "klaerung"
    return None


def normal(v) -> str:
    """A cell value as text we compare: dates as we write them, whole numbers without .0."""
    if v is None:
        return ""
    if isinstance(v, datetime):
        return f"{v:%d.%m.%Y %H:%M}" if (v.hour, v.minute) != (0, 0) else f"{v:%d.%m.%Y}"
    if isinstance(v, date):
        return f"{v:%d.%m.%Y}"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def ist_formel(v) -> bool:
    return isinstance(v, str) and v.startswith("=")


def urteil_zelle(ist: str, soll_: str, zuletzt: str | None, *, eigen: bool, formel: bool) -> str:
    """schreiben | unveraendert | konflikt | formel | fremd"""
    if formel:
        return "formel"
    if ist == soll_:
        return "unveraendert"
    if soll_ == "" and not eigen and ist != zuletzt:
        return "fremd"  # a person's value where we have nothing to say: leave it, no question
    if eigen or ist == "" or (zuletzt is not None and ist == zuletzt):
        return "schreiben"
    return "konflikt"


def hex_norm(h: str | None) -> str | None:
    if not h:
        return None
    h = h.strip().upper().lstrip("#")
    if len(h) == 8:  # openpyxl ARGB
        h = h[2:]
    if len(h) != 6 or h == "FFFFFF":
        return None  # white counts as no colour
    return "#" + h


def urteil_farbe(ist: str | None, soll_: str | None, zuletzt: str | None, farben: dict[str, str], *, design: bool) -> str:
    """schreiben | unveraendert | konflikt | hoeher | design. `farben` = bedeutung → hex of this list."""
    if design:
        return "design"  # striped table or conditional formatting: Excel paints it, not a person and not us
    if ist == soll_:
        return "unveraendert"
    rang = {hex_norm(h): BEDEUTUNGEN[b][2] for b, h in farben.items()}
    if ist is None or (zuletzt is not None and ist == zuletzt):
        return "schreiben"
    if ist in rang:
        if soll_ is None or rang[ist] > rang.get(soll_, 0):
            return "hoeher"  # the list knows more (or as much): keep, never paint down
        return "schreiben"  # status moved on: follow the legend
    return "konflikt"


def bereiche(zeile: int, letzte_spalte: int, abweichend: set[int]) -> list[str]:
    """Row ranges A<z>:X<z> without the cells somebody coloured on their own (1-based column numbers)."""
    from openpyxl.utils import get_column_letter as L
    out, start = [], None
    for c in range(1, letzte_spalte + 2):
        drin = c <= letzte_spalte and c not in abweichend
        if drin and start is None:
            start = c
        elif not drin and start is not None:
            out.append(f"{L(start)}{zeile}:{L(c - 1)}{zeile}")
            start = None
    return out
