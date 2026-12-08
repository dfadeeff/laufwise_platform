"""HTTP for stage 2: releasing objects for installation, the Trupp plan, installation dates, the Aushang.

One request, one transaction; the domain decides (app/vorgang/installation.py, app/vorgang/aushang.py).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.vorgang import Version, _ctx
from app.db.models import Buchung, Objekt, Ressource
from app.db.session import get_session, transaktion
from app.vorgang import aushang
from app.vorgang import installation as inst
from app.vorgang.basis import Abgelehnt
from app.auth.zugang import akteur, nur_admin

router = APIRouter(prefix="/api/v1")


# --- Freigabe ------------------------------------------------------------------------------------------
class FreigabeIn(BaseModel):
    projekt_id: uuid.UUID
    strassen: list[str] | None = None  # None = the whole project
    ohne_erkundung: bool = False


class FreigabeBestaetigt(FreigabeIn):
    stand: str


@router.get("/installation/strassen")
async def strassen(projekt_id: uuid.UUID, s: AsyncSession = Depends(get_session)):
    return await inst.strassen(s, projekt_id)


@router.post("/installation/freigabe/folgen", dependencies=[Depends(nur_admin)])
async def freigabe_folgen(body: FreigabeIn, s: AsyncSession = Depends(get_session)):
    return (await inst.freigabe_folgen(s, body.projekt_id, body.strassen, body.ohne_erkundung)).__dict__


@router.post("/installation/freigabe", dependencies=[Depends(nur_admin)])
async def freigeben(body: FreigabeBestaetigt, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        f = await inst.freigeben(s, body.projekt_id, body.strassen, body.ohne_erkundung, body.stand, werte, t, akteur())
        return {"frei": f.frei, "davon_ohne_erkundung": f.davon_ohne_erkundung}


# --- Plan ----------------------------------------------------------------------------------------------
@router.get("/installation/plan")
async def plan(von: date, bis: date, s: AsyncSession = Depends(get_session)):
    if bis < von or (bis - von).days > 62:
        raise Abgelehnt("zeitraum", "Zeitraum: von ≤ bis, höchstens 9 Wochen.", 422)
    werte, t = await _ctx(s)
    return await inst.plan(s, werte, t, von, bis)


# --- Objekt --------------------------------------------------------------------------------------------
class KandidatOut(BaseModel):
    ressource_id: uuid.UUID
    trupp: str
    tag: date
    halb: int | None
    tage: list[date]
    beginnt: datetime
    endet: datetime
    text: str
    grund: str = ""


def _kandidat(k, tz: ZoneInfo) -> KandidatOut:
    return KandidatOut(ressource_id=k.ressource_id, trupp=k.ressource_name, tag=k.tage[0], halb=k.halb, tage=list(k.tage),
                       beginnt=k.beginnt, endet=k.endet, text=inst.termin_text(k.beginnt, k.endet, k.tage, tz), grund=k.grund)


@router.get("/objekte/{objekt_id}/installation")
async def objekt_installation(objekt_id: uuid.UUID, s: AsyncSession = Depends(get_session)):
    """Everything the object card needs: status, estimate, the proposal it would get, and its dates."""
    werte, t = await _ctx(s)
    tz = ZoneInfo(werte["zeitzone"])
    o = await s.get(Objekt, objekt_id)
    if o is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Objekt gibt es nicht.", 404)
    v = await inst.vorschau(s, objekt_id, werte, t)  # reads only
    termine = (await s.execute(select(Buchung).where(Buchung.objekt_id == o.id, Buchung.art == inst.ART)
                               .order_by(Buchung.beginnt.desc()))).scalars().all()
    namen = dict((await s.execute(select(Ressource.id, Ressource.name).where(Ressource.art == "trupp"))).all())
    return {
        "status": o.installation_status, "status_text": inst.STATUS_TEXT.get(o.installation_status, o.installation_status),
        "freigegeben_am": o.installation_freigegeben_am, "version": o.version,
        "moeglich": v.moeglich, "satz": v.satz, "empfaenger": v.empfaenger, "hinweise": v.hinweise or [],
        "vorschlag": _kandidat(v.vorschlag, tz) if v.vorschlag else None,
        "personenstunden": v.personenstunden, "quelle": v.quelle, "umfang": v.umfang, "zugang_noetig": v.zugang_noetig,
        "termine": [{"id": b.id, "status": b.status, "beginnt": b.beginnt, "endet": b.endet, "tage": b.tage or [],
                     "text": inst._text(b, tz), "trupp": namen.get(b.ressource_id, "?"), "abgesagt_grund": b.abgesagt_grund,
                     "zugang_bestaetigt_am": b.zugang_bestaetigt_am, "zugang_bestaetigt_von": b.zugang_bestaetigt_von,
                     "rueckmeldung": b.rueckmeldung, "ausgehaengt_am": b.ausgehaengt_am, "version": b.version} for b in termine],
    }


@router.get("/objekte/{objekt_id}/installation/termine", response_model=list[KandidatOut])
async def freie_termine(objekt_id: uuid.UUID, von: date, bis: date, ressource_id: uuid.UUID | None = None,
                        s: AsyncSession = Depends(get_session)):
    if bis < von or (bis - von).days > 62:
        raise Abgelehnt("zeitraum", "Zeitraum: von ≤ bis, höchstens 9 Wochen.", 422)
    werte, t = await _ctx(s)
    o = await s.get(Objekt, objekt_id)
    if o is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Objekt gibt es nicht.", 404)
    eigene = set((await s.execute(select(Buchung.id).where(Buchung.objekt_id == o.id, Buchung.art == inst.ART,
                                                           Buchung.status.in_(inst.LIVE)))).scalars())
    tz = ZoneInfo(werte["zeitzone"])
    return [_kandidat(k, tz) for k in await inst.kandidaten_fuer(s, o, werte, t, von=von, bis=bis, ohne=eigene, nur_trupp=ressource_id)]


@router.post("/objekte/{objekt_id}/installation/vorschlag", response_model=Version)
async def vorschlag(objekt_id: uuid.UUID, body: Version, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await inst.vorschlag_senden(s, objekt_id, werte, t, akteur(), erwartet=body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


class BuchenIn(Version):
    tag: date | None = None
    halb: int | None = None
    ressource_id: uuid.UUID | None = None
    zugang: bool = False


@router.post("/objekte/{objekt_id}/installation/buchen", response_model=Version)
async def buchen(objekt_id: uuid.UUID, body: BuchenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await inst.buchen(s, objekt_id, werte, t, akteur(), tag=body.tag, halb=body.halb, ressource_id=body.ressource_id,
                          zugang=body.zugang, erwartet=body.version, quelle="buero")
        return Version(version=(await s.get(Objekt, objekt_id)).version)


class AbsageIn(Version):
    grund: str = Field("buero", max_length=200)


@router.post("/objekte/{objekt_id}/installation/absagen", response_model=Version)
async def absagen(objekt_id: uuid.UUID, body: AbsageIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await inst.absagen(s, objekt_id, werte, t, akteur(), grund=body.grund, erwartet=body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


class ErledigtIn(Version):
    personenstunden: float | None = None
    personen: int | None = None
    vorzeitig: bool = False


@router.post("/objekte/{objekt_id}/installation/erledigt", response_model=Version)
async def erledigt(objekt_id: uuid.UUID, body: ErledigtIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await inst.erledigt_melden(s, objekt_id, werte, t, akteur(), personenstunden=body.personenstunden, personen=body.personen,
                                   erwartet=body.version, vorzeitig=body.vorzeitig)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


class KeinZugangIn(Version):
    begruendung: str = Field(..., max_length=1000)


@router.post("/objekte/{objekt_id}/installation/kein-zugang", response_model=Version)
async def kein_zugang(objekt_id: uuid.UUID, body: KeinZugangIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await inst.zugang_gescheitert(s, objekt_id, werte, t, akteur(), begruendung=body.begruendung, erwartet=body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


# --- Aushang -------------------------------------------------------------------------------------------
def _zeitraum(werte: dict, t: datetime, von: date | None, bis: date | None) -> tuple[date, date]:
    heute = t.astimezone(ZoneInfo(werte["zeitzone"])).date()
    von, bis = von or heute, bis or heute + timedelta(days=14)
    if bis < von or (bis - von).days > 62:
        raise Abgelehnt("zeitraum", "Zeitraum: von ≤ bis, höchstens 9 Wochen.", 422)
    return von, bis


@router.get("/aushang-liste")
async def aushang_liste(von: date | None = None, bis: date | None = None, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    von, bis = _zeitraum(werte, t, von, bis)
    zeilen = await aushang.liste(s, werte, t, von, bis)
    return {"von": von, "bis": bis, "vorlauf_tage": aushang.VORLAUF_TAGE, "items": [z.__dict__ for z in zeilen]}


class HakenIn(BaseModel):
    ausgehaengt: bool
    erwartet_version: int


@router.post("/aushang-liste/{buchung_id}/haken")
async def aushang_haken(buchung_id: uuid.UUID, body: HakenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        b = await aushang.haken(s, buchung_id, body.ausgehaengt, body.erwartet_version, t, akteur())
        return {"ausgehaengt_am": b.ausgehaengt_am, "version": b.version}


def _pdf(inhalt: bytes, name: str) -> Response:
    return Response(inhalt, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{name}"'})


@router.get("/buchungen/{buchung_id}/aushang.pdf")
async def aushang_pdf(buchung_id: uuid.UUID, s: AsyncSession = Depends(get_session)):
    werte, _ = await _ctx(s)
    return _pdf(await aushang.pdf(s, [buchung_id], werte), "Aushang.pdf")


@router.get("/aushaenge.pdf")
async def aushaenge_pdf(von: date | None = None, bis: date | None = None, nur_offen: bool = Query(False),
                        s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    von, bis = _zeitraum(werte, t, von, bis)
    zeilen = [z for z in await aushang.liste(s, werte, t, von, bis) if not nur_offen or z.ausgehaengt_am is None]
    inhalt = await aushang.pdf(s, [z.buchung_id for z in zeilen], werte)
    return _pdf(inhalt, f"Aushaenge_{von:%Y-%m-%d}_{bis:%Y-%m-%d}.pdf")

