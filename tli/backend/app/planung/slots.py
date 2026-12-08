"""Free survey slots and the best proposal — pure functions over plain data (ARCHITECTURE.md §9).

Rules (docs/paritaet/03 R19–R26, R32–R35) and the Cockpit bugs they close:
- A day is bookable only inside the Erkunder's working time AND an active Einsatzfenster that covers the
  object's project (a main project covers its sub-projects).
- Absences and holidays remove the whole day. Cockpit let 38 bookings stand on a sick day and booked 10
  surveys on Heiligabend.
- A slot is free only if it does not overlap a live booking. Cockpit double-booked 59 slots; here the
  database refuses it as well (exclusion constraint), this check just avoids offering such a slot.
- `puffer_minuten` keeps travel time between appointments (Cockpit's field said "mit Fahrt" but packed
  30-minute slots back to back).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Fenster:
    gueltig_von: date
    gueltig_bis: date | None
    wochentage: frozenset[int]  # ISO 1=Mo … 7=So
    beginn_minute: int
    ende_minute: int
    projekt_ids: frozenset[uuid.UUID]  # already expanded to include sub-projects


@dataclass(frozen=True)
class Erkunder:
    id: uuid.UUID
    name: str
    arbeitstage: frozenset[int]  # ISO
    beginn_minute: int
    ende_minute: int
    fenster: tuple[Fenster, ...]
    abwesend: tuple[tuple[date, date], ...]
    # working time per ISO weekday with breaks (audit 06 #16); None = the legacy start + hours on `arbeitstage`
    zeitplan: dict[int, tuple[int, int, tuple[tuple[int, int], ...]]] | None = None


@dataclass(frozen=True)
class Belegung:
    ressource_id: uuid.UUID
    beginnt: datetime
    endet: datetime
    plz: str | None = None
    strasse: str | None = None


@dataclass(frozen=True)
class Slot:
    ressource_id: uuid.UUID
    ressource_name: str
    beginnt: datetime
    endet: datetime
    grund: str = ""  # why this slot ranks where it does


def iso_wochentag(cockpit_tag: int) -> int:
    """Cockpit's Erkunder/Einsatzfenster used 0=So…6=Sa; its settings used 1=Mo…7=So."""
    return 7 if cockpit_tag == 0 else cockpit_tag


def werktage_spaeter(start: date, n: int, feiertage: set[date]) -> date:
    """The n-th working day after `start` (start itself does not count)."""
    d = start
    while n > 0:
        d += timedelta(days=1)
        if d.isoweekday() <= 5 and d not in feiertage:
            n -= 1
    return d


def _arbeitszeit(e: Erkunder, tag: date) -> tuple[int, int] | None:
    if e.zeitplan is not None:
        z = e.zeitplan.get(tag.isoweekday())
        return (z[0], z[1]) if z else None
    return (e.beginn_minute, e.ende_minute) if tag.isoweekday() in e.arbeitstage else None


def pausen(e: Erkunder, tag: date) -> tuple[tuple[int, int], ...]:
    z = (e.zeitplan or {}).get(tag.isoweekday())
    return z[2] if z else ()


def tagesfenster(e: Erkunder, tag: date, projekt_id: uuid.UUID, feiertage: set[date]) -> tuple[int, int] | None:
    arbeit = _arbeitszeit(e, tag)
    if tag in feiertage or arbeit is None:
        return None
    if any(von <= tag <= bis for von, bis in e.abwesend):
        return None
    besten: tuple[int, int] | None = None
    for f in e.fenster:
        if projekt_id not in f.projekt_ids or tag.isoweekday() not in f.wochentage:
            continue
        if tag < f.gueltig_von or (f.gueltig_bis and tag > f.gueltig_bis):
            continue
        von, bis = max(arbeit[0], f.beginn_minute), min(arbeit[1], f.ende_minute)
        if bis > von and (besten is None or bis - von > besten[1] - besten[0]):
            besten = (von, bis)
    return besten


def freie_slots(
    erkunder: Iterable[Erkunder], projekt_id: uuid.UUID, von: date, bis: date, *,
    dauer: int, puffer: int, belegt: list[Belegung], feiertage: set[date], tz: ZoneInfo,
    nicht_vor: datetime,
) -> list[Slot]:
    out: list[Slot] = []
    for e in erkunder:
        eigene = [b for b in belegt if b.ressource_id == e.id]
        tag = von
        while tag <= bis:
            fenster = tagesfenster(e, tag, projekt_id, feiertage)
            if fenster:
                m = fenster[0]
                weg = pausen(e, tag)
                while m + dauer <= fenster[1]:
                    p = next((p for p in weg if m < p[1] and p[0] < m + dauer), None)
                    if p:  # no appointment runs into a break: start again when it ends
                        m = p[1]
                        continue
                    start = datetime.combine(tag, time(m // 60, m % 60), tz)
                    ende = start + timedelta(minutes=dauer)
                    frei = start >= nicht_vor and not any(
                        start < b.endet + timedelta(minutes=puffer) and b.beginnt - timedelta(minutes=puffer) < ende
                        for b in eigene
                    )
                    if frei:
                        out.append(Slot(e.id, e.name, start, ende))
                    m += dauer + puffer
            tag += timedelta(days=1)
    out.sort(key=lambda s: (s.beginnt, s.ressource_name))
    return out


def bester_vorschlag(slots: list[Slot], belegt: list[Belegung], plz: str, strasse: str, wegeplanung_tage: int) -> Slot | None:
    """Earliest slot, unless the same Erkunder is already in the same street or postcode within
    `wegeplanung_tage` of it — then that day (R34). Ties keep the earliest time."""
    if not slots:
        return None
    erster = slots[0].beginnt.date()
    grenze = erster + timedelta(days=wegeplanung_tage)

    def naehe(s: Slot) -> int:
        tag = s.beginnt.date()
        am_tag = [b for b in belegt if b.ressource_id == s.ressource_id and b.beginnt.date() == tag]
        if any(b.strasse == strasse for b in am_tag):
            return 2
        if any(b.plz == plz for b in am_tag):
            return 1
        return 0

    nah = [s for s in slots if s.beginnt.date() <= grenze and naehe(s) > 0]
    if nah:
        best = max(nah, key=lambda s: (naehe(s), -s.beginnt.timestamp()))
        art = "in derselben Straße" if naehe(best) == 2 else "im selben PLZ-Gebiet"
        return Slot(best.ressource_id, best.ressource_name, best.beginnt, best.endet, f"Erkunder ist an dem Tag schon {art}")
    s = slots[0]
    return Slot(s.ressource_id, s.ressource_name, s.beginnt, s.endet, "frühester freier Termin")
