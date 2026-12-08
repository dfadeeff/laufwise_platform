"""HTTP for block C (Daten): Protokoll and Projekte. The domain is in app/vorgang/protokoll.py and projekte.py."""

from __future__ import annotations

import base64
import csv
import io
import uuid
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import repo
from app.db.session import get_session, transaktion
from app.vorgang import importe, projekte, protokoll, sperren, tagesreport
from app.vorgang.basis import Abgelehnt, einstellungen, jetzt, protokolliere
from app.vorgang.klaerung import projekt_menge
from app.auth.zugang import akteur, ist_admin, nur_admin

router = APIRouter(prefix="/api/v1")


class EintragOut(BaseModel):
    id: uuid.UUID
    zeit: datetime
    art: str
    label: str
    gruppe: str
    akteur: str
    akteur_typ: str
    objekt_id: uuid.UUID | None
    objekt: str | None
    zusammenfassung: str | None
    vorher: str | None
    nachher: str | None
    details: dict[str, Any]
    quelle: str


class ProtokollSeite(BaseModel):
    eintraege: list[EintragOut]
    gesamt: int | None
    next_cursor: str | None


async def _filter(s: AsyncSession, art: str | None, gruppe: str | None, akteur_typ: str | None, person: str | None,
                  projekt_id: uuid.UUID | None, objekt_id: uuid.UUID | None, von: date | None, bis: date | None,
                  q: str | None, routine: bool) -> tuple[protokoll.Filter, ZoneInfo]:
    if gruppe and gruppe not in protokoll.GRUPPEN:
        raise Abgelehnt("ungueltige_eingabe", "Diese Gruppe gibt es nicht.", 422)
    if akteur_typ and akteur_typ not in protokoll.AKTEURE:
        raise Abgelehnt("ungueltige_eingabe", "Diese Art von Akteur gibt es nicht.", 422)
    if von and bis and von > bis:
        raise Abgelehnt("ungueltige_eingabe", "„Von“ liegt nach „bis“.", 422)
    werte = await einstellungen(s)
    f = protokoll.Filter(arten=[a for a in (art or "").split(",") if a] or None, gruppe=gruppe, akteur_typ=akteur_typ,
                         person=person, projekt_ids=await projekt_menge(s, projekt_id), objekt_id=objekt_id,
                         von=von, bis=bis, q=q, routine=routine)
    return f, ZoneInfo(werte["zeitzone"])


@router.get("/protokoll", response_model=ProtokollSeite)
async def protokoll_seite(art: str | None = None, gruppe: str | None = None, akteur_typ: str | None = None,
                          person: str | None = None, projekt_id: uuid.UUID | None = None, objekt_id: uuid.UUID | None = None,
                          von: date | None = None, bis: date | None = None, q: str | None = Query(None, max_length=200),
                          routine: bool = False, cursor: str | None = None, limit: int = Query(100, ge=1, le=500),
                          s: AsyncSession = Depends(get_session)):
    f, tz = await _filter(s, art, gruppe, akteur_typ, person, projekt_id, objekt_id, von, bis, q, routine)
    return await protokoll.seite(s, f, tz, cursor, limit)


@router.get("/protokoll/katalog")
async def protokoll_katalog(s: AsyncSession = Depends(get_session)):
    return await protokoll.katalog(s)


@router.get("/protokoll.csv")
async def protokoll_csv(art: str | None = None, gruppe: str | None = None, akteur_typ: str | None = None,
                        person: str | None = None, projekt_id: uuid.UUID | None = None, objekt_id: uuid.UUID | None = None,
                        von: date | None = None, bis: date | None = None, q: str | None = Query(None, max_length=200),
                        routine: bool = False, s: AsyncSession = Depends(get_session)):
    f, tz = await _filter(s, art, gruppe, akteur_typ, person, projekt_id, objekt_id, von, bis, q, routine)
    inhalt = await protokoll.export_csv(s, f, tz)
    name = f"protokoll-{datetime.now(tz).strftime('%Y-%m-%d')}.csv"
    return Response(inhalt, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})


