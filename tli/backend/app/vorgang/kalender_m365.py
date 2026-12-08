"""Outlook calendars of the resources (stage 4c, ADR-0002). A reconciler, not hooks in every action:

  should be  = confirmed bookings of the resource (our database is the truth)
  is         = events in its calendar that carry our booking id
  each difference = one step of runbooks/kalender_termin.yaml (eintragen | verschieben | austragen)

A difference we did not cause is never overwritten: an event moved or deleted by hand while the booking
kept its version becomes a Klärfall „In Outlook von Hand geändert“ (D4). Everything else in the calendar is
busy time for the planner (KalenderBelegt). No database lock is held while Graph is called.

Fail-closed: a resource whose calendar could not be read recently gets no slots offered at all — stale
busy time must not look like free time.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import anyio
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Buchung, Kontakt, KalenderBelegt, Klaerfall, Objekt, Ressource, SyncStand
from app.m365 import kalender as k365
from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar
from app.vorgang.basis import Abgelehnt, protokolliere, referenz

ZURUECK = timedelta(days=1)
VORAUS = timedelta(days=120)
FRISCH = timedelta(minutes=30)  # older calendar data → the resource is not offered
PROTOKOLL = {"eintragen": "kalender_eingetragen", "verschieben": "kalender_verschoben", "austragen": "kalender_ausgetragen"}


def _stand_name(rid: uuid.UUID) -> str:
    return f"kalender:{rid}"


async def _setzen(s: AsyncSession, name: str, wert: str, jetzt: datetime) -> None:
    await s.execute(pg_insert(SyncStand).values(name=name, wert=wert, aktualisiert_am=jetzt)
                    .on_conflict_do_update(index_elements=["name"], set_={"wert": wert, "aktualisiert_am": jetzt}))


# ------------------------------------------------------------------ for the planner ---

async def aussen(s: AsyncSession, werte: dict, jetzt: datetime) -> tuple[dict[uuid.UUID, list[tuple[datetime, datetime]]], set[uuid.UUID]]:
    """(busy intervals per resource from Outlook, resources whose calendar is not fresh). Both empty when
    the calendar sync is off — then planning works as before stage 4."""
    if not werte["m365"]["kalender"]:
        return {}, set()
    rs = list((await s.execute(select(Ressource.id).where(Ressource.aktiv.is_(True), Ressource.m365_kalender.is_not(None)))).scalars())
    staende = {x.name: x for x in (await s.execute(select(SyncStand).where(SyncStand.name.in_([_stand_name(r) for r in rs])))).scalars()}
    alt = {r for r in rs if (st := staende.get(_stand_name(r))) is None or jetzt - datetime.fromisoformat(st.wert) > FRISCH}
    belegt: dict[uuid.UUID, list[tuple[datetime, datetime]]] = {}
    for b in (await s.execute(select(KalenderBelegt).where(KalenderBelegt.ressource_id.in_(rs)))).scalars():
        belegt.setdefault(b.ressource_id, []).append((b.beginnt, b.endet))
    return belegt, alt


# ---------------------------------------------------------------------- the reconciler ---

def _termin(b: Buchung, o: Objekt, k: Kontakt | None, tz: ZoneInfo) -> k365.Termin:
    was = "Erkundung" if b.art == "erkundung" else "Installation"
    zeilen = [f"{was} · {o.we} WE · Referenz {referenz(o.id)}"]
    if k:
        zeilen.append("Kontakt: " + " · ".join(x for x in (k.name or k.firma, k.telefon) if x))
    if b.art == "installation" and b.zugang_bestaetigt_am:
        zeilen.append("Zugang zu den Wohnungen bestätigt.")
    zeilen.append("Eingetragen von TLI Terminierung. Bitte nicht hier verschieben – Änderungen im Terminbüro.")
    return k365.Termin(str(b.id), b.version, b.beginnt, b.endet, f"{was}: {o.strasse}, {o.plz} {o.ort}",
                       f"{o.strasse}, {o.plz} {o.ort}", "\n".join(zeilen))


async def _abweichung(s: AsyncSession, b: Buchung, art: str, satz: str, jetzt: datetime) -> bool:
    offen = (await s.execute(select(Klaerfall.id).where(Klaerfall.grund == "kalender_abweichung", Klaerfall.offen.is_(True),
                                                         Klaerfall.details["buchung_id"].as_string() == str(b.id)))).first()
    if offen:
        return False
    s.add(Klaerfall(id=uuid.uuid4(), objekt_id=b.objekt_id, grund="kalender_abweichung", text=satz, offen=True, erstellt_am=jetzt,
                    details={"buchung_id": str(b.id), "art": art}, quelle="tli", version=1))
    await protokolliere(s, jetzt, "kalender_abweichung", "System", b.objekt_id, None, art, buchung_id=b.id)
    return True


async def ressource_abgleichen(sm: async_sessionmaker, g: Graph, rid: uuid.UUID, werte: dict, jetzt: datetime) -> dict[str, int]:
    tz = ZoneInfo(werte["zeitzone"])
    async with sm() as s:
        r = await s.get(Ressource, rid)
        postfach = r.m365_kalender
    z: dict[str, int] = {}

    def zaehl(k: str) -> None:
        z[k] = z.get(k, 0) + 1

    try:
        ereignisse = await anyio.to_thread.run_sync(lambda: k365.ansicht(g, postfach, jetzt - ZURUECK, jetzt + VORAUS))
    except (GraphFehler, GraphNichtErreichbar) as x:
        return {"nicht_lesbar": 1, "grund": str(x)}  # type: ignore[dict-item]  (stale → planner offers nothing)
    unsere = {e.buchung_id: e for e in ereignisse if e.buchung_id}
    async with sm() as s, s.begin():
        await s.execute(delete(KalenderBelegt).where(KalenderBelegt.ressource_id == rid))
        s.add_all([KalenderBelegt(id=uuid.uuid4(), ressource_id=rid, beginnt=e.beginnt, endet=e.endet)
                   for e in ereignisse if not e.buchung_id and not e.frei])
        await _setzen(s, _stand_name(rid), jetzt.isoformat(), jetzt)
        rows = (await s.execute(
            select(Buchung, Objekt, Kontakt).join(Objekt, Objekt.id == Buchung.objekt_id)
            .outerjoin(Kontakt, (Kontakt.objekt_id == Objekt.id) & (Kontakt.rolle == "haupt"))
            .where(Buchung.ressource_id == rid, Buchung.endet > jetzt - ZURUECK,
                   (Buchung.status == "bestaetigt") | Buchung.outlook_event_id.is_not(None)))).all()
        arbeit = []
        for b, o, kontakt in rows:
            e = unsere.get(str(b.id))
            t = _termin(b, o, kontakt, tz)
            if b.status == "bestaetigt":
                if e is None and b.outlook_event_id is None:
                    arbeit.append(("eintragen", b.id, t, None))
                elif e is None:
                    if await _abweichung(s, b, "geloescht", "Der Termin wurde in Outlook gelöscht. Neu eintragen (zurücksetzen) oder umbuchen/absagen.", jetzt):
                        zaehl("abweichung")
                elif (e.beginnt, e.endet) != (b.beginnt, b.endet):
                    if e.version == b.version:
                        if await _abweichung(s, b, "verschoben", f"Der Termin wurde in Outlook auf {e.beginnt.astimezone(tz):%d.%m. %H:%M} "
                                                                  "verschoben. Übernehmen (umbuchen) oder zurücksetzen.", jetzt):
                            zaehl("abweichung")
                    else:
                        arbeit.append(("verschieben", b.id, t, e.id))
                elif e.version != b.version:
                    arbeit.append(("verschieben", b.id, t, e.id))  # same time, older stamp: re-stamp, or a later
                    # manual move would look like ours and be overwritten
                elif b.outlook_event_id != e.id:
                    b.outlook_event_id = e.id  # written before, but the answer got lost: adopt it
            elif b.status == "abgesagt" and b.outlook_event_id is not None:
                if e is not None:
                    arbeit.append(("austragen", b.id, t, e.id))
                else:
                    b.outlook_event_id = None
    for welcher, bid, t, eid in arbeit:
        e = await anyio.to_thread.run_sync(lambda w=welcher, tt=t, ee=eid: k365.schritt(g, postfach, w, tt, ee))
        async with sm() as s, s.begin():
            b = (await s.execute(select(Buchung).where(Buchung.id == bid).with_for_update())).scalar_one()
            if e.status == "ok":
                b.outlook_event_id = None if welcher == "austragen" else e.ereignis_id
                await protokolliere(s, jetzt, PROTOKOLL[welcher], "System", b.objekt_id, None, welcher, buchung_id=b.id, beleg=[e.beleg])
            elif e.ereignis_id and welcher == "eintragen":
                b.outlook_event_id = e.ereignis_id  # written, not yet confirmed: next pass compares again
        zaehl(f"{welcher}_{e.status}")
    return z


async def kalender_tick(sm: async_sessionmaker, g: Graph | None, werte: dict, jetzt: datetime) -> dict:
    if g is None or not werte["m365"]["kalender"]:
        return {}
    async with sm() as s:
        rids = list((await s.execute(select(Ressource.id).where(Ressource.aktiv.is_(True), Ressource.m365_kalender.is_not(None))
                                     .order_by(Ressource.name))).scalars())
    return {str(rid): await ressource_abgleichen(sm, g, rid, werte, jetzt) for rid in rids}


async def zuruecksetzen(s: AsyncSession, fall_id: uuid.UUID, version: int, jetzt: datetime, akteur: str) -> None:
    """„Zurücksetzen“: our time wins. Bumping the booking version makes the next pass write it again
    (a deleted event is entered anew). „Übernehmen“ is a normal rebooking in the object card."""
    k = (await s.execute(select(Klaerfall).where(Klaerfall.id == fall_id).with_for_update())).scalar_one_or_none()
    if k is None or k.grund != "kalender_abweichung":
        raise Abgelehnt("nicht_gefunden", "Diesen Kalender-Klärfall gibt es nicht.", 404)
    if k.version != version or not k.offen:
        raise Abgelehnt("veraltet", "Der Fall wurde inzwischen bearbeitet. Bitte neu laden.")
    b = (await s.execute(select(Buchung).where(Buchung.id == uuid.UUID(k.details["buchung_id"])).with_for_update()
                         .execution_options(populate_existing=True))).scalar_one()  # the calendar pass writes in its own session
    b.version += 1
    if k.details.get("art") == "geloescht":
        b.outlook_event_id = None
    k.offen, k.erledigt_am, k.erledigt_durch, k.version = False, jetzt, akteur, k.version + 1
    await protokolliere(s, jetzt, "klaerfall_erledigt", akteur, b.objekt_id, None, "kalender_zurueckgesetzt", klaerfall_id=k.id,
                        grund="In Outlook zurückgesetzt – unsere Zeit gilt")
