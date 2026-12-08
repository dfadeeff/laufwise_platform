"""Block D routes: settings, setup checklist, templates, team, working windows, holidays, support.
HTTP only; logic lives in app/vorgang/{konfiguration,vorlagenpflege,team,support}.py.
Writes: every await on the session sits inside `async with transaktion(s)` (tests/test_routen_transaktion.py)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session, transaktion
from app.vorgang import anruf_meldung, erfahrung, m365_status, konfiguration, logos, playbook, support, team, vorlagenpflege
from app.vorgang.basis import einstellungen, jetzt
from app.auth.zugang import akteur, akteur_email, anmeldung_aktiv, nur_admin

router = APIRouter(prefix="/api/v1")


async def _ctx(s: AsyncSession):
    werte = await einstellungen(s)
    return werte, jetzt(werte)


# --- Einstellungen ---------------------------------------------------------------------------------------
class EinstellungenIn(BaseModel):
    erwartet_version: int
    aenderungen: dict[str, Any]


@router.get("/einstellungen")
async def einstellungen_lesen(s: AsyncSession = Depends(get_session)):
    return await konfiguration.lesen(s)


@router.put("/einstellungen", dependencies=[Depends(nur_admin)])
async def einstellungen_speichern(body: EinstellungenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        return await konfiguration.aendern(s, body.aenderungen, body.erwartet_version, t, akteur())


@router.get("/einrichten")
async def einrichten(s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    return await konfiguration.einrichten(s, werte, t)


# --- Vorlagen ------------------------------------------------------------------------------------------
class VorlageIn(BaseModel):
    betreff: str
    text: str
    erwartet_version: int


class VersionIn(BaseModel):
    erwartet_version: int


class VorschauIn(BaseModel):
    betreff: str
    text: str
    objekt_id: uuid.UUID | None = None
    sammel: bool = False
    ohne_vorschlag: bool = False


@router.get("/vorlagen")
async def vorlagen_liste(s: AsyncSession = Depends(get_session)):
    werte, _ = await _ctx(s)
    return await vorlagenpflege.liste(s, werte)


@router.get("/vorlagen/{art}")
async def vorlage_lesen(art: str, s: AsyncSession = Depends(get_session)):
    werte, _ = await _ctx(s)
    return await vorlagenpflege.detail(s, art, werte)


@router.put("/vorlagen/{art}", dependencies=[Depends(nur_admin)])
async def vorlage_speichern(art: str, body: VorlageIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await vorlagenpflege.speichern(s, art, body.betreff, body.text, body.erwartet_version, t, akteur())
        return await vorlagenpflege.detail(s, art, werte)


@router.post("/vorlagen/{art}/freigeben", dependencies=[Depends(nur_admin)])
async def vorlage_freigeben(art: str, body: VersionIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await vorlagenpflege.freigeben(s, art, body.erwartet_version, werte, t, akteur(),
                                              vier_augen=werte["vorlagen"]["vier_augen"] and anmeldung_aktiv())


@router.post("/vorlagen/{art}/widerrufen", dependencies=[Depends(nur_admin)])
async def vorlage_widerrufen(art: str, body: VersionIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        await vorlagenpflege.widerrufen(s, art, body.erwartet_version, t, akteur())
    return {"ok": True}


@router.post("/vorlagen/{art}/vorschau")
async def vorlage_vorschau(art: str, body: VorschauIn, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    return await vorlagenpflege.vorschau(s, art, body.betreff, body.text, werte, t, body.objekt_id, body.sammel, body.ohne_vorschlag)


# --- Team ------------------------------------------------------------------------------------------------
class RessourceIn(BaseModel):
    name: str
    email: str | None = None
    arbeitstage: list[int]
    beginn_minute: int
    stunden_je_tag: int
    m365_kalender: str | None = None
    zeitplan: list[dict] | None = None
    mobil: str | None = None
    stand: str | None = None  # needed only when the change takes working time away


class RessourceNeuIn(RessourceIn):
    art: str


class AktivIn(BaseModel):
    aktiv: bool
    stand: str | None = None


class StandIn(BaseModel):
    stand: str


class FensterIn(BaseModel):
    gueltig_von: date
    gueltig_bis: date | None = None
    wochentage: list[int]
    beginn_minute: int
    ende_minute: int
    projekt_ids: list[uuid.UUID]
    aktiv: bool = True
    stand: str | None = None


class AbwesenheitAendernIn(BaseModel):
    von: date
    bis: date
    grund: str = Field("", max_length=200)
    stand: str | None = None


def _daten(body: RessourceIn) -> team.RessourceDaten:
    return team.RessourceDaten(body.name, body.email, body.arbeitstage, body.beginn_minute, body.stunden_je_tag, body.m365_kalender,
                               body.zeitplan, body.mobil)


def _fd(body: FensterIn) -> team.FensterDaten:
    return team.FensterDaten(body.gueltig_von, body.gueltig_bis, body.wochentage, body.beginn_minute, body.ende_minute,
                             body.projekt_ids, body.aktiv)


def _r(r) -> dict:
    return {"id": r.id, "art": r.art, "name": r.name, "email": r.email, "m365_kalender": r.m365_kalender, "arbeitstage": r.arbeitstage,
            "beginn_minute": r.beginn_minute, "stunden_je_tag": r.stunden_je_tag, "aktiv": r.aktiv, "zeitplan": r.zeitplan,
            "arbeitszeit": team.arbeitszeit_text(r)}


@router.post("/ressourcen", status_code=201, dependencies=[Depends(nur_admin)])
async def ressource_anlegen(body: RessourceNeuIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        r = await team.ressource_anlegen(s, body.art, _daten(body), t, akteur())
        return _r(r)


@router.put("/ressourcen/{rid}", dependencies=[Depends(nur_admin)])
async def ressource_aendern(rid: uuid.UUID, body: RessourceIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        r = await team.ressource_aendern(s, rid, _daten(body), t, akteur(), werte=werte, stand=body.stand)
        return _r(r)


@router.post("/ressourcen/{rid}/folgen", dependencies=[Depends(nur_admin)])
async def ressource_folgen(rid: uuid.UUID, body: RessourceIn, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    f = await team.ressource_folgen(s, rid, _daten(body), werte, t)
    return {k: f[k] for k in ("vorschlaege", "bestaetigte", "stand")}


@router.post("/ressourcen/{rid}/aktiv/folgen", dependencies=[Depends(nur_admin)])
async def ressource_aktiv_folgen(rid: uuid.UUID, body: AktivIn, s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    return await team.aktiv_folgen(s, rid, body.aktiv, t)


@router.put("/ressourcen/{rid}/aktiv", dependencies=[Depends(nur_admin)])
async def ressource_aktiv(rid: uuid.UUID, body: AktivIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await team.aktiv_setzen(s, rid, body.aktiv, body.stand or "", werte, t, akteur())


@router.delete("/abwesenheiten/{aid}")
async def abwesenheit_loeschen(aid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        await team.abwesenheit_loeschen(s, aid, t, akteur())
    return {"ok": True}


# --- Neue Anrufe per E-Mail (audit 06 #20) -------------------------------------------------------------------
class AnrufMeldungIn(BaseModel):
    empfaenger: list[uuid.UUID]
    version: str


@router.get("/einstellungen/m365")
async def m365_lesen(s: AsyncSession = Depends(get_session)):
    return await m365_status.lesen(s)


@router.post("/einstellungen/m365/testen", dependencies=[Depends(nur_admin)])
async def m365_testen(s: AsyncSession = Depends(get_session)):
    """Reads the mailbox and the entered calendars once. Sends and changes nothing in Microsoft 365."""
    from app.config import settings
    from app.m365.graph import graph

    async with transaktion(s):
        werte = await einstellungen(s)
        return await m365_status.testen(s, graph(), settings.m365_postfach, jetzt(werte), akteur())


@router.get("/einstellungen/anruf-meldung")
async def anruf_meldung_lesen(s: AsyncSession = Depends(get_session)):
    return await anruf_meldung.lesen(s)


@router.put("/einstellungen/anruf-meldung", dependencies=[Depends(nur_admin)])
async def anruf_meldung_setzen(body: AnrufMeldungIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        return await anruf_meldung.setzen(s, body.empfaenger, body.version, t, akteur())


# --- Erfahrungstabellen (audit 06 #18) ------------------------------------------------------------------------
@router.get("/aufwand/tabellen")
async def aufwand_tabellen(s: AsyncSession = Depends(get_session)):
    werte, _ = await _ctx(s)
    return await erfahrung.liste(s, werte)


@router.post("/aufwand/tabellen", status_code=201, dependencies=[Depends(nur_admin)])
async def aufwand_vorschlagen(s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        return {"nummer": (await erfahrung.vorschlagen(s, t, akteur())).nummer}


@router.post("/aufwand/tabellen/{tid}/{was}", dependencies=[Depends(nur_admin)])
async def aufwand_entscheiden(tid: uuid.UUID, was: Literal["freigeben", "verwerfen"], s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        x = await (erfahrung.freigeben if was == "freigeben" else erfahrung.verwerfen)(s, tid, t, akteur())
        return {"nummer": x.nummer, "status": x.status}


@router.post("/abwesenheiten/{aid}/folgen")
async def abwesenheit_aendern_folgen(aid: uuid.UUID, body: AbwesenheitAendernIn, s: AsyncSession = Depends(get_session)):
    werte, _ = await _ctx(s)
    f = await team.abwesenheit_aendern_folgen(s, aid, body.von, body.bis, werte)
    return {k: f[k] for k in ("vorschlaege", "bestaetigte", "stand")}


@router.put("/abwesenheiten/{aid}")
async def abwesenheit_aendern(aid: uuid.UUID, body: AbwesenheitAendernIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await team.abwesenheit_aendern(s, aid, body.von, body.bis, body.grund, body.stand or "", werte, t, akteur())


@router.get("/erkunder/{rid}/einsatzfenster")
async def fenster_liste(rid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    return await team.fenster_liste(s, rid, t.date())


@router.post("/erkunder/{rid}/einsatzfenster", status_code=201, dependencies=[Depends(nur_admin)])
async def fenster_anlegen(rid: uuid.UUID, body: FensterIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        w = await team.fenster_anlegen(s, rid, _fd(body), t, akteur())
        return {"id": w.id}


@router.post("/einsatzfenster/{fid}/folgen", dependencies=[Depends(nur_admin)])
async def fenster_aendern_folgen(fid: uuid.UUID, body: FensterIn, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    f = await team.fenster_aendern_folgen(s, fid, _fd(body), werte, t)
    return {k: f[k] for k in ("vorschlaege", "bestaetigte", "stand")}


@router.put("/einsatzfenster/{fid}", dependencies=[Depends(nur_admin)])
async def fenster_aendern(fid: uuid.UUID, body: FensterIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await team.fenster_aendern(s, fid, _fd(body), body.stand or "", werte, t, akteur())


@router.post("/einsatzfenster/{fid}/entfernen/folgen", dependencies=[Depends(nur_admin)])
async def fenster_folgen(fid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    f = await team.fenster_folgen(s, fid, werte, t)
    return {k: f[k] for k in ("vorschlaege", "bestaetigte", "stand")}


@router.post("/einsatzfenster/{fid}/entfernen", dependencies=[Depends(nur_admin)])
async def fenster_loeschen(fid: uuid.UUID, body: StandIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await team.fenster_loeschen(s, fid, body.stand, werte, t, akteur())


# --- Feiertage -------------------------------------------------------------------------------------------
class FeiertageIn(BaseModel):
    jahr: int | None = None
    betriebsfrei: bool = True
    datum: date | None = None
    bis: date | None = None  # a closure from `datum` to `bis` (Sperrzeit)
    bezeichnung: str | None = None
    stand: str | None = None


def _neu(body: FeiertageIn) -> dict[date, str]:
    if body.datum and body.bis and body.bis != body.datum:
        return team.sperrzeit(body.datum, body.bis, body.bezeichnung or "")
    if body.datum:
        return {body.datum: (body.bezeichnung or "").strip()}
    if body.jahr is None or not 2024 <= body.jahr <= 2100:
        from app.vorgang.aktionen import Feldfehler
        raise Feldfehler({"jahr": "Bitte ein Jahr zwischen 2024 und 2100 wählen."})
    return team.nrw(body.jahr, body.betriebsfrei)


@router.get("/feiertage")
async def feiertage(s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    return await team.feiertage(s, t.date())


@router.post("/feiertage/folgen", dependencies=[Depends(nur_admin)])
async def feiertage_folgen(body: FeiertageIn, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    f = await team.feiertage_folgen(s, _neu(body), werte, t)
    return {k: f[k] for k in ("neu", "schon_da", "vorschlaege", "bestaetigte", "stand")}


@router.post("/feiertage", dependencies=[Depends(nur_admin)])
async def feiertage_eintragen(body: FeiertageIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await team.feiertage_eintragen(s, _neu(body), body.stand or "", werte, t, akteur())


@router.delete("/feiertage/{datum}", dependencies=[Depends(nur_admin)])
async def feiertag_loeschen(datum: date, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        await team.feiertag_loeschen(s, datum, t, akteur())
    return {"ok": True}


# --- Support ---------------------------------------------------------------------------------------------
class MeldungIn(BaseModel):
    art: str
    bereich: str
    beschreibung: str
    beispiel: str | None = None
    seite: str | None = None
    schluessel: str


class NachrichtIn(BaseModel):
    text: str
    status: str | None = None
    erwartet_version: int


@router.get("/support")
async def support_liste(s: AsyncSession = Depends(get_session)):
    return {"arten": support.ARTEN, "bereiche": support.BEREICHE, "meldungen": await support.liste(s)}


@router.post("/support", status_code=201)
async def support_melden(body: MeldungIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        m = await support.melden(s, body.art, body.bereich, body.beschreibung, body.beispiel, body.seite, body.schluessel, werte, t, akteur(),
                                 email=akteur_email())
        return {"id": m.id, "frist_bis": m.frist_bis, "eingegangen_am": m.eingegangen_am}


@router.post("/support/{mid}/nachricht")
async def support_nachricht(mid: uuid.UUID, body: NachrichtIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await support.schreiben(s, mid, body.text, body.status, body.erwartet_version, t, akteur(), werte=werte)


# --- Playbook --------------------------------------------------------------------------------------------
@router.get("/playbook")
async def playbook_lesen(projekt_id: uuid.UUID, s: AsyncSession = Depends(get_session)):
    """Read-only; the drafts it counts are never written (`entwurf` with max 0)."""
    werte, t = await _ctx(s)
    try:
        return await playbook.laden(s, projekt_id, werte, t)
    finally:
        await s.rollback()


# --- Logos (audit 06 #7) -------------------------------------------------------------------------------
class LogoIn(BaseModel):
    content_type: str
    inhalt_b64: str


@router.get("/einstellungen/logos")
async def logos_lesen(s: AsyncSession = Depends(get_session)):
    return await logos.uebersicht(s)


@router.put("/einstellungen/logos/{pos}", dependencies=[Depends(nur_admin)])
async def logo_setzen(pos: str, body: LogoIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        return await logos.setzen(s, pos, body.content_type, body.inhalt_b64, t, akteur())


@router.delete("/einstellungen/logos/{pos}", dependencies=[Depends(nur_admin)])
async def logo_entfernen(pos: str, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        return await logos.entfernen(s, pos, t, akteur())


@router.get("/einstellungen/logos/{pos}/bild")
async def logo_bild(pos: str, s: AsyncSession = Depends(get_session)):
    l = await logos.bild(s, pos)
    # SVG never runs as a page: no script, sandboxed (an uploaded SVG is still the operator's file)
    return Response(l.daten, media_type=l.content_type, headers={
        "Cache-Control": "private, max-age=60", "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
        "X-Content-Type-Options": "nosniff"})


@router.get("/postausgang/{mid}/anhang/{nr}")
async def postausgang_anhang(mid: uuid.UUID, nr: int, s: AsyncSession = Depends(get_session)):
    """A PDF the queued mail carries, exactly as it will be sent (audit 06 #19)."""
    import base64

    from fastapi import Response

    from app.db.models import Postausgang
    from app.vorgang.basis import Abgelehnt
    m = await s.get(Postausgang, mid)
    if m is None or not m.anhaenge or not 0 <= nr < len(m.anhaenge):
        raise Abgelehnt("nicht_gefunden", "Diesen Anhang gibt es nicht.", 404)
    a = m.anhaenge[nr]
    return Response(base64.b64decode(a["daten"]), media_type=a["content_type"],
                    headers={"Content-Disposition": f'inline; filename="{a["name"]}"'})


@router.get("/postausgang/{mid}/html", response_class=HTMLResponse)
async def postausgang_html(mid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    """The queued mail as it will look; logos point at the app instead of the inline attachment."""
    from app.db.models import Postausgang
    from app.vorgang.basis import Abgelehnt
    m = await s.get(Postausgang, mid)
    if m is None or not m.html:
        raise Abgelehnt("nicht_gefunden", "Für diese Mail gibt es keine HTML-Fassung.", 404)
    return HTMLResponse(vorlagenpflege.mit_logo_urls(m.html), headers={
        "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; sandbox"})