# --- Projekte -----------------------------------------------------------------------------------------
class ProjektOut(BaseModel):
    id: uuid.UUID
    name: str
    gebiet: str
    haupt_id: uuid.UUID | None
    status: str
    status_text: str
    ruht_seit: datetime | None
    version: int
    frist: date | None
    unterprojekte: int
    erkunder: list[str]
    objekte: int
    we: int
    status_zahlen: dict[str, int]
    erkundung: dict[str, int]
    installation: dict[str, int] = {}
    warten_auf_termin: int
    termine_kommend: int
    vorschlaege_offen: int
    klaerfaelle_offen: int
    gesperrt: dict[str, int] = {}


class ProjektNeu(BaseModel):
    name: str
    gebiet: str = ""
    haupt_id: uuid.UUID | None = None


class ProjektAendern(BaseModel):
    version: int
    name: str
    gebiet: str | None = None


class HauptIn(BaseModel):
    haupt_id: uuid.UUID | None = None


class HauptSetzen(HauptIn):
    version: int
    stand: str


class StatusIn(BaseModel):
    status: str


class StatusSetzen(StatusIn):
    version: int
    stand: str


async def _jetzt(s: AsyncSession) -> datetime:
    return jetzt(await einstellungen(s))


@router.get("/projekte/uebersicht", response_model=list[ProjektOut])
async def projekte_uebersicht(s: AsyncSession = Depends(get_session)):
    return await projekte.uebersicht(s, await _jetzt(s))


