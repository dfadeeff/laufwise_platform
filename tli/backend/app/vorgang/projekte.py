"""Projects: create, rename, put under a main project, let rest (abgeschlossen/archiviert), wake up, delete when empty.

Fixes against Cockpit (docs/paritaet/04 §5 Projekte):
- the counts are a decomposition: the object statuses are disjoint, so they add up to „Objekte“ (Cockpit's
  „Anschreibbar + Gesperrt + Ohne E-Mail“ did not), and the Erkundung tile sums to the same number;
- a main project shows the sum of its sub-projects instead of zeros;
- every change carries the project's real version, and the consequences are counted from current state with a
  `stand` hash that the confirmation must echo (a changed situation is refused, not silently applied);
- waking a project up asks first, too: it starts mails again.
"""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Buchung, Einsatzfenster, Klaerfall, Leiter, Objekt, Projekt, Ressource
from app.vorgang.aktionen import Feldfehler
from app.vorgang.basis import Abgelehnt, protokolliere

STATUS_TEXT = {"aktiv": "Aktiv", "abgeschlossen": "Abgeschlossen", "archiviert": "Archiviert"}
MAX_NAME = 120


async def ruhend_seit(s: AsyncSession) -> dict[uuid.UUID, datetime]:
    """Resting projects and since when, including the sub-projects of a resting main project."""
    rows = (await s.execute(select(Projekt.id, Projekt.haupt_id, Projekt.status, Projekt.ruht_seit))).all()
    eigen = {pid: seit or datetime.min.replace(tzinfo=timezone.utc) for pid, _, st, seit in rows if st != "aktiv"}
    out = dict(eigen)
    for pid, haupt, _, _ in rows:
        if haupt in eigen:
            out[pid] = min(out.get(pid, eigen[haupt]), eigen[haupt])
    return out


async def ruhende_projekte(s: AsyncSession) -> set[uuid.UUID]:
    return set(await ruhend_seit(s))


async def ruht(s: AsyncSession, projekt_id: uuid.UUID) -> bool:
    return projekt_id in await ruhende_projekte(s)


# ------------------------------------------------------------------ read ---

