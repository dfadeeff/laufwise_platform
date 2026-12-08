"""The Aushang list: every confirmed installation date, the notice to print, and the tick „ausgehängt“.

Cockpit split the list by owner type and only showed companies and Hausverwaltungen; the switch was off, so
the list was empty. The customer's own process (Optimierung §10.4) says the installing firm always puts up a
notice itself — so every confirmed date is on the list, sorted by address (Standard V1 §7), and is due 10 days
before the date until someone ticks it.
"""

from __future__ import annotations

import base64
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Buchung, Objekt, Ressource
from app.domain import aushang as layout
from app.vorgang import installation as inst
from app.vorgang.basis import MONAT, WOCHENTAG, Abgelehnt, protokolliere, referenz

VORLAUF_TAGE = 10  # Standard V1 §7


@dataclass
class Zeile:
    buchung_id: uuid.UUID
    objekt_id: uuid.UUID
    adresse: str
    we: int
    beginnt: datetime
    endet: datetime
    tage: list[str]
    trupp: str
    eigentuemer_art: str
    eigentuemer_quelle: str  # erkundung | liste | regel | unbekannt
    zugang: dict | None
    leitungsweg: str | None
    ausgehaengt_am: datetime | None
    version: int
    faellig: bool
    tage_bis: int


def _eigentuemer(o: Objekt, e, werte: dict) -> tuple[str, str]:
    if e and e.eigentuemer_art and e.eigentuemer_art != "unbekannt":
        return e.eigentuemer_art, "erkundung"
    if o.eigentuemer_art and o.eigentuemer_art != "unbekannt":
        return o.eigentuemer_art, "liste"
    if (ab := werte["eigentuemer"].get("unternehmen_ab_we")) and o.we >= ab:
        return "unternehmen", "regel"
    return "unbekannt", "unbekannt"


def _sortierung(o: Objekt) -> tuple:
    """By address: place, street, then the house number as a number (2 before 10)."""
    m = re.search(r"(\d+)", o.strasse)
    return (o.ort, inst._strasse(o.strasse).lower(), int(m.group(1)) if m else 0, o.strasse)


async def liste(s: AsyncSession, werte: dict, jetzt: datetime, von: date, bis: date) -> list[Zeile]:
    tz = ZoneInfo(werte["zeitzone"])
    heute = jetzt.astimezone(tz).date()
    rows = (await s.execute(
        select(Buchung, Objekt, Ressource.name).join(Objekt, Objekt.id == Buchung.objekt_id).join(Ressource, Ressource.id == Buchung.ressource_id)
        .where(Buchung.art == inst.ART, Buchung.status == "bestaetigt",
               Buchung.beginnt >= datetime.combine(von, time(), tz), Buchung.beginnt < datetime.combine(bis + timedelta(days=1), time(), tz)))).all()
    out = []
    for b, o, trupp in sorted(rows, key=lambda r: _sortierung(r[1])):
        e = await inst.letzte_erkundung(s, o.id)
        art, quelle = _eigentuemer(o, e, werte)
        zugang = None if e is None else {"keller": e.zugang_keller, "treppenhaus": e.zugang_treppenhaus, "wohnung": e.zugang_wohnung}
        tage_bis = (b.beginnt.astimezone(tz).date() - heute).days
        out.append(Zeile(b.id, o.id, f"{o.strasse}, {o.plz} {o.ort}", o.we, b.beginnt, b.endet, b.tage or [], trupp, art, quelle,
                         zugang, e.leitungsweg if e else None, b.ausgehaengt_am, b.version,
                         b.ausgehaengt_am is None and tage_bis <= VORLAUF_TAGE, tage_bis))
    return out


async def haken(s: AsyncSession, buchung_id: uuid.UUID, ausgehaengt: bool, erwartet: int, jetzt: datetime, akteur: str) -> Buchung:
    b = (await s.execute(select(Buchung).where(Buchung.id == buchung_id).with_for_update())).scalar_one_or_none()
    if b is None or b.art != inst.ART or b.status != "bestaetigt":
        raise Abgelehnt("nicht_gefunden", "Zu diesem Termin gibt es keine bestätigte Installation.", 404)
    if b.version != erwartet:
        raise Abgelehnt("veraltet", "Der Haken wurde inzwischen von jemand anderem geändert. Die Liste ist neu geladen.", 409)
    b.ausgehaengt_am, b.version = (jetzt if ausgehaengt else None), b.version + 1
    await s.flush()
    await protokolliere(s, jetzt, "aushang_abgehakt" if ausgehaengt else "aushang_haken_entfernt", akteur, b.objekt_id,
                        buchung_id=b.id, termin=b.beginnt)
    return b


