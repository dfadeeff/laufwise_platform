"""The calendar (audit 06 #14/#15, spec 03 S1): one read for month, week and day — every booking that touches
the range (a multi-day installation shows on each of its days), one person or all, filters, installation capacity
per day — and CSV/ICS of exactly that view. Reads only."""
from __future__ import annotations

import csv
import io
import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Buchung, Objekt, Projekt, Ressource
from app.domain.ics import _esc, _utc
from app.vorgang import installation
from app.vorgang.planung import feiertage

MAX_TAGE = 62
LIVE = ("vorgeschlagen", "bestaetigt", "konflikt", "erledigt")
STAND = {"vorgeschlagen": "Vorschlag", "bestaetigt": "Bestätigt", "abgesagt": "Abgesagt", "erledigt": "Erledigt",
         "konflikt": "Doppelt belegt"}


def _tage(b: Buchung, tz: ZoneInfo) -> list[date]:
    if b.tage:
        return [date.fromisoformat(t) for t in b.tage]
    return [b.beginnt.astimezone(tz).date()]


async def ansicht(s: AsyncSession, werte: dict, von: date, bis: date, art: str, *, ressource_id: uuid.UUID | None = None,
                  q: str | None = None, plz: list[str] | None = None, status: list[str] | None = None,
                  projekt_id: uuid.UUID | None = None) -> dict:
    tz = ZoneInfo(werte["zeitzone"])
    a = datetime.combine(von, time.min, tz)
    e = datetime.combine(bis + timedelta(days=1), time.min, tz)
    qy = (select(Buchung, Objekt, Ressource, Projekt.name).join(Objekt, Objekt.id == Buchung.objekt_id)
          .join(Ressource, Ressource.id == Buchung.ressource_id).join(Projekt, Projekt.id == Objekt.projekt_id)
          .where(Buchung.art == art, Buchung.beginnt < e, Buchung.endet > a).order_by(Buchung.beginnt))
    if projekt_id:
        qy = qy.where(or_(Projekt.id == projekt_id, Projekt.haupt_id == projekt_id))
    rows = (await s.execute(qy)).all()

    # people: everyone of this kind still active, plus anyone gone who still has an appointment here
    personen = {r.id: r for r in (await s.execute(select(Ressource).where(
        Ressource.art == ("trupp" if art == "installation" else "erkunder"), Ressource.aktiv.is_(True)))).scalars()}
    for _, _, r, _ in rows:
        personen.setdefault(r.id, r)

    alle_plz = sorted({o.plz for _, o, _, _ in rows})
    nadel = (q or "").strip().lower()
    eintraege, zaehler = [], {}
    for b, o, r, pname in rows:
        tage = _tage(b, tz)
        if not any(von <= t <= bis for t in tage):
            continue
        if ressource_id and b.ressource_id != ressource_id:
            continue
        if plz and o.plz not in plz:
            continue
        if nadel and nadel not in f"{o.strasse} {o.plz} {o.ort}".lower():
            continue
        zaehler[b.status] = zaehler.get(b.status, 0) + 1
        if status and b.status not in status:
            continue
        if not status and b.status == "abgesagt":  # counted in the facet, shown only when asked for
            continue
        eintraege.append({"id": b.id, "art": b.art, "status": b.status, "beginnt": b.beginnt, "endet": b.endet, "tage": tage,
                          "ressource_id": r.id, "ressource": r.name, "objekt_id": o.id, "adresse": o.strasse, "plz": o.plz,
                          "ort": o.ort, "we": o.we, "projekt": pname, "personenstunden": b.personenstunden,
                          "erledigt": b.status == "erledigt" or o.installation_status == "erledigt" and art == "installation",
                          "version": b.version})

    tage_out = []
    if art == "installation":
        ft = await feiertage(s)
        trupps = [t for t in await installation.trupps(s) if not ressource_id or t.id == ressource_id]
        rg = installation.regeln(werte)
        max_we = rg.max_we_je_tag
        belegt: dict[date, int] = {}
        objekte: dict[date, int] = {}
        for b, o, _, _ in rows:
            if b.status in LIVE and (not ressource_id or b.ressource_id == ressource_id):
                for t in _tage(b, tz):
                    belegt[t] = belegt.get(t, 0) + o.we
                    objekte[t] = objekte.get(t, 0) + 1
        t = von
        while t <= bis:
            da = 0 if t in ft else sum(1 for tr in trupps if t.isoweekday() in tr.arbeitstage
                                      and not any(v <= t <= w for v, w in tr.abwesend))
            tage_out.append({"datum": t, "kapazitaet_we": da * max_we, "belegt_we": belegt.get(t, 0),
                             "kapazitaet_objekte": da * rg.max_objekte_je_tag, "belegt_objekte": objekte.get(t, 0)})
            t += timedelta(days=1)

    return {"art": art, "von": von, "bis": bis, "eintraege": eintraege, "zaehler": zaehler, "plz": alle_plz, "tage": tage_out,
            "personen": sorted(({"id": p.id, "name": p.name, "aktiv": p.aktiv} for p in personen.values()),
                               key=lambda p: (not p["aktiv"], p["name"].lower()))}


