"""The two pages anyone with a link can open: the owner's booking page and the Erkunder's day page.

The token is the only credential: 256 random bits, stored as a hash. The pages show what the holder needs
and nothing more — the booking page shows the address, never the contact's name or other objects.
"""

from __future__ import annotations

import uuid
from collections import OrderedDict
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.vorgang import BefundIn, KeinZugangIn, SlotOut, _ctx, _slot
from app.db.models import Buchung, Erkundung, Kontakt, Objekt, Ressource
from app.db.session import get_session, transaktion
from app.domain.aufwand import faustformel, vorlaeufig
from app.vorgang import aktionen, leiter
from app.vorgang import installation as inst
from app.vorgang.basis import Abgelehnt, referenz
from app.vorgang.planung import _strasse, belegungen, frist_fuer, slots_fuer

router = APIRouter(prefix="/api/public")


# --- Buchungsseite -----------------------------------------------------------------------------------
class TerminOut(BaseModel):
    beginnt: datetime
    endet: datetime
    status: str  # vorgeschlagen | bestaetigt
    reserviert_bis: datetime | None
    text: str | None = None  # installation: „Dienstag, 16. März 2027, 09:00–14:00 Uhr“ or several days


class Tag(BaseModel):
    tag: date
    slots: list[SlotOut]
    in_der_naehe: bool = False  # the Erkunder is already in this street or postcode that day (R51)


class BuchungsSeite(BaseModel):
    adresse: str
    we: int
    referenz: str
    zustand: str  # offen | vorgeschlagen | bestaetigt | erledigt | pausiert | geschlossen | frist_vorbei
    satz: str
    termin: TerminOut | None
    tage: list[Tag]
    absender: str
    telefon: str | None
    dauer_minuten: int
    art: str = "erkundung"  # erkundung | installation
    zugang_noetig: bool = False  # installation through the flats: access must be confirmed (Optimierung §15)
    # legal footer (audit 06 wave 4): the sender's address, imprint and privacy pages
    anschrift: str | None = None
    impressum_url: str | None = None
    datenschutz_url: str | None = None


def _rechtliches(a: dict) -> dict:
    return {"anschrift": a.get("anschrift") or None, "impressum_url": a.get("impressum_url") or None,
            "datenschutz_url": a.get("datenschutz_url") or None}


class WahlIn(BaseModel):
    beginnt: datetime
    ressource_id: uuid.UUID
    endet: datetime | None = None  # installation: tells a half day from the whole day
    zugang: bool = False


class BestaetigenIn(BaseModel):
    zugang: bool = False


class RueckrufIn(BaseModel):
    nachricht: str | None = Field(None, max_length=1000)


