"""HTTP for block B: Heute, Klärfälle, Anrufliste, Posteingang. The domain is in app/vorgang/klaerung.py."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db.models import Eingang, Klaerfall, Objekt
from app.db.session import get_session, transaktion
from app.vorgang import kalender_m365, klaerung
from app.vorgang.basis import Abgelehnt, einstellungen, jetzt
from app.auth.zugang import akteur, nur_admin

router = APIRouter(prefix="/api/v1")


async def _ctx(s: AsyncSession) -> tuple[dict, datetime]:
    werte = await einstellungen(s)
    return werte, jetzt(werte)


class FallOut(BaseModel):
    id: uuid.UUID
    version: int
    objekt_id: uuid.UUID | None
    grund: str
    grund_text: str
    text: str | None
    erstellt_am: datetime
    wartet_stunden: int
    ueberfaellig: bool
    zurueck_bis: datetime | None
    adresse: str | None
    we: int | None
    lage_text: str | None
    sperre: str | None
    kontakt: str | None
    telefon: str | None
    email: str | None
    nachricht_id: uuid.UUID | None
    antwort_auszug: str | None
    sammel_objekte: list[dict]
    wiederholt: int = 0


def _fall(f: klaerung.Fall) -> FallOut:
    return FallOut(**f.__dict__)


class AnrufEintragOut(BaseModel):
    objekt_id: uuid.UUID
    adresse: str
    we: int
    aufgabe: str
    prioritaet: int
    termin_am: datetime | None
    wartet_stunden: int
    lage_text: str | None
    versuche: int
    letzter_versuch: datetime | None
    letztes_ergebnis: str | None


class AnrufGruppeOut(BaseModel):
    telefon: str | None
    kontakt: str | None
    eintraege: list[AnrufEintragOut]


def _gruppe(g: klaerung.AnrufGruppe) -> AnrufGruppeOut:
    return AnrufGruppeOut(telefon=g.telefon, kontakt=g.kontakt, eintraege=[AnrufEintragOut(**e.__dict__) for e in g.eintraege])


class HeuteErkundung(BaseModel):
    objekt_id: uuid.UUID
    beginnt: datetime
    endet: datetime
    adresse: str
    we: int
    erkunder: str
    mobil: str | None = None
    ergebnis: str


class HeuteInstallation(BaseModel):
    objekt_id: uuid.UUID
    beginnt: datetime
    endet: datetime
    adresse: str
    we: int
    trupp: str
    erledigt: bool


class Hinweis(BaseModel):
    code: str
    satz: str
    ziel: str | None


class HeuteOut(BaseModel):
    datum: date
    stand: datetime
    antworten: list[FallOut]
    antworten_gesamt: int
    anrufe: list[AnrufGruppeOut]
    anrufe_gesamt: int
    anrufe_ohne_telefon: int
    klaerfaelle_offen: int
    klaerfaelle_gesperrt: int
    klaerfaelle_zurueckgestellt: int
    erkundungen_heute: list[HeuteErkundung]
    installationen_heute: list[HeuteInstallation]
    erkundungen_morgen: int
    ergebnisse_fehlen: int
    unzugeordnet: int
    unzugeordnet_aelteste_tage: int | None
    unzugeordnet_aelter_drei_tage: int
    fehlt: list[Hinweis]
    postausgang_wartet: int
    zusagen_woche: int
    support_offen: int
    excel_fragen: int = 0
    assistent_offen: int = 0


@router.get("/heute", response_model=HeuteOut)
async def heute(projekt_id: uuid.UUID | None = None, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    h = await klaerung.heute(s, werte, t, projekt_id, settings.worker_an)
    return HeuteOut(**{**h, "antworten": [_fall(f) for f in h["antworten"]], "anrufe": [_gruppe(g) for g in h["anrufe"]]})


class FallSeite(BaseModel):
    gesamt: int
    items: list[FallOut]
    zaehler: dict[str, int]


@router.get("/klaerfaelle", response_model=FallSeite)
async def klaerfaelle(projekt_id: uuid.UUID | None = None, grund: str | None = None, ansicht: str = "offen",
                      objekt_id: uuid.UUID | None = None, ohne_anrufe: bool = False, limit: int = Query(50, ge=1, le=2000), offset: int = Query(0, ge=0),
                      s: AsyncSession = Depends(get_session)):
    if ansicht not in ("offen", "zurueckgestellt", "gesperrt", "erkundet", "alle_offen"):
        raise Abgelehnt("ungueltig", "Unbekannte Ansicht.", 422)
    _, t = await _ctx(s)
    alle = await klaerung.faelle(s, t, projekt_id=projekt_id, grund=grund, ansicht=ansicht, objekt_id=objekt_id, ohne_anrufe=ohne_anrufe)
    zaehler: dict[str, int] = {}
    for f in await klaerung.faelle(s, t, projekt_id=projekt_id, ansicht=ansicht, objekt_id=objekt_id, ohne_anrufe=ohne_anrufe):
        zaehler[f.grund] = zaehler.get(f.grund, 0) + 1
    return FallSeite(gesamt=len(alle), items=[_fall(f) for f in alle[offset:offset + limit]], zaehler=zaehler)


class StandIn(BaseModel):
    stand: str


@router.get("/klaerfaelle/doppelte")
async def doppelte(s: AsyncSession = Depends(get_session)):
    return await klaerung.doppelte(s)


@router.post("/klaerfaelle/zusammenfuehren", dependencies=[Depends(nur_admin)])
async def zusammenfuehren(body: StandIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte = await einstellungen(s)
        return {"zusammengefuehrt": await klaerung.zusammenfuehren(s, body.stand, jetzt(werte), akteur())}


@router.get("/klaerfaelle/gruende")
async def gruende():
    return {k: {"text": g.text, "anruf": g.anruf is not None, "antwort": g.antwort} for k, g in klaerung.GRUENDE.items()}


class ErledigenIn(BaseModel):
    versionen: dict[uuid.UUID, int] = Field(min_length=1, max_length=500)
    grund: str = Field("", max_length=500)


@router.post("/klaerfaelle/erledigen")
async def erledigen(body: ErledigenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return {"erledigt": await klaerung.erledigen(s, body.versionen, body.grund, werte, t, akteur())}


class VersionIn(BaseModel):
    version: int


@router.post("/klaerfaelle/{fall_id}/kalender_zuruecksetzen")
async def kalender_zuruecksetzen(fall_id: uuid.UUID, body: VersionIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        await kalender_m365.zuruecksetzen(s, fall_id, body.version, t, akteur())
    return {"ok": True}


class ZurueckIn(BaseModel):
    version: int
    tage: int


@router.post("/klaerfaelle/{fall_id}/zurueckstellen")
async def zurueckstellen(fall_id: uuid.UUID, body: ZurueckIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return {"bis": await klaerung.zurueckstellen(s, fall_id, body.version, body.tage, t, akteur(), ZoneInfo(werte["zeitzone"]))}


class ZuordnenIn(BaseModel):
    version: int
    objekt_ids: list[uuid.UUID] = Field(max_length=50)


@router.post("/klaerfaelle/{fall_id}/zuordnen")
async def sammel_zuordnen(fall_id: uuid.UUID, body: ZuordnenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return {"objekte": await klaerung.sammelantwort_zuordnen(s, fall_id, body.version, body.objekt_ids, werte, t, akteur())}


class AblehnenIn(BaseModel):
    version: int
    grund: str = Field("", max_length=500)


@router.post("/objekte/{objekt_id}/ablehnen")
async def ablehnen(objekt_id: uuid.UUID, body: AblehnenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await klaerung.vorgang_ablehnen(s, objekt_id, body.grund, werte, t, akteur(), body.version)
        return {"version": (await s.get(Objekt, objekt_id)).version}


@router.get("/anrufliste", response_model=list[AnrufGruppeOut])
async def anrufliste(projekt_id: uuid.UUID | None = None, s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    return [_gruppe(g) for g in await klaerung.anrufliste(s, t, projekt_id)]


class AnrufIn(BaseModel):
    objekt_ids: list[uuid.UUID] = Field(min_length=1, max_length=50)
    ergebnis: str
    notiz: str = Field("", max_length=1000)


@router.post("/anrufe")
async def anruf(body: AnrufIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await klaerung.anruf_erfassen(s, body.objekt_ids, body.ergebnis, body.notiz, werte, t, akteur())


class EingangOut(BaseModel):
    id: uuid.UUID
    version: int
    empfangen_am: datetime
    absender: str | None
    betreff: str | None
    klassifikation: str
    klassifikation_text: str
    zuordnung: str
    zuordnung_text: str
    sichtung: str | None
    quarantaene_grund: str | None
    hat_text: bool
    objekt_id: uuid.UUID | None
    adresse: str | None


class EingangSeite(BaseModel):
    gesamt: int
    zaehler: dict[str, int]
    items: list[EingangOut]


@router.get("/posteingang", response_model=EingangSeite)
async def posteingang(filter: str | None = None, q: str | None = Query(None, max_length=100), projekt_id: uuid.UUID | None = None,
                      limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    r = await klaerung.posteingang(s, t, filter=filter, q=q, projekt_id=projekt_id, limit=limit, offset=offset)
    return EingangSeite(gesamt=r["gesamt"], zaehler=r["zaehler"], items=[EingangOut(
        id=m.id, version=m.version, empfangen_am=m.empfangen_am, absender=m.absender, betreff=m.betreff,
        klassifikation=m.klassifikation, klassifikation_text=klaerung.KLASSEN.get(m.klassifikation, m.klassifikation),
        zuordnung=m.zuordnung, zuordnung_text=klaerung.ZUORDNUNGEN.get(m.zuordnung, m.zuordnung), sichtung=m.sichtung,
        quarantaene_grund=m.quarantaene_grund, hat_text=bool(m.text), objekt_id=m.objekt_id,
        adresse=f"{o.strasse}, {o.plz} {o.ort}" if o else None) for m, o in r["items"]])


class TextOut(BaseModel):
    verfuegbar: bool
    text: str | None
    zitat: str | None
    hinweis: str | None


@router.get("/nachrichten/{eingang_id}/text", response_model=TextOut)
async def nachricht_text(eingang_id: uuid.UUID, s: AsyncSession = Depends(get_session)):
    m = await s.get(Eingang, eingang_id)
    if m is None:
        raise Abgelehnt("nicht_gefunden", "Diese Nachricht gibt es nicht.", 404)
    if not m.text:
        return TextOut(verfuegbar=False, text=None, zitat=None,
                       hinweis="Den Text hat das Cockpit für diese Nachricht nicht herausgegeben. Bitte im Postfach lesen.")
    return TextOut(verfuegbar=True, text=m.text, zitat=m.zitat, hinweis=None)


class SichtungIn(BaseModel):
    version: int
    aktion: str = Field(pattern="^(zuordnen|kein_objekt)$")
    objekt_id: uuid.UUID | None = None


@router.post("/posteingang/{eingang_id}/sichtung")
async def sichtung(eingang_id: uuid.UUID, body: SichtungIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await klaerung.eingang_sichten(s, eingang_id, body.version, body.aktion, body.objekt_id, werte, t, akteur())
        return {"ok": True}


@router.get("/objekte/{objekt_id}/verlauf")
async def verlauf(objekt_id: uuid.UUID, s: AsyncSession = Depends(get_session)):
    return await klaerung.verlauf(s, objekt_id)


@router.get("/klaerfaelle/{fall_id}", response_model=FallOut)
async def fall(fall_id: uuid.UUID, s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    k = await s.get(Klaerfall, fall_id)
    if k is None:
        raise Abgelehnt("nicht_gefunden", "Diesen Klärfall gibt es nicht mehr.", 404)
    for f in await klaerung.faelle(s, t, ansicht="alle_offen", objekt_id=k.objekt_id) if k.objekt_id else []:
        if f.id == fall_id:
            return _fall(f)
    raise Abgelehnt("schon_erledigt", "Dieser Klärfall ist schon erledigt.", 404)

