"""Experience tables from what was measured (audit 06 #18): per object the hours the Trupp reported back, else the
surveyor's estimate, grouped by the survey's Leitungsweg, confirmed WE and storeys. Built on request, released by an
admin; only a released table changes any estimate."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AufwandTabelle, Buchung, Erkundung
from app.domain import erfahrung
from app.domain.aufwand import Schaetzung, faustformel
from app.vorgang.basis import Abgelehnt, protokolliere


async def freigegebene(s: AsyncSession) -> AufwandTabelle | None:
    return (await s.execute(select(AufwandTabelle).where(AufwandTabelle.status == "freigegeben"))).scalar_one_or_none()


async def systemwert(s: AsyncSession, we: int, leitungsweg: str, geschosse: int | None, werte: dict) -> Schaetzung:
    """Experience if a released cell has enough objects, else the rule of thumb."""
    t = await freigegebene(s) if geschosse else None
    x = t and erfahrung.nachschlagen(t.zellen, leitungsweg, we, geschosse, mindest=int(werte["aufwand"]["mindest_vergleichsobjekte"]))
    return x or faustformel(we, leitungsweg, werte["aufwand"])


async def _zeilen(s: AsyncSession) -> tuple[list[erfahrung.Zeile], int, int, int]:
    letzte: dict[uuid.UUID, Erkundung] = {}
    for e in (await s.execute(select(Erkundung).order_by(Erkundung.erfasst_am))).scalars():
        letzte[e.objekt_id] = e
    ist: dict[uuid.UUID, float] = {}
    for b in (await s.execute(select(Buchung).where(Buchung.art == "installation", Buchung.status == "erledigt",
                                                    Buchung.rueckmeldung.is_not(None)).order_by(Buchung.beginnt))).scalars():
        if (b.rueckmeldung or {}).get("personenstunden"):
            ist[b.objekt_id] = float(b.rueckmeldung["personenstunden"])
    zeilen, tats = [], 0
    for oid, e in letzte.items():
        if not (e.leitungsweg and e.we_bestaetigt and e.geschosse):
            continue
        stunden = ist.get(oid) or e.aufwand_stunden
        if not stunden:
            continue
        tats += oid in ist
        zeilen.append(erfahrung.Zeile(e.leitungsweg, e.we_bestaetigt, e.geschosse, float(stunden)))
    return zeilen, len(letzte), tats, len(zeilen) - tats


async def vorschlagen(s: AsyncSession, jetzt: datetime, akteur: str) -> AufwandTabelle:
    zeilen, gelesen, tats, gesch = await _zeilen(s)
    if not zeilen:
        raise Abgelehnt("keine_daten", "Noch keine Erkundung mit Leitungsweg, WE, Geschossen und Stunden – daraus lässt sich keine Tabelle bilden.")
    await s.execute(update(AufwandTabelle).where(AufwandTabelle.status == "vorschlag").values(
        status="verworfen", entschieden_am=jetzt, entschieden_von=f"{akteur} (neuer Vorschlag)"))
    nr = ((await s.execute(select(func.max(AufwandTabelle.nummer)))).scalar() or 0) + 1
    t = AufwandTabelle(id=uuid.uuid4(), nummer=nr, status="vorschlag", zeilen_gelesen=gelesen, tatsaechlich=tats, geschaetzt=gesch,
                       zellen=erfahrung.zellen(zeilen), erstellt_am=jetzt, erstellt_von=akteur)
    s.add(t)
    await s.flush()
    await protokolliere(s, jetzt, "aufwand_tabelle_vorgeschlagen", akteur, None, nachher=f"Tabelle {nr}",
                        objekte=len(zeilen), zellen=len(t.zellen), tatsaechlich=tats, geschaetzt=gesch)
    return t


async def _entscheiden(s: AsyncSession, tid: uuid.UUID, status: str, jetzt: datetime, akteur: str) -> AufwandTabelle:
    t = (await s.execute(select(AufwandTabelle).where(AufwandTabelle.id == tid).with_for_update())).scalar_one_or_none()
    if t is None:
        raise Abgelehnt("nicht_gefunden", "Diese Tabelle gibt es nicht.", 404)
    if t.status != "vorschlag":
        raise Abgelehnt("schon_entschieden", f"Tabelle {t.nummer} ist schon entschieden.")
    if status == "freigegeben":
        await s.execute(update(AufwandTabelle).where(AufwandTabelle.status == "freigegeben").values(status="abgeloest"))
        await s.flush()
    t.status, t.entschieden_am, t.entschieden_von = status, jetzt, akteur
    await s.flush()
    await protokolliere(s, jetzt, f"aufwand_tabelle_{status}", akteur, None, vorher="vorschlag", nachher=f"Tabelle {t.nummer}")
    return t


async def freigeben(s: AsyncSession, tid: uuid.UUID, jetzt: datetime, akteur: str) -> AufwandTabelle:
    return await _entscheiden(s, tid, "freigegeben", jetzt, akteur)


async def verwerfen(s: AsyncSession, tid: uuid.UUID, jetzt: datetime, akteur: str) -> AufwandTabelle:
    return await _entscheiden(s, tid, "verworfen", jetzt, akteur)


async def liste(s: AsyncSession, werte: dict) -> dict:
    """All tables, newest first; each cell compared with the released table („neu“ if it had none)."""
    tabellen = (await s.execute(select(AufwandTabelle).order_by(AufwandTabelle.nummer.desc()))).scalars().all()
    alt = next((t for t in tabellen if t.status == "freigegeben"), None)
    vorher = {(z["leitungsweg"], z["we_klasse"], z["geschoss_klasse"]): z["median"] for z in (alt.zellen if alt else [])}
    out = []
    for t in tabellen:
        zellen = []
        for z in t.zellen:
            m = vorher.get((z["leitungsweg"], z["we_klasse"], z["geschoss_klasse"])) if t is not alt else None
            zellen.append({**z, "alt_median": m, "abweichung": round((z["median"] - m) / m * 100) if m else None})
        out.append({"id": t.id, "nummer": t.nummer, "status": t.status, "zeilen_gelesen": t.zeilen_gelesen, "tatsaechlich": t.tatsaechlich,
                    "geschaetzt": t.geschaetzt, "erstellt_am": t.erstellt_am, "erstellt_von": t.erstellt_von,
                    "entschieden_am": t.entschieden_am, "entschieden_von": t.entschieden_von, "zellen": zellen})
    return {"mindest": int(werte["aufwand"]["mindest_vergleichsobjekte"]), "tabellen": out}