@router.post("/projekte", response_model=ProjektOut, status_code=201, dependencies=[Depends(nur_admin)])
async def projekt_anlegen(body: ProjektNeu, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        t = await _jetzt(s)
        p = await projekte.anlegen(s, body.name, body.gebiet, body.haupt_id, t, akteur())
    return next(x for x in await projekte.uebersicht(s, t) if x["id"] == p.id)


@router.put("/projekte/{projekt_id}", response_model=ProjektOut, dependencies=[Depends(nur_admin)])
async def projekt_aendern(projekt_id: uuid.UUID, body: ProjektAendern, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        t = await _jetzt(s)
        await projekte.umbenennen(s, projekt_id, body.version, body.name, body.gebiet, t, akteur())
    return next(x for x in await projekte.uebersicht(s, t) if x["id"] == projekt_id)


@router.post("/projekte/{projekt_id}/haupt/folgen", dependencies=[Depends(nur_admin)])
async def projekt_haupt_folgen(projekt_id: uuid.UUID, body: HauptIn, s: AsyncSession = Depends(get_session)):
    return await projekte.haupt_folgen(s, projekt_id, body.haupt_id, await _jetzt(s))


@router.put("/projekte/{projekt_id}/haupt", response_model=ProjektOut, dependencies=[Depends(nur_admin)])
async def projekt_haupt_setzen(projekt_id: uuid.UUID, body: HauptSetzen, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        t = await _jetzt(s)
        await projekte.haupt_setzen(s, projekt_id, body.version, body.haupt_id, body.stand, t, akteur())
    return next(x for x in await projekte.uebersicht(s, t) if x["id"] == projekt_id)


@router.post("/projekte/{projekt_id}/status/folgen", dependencies=[Depends(nur_admin)])
async def projekt_status_folgen(projekt_id: uuid.UUID, body: StatusIn, s: AsyncSession = Depends(get_session)):
    return await projekte.status_folgen(s, projekt_id, body.status, await _jetzt(s))


@router.put("/projekte/{projekt_id}/status", response_model=ProjektOut, dependencies=[Depends(nur_admin)])
async def projekt_status_setzen(projekt_id: uuid.UUID, body: StatusSetzen, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        t = await _jetzt(s)
        await projekte.status_setzen(s, projekt_id, body.version, body.status, body.stand, t, akteur())
    return next(x for x in await projekte.uebersicht(s, t) if x["id"] == projekt_id)


@router.delete("/projekte/{projekt_id}", status_code=204, dependencies=[Depends(nur_admin)])
async def projekt_loeschen(projekt_id: uuid.UUID, version: int, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        t = await _jetzt(s)
        await projekte.loeschen(s, projekt_id, version, t, akteur())
    return Response(status_code=204)


# --- Sperren & Pausen ---------------------------------------------------------------------------------
class AuswahlIn(BaseModel):
    objekt_id: uuid.UUID | None = None
    projekt_id: uuid.UUID | None = None
    sperre: str | None = None
    quelle: str | None = None


class AufhebenIn(AuswahlIn):
    stand: str


class FreigebenIn(BaseModel):
    buchung_id: uuid.UUID | None = None
    stand: str | None = None
    projekt_id: uuid.UUID | None = None


class SperrlisteIn(BaseModel):
    eintrag: str


class SperrlisteSetzen(SperrlisteIn):
    stand: str
    notiz: str | None = None


class StandIn(BaseModel):
    stand: str


@router.get("/sperren")
async def sperren_uebersicht(projekt_id: uuid.UUID | None = None, sperre: str | None = None, quelle: str | None = None,
                             q: str | None = Query(None, max_length=200), offset: int = Query(0, ge=0),
                             limit: int = Query(100, ge=1, le=500), s: AsyncSession = Depends(get_session)):
    return await sperren.uebersicht(s, await _jetzt(s), projekt_ids=await projekt_menge(s, projekt_id), sperre=sperre,
                                    quelle=quelle, suche=q, offset=offset, limit=limit)


@router.post("/sperren/aufheben/folgen", dependencies=[Depends(nur_admin)])
async def sperren_aufheben_folgen(body: AuswahlIn, s: AsyncSession = Depends(get_session)):
    return await sperren.aufheben_folgen(s, await _jetzt(s), **body.model_dump())


@router.post("/sperren/aufheben", dependencies=[Depends(nur_admin)])
async def sperren_aufheben(body: AufhebenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte = await einstellungen(s)
        n = await sperren.aufheben(s, werte, jetzt(werte), akteur(), body.stand,
                                   **body.model_dump(exclude={"stand"}))
    return {"aufgehoben": n}


@router.get("/sperren/pausiert")
async def sperren_pausiert(projekt_id: uuid.UUID | None = None, s: AsyncSession = Depends(get_session)):
    return await sperren.pausiert(s, await _jetzt(s), await projekt_menge(s, projekt_id))


@router.post("/sperren/pausiert/freigeben")
async def sperren_freigeben(body: FreigebenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte = await einstellungen(s)
        n = await sperren.freigeben(s, werte, jetzt(werte), akteur(), buchung_id=body.buchung_id, alle_stand=body.stand,
                                    projekt_ids=await projekt_menge(s, body.projekt_id))
    return {"freigegeben": n}


@router.get("/sperren/zurueckholbar")
async def sperren_zurueckholbar(projekt_id: uuid.UUID | None = None, s: AsyncSession = Depends(get_session)):
    return await sperren.zurueckholbar(s, await _jetzt(s), await projekt_menge(s, projekt_id))


class ZurueckholenIn(BaseModel):
    stand: str
    projekt_id: uuid.UUID | None = None


@router.post("/sperren/zurueckholen", dependencies=[Depends(nur_admin)])
async def sperren_zurueckholen(body: ZurueckholenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte = await einstellungen(s)
        return await sperren.zurueckholen(s, werte, jetzt(werte), akteur(), body.stand, await projekt_menge(s, body.projekt_id))


@router.get("/sperrliste")
async def sperrliste(s: AsyncSession = Depends(get_session)):
    return await sperren.sperrliste(s)


@router.post("/sperrliste/folgen")
async def sperrliste_folgen(body: SperrlisteIn, s: AsyncSession = Depends(get_session)):
    return await sperren.sperrliste_folgen(s, body.eintrag, await _jetzt(s))


@router.post("/sperrliste", status_code=201)
async def sperrliste_setzen(body: SperrlisteSetzen, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte = await einstellungen(s)
        return await sperren.sperrliste_setzen(s, body.eintrag, body.notiz, body.stand, werte, jetzt(werte), akteur())


@router.post("/sperrliste/{eintrag_id}/entfernen/folgen", dependencies=[Depends(nur_admin)])
async def sperrliste_entfernen_folgen(eintrag_id: uuid.UUID, s: AsyncSession = Depends(get_session)):
    return await sperren.sperrliste_entfernen_folgen(s, eintrag_id, await _jetzt(s))


@router.post("/sperrliste/{eintrag_id}/entfernen", dependencies=[Depends(nur_admin)])
async def sperrliste_entfernen(eintrag_id: uuid.UUID, body: StandIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte = await einstellungen(s)
        n = await sperren.sperrliste_entfernen(s, eintrag_id, body.stand, werte, jetzt(werte), akteur())
    return {"frei": n}


# --- Import --------------------------------------------------------------------------------------------
# The file travels as base64 inside JSON: no multipart dependency, and the same body shape for all three steps.
class DateiIn(BaseModel):
    dateiname: str
    inhalt_b64: str
    blatt: str | None = None
    kopfzeile: int | None = None


class ZuordnungIn(DateiIn):
    sha256: str
    zuordnung: dict[str, int | None]
    ausgeschlossen: list[int] = []
    projekt_id: uuid.UUID | None = None
    projekt_spalte: int | None = None  # project per row from this column (Cockpit: polygon)


class ImportIn(ZuordnungIn):
    stand: str


def _tabelle(body: DateiIn) -> importe.Tabelle:
    try:
        daten = base64.b64decode(body.inhalt_b64, validate=True)
    except ValueError:
        raise Abgelehnt("datei_unlesbar", "Die Datei kam nicht vollständig an. Bitte noch einmal wählen.", 422) from None
    t = importe.lesen(daten, body.dateiname[:300], body.blatt, body.kopfzeile)
    if isinstance(body, ZuordnungIn) and t.sha256 != body.sha256:
        raise Abgelehnt("andere_datei", "Das ist nicht die Datei, die geprüft wurde. Bitte neu prüfen.")
    return t


@router.post("/importe/analyse")
async def import_analyse(body: DateiIn):
    return importe.analyse(_tabelle(body))


@router.post("/importe/vorschau")
async def import_vorschau(body: ZuordnungIn, s: AsyncSession = Depends(get_session)):
    t = _tabelle(body)
    z = importe.zuordnung_pruefen(body.zuordnung, body.ausgeschlossen, t.kopf)
    p = await importe.pruefen(s, t, z, body.ausgeschlossen)
    plan = await importe.projekt_plan(s, t, body.projekt_spalte, body.projekt_id, p)
    return importe.vorschau(t, z, body.ausgeschlossen, body.projekt_id, p, plan)


@router.post("/importe", status_code=201)
async def import_ausfuehren(body: ImportIn, s: AsyncSession = Depends(get_session)):
    if body.projekt_spalte and not ist_admin():  # it may create projects
        raise Abgelehnt("nur_admin", "Projekte aus einer Spalte anlegen dürfen nur Admins. Ohne diese Option geht der Import für alle.", 403)
    t = _tabelle(body)
    z = importe.zuordnung_pruefen(body.zuordnung, body.ausgeschlossen, t.kopf)
    async with transaktion(s):
        werte = await einstellungen(s)
        lauf = await importe.ausfuehren(s, t, z, body.ausgeschlossen, body.projekt_id, body.stand, werte, jetzt(werte), akteur(),
                                       projekt_spalte=body.projekt_spalte)
    return next(x for x in await importe.laeufe(s) if x["id"] == lauf.id)


@router.get("/importe")
async def import_laeufe(s: AsyncSession = Depends(get_session)):
    return await importe.laeufe(s)


@router.get("/importe/{lauf_id}/befunde")
async def import_befunde(lauf_id: uuid.UUID, art: str | None = None, code: str | None = None, q: str | None = Query(None, max_length=200),
                         offset: int = Query(0, ge=0), limit: int = Query(200, ge=1, le=1000), s: AsyncSession = Depends(get_session)):
    return await importe.befunde(s, lauf_id, art=art, code=code, q=q, offset=offset, limit=limit)


@router.get("/importe/{lauf_id}/korrekturliste.csv")
async def import_korrekturliste_csv(lauf_id: uuid.UUID, art: str | None = None, s: AsyncSession = Depends(get_session)):
    d = await importe.befunde(s, lauf_id, art=art, limit=1_000_000)
    puffer = io.StringIO()
    w = csv.writer(puffer, delimiter=";")
    w.writerow(["Zeile", "Feld", "Art", "Meldung", "Wert in der Liste"])
    for b in d["items"]:
        w.writerow([b["zeile"], b["feld_text"], "nicht importiert" if b["art"] == "fehler" else "Hinweis", b["meldung"], b["wert"] or ""])
    return Response("﻿" + puffer.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="korrekturliste-{lauf_id}.csv"'})


# --- Tagesreport + Excel-Export -------------------------------------------------------------------------
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class ErzeugenIn(BaseModel):
    erwartet_version: int


def _datei(inhalt: bytes, name: str) -> Response:
    return Response(inhalt, media_type=XLSX, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/tagesreport/tage")
async def tagesreport_tage(s: AsyncSession = Depends(get_session)):
    return await tagesreport.tage(s)


@router.get("/tagesreport")
async def tagesreport_lesen(datum: date | None = None, version: int | None = None, projekt_id: uuid.UUID | None = None,
                            ansicht: str | None = None, status: str | None = None, q: str | None = Query(None, max_length=200),
                            offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
                            s: AsyncSession = Depends(get_session)):
    r = await tagesreport.laden(s, datum, version)
    alle = tagesreport.zeilen(r, await projekt_menge(s, projekt_id))
    gefiltert = tagesreport.filtern(alle, ansicht, q, status)
    return {"datum": r.datum, "version": r.version, "erzeugt_am": r.erzeugt_am, "erzeugt_von": r.erzeugt_von,
            "kennzahlen": tagesreport.kennzahlen(alle), "braucht_dich": tagesreport.braucht_dich(r.kopf, alle, r.erzeugt_am),
            "erledigt": r.kopf.get("erledigt", []), "leistung": r.kopf.get("leistung"), "gesamt": len(gefiltert), "zeilen": gefiltert[offset:offset + limit]}


@router.post("/tagesreport", status_code=201)
async def tagesreport_erzeugen(body: ErzeugenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte = await einstellungen(s)
        r = await tagesreport.erzeugen(s, werte, jetzt(werte), akteur(), body.erwartet_version)
    return {"datum": r.datum, "version": r.version}


@router.get("/tagesreport.xlsx")
async def tagesreport_xlsx(datum: date | None = None, version: int | None = None, projekt_id: uuid.UUID | None = None,
                           s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte = await einstellungen(s)
        r = await tagesreport.laden(s, datum, version)
        z = tagesreport.zeilen(r, await projekt_menge(s, projekt_id))
        await protokoll_eintrag(s, jetzt(werte), "tagesreport_download", r, projekt_id)
    tz = ZoneInfo(werte["zeitzone"])
    titel = f"Tagesreport {r.datum:%d.%m.%Y} · Version {r.version} · erzeugt {r.erzeugt_am.astimezone(tz):%d.%m.%Y %H:%M} Uhr"
    inhalt = tagesreport.xlsx(titel, z, tz, kennzahlen_=tagesreport.kennzahlen(z), hinweise=r.kopf.get("erledigt"))
    return _datei(inhalt, f"tagesreport-{r.datum}-v{r.version}.xlsx")


async def protokoll_eintrag(s: AsyncSession, zeit: datetime, art: str, r, projekt_id: uuid.UUID | None) -> None:
    await protokolliere(s, zeit, art, akteur(), None, vorher=None, nachher=f"v{r.version}", datum=r.datum.isoformat(),
                        version=r.version, projekt_id=projekt_id)


@router.get("/objekte.xlsx")
async def objekte_xlsx(q: str | None = None, projekt_id: uuid.UUID | None = None, status: list[str] | None = Query(None),
                       s: AsyncSession = Depends(get_session)):
    """The object list as Excel, exactly the filter of the Objekte page, live data."""
    werte = await einstellungen(s)
    t = jetzt(werte)
    ids = await repo.objekt_ids_suchen(s, text=q, projekt_id=projekt_id, status=status)
    z = await tagesreport.zeilen_bauen(s, t, ids)
    tz = ZoneInfo(werte["zeitzone"])
    titel = f"Objekte · Stand {t.astimezone(tz):%d.%m.%Y %H:%M} Uhr · {len(z)} Objekte" + (f" · Suche „{q}“" if q else "")
    return _datei(tagesreport.xlsx(titel, z, tz), f"objekte-{t.astimezone(tz):%Y-%m-%d}.xlsx")