def _termin_und_zeit(b: Buchung, tz: ZoneInfo) -> tuple[str, str]:
    v, e = b.beginnt.astimezone(tz), b.endet.astimezone(tz)
    zeit = f"{v:%H:%M} – {e:%H:%M} Uhr"
    if b.tage and len(b.tage) > 1:
        erst = f"{WOCHENTAG[v.weekday()]}, {v.day}. {MONAT[v.month - 1]}" + (f" {v.year}" if v.year != e.year else "")
        return f"{erst} bis {WOCHENTAG[e.weekday()]}, {e.day}. {MONAT[e.month - 1]} {e.year}", f"jeweils {zeit} ({len(b.tage)} Arbeitstage)"
    return f"{WOCHENTAG[v.weekday()]}, {v.day}. {MONAT[v.month - 1]} {v.year}", zeit


async def pdf(s: AsyncSession, buchung_ids: list[uuid.UUID], werte: dict) -> bytes:
    if not buchung_ids:
        raise Abgelehnt("keine_termine", "In diesem Zeitraum gibt es keinen Aushang zu drucken.", 404)
    tz = ZoneInfo(werte["zeitzone"])
    a = werte["absender"]
    rows = (await s.execute(select(Buchung, Objekt).join(Objekt, Objekt.id == Buchung.objekt_id)
                            .where(Buchung.id.in_(buchung_ids), Buchung.art == inst.ART, Buchung.status == "bestaetigt"))).all()
    if not rows:
        raise Abgelehnt("nicht_gefunden", "Zu diesem Termin gibt es keine bestätigte Installation.", 404)
    seiten = []
    for b, o in sorted(rows, key=lambda r: _sortierung(r[1])):
        e = await inst.letzte_erkundung(s, o.id)
        termin, zeit = _termin_und_zeit(b, tz)
        seiten.append(layout.Aushang(o.strasse, f"{o.plz} {o.ort}", termin, zeit, e.leitungsweg if e else None,
                                     a.get("firma") or a.get("absendername") or "", a.get("kennzeichnung") or "",
                                     a.get("kontakt_telefon") or None, a.get("kontakt_email") or None, referenz(o.id)))
    return layout.pdf(seiten)


async def anhaenge_bestaetigung(s: AsyncSession, o: Objekt, b: Buchung, werte: dict) -> list[dict]:
    """The PDFs a confirmed installation's mail carries (audit 06 #19), rendered now so the preview is what is sent."""
    d = werte["dokumente"]
    out = []
    if d["aushang_an_bestaetigung"]:
        art, _ = _eigentuemer(o, await inst.letzte_erkundung(s, o.id), werte)
        if art == "privat" or (art == "weg" and d["aushang_weg_weg"] == "pdf") or (art == "unbekannt" and d["aushang_weg_unbekannt"] == "pdf"):
            out.append(("Aushang.pdf", await pdf(s, [b.id], werte)))
    if d["infoblatt_an_bestaetigung"]:
        out.append(("Info-Blatt.pdf", await info_blatt(s, b.id, werte)))
    return [{"name": n, "content_type": "application/pdf", "daten": base64.b64encode(x).decode()} for n, x in out]


async def dokument_buchung(s: AsyncSession, buchung_id: uuid.UUID) -> tuple[Buchung, Objekt, str]:
    """A confirmed booking with its object and the Erkunder/Trupp name; otherwise there is no document (spec 02 K10)."""
    from app.db.models import Ressource
    row = (await s.execute(select(Buchung, Objekt, Ressource.name).join(Objekt, Objekt.id == Buchung.objekt_id)
                           .join(Ressource, Ressource.id == Buchung.ressource_id).where(Buchung.id == buchung_id))).first()
    if row is None or row[0].status != "bestaetigt":
        raise Abgelehnt("nicht_gefunden", "Für dieses Objekt ist kein Termin bestätigt.", 404)
    return row[0], row[1], row[2]


async def termin_ics(s: AsyncSession, buchung_id: uuid.UUID, werte: dict) -> str:
    from app.vorgang import aktionen
    b, o, _ = await dokument_buchung(s, buchung_id)
    return (inst._ics if b.art == inst.ART else aktionen._ics)(b, o, werte)


async def info_blatt(s: AsyncSession, buchung_id: uuid.UUID, werte: dict) -> bytes:
    b, o, wer = await dokument_buchung(s, buchung_id)
    tz = ZoneInfo(werte["zeitzone"])
    termin, zeit = _termin_und_zeit(b, tz)
    e = await inst.letzte_erkundung(s, o.id) if b.art == inst.ART else None
    a = werte["absender"]
    return layout.info_blatt(layout.InfoBlatt(
        b.art, o.strasse, f"{o.plz} {o.ort}", o.we, termin, zeit, wer, e.leitungsweg if e else None,
        a.get("firma") or a.get("absendername") or "", a.get("kontakt_telefon") or None, a.get("kontakt_email") or None, referenz(o.id)))
