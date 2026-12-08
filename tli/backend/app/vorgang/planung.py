"""Load what `planung.slots` needs from the database and ask it for slots."""

from __future__ import annotations

import dataclasses
import re

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LIVE_BUCHUNG, Abwesenheit, Buchung, Einsatzfenster, Feiertag, Objekt, Projekt, Ressource
from app.vorgang.kalender_m365 import aussen
from app.planung.slots import Belegung, Erkunder, Fenster, Slot, bester_vorschlag, freie_slots, werktage_spaeter


async def feiertage(s: AsyncSession) -> set[date]:
    return set((await s.execute(select(Feiertag.datum))).scalars())


async def erkunder(s: AsyncSession, nur_id: uuid.UUID | None = None) -> list[Erkunder]:
    q = select(Ressource).where(Ressource.art == "erkunder", Ressource.aktiv.is_(True))
    if nur_id:
        q = q.where(Ressource.id == nur_id)
    ressourcen = (await s.execute(q)).scalars().all()
    fenster = (await s.execute(select(Einsatzfenster).where(Einsatzfenster.aktiv.is_(True)))).scalars().all()
    abwesend = (await s.execute(select(Abwesenheit))).scalars().all()
    out = []
    for r in ressourcen:
        out.append(Erkunder(
            id=r.id, name=r.name, arbeitstage=frozenset(7 if t == 0 else t for t in r.arbeitstage),
            beginn_minute=r.beginn_minute, ende_minute=r.beginn_minute + r.stunden_je_tag * 60,
            fenster=tuple(Fenster(f.gueltig_von, f.gueltig_bis, frozenset(f.wochentage), f.beginn_minute, f.ende_minute,
                                  frozenset(uuid.UUID(p) for p in f.projekt_ids)) for f in fenster if f.ressource_id == r.id),
            abwesend=tuple((a.von, a.bis) for a in abwesend if a.ressource_id == r.id),
            zeitplan={z["tag"]: (z["von"], z["bis"], tuple((p[0], p[1]) for p in z.get("pausen") or ())) for z in r.zeitplan}
            if r.zeitplan else None,
        ))
    return out


IMMER = (date.min, date.max)


async def mit_outlook(s: AsyncSession, werte: dict, jetzt: datetime, leute: list, beleg: list[Belegung] | None = None):
    """Busy time from the resources' Outlook calendars (stage 4c) joins the planning: as bookings for Erkunder,
    as whole days for Trupps (their half-day rules stay intact). A resource whose calendar is not fresh is
    treated as absent — fail-closed. Without the calendar sync nothing changes."""
    belegt, alt = await aussen(s, werte, jetzt)
    if not belegt and not alt:
        return leute, beleg
    tz = ZoneInfo(werte["zeitzone"])
    neu = []
    for r in leute:
        weg = r.abwesend + ((IMMER,) if r.id in alt else ())
        if beleg is None:  # Trupps: every day touched by Outlook busy time is taken
            weg += tuple((a.astimezone(tz).date(), (e - timedelta(seconds=1)).astimezone(tz).date()) for a, e in belegt.get(r.id, []))
        neu.append(dataclasses.replace(r, abwesend=weg))
    if beleg is not None:
        beleg = beleg + [Belegung(rid, a, e) for rid, xs in belegt.items() for a, e in xs]
    return neu, beleg


async def belegungen(s: AsyncSession, von: datetime, bis: datetime, ohne: set[uuid.UUID] = frozenset()) -> list[Belegung]:
    rows = (await s.execute(
        select(Buchung.id, Buchung.ressource_id, Buchung.beginnt, Buchung.endet, Objekt.plz, Objekt.strasse)
        .join(Objekt, Objekt.id == Buchung.objekt_id)
        .where(Buchung.status.in_(LIVE_BUCHUNG + ("konflikt",)), Buchung.beginnt < bis, Buchung.endet > von)
    )).all()
    return [Belegung(r.ressource_id, r.beginnt, r.endet, r.plz, _strasse(r.strasse)) for r in rows if r.id not in ohne]


async def frist_fuer(s: AsyncSession, projekt_id: uuid.UUID) -> date | None:
    """„Terminiert bis“ of the project, or of its main project (R50)."""
    p = await s.get(Projekt, projekt_id)
    if p is None:
        return None
    if p.frist is None and p.haupt_id:
        h = await s.get(Projekt, p.haupt_id)
        return h.frist if h else None
    return p.frist


_HAUSNUMMER = re.compile(r"\s+\d+\s*[a-zA-Z]?(\s*[-/]\s*\d*\s*[a-zA-Z]?)?\s*$")


def _strasse(s: str) -> str:
    """Street without house number („Amselweg 12a-14“ → „Amselweg“), for 'already in the same street'.
    (The first version stripped trailing letters a–h too, so „Amselweg“ became „Amselw“.)"""
    return _HAUSNUMMER.sub("", s).strip()


def erster_tag(jetzt: datetime, werte: dict, tz: ZoneInfo, vorschlag: bool) -> date:
    """R32: the lead time counts from today — for a proposal from the end of its reply period, so the owner has
    the whole period to answer and the reminders come before the appointment."""
    heute = jetzt.astimezone(tz).date()
    frist = werte["terminart"]["erkundung"].get("antwortfrist_tage") or 0
    return heute + timedelta(days=frist) if vorschlag else heute


async def slots_fuer(s: AsyncSession, objekt: Objekt, werte: dict, jetzt: datetime, *, von: date | None = None,
                     bis: date | None = None, ohne_buchung: set[uuid.UUID] = frozenset(),
                     nur_erkunder: uuid.UUID | None = None, vorschlag: bool = False) -> list[Slot]:
    tz = ZoneInfo(werte["zeitzone"])
    ta = werte["terminart"]["erkundung"]
    ft = await feiertage(s)
    frueh = werktage_spaeter(erster_tag(jetzt, werte, tz, vorschlag), werte["fruehester_termin_werktage"], ft)
    von = max(von or frueh, frueh)
    bis = bis or (jetzt.astimezone(tz).date() + timedelta(days=werte["buchungsseite_horizont_tage"]))
    if (frist := await frist_fuer(s, objekt.projekt_id)) is not None:
        bis = min(bis, frist)
    if bis < von:
        return []
    beleg = await belegungen(s, datetime.combine(von, datetime.min.time(), tz),
                             datetime.combine(bis + timedelta(days=1), datetime.min.time(), tz), ohne_buchung)
    leute, beleg = await mit_outlook(s, werte, jetzt, await erkunder(s, nur_erkunder), beleg)
    return freie_slots(leute, objekt.projekt_id, von, bis, dauer=ta["dauer_minuten"],
                       puffer=ta.get("puffer_minuten") or 0, belegt=beleg, feiertage=ft, tz=tz,
                       nicht_vor=jetzt)


async def vorschlag_fuer(s: AsyncSession, objekt: Objekt, werte: dict, jetzt: datetime,
                         ohne_buchung: set[uuid.UUID] = frozenset()) -> Slot | None:
    slots = await slots_fuer(s, objekt, werte, jetzt, ohne_buchung=ohne_buchung, vorschlag=True)
    if not slots:
        return None
    tz = ZoneInfo(werte["zeitzone"])
    tag0 = slots[0].beginnt.date()
    beleg = await belegungen(s, datetime.combine(tag0, datetime.min.time(), tz),
                             datetime.combine(tag0 + timedelta(days=werte["wegeplanung_tage"] + 1), datetime.min.time(), tz))
    return bester_vorschlag(slots, beleg, objekt.plz, _strasse(objekt.strasse), werte["wegeplanung_tage"])
