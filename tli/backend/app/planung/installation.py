"""Free installation dates for Trupps — pure functions over plain data (stage 2A).

What the customer asked for (Standard V1 §6, Optimierung §3/§6/§7/§8/§18/§19) and what Cockpit did instead:
- Two objects a day in fixed half days, 09–14 and 14–19. Cockpit offered one slot over the whole Trupp-Tag, so an
  owner only learned "etwa einen halben Tag".
- At most 12 WE and at most 2 objects per Trupp-Tag; from 13 WE an object has the day alone.
- Working hours decide, not WE alone: an object that needs more person-hours than a half day takes a whole day,
  and more than a day takes consecutive working days of the same Trupp (holidays, weekends and absences are
  skipped, never counted). Cockpit had this only behind a switch that was off.
- A Trupp already in the same street (or postcode) gets the neighbour, even some days later.

Nothing here reads or writes the database; the caller passes the bookings it already holds.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.planung.slots import Fenster


@dataclass(frozen=True)
class Regeln:
    personen_je_trupp: int = 2
    stunden_je_tag: float = 9.0
    max_objekte_je_tag: int = 2
    max_we_je_tag: int = 12
    alleine_ab_we: int = 13
    halbtage: tuple[tuple[int, int], ...] = ((540, 840), (840, 1140))  # 09–14, 14–19

    @property
    def tag_ph(self) -> float:
        return self.personen_je_trupp * self.stunden_je_tag

    @property
    def halbtag_ph(self) -> float:
        return self.tag_ph / len(self.halbtage)

    @property
    def ganzer_tag(self) -> tuple[int, int]:
        return self.halbtage[0][0], self.halbtage[-1][1]


@dataclass(frozen=True)
class Trupp:
    id: uuid.UUID
    name: str
    arbeitstage: frozenset[int]  # ISO 1=Mo … 7=So
    fenster: tuple[Fenster, ...]
    abwesend: tuple[tuple[date, date], ...]


@dataclass(frozen=True)
class Bedarf:
    projekt_id: uuid.UUID
    we: int
    personenstunden: float
    plz: str
    strasse: str


@dataclass(frozen=True)
class Belegt:
    """One Trupp-Tag taken by one booking. A multi-day booking is one entry per day, with halb=None."""

    ressource_id: uuid.UUID
    tag: date
    halb: int | None  # index into Regeln.halbtage; None = the whole day
    we: int
    personenstunden: float
    plz: str | None = None
    strasse: str | None = None


@dataclass(frozen=True)
class Kandidat:
    ressource_id: uuid.UUID
    ressource_name: str
    tage: tuple[date, ...]
    halb: int | None
    beginnt: datetime
    endet: datetime
    grund: str = ""


def umfang(b: Bedarf, r: Regeln) -> tuple[str, int]:
    """("halb", 1) | ("tag", 1) | ("tage", n): how much of a Trupp the object takes."""
    if b.personenstunden > r.tag_ph:
        return "tage", math.ceil(b.personenstunden / r.tag_ph)
    if b.we >= r.alleine_ab_we or b.personenstunden > r.halbtag_ph:
        return "tag", 1
    return "halb", 1


def _einsetzbar(t: Trupp, d: date, projekt_id: uuid.UUID, feiertage: set[date], von_min: int, bis_min: int) -> bool:
    if d.isoweekday() not in t.arbeitstage or d in feiertage:
        return False
    if any(a <= d <= b for a, b in t.abwesend):
        return False
    return any(
        f.gueltig_von <= d and (f.gueltig_bis is None or d <= f.gueltig_bis) and d.isoweekday() in f.wochentage
        and f.beginn_minute <= von_min and bis_min <= f.ende_minute and projekt_id in f.projekt_ids
        for f in t.fenster
    )


def _zeit(d: date, minute: int, tz: ZoneInfo) -> datetime:
    return datetime.combine(d, time(minute // 60, minute % 60), tzinfo=tz)


def kandidaten(trupps: list[Trupp], b: Bedarf, von: date, bis: date, belegt: list[Belegt],
               feiertage: set[date], r: Regeln, tz: ZoneInfo) -> list[Kandidat]:
    """Every place the object fits, earliest first; on the same start, the Trupp order decides."""
    art, n = umfang(b, r)
    tag_von, tag_bis = r.ganzer_tag
    am: dict[tuple[uuid.UUID, date], list[Belegt]] = {}
    for x in belegt:
        am.setdefault((x.ressource_id, x.tag), []).append(x)

    out: list[tuple[datetime, int, Kandidat]] = []
    for rang, t in enumerate(trupps):
        d = von
        while d <= bis:
            schon = am.get((t.id, d), [])
            if art == "halb":
                voll = (len(schon) >= r.max_objekte_je_tag or any(x.halb is None for x in schon)
                        or sum(x.we for x in schon) + b.we > r.max_we_je_tag)
                if not voll:
                    for h, (a, e) in enumerate(r.halbtage):
                        if any(x.halb == h for x in schon) or not _einsetzbar(t, d, b.projekt_id, feiertage, a, e):
                            continue
                        k = Kandidat(t.id, t.name, (d,), h, _zeit(d, a, tz), _zeit(d, e, tz))
                        out.append((k.beginnt, rang, k))
            elif not schon and _einsetzbar(t, d, b.projekt_id, feiertage, tag_von, tag_bis):
                tage = [d]
                x = d
                while len(tage) < n and x < bis + timedelta(days=21):
                    x += timedelta(days=1)
                    if not _einsetzbar(t, x, b.projekt_id, feiertage, tag_von, tag_bis):
                        continue  # weekend, holiday, absence: skipped, the chain goes on
                    if am.get((t.id, x)):
                        break  # a taken working day breaks the chain
                    tage.append(x)
                if len(tage) == n:
                    k = Kandidat(t.id, t.name, tuple(tage), None, _zeit(d, tag_von, tz), _zeit(tage[-1], tag_bis, tz))
                    out.append((k.beginnt, rang, k))
            d += timedelta(days=1)
    out.sort(key=lambda z: (z[0], z[1]))
    return [k for _, _, k in out]


def bester(ks: list[Kandidat], belegt: list[Belegt], b: Bedarf, wegeplanung_tage: int) -> Kandidat | None:
    """The earliest place, unless a Trupp is already in the same street or postcode within
    `wegeplanung_tage` of it — then that one (Optimierung §19)."""
    if not ks:
        return None
    grenze = ks[0].tage[0] + timedelta(days=wegeplanung_tage)

    def naehe(k: Kandidat) -> int:
        dort = [x for x in belegt if x.ressource_id == k.ressource_id and x.tag in k.tage]
        if any(x.strasse == b.strasse and x.plz == b.plz for x in dort):
            return 2
        return 1 if any(x.plz == b.plz for x in dort) else 0

    nah = [k for k in ks if k.tage[0] <= grenze and naehe(k) > 0]
    if nah:
        k = max(nah, key=lambda k: (naehe(k), -k.beginnt.timestamp()))
        wo = "in derselben Straße" if naehe(k) == 2 else "im selben PLZ-Gebiet"
        return replace(k, grund=f"{k.ressource_name} ist an dem Tag schon {wo}")
    return replace(ks[0], grund="frühester freier Termin")