async def uebersicht(s: AsyncSession, jetzt: datetime) -> list[dict]:
    projekte = (await s.execute(select(Projekt).order_by(Projekt.gebiet, Projekt.name))).scalars().all()
    zahlen: dict[uuid.UUID, dict] = {p.id: {"status": {}, "erkundung": {}, "installation": {}, "objekte": 0, "we": 0, "warten_auf_termin": 0,
                                            "termine_kommend": 0, "klaerfaelle_offen": 0, "vorschlaege_offen": 0, "gesperrt": {}} for p in projekte}
    for pid, st, est, n, we in (await s.execute(select(Objekt.projekt_id, Objekt.status, Objekt.erkundung_status, func.count(),
                                                       func.sum(Objekt.we)).group_by(Objekt.projekt_id, Objekt.status, Objekt.erkundung_status))).all():
        z = zahlen[pid]
        z["status"][st] = z["status"].get(st, 0) + n
        z["erkundung"][est] = z["erkundung"].get(est, 0) + n
        z["objekte"] += n
        z["we"] += we or 0
        if est in ("offen", "in_terminierung"):
            z["warten_auf_termin"] += n
    for pid, ist, n in (await s.execute(select(Objekt.projekt_id, Objekt.installation_status, func.count())
                                         .group_by(Objekt.projekt_id, Objekt.installation_status))).all():
        zahlen[pid]["installation"][ist] = n
    for pid, status, n in (await s.execute(select(Objekt.projekt_id, Buchung.status, func.count()).select_from(Buchung).join(Objekt, Objekt.id == Buchung.objekt_id)
                                            .where(Buchung.status.in_(("bestaetigt", "vorgeschlagen")), Buchung.beginnt > jetzt)
                                            .group_by(Objekt.projekt_id, Buchung.status))).all():
        zahlen[pid]["termine_kommend" if status == "bestaetigt" else "vorschlaege_offen"] += n
    for pid, n in (await s.execute(select(Objekt.projekt_id, func.count()).select_from(Klaerfall).join(Objekt, Objekt.id == Klaerfall.objekt_id)
                                    .where(Klaerfall.offen.is_(True)).group_by(Objekt.projekt_id))).all():
        zahlen[pid]["klaerfaelle_offen"] += n
    from app.vorgang.sperren import grund_text
    for pid, sperre, n in (await s.execute(select(Objekt.projekt_id, Objekt.sperre, func.count()).where(Objekt.sperre.is_not(None))
                                            .group_by(Objekt.projekt_id, Objekt.sperre))).all():
        g = zahlen[pid]["gesperrt"]
        g[grund_text(sperre)] = g.get(grund_text(sperre), 0) + n  # audit 06 wave 4: why objects on this card are locked
    erkunder: dict[uuid.UUID, set[str]] = {}
    for f, name in (await s.execute(select(Einsatzfenster, Ressource.name).join(Ressource, Ressource.id == Einsatzfenster.ressource_id)
                                     .where(Einsatzfenster.aktiv.is_(True), Ressource.aktiv.is_(True),
                                            or_(Einsatzfenster.gueltig_bis.is_(None), Einsatzfenster.gueltig_bis >= jetzt.date())))).all():
        for pid in f.projekt_ids or []:
            erkunder.setdefault(uuid.UUID(str(pid)), set()).add(name)

    kinder: dict[uuid.UUID, list[Projekt]] = {}
    for p in projekte:
        if p.haupt_id:
            kinder.setdefault(p.haupt_id, []).append(p)
    out = []
    for p in projekte:
        z = {k: (dict(v) if isinstance(v, dict) else v) for k, v in zahlen[p.id].items()}
        for k in kinder.get(p.id, []):  # a main project is the sum of its parts (Cockpit showed zeros)
            for key, v in zahlen[k.id].items():
                if isinstance(v, dict):
                    for a, b in v.items():
                        z[key][a] = z[key].get(a, 0) + b
                else:
                    z[key] += v
        namen = set(erkunder.get(p.id, set()))
        if p.haupt_id:
            namen |= erkunder.get(p.haupt_id, set())  # a window on the main project covers its parts
        for k in kinder.get(p.id, []):
            namen |= erkunder.get(k.id, set())
        status_zahlen = z.pop("status")
        out.append({"id": p.id, "name": p.name, "gebiet": p.gebiet, "haupt_id": p.haupt_id, "status": p.status,
                    "status_text": STATUS_TEXT.get(p.status, p.status), "ruht_seit": p.ruht_seit, "version": p.version,
                    "frist": p.frist, "unterprojekte": len(kinder.get(p.id, [])), "erkunder": sorted(namen), **z,
                    "status_zahlen": status_zahlen})
    return out


# ----------------------------------------------------------------- write ---

def _name_pruefen(name: str) -> str:
    n = " ".join((name or "").split())
    if not n:
        raise Feldfehler({"name": "Bitte einen Namen eingeben."})
    if len(n) > MAX_NAME:
        raise Feldfehler({"name": f"Höchstens {MAX_NAME} Zeichen."})
    return n


async def _name_frei(s: AsyncSession, name: str, ausser: uuid.UUID | None = None) -> None:
    q = select(Projekt.id).where(func.lower(Projekt.name) == name.lower())
    if ausser:
        q = q.where(Projekt.id != ausser)
    if (await s.execute(q)).first():
        raise Feldfehler({"name": "Ein Projekt mit diesem Namen gibt es schon."})


async def _sperre(s: AsyncSession, projekt_id: uuid.UUID, version: int | None) -> Projekt:
    p = await s.get(Projekt, projekt_id, with_for_update=True, populate_existing=True)
    if p is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Projekt gibt es nicht.", 404)
    if version is not None and p.version != version:
        raise Abgelehnt("veraltet", "Das Projekt wurde inzwischen geändert. Die Übersicht ist neu geladen – bitte noch einmal.")
    return p


async def anlegen(s: AsyncSession, name: str, gebiet: str, haupt_id: uuid.UUID | None, jetzt: datetime, akteur: str) -> Projekt:
    n = _name_pruefen(name)
    g = " ".join((gebiet or "").split())[:MAX_NAME]
    await _name_frei(s, n)
    if haupt_id:
        h = await s.get(Projekt, haupt_id)
        if h is None or h.haupt_id is not None:
            raise Feldfehler({"haupt_id": "Nur ein Projekt ohne eigenes Hauptprojekt kann Hauptprojekt sein."})
        g = g or h.gebiet
    p = Projekt(id=uuid.uuid4(), name=n, gebiet=g, haupt_id=haupt_id, status="aktiv", version=1)
    s.add(p)
    await s.flush()
    await protokolliere(s, jetzt, "projekt_angelegt", akteur, None, nachher="aktiv", projekt_id=p.id, name=n, gebiet=g)
    return p


