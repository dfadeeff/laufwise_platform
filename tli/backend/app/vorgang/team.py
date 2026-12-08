"""Team, working windows and holidays (block D).

Every change that takes time away from a person shows its consequences first (`folgen` + `stand`) and then
hands the affected bookings to `aktionen.termine_entziehen`: open proposals get a new one, confirmed
appointments become a Klärfall. Cockpit could not delete a window (F8) and its holiday list ended in 2027 (F9).
"""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import LIVE_BUCHUNG, Abwesenheit, Buchung, Einsatzfenster, Feiertag, Objekt, Projekt, Ressource
from app.vorgang.aktionen import AbwesenheitFolgen, Feldfehler, termine_entziehen
from app.vorgang.basis import Abgelehnt, protokolliere

_MAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
WT = ["", "Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def _stand(*teile) -> str:
    return hashlib.sha256("|".join(map(str, teile)).encode()).hexdigest()[:16]


def _pruefe_stand(erwartet: str, ist: str) -> None:
    if erwartet != ist:
        raise Abgelehnt("folgen_geaendert", "Inzwischen hat sich etwas geändert. Bitte die Folgen noch einmal ansehen.")


# --- Erkunder und Trupps -------------------------------------------------------------------------------
@dataclass
class RessourceDaten:
    name: str
    email: str | None
    arbeitstage: list[int]
    beginn_minute: int
    stunden_je_tag: int
    m365_kalender: str | None = None  # the mailbox whose calendar mirrors this resource (stage 4c)
    # [{tag: 1–7, von, bis, pausen: [[von, bis], …]}] in minutes; replaces start + hours when given (audit 06 #16)
    zeitplan: list[dict] | None = None
    mobil: str | None = None

    def ableiten(self) -> None:
        """Days, earliest start and average net hours follow from the plan, for every reader of the old fields."""
        if self.zeitplan:
            self.arbeitstage = sorted({z["tag"] for z in self.zeitplan})
            self.beginn_minute = min(z["von"] for z in self.zeitplan)
            netto = [z["bis"] - z["von"] - sum(b - a for a, b in z.get("pausen") or []) for z in self.zeitplan]
            self.stunden_je_tag = max(1, round(sum(netto) / len(netto) / 60))

    def _pruefe_zeitplan(self) -> str | None:
        tage = [z.get("tag") for z in self.zeitplan]
        if not tage or len(set(tage)) != len(tage) or any(t not in range(1, 8) for t in tage):
            return "Bitte jeden Arbeitstag einmal angeben."
        for z in self.zeitplan:
            wt = WT[z["tag"]]
            von, bis, ps = z.get("von"), z.get("bis"), sorted(z.get("pausen") or [])
            if not all(isinstance(x, int) and x % 15 == 0 for x in (von, bis, *[m for p in ps for m in p])):
                return f"{wt}: Zeiten bitte in Viertelstunden."
            if not 0 <= von < bis <= 24 * 60:
                return f"{wt}: Das Ende muss nach dem Beginn liegen."
            if len(ps) > 4:
                return f"{wt}: Höchstens vier Pausen."
            for i, (a, b) in enumerate(ps):
                if not von < a < b < bis:
                    return f"{wt}: Jede Pause muss innerhalb der Arbeitszeit liegen."
                if i and a < ps[i - 1][1]:
                    return f"{wt}: Pausen dürfen sich nicht überschneiden."
            netto = bis - von - sum(b - a for a, b in ps)
            if not 30 <= netto <= 12 * 60:
                return f"{wt}: Zwischen einer halben und zwölf Stunden Arbeitszeit."
        return None

    def pruefe(self) -> dict[str, str]:
        f = {}
        if self.zeitplan is not None:
            if fehler := self._pruefe_zeitplan():
                return {"zeitplan": fehler}
            self.ableiten()
        if not self.name.strip():
            f["name"] = "Bitte einen Namen eingeben."
        elif len(self.name.strip()) > 120:
            f["name"] = "Der Name ist zu lang."
        if self.email and not _MAIL.match(self.email.strip()):
            f["email"] = "Das ist keine gültige E-Mail-Adresse."
        if self.mobil and not re.fullmatch(r"\+?[0-9][0-9 /()-]{5,30}", self.mobil.strip()):
            f["mobil"] = "Bitte eine Telefonnummer eingeben, z. B. 0151 23456789."
        if self.m365_kalender and not _MAIL.match(self.m365_kalender.strip()):
            f["m365_kalender"] = "Bitte die Adresse des Postfachs eingeben, dessen Kalender gilt."
        if not self.arbeitstage or any(not 1 <= t <= 7 for t in self.arbeitstage):
            f["arbeitstage"] = "Bitte mindestens einen Arbeitstag wählen."
        if not 0 <= self.beginn_minute <= 22 * 60:
            f["beginn_minute"] = "Beginn zwischen 00:00 und 22:00."
        if not 1 <= self.stunden_je_tag <= 16:
            f["stunden_je_tag"] = "1 bis 16 Stunden."
        elif self.beginn_minute + self.stunden_je_tag * 60 > 24 * 60:
            f["stunden_je_tag"] = "Der Arbeitstag endet nach Mitternacht."
        return f


def _hm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def arbeitszeit_text(r: Ressource) -> str:
    """„Mo–Fr 09:00–18:00 · Pause 12:00–13:00“; days that differ are named on their own (Cockpit F13: one wording)."""
    plan = r.zeitplan or [{"tag": 7 if t == 0 else t, "von": r.beginn_minute, "bis": r.beginn_minute + r.stunden_je_tag * 60}
                          for t in r.arbeitstage]
    gruppen: dict[str, list[int]] = {}
    for z in sorted(plan, key=lambda z: z["tag"]):
        t = f"{_hm(z['von'])}–{_hm(z['bis'])}" + "".join(f" · Pause {_hm(a)}–{_hm(b)}" for a, b in z.get("pausen") or [])
        gruppen.setdefault(t, []).append(z["tag"])
    teile = []
    for t, tage in gruppen.items():
        zus = len(tage) > 2 and tage == list(range(tage[0], tage[-1] + 1))
        teile.append(f"{WT[tage[0]]}–{WT[tage[-1]]} {t}" if zus else f"{','.join(WT[x] for x in tage)} {t}")
    return "; ".join(teile)


async def _name_frei(s: AsyncSession, art: str, name: str, ausser: uuid.UUID | None = None) -> None:
    q = select(func.count()).select_from(Ressource).where(Ressource.art == art, func.lower(Ressource.name) == name.strip().lower())
    if ausser:
        q = q.where(Ressource.id != ausser)
    if (await s.execute(q)).scalar_one():
        raise Feldfehler({"name": "Diesen Namen gibt es schon."})


async def ressource_anlegen(s: AsyncSession, art: str, d: RessourceDaten, jetzt: datetime, akteur: str) -> Ressource:
    if art not in ("erkunder", "trupp"):
        raise Feldfehler({"art": "Erkunder oder Trupp."})
    if f := d.pruefe():
        raise Feldfehler(f)
    await _name_frei(s, art, d.name)
    r = Ressource(id=uuid.uuid4(), art=art, name=d.name.strip(), email=(d.email or "").strip() or None, mobil=(d.mobil or "").strip() or None,
                  m365_kalender=(d.m365_kalender or "").strip() or None,
                  arbeitstage=sorted(set(d.arbeitstage)), beginn_minute=d.beginn_minute, stunden_je_tag=d.stunden_je_tag,
                  zeitplan=d.zeitplan or None, aktiv=True)
    s.add(r)
    await s.flush()
    await protokolliere(s, jetzt, "ressource_angelegt", akteur, None, nachher=r.name, ressource=r.name, ressource_art=art)
    return r


def _im_dienst(b: Buchung, art: str, arbeitstage, beginn: int, stunden: int, zeitplan, tz: ZoneInfo) -> bool:
    """Does the booking lie inside this working time? Trupps: only the weekday counts (their day comes from the
    Trupp settings); Erkunder: weekday, from–to and no break overlapping it."""
    tage = [date.fromisoformat(t) for t in b.tage] if b.tage else [b.beginnt.astimezone(tz).date()]
    plan = {z["tag"]: z for z in zeitplan} if zeitplan else \
        {7 if t == 0 else t: {"von": beginn, "bis": beginn + stunden * 60, "pausen": []} for t in arbeitstage}
    if any(t.isoweekday() not in plan for t in tage):
        return False
    if art == "trupp":
        return True
    a, e = b.beginnt.astimezone(tz), b.endet.astimezone(tz)
    m0, m1 = a.hour * 60 + a.minute, e.hour * 60 + e.minute or 24 * 60
    z = plan[a.isoweekday()]
    return z["von"] <= m0 and m1 <= z["bis"] and not any(m0 < q and p < m1 for p, q in z.get("pausen") or [])


async def ressource_folgen(s: AsyncSession, rid: uuid.UUID, d: RessourceDaten, werte: dict, jetzt: datetime) -> dict:
    """Appointments inside the old working time and outside the new one (audit 06 #17)."""
    r = await s.get(Ressource, rid)
    if r is None:
        raise Abgelehnt("nicht_gefunden", "Diese Person gibt es nicht.", 404)
    if f := d.pruefe():
        raise Feldfehler(f)
    tz = ZoneInfo(werte["zeitzone"])
    betroffen = [b for b in await _zukunft(s, rid, jetzt)
                 if _im_dienst(b, r.art, r.arbeitstage, r.beginn_minute, r.stunden_je_tag, r.zeitplan, tz)
                 and not _im_dienst(b, r.art, d.arbeitstage, d.beginn_minute, d.stunden_je_tag, d.zeitplan, tz)]
    return _folgen(betroffen, rid)


def _folgen(betroffen: list[Buchung], *schluessel) -> dict:
    v = [(b.objekt_id, b.beginnt) for b in betroffen if b.status == "vorgeschlagen"]
    k = [(b.objekt_id, b.beginnt) for b in betroffen if b.status == "bestaetigt"]
    return {"folgen": AbwesenheitFolgen(v, k), "vorschlaege": len(v), "bestaetigte": len(k),
            "stand": _stand(*schluessel, *sorted(str(b.id) for b in betroffen))}


async def ressource_aendern(s: AsyncSession, rid: uuid.UUID, d: RessourceDaten, jetzt: datetime, akteur: str, *,
                            werte: dict | None = None, stand: str | None = None) -> Ressource:
    """A change that takes working time away needs the `stand` of its consequences; one that does not, needs none."""
    from app.vorgang.basis import einstellungen

    r = (await s.execute(select(Ressource).where(Ressource.id == rid).with_for_update())).scalar_one_or_none()
    if r is None:
        raise Abgelehnt("nicht_gefunden", "Diese Person gibt es nicht.", 404)
    if f := d.pruefe():
        raise Feldfehler(f)
    await _name_frei(s, r.art, d.name, ausser=r.id)
    werte = werte or await einstellungen(s)
    folgen = await ressource_folgen(s, rid, d, werte, jetzt)
    if folgen["vorschlaege"] + folgen["bestaetigte"]:
        _pruefe_stand(stand or "", folgen["stand"])
    vorher = f"{r.name} · {r.email or '—'} · Kalender {r.m365_kalender or '—'} · {arbeitszeit_text(r)}"
    r.name, r.email, r.m365_kalender = d.name.strip(), (d.email or "").strip() or None, (d.m365_kalender or "").strip() or None
    r.mobil = (d.mobil or "").strip() or None
    r.arbeitstage, r.beginn_minute, r.stunden_je_tag = sorted(set(d.arbeitstage)), d.beginn_minute, d.stunden_je_tag
    r.zeitplan = d.zeitplan or None
    nachher = f"{r.name} · {r.email or '—'} · Kalender {r.m365_kalender or '—'} · {arbeitszeit_text(r)}"
    if vorher != nachher:
        await s.flush()
        await termine_entziehen(s, folgen["folgen"], "arbeitszeit_geaendert",
                                lambda t: f"{r.name} arbeitet am {t:%d.%m.%Y} zu dieser Zeit nicht mehr", werte, jetzt, akteur)
        await protokolliere(s, jetzt, "ressource_geaendert", akteur, None, vorher=vorher, nachher=nachher, ressource=r.name,
                            vorschlaege_ersetzt=folgen["vorschlaege"], termine_zu_klaeren=folgen["bestaetigte"])
    return r


async def _zukunft(s: AsyncSession, rid: uuid.UUID, jetzt: datetime) -> list[Buchung]:
    return list((await s.execute(select(Buchung).where(Buchung.ressource_id == rid, Buchung.beginnt > jetzt,
                                                       Buchung.status.in_(LIVE_BUCHUNG)).order_by(Buchung.beginnt))).scalars())


async def aktiv_folgen(s: AsyncSession, rid: uuid.UUID, aktiv: bool, jetzt: datetime) -> dict:
    r = await s.get(Ressource, rid)
    if r is None:
        raise Abgelehnt("nicht_gefunden", "Diese Person gibt es nicht.", 404)
    b = [] if aktiv else await _zukunft(s, rid, jetzt)
    v = sum(x.status == "vorgeschlagen" for x in b)
    return {"vorschlaege": v, "bestaetigte": len(b) - v, "stand": _stand(r.aktiv, aktiv, *(x.id for x in b))}


async def aktiv_setzen(s: AsyncSession, rid: uuid.UUID, aktiv: bool, stand: str, werte: dict, jetzt: datetime, akteur: str) -> dict:
    r = (await s.execute(select(Ressource).where(Ressource.id == rid).with_for_update())).scalar_one_or_none()
    if r is None:
        raise Abgelehnt("nicht_gefunden", "Diese Person gibt es nicht.", 404)
    f = await aktiv_folgen(s, rid, aktiv, jetzt)
    _pruefe_stand(stand, f["stand"])
    if r.aktiv == aktiv:
        return f
    b = [] if aktiv else await _zukunft(s, rid, jetzt)
    r.aktiv = aktiv
    await s.flush()
    if b:
        await termine_entziehen(s, AbwesenheitFolgen([(x.objekt_id, x.beginnt) for x in b if x.status == "vorgeschlagen"],
                                                     [(x.objekt_id, x.beginnt) for x in b if x.status == "bestaetigt"]),
                                "trupp_abwesend" if r.art == "trupp" else "erkunder_abwesend",
                                lambda t: f"{r.name} ist ab {t:%d.%m.%Y} nicht mehr im Einsatz", werte, jetzt, akteur)
    await protokolliere(s, jetzt, "ressource_aktiv" if aktiv else "ressource_inaktiv", akteur, None,
                        vorher="inaktiv" if aktiv else "aktiv", nachher="aktiv" if aktiv else "inaktiv", ressource=r.name,
                        vorschlaege_ersetzt=f["vorschlaege"], termine_zu_klaeren=f["bestaetigte"])
    return f


async def abwesenheit_loeschen(s: AsyncSession, aid: uuid.UUID, jetzt: datetime, akteur: str) -> None:
    """Only gives time back; nothing to rebook."""
    a = await s.get(Abwesenheit, aid)
    if a is None:
        raise Abgelehnt("nicht_gefunden", "Diese Abwesenheit gibt es nicht mehr.", 404)
    r = await s.get(Ressource, a.ressource_id)
    await s.execute(delete(Abwesenheit).where(Abwesenheit.id == aid))
    await protokolliere(s, jetzt, "erkunder_abwesenheit_entfernt", akteur, None, vorher=f"{a.von:%d.%m.%Y}–{a.bis:%d.%m.%Y}",
                        erkunder=r.name if r else None, von=a.von.isoformat(), bis=a.bis.isoformat())


async def abwesenheit_aendern_folgen(s: AsyncSession, aid: uuid.UUID, von: date, bis: date, werte: dict) -> dict:
    """Only what the new period adds: a confirmed appointment inside the old period already became a Klärfall."""
    from app.vorgang.aktionen import abwesenheit_folgen

    a = await s.get(Abwesenheit, aid)
    if a is None:
        raise Abgelehnt("nicht_gefunden", "Diese Abwesenheit gibt es nicht mehr.", 404)
    if bis < von:
        raise Feldfehler({"bis": "„Bis“ liegt vor „von“."})
    neu, alt = await abwesenheit_folgen(s, a.ressource_id, von, bis, werte), await abwesenheit_folgen(s, a.ressource_id, a.von, a.bis, werte)
    f = AbwesenheitFolgen([x for x in neu.vorschlaege if x not in alt.vorschlaege], [x for x in neu.bestaetigte if x not in alt.bestaetigte])
    return {"folgen": f, "vorschlaege": len(f.vorschlaege), "bestaetigte": len(f.bestaetigte),
            "stand": _stand(aid, von, bis, *sorted(map(str, f.vorschlaege + f.bestaetigte)))}


async def abwesenheit_aendern(s: AsyncSession, aid: uuid.UUID, von: date, bis: date, grund: str, stand: str, werte: dict,
                              jetzt: datetime, akteur: str) -> dict:
    a = (await s.execute(select(Abwesenheit).where(Abwesenheit.id == aid).with_for_update())).scalar_one_or_none()
    if a is None:
        raise Abgelehnt("nicht_gefunden", "Diese Abwesenheit gibt es nicht mehr.", 404)
    f = await abwesenheit_aendern_folgen(s, aid, von, bis, werte)
    _pruefe_stand(stand, f["stand"])
    r = await s.get(Ressource, a.ressource_id)
    vorher = f"{a.von:%d.%m.%Y}–{a.bis:%d.%m.%Y} · {a.grund or '—'}"
    a.von, a.bis, a.grund = von, bis, grund.strip() or None
    await s.flush()
    await termine_entziehen(s, f["folgen"], "trupp_abwesend" if r.art == "trupp" else "erkunder_abwesend",
                            lambda t: f"{r.name} ist am {t:%d.%m.%Y} abwesend", werte, jetzt, akteur)
    await protokolliere(s, jetzt, "erkunder_abwesenheit_geaendert", akteur, None, vorher=vorher,
                        nachher=f"{von:%d.%m.%Y}–{bis:%d.%m.%Y} · {a.grund or '—'}", erkunder=r.name,
                        vorschlaege_ersetzt=f["vorschlaege"], termine_zu_klaeren=f["bestaetigte"])
    return {"vorschlaege": f["vorschlaege"], "bestaetigte": f["bestaetigte"]}


# --- Einsatzfenster ---------------------------------------------------------------------------------------
async def _expandiert(s: AsyncSession, ids: list[uuid.UUID]) -> list[str]:
    """A main project includes its sub-projects (stored expanded, as the planner reads them)."""
    if not ids:
        return []
    kinder = (await s.execute(select(Projekt.id).where(Projekt.haupt_id.in_(ids)))).scalars().all()
    da = set((await s.execute(select(Projekt.id).where(Projekt.id.in_(ids)))).scalars())
    if fremd := set(ids) - da:
        raise Feldfehler({"projekt_ids": f"{len(fremd)} Projekt(e) gibt es nicht."})
    return sorted({str(x) for x in [*ids, *kinder]})


def _fenster_out(f: Einsatzfenster, namen: dict) -> dict:
    ids = set(f.projekt_ids)
    # name a main project once instead of listing all its sub-projects
    gezeigt = sorted(name for pid, (name, haupt) in namen.items()
                     if str(pid) in ids and (haupt is None or str(haupt) not in ids))
    return {"id": f.id, "gueltig_von": f.gueltig_von, "gueltig_bis": f.gueltig_bis, "wochentage": f.wochentage,
            "beginn_minute": f.beginn_minute, "ende_minute": f.ende_minute, "aktiv": f.aktiv, "projekte": gezeigt,
            "projekt_ids": f.projekt_ids}


async def fenster_liste(s: AsyncSession, rid: uuid.UUID, heute: date) -> list[dict]:
    namen = {p.id: (p.name, p.haupt_id) for p in (await s.execute(select(Projekt))).scalars()}
    rows = (await s.execute(select(Einsatzfenster).where(Einsatzfenster.ressource_id == rid)
                            .order_by(Einsatzfenster.aktiv.desc(), Einsatzfenster.gueltig_von.desc()))).scalars()
    return [{**_fenster_out(f, namen), "abgelaufen": f.gueltig_bis is not None and f.gueltig_bis < heute} for f in rows]


@dataclass
class FensterDaten:
    gueltig_von: date
    gueltig_bis: date | None
    wochentage: list[int]
    beginn_minute: int
    ende_minute: int
    projekt_ids: list[uuid.UUID]
    aktiv: bool = True

    def pruefe(self) -> dict[str, str]:
        f = {}
        if self.gueltig_bis and self.gueltig_bis < self.gueltig_von:
            f["gueltig_bis"] = "„Bis“ liegt vor „ab“."
        if not self.wochentage or any(not 1 <= t <= 7 for t in self.wochentage):
            f["wochentage"] = "Bitte mindestens einen Wochentag wählen."
        if not 0 <= self.beginn_minute < self.ende_minute <= 24 * 60:
            f["ende_minute"] = "Das Ende muss nach dem Beginn liegen."
        elif self.ende_minute - self.beginn_minute < 30:
            f["ende_minute"] = "Ein Fenster braucht mindestens 30 Minuten."
        if not self.projekt_ids:
            f["projekt_ids"] = "Bitte mindestens ein Projekt wählen – sonst ist der Erkunder nirgends buchbar."
        return f


async def fenster_anlegen(s: AsyncSession, rid: uuid.UUID, d: FensterDaten, jetzt: datetime, akteur: str) -> Einsatzfenster:
    r = await s.get(Ressource, rid)
    if r is None or r.art != "erkunder":
        raise Abgelehnt("nicht_gefunden", "Diesen Erkunder gibt es nicht.", 404)
    if f := d.pruefe():
        raise Feldfehler(f)
    w = Einsatzfenster(id=uuid.uuid4(), ressource_id=rid, gueltig_von=d.gueltig_von, gueltig_bis=d.gueltig_bis,
                       wochentage=sorted(set(d.wochentage)), beginn_minute=d.beginn_minute, ende_minute=d.ende_minute,
                       projekt_ids=await _expandiert(s, d.projekt_ids), aktiv=True)
    s.add(w)
    await s.flush()
    await protokolliere(s, jetzt, "einsatzfenster_angelegt", akteur, None, nachher=_fenster_text(w), erkunder=r.name)
    return w


def _fenster_text(w: Einsatzfenster) -> str:
    bis = f"{w.gueltig_bis:%d.%m.%Y}" if w.gueltig_bis else "offen"
    return (f"{w.gueltig_von:%d.%m.%Y}–{bis} · {','.join(WT[t] for t in w.wochentage)} · "
            f"{w.beginn_minute // 60:02d}:{w.beginn_minute % 60:02d}–{w.ende_minute // 60:02d}:{w.ende_minute % 60:02d}")


def _deckt(w: Einsatzfenster, b: Buchung, projekt_id: uuid.UUID, tz: ZoneInfo) -> bool:
    a, e = b.beginnt.astimezone(tz), b.endet.astimezone(tz)
    m0, m1 = a.hour * 60 + a.minute, e.hour * 60 + e.minute or 24 * 60
    return (w.aktiv and w.gueltig_von <= a.date() and (w.gueltig_bis is None or a.date() <= w.gueltig_bis)
            and a.isoweekday() in w.wochentage and w.beginn_minute <= m0 and m1 <= w.ende_minute and str(projekt_id) in w.projekt_ids)


async def _fenster_folgen(s: AsyncSession, w: Einsatzfenster, ersatz: Einsatzfenster | None, werte: dict, jetzt: datetime,
                          *schluessel) -> dict:
    """Bookings covered by this window and by no other active one that the replacement (None = removal) leaves out."""
    tz = ZoneInfo(werte["zeitzone"])
    andere = (await s.execute(select(Einsatzfenster).where(Einsatzfenster.ressource_id == w.ressource_id, Einsatzfenster.id != w.id,
                                                           Einsatzfenster.aktiv.is_(True)))).scalars().all()
    betroffen = []
    for b in await _zukunft(s, w.ressource_id, jetzt):
        pid = (await s.execute(select(Objekt.projekt_id).where(Objekt.id == b.objekt_id))).scalar_one()
        if _deckt(w, b, pid, tz) and not any(_deckt(x, b, pid, tz) for x in andere) and not (ersatz and _deckt(ersatz, b, pid, tz)):
            betroffen.append(b)
    return _folgen(betroffen, w.id, *schluessel)


async def fenster_folgen(s: AsyncSession, fid: uuid.UUID, werte: dict, jetzt: datetime) -> dict:
    w = await s.get(Einsatzfenster, fid)
    if w is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Einsatzfenster gibt es nicht mehr.", 404)
    return await _fenster_folgen(s, w, None, werte, jetzt)


async def _ersatz(s: AsyncSession, w: Einsatzfenster, d: FensterDaten) -> Einsatzfenster:
    """The window as it would be after the change — a detached object, never added to the session."""
    if f := d.pruefe():
        raise Feldfehler(f)
    return Einsatzfenster(id=w.id, ressource_id=w.ressource_id, gueltig_von=d.gueltig_von, gueltig_bis=d.gueltig_bis,
                          wochentage=sorted(set(d.wochentage)), beginn_minute=d.beginn_minute, ende_minute=d.ende_minute,
                          projekt_ids=await _expandiert(s, d.projekt_ids), aktiv=d.aktiv)


async def fenster_aendern_folgen(s: AsyncSession, fid: uuid.UUID, d: FensterDaten, werte: dict, jetzt: datetime) -> dict:
    w = await s.get(Einsatzfenster, fid)
    if w is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Einsatzfenster gibt es nicht mehr.", 404)
    neu = await _ersatz(s, w, d)
    return await _fenster_folgen(s, w, neu, werte, jetzt, _fenster_text(neu), neu.aktiv, *neu.projekt_ids)


async def fenster_aendern(s: AsyncSession, fid: uuid.UUID, d: FensterDaten, stand: str, werte: dict, jetzt: datetime,
                          akteur: str) -> dict:
    """Cockpit could only add windows (F8). Narrowing one moves what no longer fits, like a removal."""
    w = (await s.execute(select(Einsatzfenster).where(Einsatzfenster.id == fid).with_for_update())).scalar_one_or_none()
    if w is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Einsatzfenster gibt es nicht mehr.", 404)
    f = await fenster_aendern_folgen(s, fid, d, werte, jetzt)
    _pruefe_stand(stand, f["stand"])
    neu = await _ersatz(s, w, d)
    r = await s.get(Ressource, w.ressource_id)
    vorher = _fenster_text(w) + ("" if w.aktiv else " · aus")
    for k in ("gueltig_von", "gueltig_bis", "wochentage", "beginn_minute", "ende_minute", "projekt_ids", "aktiv"):
        setattr(w, k, getattr(neu, k))
    await s.flush()
    await termine_entziehen(s, f["folgen"], "einsatz_geaendert", lambda t: f"{r.name} ist am {t:%d.%m.%Y} nicht mehr eingeplant",
                            werte, jetzt, akteur)
    await protokolliere(s, jetzt, "einsatzfenster_geaendert", akteur, None, vorher=vorher,
                        nachher=_fenster_text(w) + ("" if w.aktiv else " · aus"), erkunder=r.name,
                        vorschlaege_ersetzt=f["vorschlaege"], termine_zu_klaeren=f["bestaetigte"])
    return {"vorschlaege": f["vorschlaege"], "bestaetigte": f["bestaetigte"]}


async def fenster_loeschen(s: AsyncSession, fid: uuid.UUID, stand: str, werte: dict, jetzt: datetime, akteur: str) -> dict:
    w = (await s.execute(select(Einsatzfenster).where(Einsatzfenster.id == fid).with_for_update())).scalar_one_or_none()
    if w is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Einsatzfenster gibt es nicht mehr.", 404)
    f = await fenster_folgen(s, fid, werte, jetzt)
    _pruefe_stand(stand, f["stand"])
    r = await s.get(Ressource, w.ressource_id)
    text = _fenster_text(w)
    await s.execute(delete(Einsatzfenster).where(Einsatzfenster.id == fid))
    await s.flush()
    await termine_entziehen(s, f["folgen"], "einsatz_entfernt", lambda t: f"{r.name} ist am {t:%d.%m.%Y} nicht mehr eingeplant",
                            werte, jetzt, akteur)
    await protokolliere(s, jetzt, "einsatzfenster_entfernt", akteur, None, vorher=text, erkunder=r.name,
                        vorschlaege_ersetzt=f["vorschlaege"], termine_zu_klaeren=f["bestaetigte"])
    return {"vorschlaege": f["vorschlaege"], "bestaetigte": f["bestaetigte"]}


# --- Feiertage ----------------------------------------------------------------------------------------------
def ostersonntag(jahr: int) -> date:
    """Anonymous Gregorian algorithm (Meeus/Jones/Butcher)."""
    a, b, c = jahr % 19, jahr // 100, jahr % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    monat = (h + l - 7 * m + 114) // 31
    tag = (h + l - 7 * m + 114) % 31 + 1
    return date(jahr, monat, tag)


def nrw(jahr: int, betriebsfrei: bool = True) -> dict[date, str]:
    """Statutory holidays in North Rhine-Westphalia (all three projects lie there), plus optional company days off."""
    o = ostersonntag(jahr)
    t = {date(jahr, 1, 1): "Neujahr", o - timedelta(days=2): "Karfreitag", o + timedelta(days=1): "Ostermontag",
         date(jahr, 5, 1): "Tag der Arbeit", o + timedelta(days=39): "Christi Himmelfahrt", o + timedelta(days=50): "Pfingstmontag",
         o + timedelta(days=60): "Fronleichnam", date(jahr, 10, 3): "Tag der Deutschen Einheit", date(jahr, 11, 1): "Allerheiligen",
         date(jahr, 12, 25): "1. Weihnachtstag", date(jahr, 12, 26): "2. Weihnachtstag"}
    if betriebsfrei:
        t |= {date(jahr, 12, 24): "Heiligabend (betriebsfrei)", date(jahr, 12, 31): "Silvester (betriebsfrei)"}
    return t


MAX_SPERRZEIT_TAGE = 62


def sperrzeit(von: date, bis: date, grund: str) -> dict[date, str]:
    """A closure for the whole company, from–to, as free days (audit 06 wave 4). The planner reads them like holidays."""
    from app.vorgang.aktionen import Feldfehler
    if not grund.strip():
        raise Feldfehler({"bezeichnung": "Bitte einen Grund angeben."})
    if bis < von:
        raise Feldfehler({"bis": "„Bis“ liegt vor „Von“."})
    if (bis - von).days + 1 > MAX_SPERRZEIT_TAGE:
        raise Feldfehler({"bis": f"Höchstens {MAX_SPERRZEIT_TAGE} Tage am Stück."})
    return {von + timedelta(days=i): grund.strip() for i in range((bis - von).days + 1)}


async def feiertage(s: AsyncSession, ab: date) -> list[dict]:
    rows = (await s.execute(select(Feiertag).where(Feiertag.datum >= ab - timedelta(days=366)).order_by(Feiertag.datum))).scalars()
    return [{"datum": f.datum, "bezeichnung": f.bezeichnung} for f in rows]


async def _betroffen(s: AsyncSession, tage: list[date], tz: ZoneInfo, jetzt: datetime) -> AbwesenheitFolgen:
    v, k = [], []
    gesehen: set[uuid.UUID] = set()
    for d in tage:
        a = datetime.combine(d, datetime.min.time(), tz)
        for b in (await s.execute(select(Buchung).where(Buchung.endet > max(a, jetzt), Buchung.beginnt < a + timedelta(days=1),
                                                        Buchung.status.in_(LIVE_BUCHUNG)))).scalars():
            # an installation over several days only if it works on that day
            if b.id in gesehen or (b.tage and d.isoformat() not in b.tage):
                continue
            gesehen.add(b.id)
            (v if b.status == "vorgeschlagen" else k).append((b.objekt_id, b.beginnt))
    return AbwesenheitFolgen(v, k)


async def feiertage_folgen(s: AsyncSession, neu: dict[date, str], werte: dict, jetzt: datetime) -> dict:
    da = set((await s.execute(select(Feiertag.datum).where(Feiertag.datum.in_(list(neu))))).scalars()) if neu else set()
    fehlen = {d: n for d, n in sorted(neu.items()) if d not in da and d >= jetzt.date()}
    f = await _betroffen(s, list(fehlen), ZoneInfo(werte["zeitzone"]), jetzt)
    return {"neu": [{"datum": d, "bezeichnung": n} for d, n in fehlen.items()], "schon_da": len(da),
            "vorschlaege": len(f.vorschlaege), "bestaetigte": len(f.bestaetigte), "folgen": f,
            "stand": _stand(*fehlen, *(x[0] for x in f.vorschlaege), *(x[0] for x in f.bestaetigte))}


async def feiertage_eintragen(s: AsyncSession, neu: dict[date, str], stand: str, werte: dict, jetzt: datetime, akteur: str) -> dict:
    for d, n in neu.items():
        if not n.strip() or len(n.strip()) > 100:
            raise Feldfehler({"bezeichnung": "Bitte eine Bezeichnung (höchstens 100 Zeichen) eingeben."})
    f = await feiertage_folgen(s, neu, werte, jetzt)
    _pruefe_stand(stand, f["stand"])
    if not f["neu"]:
        return {"eingetragen": 0, "vorschlaege": 0, "bestaetigte": 0}
    await s.execute(insert(Feiertag), [{"datum": x["datum"], "bezeichnung": x["bezeichnung"].strip()} for x in f["neu"]])
    await s.flush()
    await termine_entziehen(s, f["folgen"], "feiertag", lambda t: f"Der {t:%d.%m.%Y} ist ein Feiertag", werte, jetzt, akteur)
    await protokolliere(s, jetzt, "feiertage_eingetragen", akteur, None, nachher=f"{len(f['neu'])} Tage",
                        von=f["neu"][0]["datum"].isoformat(), bis=f["neu"][-1]["datum"].isoformat(),
                        vorschlaege_ersetzt=f["vorschlaege"], termine_zu_klaeren=f["bestaetigte"])
    return {"eingetragen": len(f["neu"]), "vorschlaege": f["vorschlaege"], "bestaetigte": f["bestaetigte"]}


async def feiertag_loeschen(s: AsyncSession, datum: date, jetzt: datetime, akteur: str) -> None:
    f = await s.get(Feiertag, datum)
    if f is None:
        raise Abgelehnt("nicht_gefunden", "Diesen Feiertag gibt es nicht.", 404)
    await s.execute(delete(Feiertag).where(Feiertag.datum == datum))
    await protokolliere(s, jetzt, "feiertag_entfernt", akteur, None, vorher=f"{datum:%d.%m.%Y} {f.bezeichnung}")