async def _seite(s: AsyncSession, token: str) -> BuchungsSeite:
    werte, t = await _ctx(s)
    tz = ZoneInfo(werte["zeitzone"])
    link = await aktionen.link_aufloesen(s, token, t)
    o = await s.get(Objekt, link.objekt_id)
    if link.art == inst.ART:
        return await _seite_installation(s, o, werte, t)
    buchungen = (await s.execute(select(Buchung).where(
        Buchung.objekt_id == o.id, Buchung.art == "erkundung", Buchung.status.in_(("vorgeschlagen", "bestaetigt")))
        .order_by(Buchung.beginnt))).scalars().all()
    bestaetigt = next((b for b in buchungen if b.status == "bestaetigt"), None)
    vorschlag = next((b for b in buchungen if b.status == "vorgeschlagen" and b.beginnt > t
                      and (b.reserviert_bis is None or b.reserviert_bis > t)), None)
    a = werte["absender"]
    absender = a.get("firma") or a.get("absendername") or "Ihr Glasfaser-Team"
    termin, tage = None, []
    if o.erkundung_status in ("erkundet", "nicht_noetig"):
        zustand, satz = "erledigt", "Die technische Auskundung für dieses Haus ist erledigt. Vielen Dank!"
    elif o.sperre and bestaetigt:
        zustand, satz = "bestaetigt", "Ihr Termin ist bestätigt."
        termin = TerminOut(beginnt=bestaetigt.beginnt, endet=bestaetigt.endet, status="bestaetigt", reserviert_bis=None)
    elif o.sperre:
        zustand, satz = "pausiert", "Ein Termin ist zurzeit nicht buchbar. Wir melden uns bei Ihnen."
    elif o.vorgang_status in aktionen.ABGESCHLOSSEN:
        zustand, satz = "geschlossen", "Für dieses Haus ist zurzeit kein Termin nötig."
    else:
        if bestaetigt:
            zustand, satz = "bestaetigt", "Ihr Termin ist bestätigt."
            termin = TerminOut(beginnt=bestaetigt.beginnt, endet=bestaetigt.endet, status="bestaetigt", reserviert_bis=None)
        elif vorschlag:
            zustand, satz = "vorgeschlagen", "Wir haben einen Termin für Sie reserviert. Passt er?"
            termin = TerminOut(beginnt=vorschlag.beginnt, endet=vorschlag.endet, status="vorgeschlagen",
                               reserviert_bis=vorschlag.reserviert_bis)
        else:
            zustand, satz = "offen", "Bitte wählen Sie einen Termin."
        eigene = {b.id for b in buchungen}
        frei = await slots_fuer(s, o, werte, t, ohne_buchung=eigene)
        gruppen: OrderedDict[date, list] = OrderedDict()
        gesehen = set()
        for x in frei:
            # the owner chooses a time, not a person: one entry per start time
            key = x.beginnt
            if key in gesehen:
                continue
            gesehen.add(key)
            gruppen.setdefault(x.beginnt.astimezone(tz).date(), []).append(_slot(x))
        # R51: days where an Erkunder is already nearby first (within the route-planning window), then by date
        naehe: set[date] = set()
        if gruppen:
            erster = min(gruppen)
            beleg = await belegungen(s, datetime.combine(erster, datetime.min.time(), tz),
                                     datetime.combine(max(gruppen) + timedelta(days=1), datetime.min.time(), tz))
            strasse = _strasse(o.strasse)
            for b in beleg:
                d = b.beginnt.astimezone(tz).date()
                if d in gruppen and d <= erster + timedelta(days=werte["wegeplanung_tage"]) and (b.plz == o.plz or b.strasse == strasse) \
                        and any(x.ressource_id == b.ressource_id for x in gruppen[d]):
                    naehe.add(d)
        tage = [Tag(tag=d, slots=v, in_der_naehe=d in naehe) for d, v in gruppen.items()]
        tage.sort(key=lambda x: (not x.in_der_naehe, x.tag))
        if not tage and (frist := await frist_fuer(s, o.projekt_id)) is not None and frist < t.astimezone(tz).date():
            zustand = "frist_vorbei" if zustand == "offen" else zustand
            satz = "Für dieses Gebiet vergeben wir online keine Termine mehr. Bitte rufen Sie uns an oder erbitten Sie einen Rückruf."
    return BuchungsSeite(adresse=f"{o.strasse}, {o.plz} {o.ort}", we=o.we, referenz=referenz(o.id), zustand=zustand,
                         satz=satz, termin=termin, tage=tage, absender=absender, telefon=a.get("kontakt_telefon") or None, **_rechtliches(a),
                         dauer_minuten=werte["terminart"]["erkundung"]["dauer_minuten"])


def _option_text(k, tz: ZoneInfo) -> str:
    if len(k.tage) > 1:
        e = k.endet.astimezone(tz)
        return f"{len(k.tage)} Arbeitstage, bis {e:%d.%m.}"
    return {0: "Vormittag", 1: "Nachmittag"}.get(k.halb, "ganzer Tag")