SPALTEN = ["Datum", "Von", "Bis", "Terminart", "Erkunder/Trupp", "Status", "Stand", "Adresse", "PLZ", "Ort", "Wohneinheiten",
           "Projekt", "Tage", "Personenstunden", "Buchung"]


def als_csv(k: dict, tz: ZoneInfo = ZoneInfo("Europe/Berlin")) -> bytes:
    """UTF-8 with BOM and „;“, so Excel opens it as it is. Every status, like the view."""
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\n")
    w.writerow(SPALTEN)
    for x in k["eintraege"]:
        b, e = x["beginnt"].astimezone(tz), x["endet"].astimezone(tz)
        w.writerow([b.strftime("%d.%m.%Y"), b.strftime("%H:%M"), e.strftime("%H:%M"), x["art"].capitalize(), x["ressource"],
                    x["status"], STAND.get(x["status"], x["status"]), x["adresse"], x["plz"], x["ort"], x["we"], x["projekt"],
                    len(x["tage"]), str(x["personenstunden"] or "").replace(".", ","), x["id"]])
    return out.getvalue().encode("utf-8-sig")


def als_ics(k: dict) -> str:
    """Confirmed appointments only (a proposal in someone's calendar looks like a promise). Stable UID per booking,
    SEQUENCE = version: importing again updates instead of doubling."""
    jetzt = _utc(datetime.now().astimezone())
    zeilen = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TLI Terminierung//DE", "METHOD:PUBLISH", "CALSCALE:GREGORIAN"]
    for x in k["eintraege"]:
        if x["status"] != "bestaetigt":
            continue
        titel = f"{'Glasfaser-Erkundung' if x['art'] == 'erkundung' else 'Glasfaser-Installation'} {x['adresse']}"
        text = f"{x['ressource']} · {x['we']} WE · {x['projekt']}" + (f" · {len(x['tage'])} Tage" if len(x["tage"]) > 1 else "")
        zeilen += ["BEGIN:VEVENT", f"UID:{x['id']}@tli-terminierung", f"SEQUENCE:{x['version']}", f"DTSTAMP:{jetzt}",
                   f"DTSTART:{_utc(x['beginnt'])}", f"DTEND:{_utc(x['endet'])}", f"SUMMARY:{_esc(titel)}",
                   f"LOCATION:{_esc(x['adresse'] + ', ' + x['plz'] + ' ' + x['ort'])}", f"DESCRIPTION:{_esc(text)}",
                   "STATUS:CONFIRMED", "TRANSP:OPAQUE", "END:VEVENT"]
    zeilen.append("END:VCALENDAR")
    return "\r\n".join(zeilen) + "\r\n"