async def umbenennen(s: AsyncSession, projekt_id: uuid.UUID, version: int, name: str, gebiet: str | None, jetzt: datetime, akteur: str) -> Projekt:
    p = await _sperre(s, projekt_id, version)
    n = _name_pruefen(name)
    await _name_frei(s, n, ausser=p.id)
    alt = p.name
    p.name = n
    if gebiet is not None:
        p.gebiet = " ".join(gebiet.split())[:MAX_NAME]
    p.version += 1
    await protokolliere(s, jetzt, "projekt_umbenannt", akteur, None, vorher=alt, nachher=n, projekt_id=p.id)
    return p


async def _offene(s: AsyncSession, ids: list[uuid.UUID], jetzt: datetime) -> tuple[int, int]:
    rows = dict((await s.execute(select(Buchung.status, func.count()).join(Objekt, Objekt.id == Buchung.objekt_id)
                                 .where(Objekt.projekt_id.in_(ids), Buchung.beginnt > jetzt,
                                        Buchung.status.in_(("vorgeschlagen", "bestaetigt"))).group_by(Buchung.status))).all())
    return rows.get("vorgeschlagen", 0), rows.get("bestaetigt", 0)


def _stand(*teile) -> str:
    return hashlib.sha256("|".join(map(str, teile)).encode()).hexdigest()[:16]


async def haupt_folgen(s: AsyncSession, projekt_id: uuid.UUID, haupt_id: uuid.UUID | None, jetzt: datetime) -> dict:
    """What moving a project under (or away from) a main project changes. Bookings stay; only which
    Erkunder windows cover the project for *new* proposals changes."""
    p = await s.get(Projekt, projekt_id)
    if p is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Projekt gibt es nicht.", 404)
    if haupt_id == p.id:
        raise Feldfehler({"haupt_id": "Ein Projekt kann nicht sein eigenes Hauptprojekt sein."})
    if (await s.execute(select(Projekt.id).where(Projekt.haupt_id == p.id))).first():
        raise Feldfehler({"haupt_id": "Dieses Projekt ist selbst Hauptprojekt; es kann keinem anderen untergeordnet werden."})
    ziel = None
    if haupt_id:
        ziel = await s.get(Projekt, haupt_id)
        if ziel is None or ziel.haupt_id is not None:
            raise Feldfehler({"haupt_id": "Nur ein Projekt ohne eigenes Hauptprojekt kann Hauptprojekt sein."})
        if ziel.status == "archiviert":
            raise Feldfehler({"haupt_id": "Ein archiviertes Projekt kann kein Hauptprojekt werden."})
    vorschlaege, termine = await _offene(s, [p.id], jetzt)
    fenster = (await s.execute(select(Einsatzfenster.projekt_ids, Ressource.name).join(Ressource, Ressource.id == Einsatzfenster.ressource_id)
                               .where(Einsatzfenster.aktiv.is_(True), Ressource.aktiv.is_(True)))).all()

    def deckt(pid: uuid.UUID | None) -> set[str]:
        return {name for ids, name in fenster if pid and str(pid) in {str(x) for x in (ids or [])}}
    vorher, nachher = deckt(p.id) | deckt(p.haupt_id), deckt(p.id) | deckt(haupt_id)
    return {"projekt": p.name, "ziel": ziel.name if ziel else None, "vorschlaege": vorschlaege, "termine": termine,
            "erkunder_vorher": sorted(vorher), "erkunder_nachher": sorted(nachher),
            "stand": _stand(p.version, haupt_id, vorschlaege, termine, sorted(nachher))}


async def haupt_setzen(s: AsyncSession, projekt_id: uuid.UUID, version: int, haupt_id: uuid.UUID | None, stand: str,
                       jetzt: datetime, akteur: str) -> Projekt:
    p = await _sperre(s, projekt_id, version)
    f = await haupt_folgen(s, projekt_id, haupt_id, jetzt)
    if f["stand"] != stand:
        raise Abgelehnt("folgen_geaendert", "Die betroffenen Termine oder Erkunder haben sich geändert. Bitte die Folgen noch einmal ansehen.")
    alt = p.haupt_id
    p.haupt_id = haupt_id
    if haupt_id:
        p.gebiet = p.gebiet or (await s.get(Projekt, haupt_id)).gebiet
    p.version += 1
    await protokolliere(s, jetzt, "projekt_geordnet", akteur, None, vorher=str(alt) if alt else "ohne_hauptprojekt",
                        nachher=str(haupt_id) if haupt_id else "ohne_hauptprojekt", projekt_id=p.id,
                        vorher_haupt_id=alt, nachher_haupt_id=haupt_id)
    return p