async def _seite_installation(s: AsyncSession, o: Objekt, werte: dict, t: datetime) -> BuchungsSeite:
    """The same page for the installation date: half days, a whole day or several days, and the access check."""
    tz = ZoneInfo(werte["zeitzone"])
    a = werte["absender"]
    absender = a.get("firma") or a.get("absendername") or "Ihr Glasfaser-Team"
    buchungen = (await s.execute(select(Buchung).where(
        Buchung.objekt_id == o.id, Buchung.art == inst.ART, Buchung.status.in_(("vorgeschlagen", "bestaetigt")))
        .order_by(Buchung.beginnt))).scalars().all()
    bestaetigt = next((b for b in buchungen if b.status == "bestaetigt"), None)
    vorschlag = next((b for b in buchungen if b.status == "vorgeschlagen" and b.beginnt > t
                      and (b.reserviert_bis is None or b.reserviert_bis > t)), None)
    _, e = await inst.schaetzung(s, o, werte)
    termin, tage = None, []
    if o.installation_status == "erledigt":
        zustand, satz = "erledigt", "Die Glasfaser-Installation in diesem Haus ist erledigt. Vielen Dank!"
    elif o.sperre and bestaetigt:
        zustand, satz = "bestaetigt", "Ihr Termin ist bestätigt."
        termin = TerminOut(beginnt=bestaetigt.beginnt, endet=bestaetigt.endet, status="bestaetigt", reserviert_bis=None,
                           text=inst._text(bestaetigt, tz))
    elif o.sperre:
        zustand, satz = "pausiert", "Ein Termin ist zurzeit nicht buchbar. Wir melden uns bei Ihnen."
    elif o.vorgang_status in aktionen.ABGESCHLOSSEN or o.installation_status == "gesperrt":
        zustand, satz = "geschlossen", "Für dieses Haus ist zurzeit kein Termin nötig."
    else:
        b = bestaetigt or vorschlag
        if bestaetigt:
            zustand, satz = "bestaetigt", "Ihr Termin ist bestätigt."
        elif vorschlag:
            zustand, satz = "vorgeschlagen", "Wir haben einen Termin für Sie reserviert. Passt er?"
        else:
            zustand, satz = "offen", "Bitte wählen Sie einen Termin."
        if b:
            termin = TerminOut(beginnt=b.beginnt, endet=b.endet, status=b.status, reserviert_bis=b.reserviert_bis,
                               text=inst._text(b, tz))
        gruppen: OrderedDict[date, list] = OrderedDict()
        gesehen = set()
        for k in await inst.kandidaten_fuer(s, o, werte, t, ohne={x.id for x in buchungen}):
            if (k.beginnt, k.endet) in gesehen:  # the owner chooses a time, not a Trupp
                continue
            gesehen.add((k.beginnt, k.endet))
            gruppen.setdefault(k.tage[0], []).append(SlotOut(ressource_id=k.ressource_id, ressource="", beginnt=k.beginnt,
                                                             endet=k.endet, grund=_option_text(k, tz)))
        tage = [Tag(tag=d, slots=v) for d, v in gruppen.items()]
    return BuchungsSeite(adresse=f"{o.strasse}, {o.plz} {o.ort}", we=o.we, referenz=referenz(o.id), zustand=zustand, satz=satz,
                         termin=termin, tage=tage, absender=absender, telefon=a.get("kontakt_telefon") or None, **_rechtliches(a), dauer_minuten=0,
                         art=inst.ART, zugang_noetig=inst.zugang_noetig(e))


def _tag_und_halb(beginnt: datetime, endet: datetime | None, werte: dict) -> tuple[date, int | None]:
    tz = ZoneInfo(werte["zeitzone"])
    b = beginnt.astimezone(tz)
    if endet is None:
        return b.date(), None
    e = endet.astimezone(tz)
    span = (b.hour * 60 + b.minute, e.hour * 60 + e.minute)
    halbtage = inst.regeln(werte).halbtage
    return b.date(), (halbtage.index(span) if e.date() == b.date() and span in halbtage else None)


@router.get("/buchung/{token}", response_model=BuchungsSeite)
async def buchungsseite(token: str, s: AsyncSession = Depends(get_session)):
    return await _seite(s, token)


