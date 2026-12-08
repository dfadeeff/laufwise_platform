"""HTTP for stage 4d: the customer's Excel lists in SharePoint. The domain is in app/vorgang/excel_m365.py.

Routes that call Graph (resolve a link, preview, create columns) hold no database transaction while they wait;
they use their own short sessions, like the worker."""

from __future__ import annotations

import uuid
from datetime import datetime

import anyio
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import ExcelKonflikt, ExcelZiel, Objekt, Protokoll
from app.db.session import get_session, get_sessionmaker, transaktion
from app.domain import excel_rueck as dom
from app.m365 import excel as mx
from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar, graph
from app.vorgang import excel_m365
from app.vorgang.basis import Abgelehnt, einstellungen, jetzt, protokolliere
from app.auth.zugang import akteur, ist_admin, nur_admin

router = APIRouter(prefix="/api/v1/excel")


def _sm() -> async_sessionmaker:
    return get_sessionmaker()


def _g() -> Graph | None:
    return graph()


def _verbunden(g: Graph | None) -> Graph:
    if g is None:
        raise Abgelehnt("m365_fehlt", "Microsoft 365 ist noch nicht verbunden. Die App-Registrierung von TLI fehlt.")
    return g


async def _werte(sm: async_sessionmaker) -> tuple[dict, datetime]:
    async with sm() as s:
        w = await einstellungen(s)
    return w, jetzt(w)


def _ziel(z: ExcelZiel, offen: int, t: datetime) -> dict:
    return {"id": z.id, "version": z.version, "name": z.name, "web_url": z.web_url, "blatt": z.blatt, "anker_spalte": z.anker_spalte,
            "regeln": z.regeln, "farben": z.farben, "farben_aktiv": z.farben_aktiv, "aktiv": z.aktiv,
            "vorschau": z.vorschau, "vorschau_am": z.vorschau_am, "vorschau_frisch": excel_m365.vorschau_frisch(z, t),
            "gelesen_am": z.gelesen_am, "geschrieben_am": z.geschrieben_am, "letzter_fehler": z.letzter_fehler, "fehler_am": z.fehler_am,
            "konflikte_offen": offen}


@router.get("/meta")
async def meta(s: AsyncSession = Depends(get_session), g: Graph | None = Depends(_g)):
    w = await einstellungen(s)
    return {"verbunden": g is not None, "eingeschaltet": w["m365"]["excel"],
            "felder": [{"feld": k, "label": v[0], "formate": list(v[1])} for k, v in dom.FELDER.items()],
            "formate": dom.FORMATE, "standard": dom.STANDARD,
            "bedeutungen": [{"wert": k, "text": v[0], "farbe": v[1], "rang": v[2]} for k, v in dom.BEDEUTUNGEN.items()]}


@router.get("/ziele")
async def ziele(s: AsyncSession = Depends(get_session)):
    t = jetzt(await einstellungen(s))
    offen = dict((await s.execute(select(ExcelKonflikt.ziel_id, func.count()).where(ExcelKonflikt.status == "offen")
                                  .group_by(ExcelKonflikt.ziel_id))).all())
    return [_ziel(z, offen.get(z.id, 0), t) for z in (await s.execute(select(ExcelZiel).order_by(ExcelZiel.name, ExcelZiel.blatt))).scalars()]


class LinkIn(BaseModel):
    url: str = Field(min_length=8, max_length=2000)


@router.post("/aufloesen", dependencies=[Depends(nur_admin)])
async def aufloesen(body: LinkIn, g: Graph | None = Depends(_g)):
    """Which file is behind the link, and its sheets. Reads only."""
    gg = _verbunden(g)
    try:
        d = await anyio.to_thread.run_sync(lambda: mx.datei_aus_link(gg, body.url))
        d["blaetter"] = await anyio.to_thread.run_sync(lambda: mx.blaetter(gg, d["drive_id"], d["item_id"]))
    except GraphFehler as x:
        raise Abgelehnt("link", "Mit diesem Link kommt die App nicht an die Datei. Bitte die Datei für die App freigeben "
                                "(Sites.Selected) und den Link aus SharePoint kopieren." if x.status in (401, 403, 404) else str(x)) from None
    except GraphNichtErreichbar as x:
        raise Abgelehnt("m365", str(x), 503) from None
    return d


class ZielIn(LinkIn):
    blatt: str = Field(min_length=1, max_length=200)
    anker_spalte: str = Field(default="OXG Object ID", min_length=1, max_length=200)


@router.post("/ziele", status_code=201, dependencies=[Depends(nur_admin)])
async def ziel_anlegen(body: ZielIn, sm: async_sessionmaker = Depends(_sm), g: Graph | None = Depends(_g)):
    gg = _verbunden(g)
    try:
        d = await anyio.to_thread.run_sync(lambda: mx.datei_aus_link(gg, body.url))
    except (GraphFehler, GraphNichtErreichbar) as x:
        raise Abgelehnt("link", f"Die Datei ist nicht erreichbar: {x}") from None
    w, t = await _werte(sm)
    async with sm() as s, s.begin():
        if (await s.execute(select(ExcelZiel.id).where(ExcelZiel.item_id == d["item_id"], ExcelZiel.blatt == body.blatt))).first():
            raise Abgelehnt("doppelt", "Dieses Blatt dieser Datei ist schon eingetragen.")
        z = ExcelZiel(id=uuid.uuid4(), name=d["name"], web_url=d["web_url"], drive_id=d["drive_id"], item_id=d["item_id"],
                      blatt=body.blatt, anker_spalte=body.anker_spalte.strip(), regeln=[dict(r) for r in dom.STANDARD],
                      farben=dict(dom.STANDARD_FARBEN), farben_aktiv=False, aktiv=False, regeln_stand=1, version=1)
        s.add(z)
        await protokolliere(s, t, "excel_regeln_geaendert", akteur(), None, None, "neu", datei=z.name, blatt=z.blatt)
    return _ziel(z, 0, t)