async def status_folgen(s: AsyncSession, projekt_id: uuid.UUID, status: str, jetzt: datetime) -> dict:
    if status not in STATUS_TEXT:
        raise Feldfehler({"status": "Unbekannter Status."})
    p = await s.get(Projekt, projekt_id)
    if p is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Projekt gibt es nicht.", 404)
    ids = [p.id, *(await s.execute(select(Projekt.id).where(Projekt.haupt_id == p.id))).scalars()]
    warten = (await s.execute(select(func.count()).select_from(Objekt).where(
        Objekt.projekt_id.in_(ids), Objekt.erkundung_status.in_(("offen", "in_terminierung")), Objekt.sperre.is_(None)))).scalar_one()
    leitern = (await s.execute(select(func.count()).select_from(Leiter).join(Objekt, Objekt.id == Leiter.objekt_id).where(
        Objekt.projekt_id.in_(ids), Leiter.beendet.is_(None)))).scalar_one()
    vorschlaege, termine = await _offene(s, ids, jetzt)
    klaer = (await s.execute(select(func.count()).select_from(Klaerfall).join(Objekt, Objekt.id == Klaerfall.objekt_id).where(
        Objekt.projekt_id.in_(ids), Klaerfall.offen.is_(True)))).scalar_one()
    return {"projekt": p.name, "von": p.status, "nach": status, "unterprojekte": len(ids) - 1, "warten_auf_termin": warten,
            "laufende_erinnerungen": leitern, "vorschlaege": vorschlaege, "termine": termine, "klaerfaelle_offen": klaer,
            "stand": _stand(p.version, status, warten, leitern, vorschlaege, termine)}


async def status_setzen(s: AsyncSession, projekt_id: uuid.UUID, version: int, status: str, stand: str,
                        jetzt: datetime, akteur: str) -> Projekt:
    p = await _sperre(s, projekt_id, version)
    if p.status == status:
        return p
    f = await status_folgen(s, projekt_id, status, jetzt)
    if f["stand"] != stand:
        raise Abgelehnt("folgen_geaendert", "Seit der Rückfrage hat sich etwas geändert. Bitte die Folgen noch einmal ansehen.")
    alt = p.status
    p.status = status
    p.ruht_seit = None if status == "aktiv" else (p.ruht_seit if alt != "aktiv" else jetzt)
    p.version += 1
    await protokolliere(s, jetzt, "projekt_status", akteur, None, vorher=alt, nachher=status, projekt_id=p.id, name=p.name,
                        warten_auf_termin=f["warten_auf_termin"], laufende_erinnerungen=f["laufende_erinnerungen"])
    return p


async def loeschen(s: AsyncSession, projekt_id: uuid.UUID, version: int, jetzt: datetime, akteur: str) -> None:
    """Only an empty project: no objects, no sub-projects, no Erkunder window that names it."""
    p = await _sperre(s, projekt_id, version)
    if (await s.execute(select(Objekt.id).where(Objekt.projekt_id == p.id).limit(1))).first():
        raise Abgelehnt("nicht_leer", "Das Projekt hat Objekte. Archivieren Sie es stattdessen – gelöscht wird nur ein leeres Projekt.")
    if (await s.execute(select(Projekt.id).where(Projekt.haupt_id == p.id).limit(1))).first():
        raise Abgelehnt("nicht_leer", "Das Projekt ist Hauptprojekt anderer Projekte. Lösen Sie diese zuerst.")
    fenster = (await s.execute(select(Einsatzfenster.projekt_ids))).scalars().all()
    if any(str(p.id) in {str(x) for x in (ids or [])} for ids in fenster):
        raise Abgelehnt("nicht_leer", "Ein Einsatzfenster eines Erkunders nennt dieses Projekt. Ändern Sie es zuerst unter Team.")
    name = p.name
    await s.execute(delete(Projekt).where(Projekt.id == p.id))
    await protokolliere(s, jetzt, "projekt_geloescht", akteur, None, vorher="aktiv", nachher="geloescht", projekt_id=projekt_id, name=name)