@router.post("/buchung/{token}/bestaetigen", response_model=BuchungsSeite)
async def bestaetigen(token: str, body: BestaetigenIn | None = None, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        link = await aktionen.link_aufloesen(s, token, t)
        if link.art == inst.ART:
            await inst.buchen(s, link.objekt_id, werte, t, "kunde", zugang=bool(body and body.zugang))
        else:
            await aktionen.buchen(s, link.objekt_id, werte, t, "kunde")
    return await _seite(s, token)


@router.post("/buchung/{token}/waehlen", response_model=BuchungsSeite)
async def waehlen(token: str, body: WahlIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        link = await aktionen.link_aufloesen(s, token, t)
        if link.art == inst.ART:
            tag, halb = _tag_und_halb(body.beginnt, body.endet, werte)
            await inst.buchen(s, link.objekt_id, werte, t, "kunde", tag=tag, halb=halb, ressource_id=body.ressource_id,
                              zugang=body.zugang)
        else:
            await aktionen.buchen(s, link.objekt_id, werte, t, "kunde", beginnt=body.beginnt, ressource_id=body.ressource_id)
    return await _seite(s, token)


@router.post("/buchung/{token}/absagen", response_model=BuchungsSeite)
async def absagen(token: str, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        link = await aktionen.link_aufloesen(s, token, t)
        if link.art == inst.ART:
            await inst.absagen(s, link.objekt_id, werte, t, "kunde", grund="kunde")
        else:
            await aktionen.absagen(s, link.objekt_id, werte, t, "kunde", grund="kunde")
    return await _seite(s, token)


@router.post("/buchung/{token}/rueckruf", status_code=204)
async def rueckruf(token: str, body: RueckrufIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        link = await aktionen.link_aufloesen(s, token, t)
        if link.art == inst.ART:
            await inst.rueckruf(s, link.objekt_id, werte, t, body.nachricht)
        else:
            await aktionen.rueckruf(s, link.objekt_id, werte, t, body.nachricht)


# --- Erkunder-Tagesseite -------------------------------------------------------------------------------
class TagTermin(BaseModel):
    objekt_id: uuid.UUID
    buchung_status: str
    beginnt: datetime
    endet: datetime
    adresse: str
    plz_ort: str
    we: int
    referenz: str
    kontakt: str | None
    telefon: str | None
    hinweis: str | None
    ergebnis: str  # offen | erfasst | kein_zugang
    aufwand_vorschlag: float
    aufwand_quelle: str


class TagesSeite(BaseModel):
    erkunder: str
    tag: date
    gueltig_bis: datetime
    termine: list[TagTermin]


async def _tag(s: AsyncSession, token: str) -> tuple[TagesSeite, set[uuid.UUID]]:
    werte, t = await _ctx(s)
    tz = ZoneInfo(werte["zeitzone"])
    link = await leiter.tageslink_aufloesen(s, token, t)
    r = await s.get(Ressource, link.ressource_id)
    out = []
    for b in await leiter.tageslink_termine(s, link, tz):
        o = await s.get(Objekt, b.objekt_id)
        k = (await s.execute(select(Kontakt).where(Kontakt.objekt_id == o.id, Kontakt.rolle == "haupt"))).scalar_one_or_none()
        e = (await s.execute(select(Erkundung).where(Erkundung.objekt_id == o.id).order_by(Erkundung.erfasst_am.desc()))).scalars().first()
        schaetzung = vorlaeufig(o.we, werte["aufwand"])
        if e and e.leitungsweg and e.we_bestaetigt is not None:
            schaetzung = faustformel(e.we_bestaetigt, e.leitungsweg, werte["aufwand"])
        out.append(TagTermin(
            objekt_id=o.id, buchung_status=b.status, beginnt=b.beginnt, endet=b.endet, adresse=o.strasse,
            plz_ort=f"{o.plz} {o.ort}", we=o.we, referenz=referenz(o.id), kontakt=(k.name or k.firma) if k else None,
            telefon=k.telefon if k else None, hinweis=o.status_grund,
            ergebnis="erfasst" if o.erkundung_ergebnis == "erfasst" else ("kein_zugang" if o.erkundung_ergebnis == "kein_zugang" else "offen"),
            aufwand_vorschlag=schaetzung.stunden, aufwand_quelle=schaetzung.quelle))
    return TagesSeite(erkunder=r.name, tag=link.tag, gueltig_bis=link.gueltig_bis, termine=out), {x.objekt_id for x in out}


@router.get("/tag/{token}", response_model=TagesSeite)
async def tagesseite(token: str, s: AsyncSession = Depends(get_session)):
    return (await _tag(s, token))[0]


@router.post("/tag/{token}/erkundung/{objekt_id}", response_model=TagesSeite)
async def tag_erkundung(token: str, objekt_id: uuid.UUID, body: BefundIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        seite, ids = await _tag(s, token)
        if objekt_id not in ids:
            raise Abgelehnt("nicht_ihr_termin", "Dieses Objekt steht nicht auf Ihrem Tagesplan.", 403)
        werte, t = await _ctx(s)
        await aktionen.erkundung_erfassen(s, objekt_id, body.befund(), werte, t, seite.erkunder, "tageslink")
    return (await _tag(s, token))[0]


@router.post("/tag/{token}/kein-zugang/{objekt_id}", response_model=TagesSeite)
async def tag_kein_zugang(token: str, objekt_id: uuid.UUID, body: KeinZugangIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        seite, ids = await _tag(s, token)
        if objekt_id not in ids:
            raise Abgelehnt("nicht_ihr_termin", "Dieses Objekt steht nicht auf Ihrem Tagesplan.", 403)
        werte, t = await _ctx(s)
        await aktionen.kein_zugang(s, objekt_id, werte, t, seite.erkunder, "tageslink", body.grund, body.art)
    return (await _tag(s, token))[0]



@router.get("/kontakt")
async def kontakt(s: AsyncSession = Depends(get_session)):
    """Who to call, for pages a stranger may land on (an old Cockpit link). Only the sender's public details."""
    w, _ = await _ctx(s)
    a = w["absender"]
    return {k: a.get(k) or None for k in ("firma", "kontakt_telefon", "kontakt_email", "impressum_url", "datenschutz_url")}
