"""HTTP only: parse, call the repo, shape the answer. Read-only in stage 0."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import repo
from app.vorgang import kalender as kalender_mod
from app.vorgang.basis import einstellungen
from app.vorgang.team import arbeitszeit_text
from app.db.session import get_session
from app.domain.lage import LAGE_TEXT
from app.domain.status import LABEL, PHASE, Status
from app.schemas import api as dto

router = APIRouter(prefix="/api/v1")
TZ = ZoneInfo(settings.zeitzone)


def _tag_beginn(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=TZ)


@router.get("/uebersicht", response_model=dto.Uebersicht)
async def uebersicht(projekt_id: uuid.UUID | None = None, s: AsyncSession = Depends(get_session)) -> dto.Uebersicht:
    jetzt = datetime.now(TZ)
    heute = jetzt.date()
    montag = heute - timedelta(days=heute.weekday())
    zaehler = await repo.status_zaehler(s, projekt_id=projekt_id)
    projekte = [x for x in await repo.projekte_mit_zahlen(s)
                if projekt_id is None or x[0].id == projekt_id or x[0].haupt_id == projekt_id]
    heute_zahlen = await repo.buchungen_zaehler(s, _tag_beginn(heute), _tag_beginn(heute + timedelta(days=1)), projekt_id)
    return dto.Uebersicht(
        stand=jetzt,
        objekte_gesamt=sum(zaehler.values()),
        we_gesamt=sum(we for _, _, we in projekte),
        status=[dto.StatusZahl(status=st, label=LABEL[st], phase=PHASE[st], anzahl=zaehler.get(st, 0)) for st in Status],
        termine_heute=heute_zahlen.get("bestaetigt", 0) + heute_zahlen.get("erledigt", 0),  # proposals are not appointments
        woche=await repo.buchungen_zaehler(s, _tag_beginn(montag), _tag_beginn(montag + timedelta(days=7)), projekt_id),
        erkundungen_ohne_ergebnis=await repo.erkundungen_ohne_ergebnis(s, jetzt),
        aufwand=[dto.AufwandZeile(leitungsweg=w, anzahl=n, aufwand_stunden_mittel=a, we_mittel=we)
                 for w, n, a, we in await repo.aufwand_nach_leitungsweg(s)],
        ereignisse=[dto.Ereignis(zeit=p.zeit, art=p.art, akteur=p.akteur, objekt_id=p.objekt_id,
                                 adresse=f"{st}, {ort}" if st else None)
                    for p, st, ort in await repo.letzte_ereignisse(s)],
    )


@router.get("/projekte", response_model=list[dto.ProjektKarte])
async def projekte(s: AsyncSession = Depends(get_session)) -> list[dto.ProjektKarte]:
    return [dto.ProjektKarte(id=p.id, name=p.name, gebiet=p.gebiet, haupt_id=p.haupt_id, frist=p.frist,
                             objekte=sum(z.values()), we=we, status=z, projekt_status=p.status)
            for p, z, we in await repo.projekte_mit_zahlen(s)]


@router.get("/objekte", response_model=dto.ObjektSeite)
async def objekte(
    q: str | None = None, projekt_id: uuid.UUID | None = None, status: list[str] | None = Query(None),
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),  # pages of up to 200, any offset
    s: AsyncSession = Depends(get_session),
) -> dto.ObjektSeite:
    rows, gesamt = await repo.objekte_suchen(s, text=q, projekt_id=projekt_id, status=status, limit=limit, offset=offset)
    termine, stunden = await repo.listen_extras(s, [o.id for o, _ in rows])
    zaehler = await repo.status_zaehler(s, text=q, projekt_id=projekt_id)
    items = [_zeile(o, name).model_copy(update={
        "lage_text": LAGE_TEXT.get(o.lage or ""), "erkundung_status": o.erkundung_status,
        "sperre": o.sperre, "sperre_text": o.sperre_text, "termin": termine.get(o.id), "aufwand_stunden": stunden.get(o.id)})
        for o, name in rows]
    return dto.ObjektSeite(gesamt=gesamt, items=items, zaehler=zaehler)


def _zeile(o, kontakt: str | None) -> dto.ObjektZeile:
    return dto.ObjektZeile(id=o.id, projekt_id=o.projekt_id, strasse=o.strasse, plz=o.plz, ort=o.ort, we=o.we,
                           status=o.status, status_grund=o.status_grund, kontakt=kontakt,
                           eigentuemer_art=o.eigentuemer_art)


@router.get("/objekte/{objekt_id}", response_model=dto.ObjektDetail)
async def objekt(objekt_id: uuid.UUID, s: AsyncSession = Depends(get_session)) -> dto.ObjektDetail:
    found = await repo.objekt_detail(s, objekt_id)
    if found is None:
        raise HTTPException(404, "Objekt nicht gefunden")
    o, projekt, buchungen, erkundungen, verlauf, klaerfaelle, mails = found
    haupt = next((k for k in o.kontakte if k.rolle == "haupt"), None)
    from app.vorgang import objekt_info
    from app.vorgang.basis import einstellungen
    warum = await objekt_info.warum(s, o, await einstellungen(s))
    gleich = await objekt_info.gleicher_kontakt(s, o)
    return dto.ObjektDetail(
        **_zeile(o, haupt.name if haupt else None).model_dump(exclude_unset=True),
        projekt=projekt.name, extern_id=o.extern_id, extern_felder=o.extern_felder, quelle_blatt=o.quelle_blatt,
        kontakte=[dto.KontaktOut(rolle=k.rolle, name=k.name, firma=k.firma, email=k.email, telefon=k.telefon)
                  for k in sorted(o.kontakte, key=lambda k: k.rolle != "haupt")],
        buchungen=[dto.BuchungOut(id=b.id, art=b.art, status=b.status, beginnt=b.beginnt, endet=b.endet, ressource=r,
                                     status_vor_konflikt=b.status_vor_konflikt)
                   for b, r in buchungen],
        erkundungen=[dto.ErkundungOut.model_validate(e, from_attributes=True) for e in erkundungen],
        verlauf=[dto.VerlaufOut.model_validate(v, from_attributes=True) for v in verlauf],
        version=o.version, lage=o.lage, lage_text=LAGE_TEXT.get(o.lage, o.lage), lage_seit=o.lage_seit,
        lage_durch=o.lage_durch, erkundung_status=o.erkundung_status, vorgang_status=o.vorgang_status, erkundung_ergebnis=o.erkundung_ergebnis,
        sperre=o.sperre, sperre_text=o.sperre_text, sperre_quelle=o.sperre_quelle, mail_unzustellbar=o.mail_unzustellbar,
        klaerfaelle=[dto.KlaerfallOut.model_validate(k, from_attributes=True) for k in klaerfaelle],
        mails=[mail_out(m) for m in mails],
        installation_status=o.installation_status, warum=warum, gleicher_kontakt=gleich,
    )


def mail_out(m) -> dto.MailOut:
    return dto.MailOut(id=m.id, art=m.art, empfaenger=m.empfaenger, betreff=m.betreff, text=m.text, status=m.status,
                       grund=m.grund, erstellt_am=m.erstellt_am, faellig_am=m.faellig_am, gesendet_am=m.gesendet_am,
                       quelle=m.quelle, hat_ics=bool(m.anhang_ics), hat_html=bool(m.html),
                       anhaenge=[a["name"] for a in m.anhaenge or []])


@router.get("/ressourcen", response_model=list[dto.RessourceOut])
async def ressourcen(s: AsyncSession = Depends(get_session)) -> list[dto.RessourceOut]:
    return [dto.RessourceOut(id=r.id, art=r.art, name=r.name, email=r.email, kalender_verbunden=bool(r.m365_kalender), m365_kalender=r.m365_kalender, mobil=r.mobil,
                             arbeitstage=r.arbeitstage, beginn_minute=r.beginn_minute,
                             stunden_je_tag=r.stunden_je_tag, aktiv=r.aktiv, zeitplan=r.zeitplan, arbeitszeit=arbeitszeit_text(r))
            for r in await repo.ressourcen(s)]


class _KalenderFilter:
    """The same filters for the view and both exports, so a download is exactly what is on screen."""
    def __init__(self, von: date, bis: date, art: Literal["erkundung", "installation"] | None = None,
                 ressource_id: uuid.UUID | None = None, q: str | None = None, plz: list[str] | None = Query(None),
                 status: list[str] | None = Query(None), projekt_id: uuid.UUID | None = None):
        if bis < von or (bis - von).days > kalender_mod.MAX_TAGE:
            raise HTTPException(422, f"Zeitraum: von ≤ bis, höchstens {kalender_mod.MAX_TAGE} Tage")
        self.von, self.bis, self.art = von, bis, art
        self.kw = {"ressource_id": ressource_id, "q": q, "plz": plz, "status": status, "projekt_id": projekt_id}

    async def lesen(self, s: AsyncSession) -> dict:
        werte = await einstellungen(s)
        arten = [self.art] if self.art else ["erkundung", "installation"]
        teile = [await kalender_mod.ansicht(s, werte, self.von, self.bis, a, **self.kw) for a in arten]
        if len(teile) == 1:
            return teile[0]
        return {**teile[0], "art": None, "tage": [], "personen": [p for t in teile for p in t["personen"]],
                "eintraege": sorted([x for t in teile for x in t["eintraege"]], key=lambda x: x["beginnt"]),
                "zaehler": {k: sum(t["zaehler"].get(k, 0) for t in teile) for t in teile for k in t["zaehler"]}}


@router.get("/kalender")
async def kalender(f: _KalenderFilter = Depends(), s: AsyncSession = Depends(get_session)):
    return await f.lesen(s)


@router.get("/kalender.csv")
async def kalender_csv(f: _KalenderFilter = Depends(), s: AsyncSession = Depends(get_session)):
    return Response(kalender_mod.als_csv(await f.lesen(s)), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="kalender-{f.von}-bis-{f.bis}.csv"'})


@router.get("/kalender.ics")
async def kalender_ics(f: _KalenderFilter = Depends(), s: AsyncSession = Depends(get_session)):
    return Response(kalender_mod.als_ics(await f.lesen(s)), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="kalender-{f.von}-bis-{f.bis}.ics"'})


@router.get("/buchungen/{bid}/termin.ics")
async def buchung_ics(bid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    from app.vorgang import aushang
    werte = await einstellungen(s)
    return Response(await aushang.termin_ics(s, bid, werte), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="termin.ics"'})


@router.get("/buchungen/{bid}/info-blatt")
async def buchung_info_blatt(bid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    from app.vorgang import aushang
    werte = await einstellungen(s)
    return Response(await aushang.info_blatt(s, bid, werte), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="info-blatt.pdf"'})