class RegelIn(BaseModel):
    spalte: str = Field(max_length=200)
    feld: str
    format: str


class RegelnIn(BaseModel):
    version: int
    anker_spalte: str = Field(max_length=200)
    regeln: list[RegelIn] = Field(max_length=30)
    farben: dict[str, str]
    farben_aktiv: bool


@router.put("/ziele/{zid}/regeln", dependencies=[Depends(nur_admin)])
async def regeln_speichern(zid: uuid.UUID, body: RegelnIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        t = jetzt(await einstellungen(s))
        z = await excel_m365.regeln_speichern(s, zid, body.version, body.anker_spalte, [r.model_dump() for r in body.regeln],
                                              body.farben, body.farben_aktiv, t, akteur())
        return _ziel(z, 0, t)


@router.post("/ziele/{zid}/vorschau", dependencies=[Depends(nur_admin)])
async def vorschau(zid: uuid.UUID, sm: async_sessionmaker = Depends(_sm), g: Graph | None = Depends(_g)):
    gg = _verbunden(g)
    w, t = await _werte(sm)
    return await excel_m365.vorschau(sm, gg, zid, w, t)


class VersionIn(BaseModel):
    version: int


@router.post("/ziele/{zid}/spalten", dependencies=[Depends(nur_admin)])
async def spalten_anlegen(zid: uuid.UUID, body: VersionIn, sm: async_sessionmaker = Depends(_sm), g: Graph | None = Depends(_g)):
    gg = _verbunden(g)
    w, t = await _werte(sm)
    return await excel_m365.spalten_anlegen(sm, gg, zid, body.version, w, t, akteur())


class SchaltenIn(VersionIn):
    aktiv: bool


@router.post("/ziele/{zid}/schalten", dependencies=[Depends(nur_admin)])
async def schalten(zid: uuid.UUID, body: SchaltenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        t = jetzt(await einstellungen(s))
        z = await excel_m365.schalten(s, zid, body.version, body.aktiv, t, akteur())
        return _ziel(z, 0, t)


@router.get("/konflikte")
async def konflikte(ziel_id: uuid.UUID | None = None, s: AsyncSession = Depends(get_session)):
    q = (select(ExcelKonflikt, ExcelZiel.name, ExcelZiel.blatt, ExcelZiel.web_url, Objekt.strasse, Objekt.plz, Objekt.ort)
         .join(ExcelZiel, ExcelZiel.id == ExcelKonflikt.ziel_id).join(Objekt, Objekt.id == ExcelKonflikt.objekt_id)
         .where(ExcelKonflikt.status == "offen").order_by(ExcelZiel.name, Objekt.strasse))
    if ziel_id:
        q = q.where(ExcelKonflikt.ziel_id == ziel_id)
    return [{"id": k.id, "version": k.version, "ziel_id": k.ziel_id, "datei": n, "blatt": b, "web_url": u, "objekt_id": k.objekt_id,
             "adresse": f"{st}, {p} {o}", "feld": k.feld, "spalte": k.spalte, "zelle": k.zelle, "ist": k.ist, "soll": k.soll,
             "erstellt_am": k.erstellt_am} for k, n, b, u, st, p, o in (await s.execute(q)).all()]


class EntscheidenIn(BaseModel):
    versionen: dict[uuid.UUID, int] = Field(min_length=1, max_length=500)
    aktion: str


@router.post("/konflikte/entscheiden")
async def entscheiden(body: EntscheidenIn, s: AsyncSession = Depends(get_session)):
    if body.aktion == "ueberschreiben" and not ist_admin():
        raise Abgelehnt("nur_admin", "Überschreiben dürfen nur Admins. „Excel behalten“ geht für alle.", 403)
    async with transaktion(s):
        t = jetzt(await einstellungen(s))
        return {"entschieden": await excel_m365.entscheiden(s, body.versionen, body.aktion, t, akteur())}


@router.get("/geschrieben")
async def geschrieben(ziel_id: uuid.UUID | None = None, limit: int = Query(50, ge=1, le=200), s: AsyncSession = Depends(get_session)):
    q = select(Protokoll).where(Protokoll.art == "excel_geschrieben").order_by(Protokoll.zeit.desc()).limit(limit)
    if ziel_id:
        q = q.where(Protokoll.details["ziel_id"].as_string() == str(ziel_id))
    return [{"zeit": p.zeit, "objekt_id": p.objekt_id, "vorher": p.vorher, "nachher": p.nachher, "datei": p.details.get("datei"),
             "blatt": p.details.get("blatt"), "zelle": p.details.get("zelle"), "spalte": p.details.get("spalte")}
            for p in (await s.execute(q)).scalars()]
