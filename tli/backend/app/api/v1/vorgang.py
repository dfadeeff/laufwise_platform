"""HTTP for the office actions. Each request is one transaction; the domain decides (app/vorgang).

The actor is the signed-in person (app/auth/zugang.py, ADR-0003).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Objekt, Postausgang, Ressource, Tageslink
from app.db.session import get_session, transaktion
from app.schemas import api as dto
from app.vorgang import aktionen, leiter, umstellung
from app.vorgang.basis import Abgelehnt, einstellungen, jetzt, referenz
from app.vorgang.planung import slots_fuer
from app.auth.zugang import akteur, akteur_email, nur_admin

router = APIRouter(prefix="/api/v1")


class SlotOut(BaseModel):
    ressource_id: uuid.UUID
    ressource: str
    beginnt: datetime
    endet: datetime
    grund: str = ""


class VorschauOut(BaseModel):
    moeglich: bool
    satz: str
    empfaenger: str | None
    vorschlag: SlotOut | None
    bisher: str | None
    hinweise: list[str]
    bestaetigung: str | None
    version: int


class Version(BaseModel):
    version: int


class VorschlagIn(Version):
    bestaetigt: bool = False
    nicht_wahrgenommen: bool = False


class TerminIn(Version):
    beginnt: datetime
    ressource_id: uuid.UUID


class AbsageIn(Version):
    grund: str = Field("buero", max_length=200)
    mail: bool = True


class BefundIn(Version):
    leitungsweg: str
    geschosse: int
    we_bestaetigt: int
    aufwand_stunden: float | None = None  # empty: the server's suggestion
    zugang_keller: bool = False
    zugang_treppenhaus: bool = False
    zugang_wohnung: bool = False
    eigentuemer_art: str = "unbekannt"
    notiz: str | None = None

    def befund(self) -> aktionen.Befund:
        return aktionen.Befund(**self.model_dump(exclude={"version"}))


class KeinZugangIn(BaseModel):
    art: str = Field("kein_zugang", pattern="^(kein_zugang|niemand_angetroffen)$")
    grund: str = Field("", max_length=500)


class StundenIn(Version):
    aufwand_stunden: float


class SperreIn(Version):
    grund: str = Field(max_length=500)


class AdresseIn(Version):
    adresse: str = Field(max_length=320)


def _slot(x) -> SlotOut:
    return SlotOut(ressource_id=x.ressource_id, ressource=x.ressource_name, beginnt=x.beginnt, endet=x.endet, grund=x.grund)


async def _ctx(s: AsyncSession):
    werte = await einstellungen(s)
    return werte, jetzt(werte)


@router.get("/objekte/{objekt_id}/vorschlag", response_model=VorschauOut)
async def vorschau(objekt_id: uuid.UUID, nicht_wahrgenommen: bool = False, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    v = await aktionen.vorschau(s, objekt_id, werte, t, nicht_wahrgenommen)  # reads only; never committed
    return VorschauOut(moeglich=v.moeglich, satz=v.satz, empfaenger=v.empfaenger,
                       vorschlag=_slot(v.vorschlag) if v.vorschlag else None, bisher=v.bisher,
                       hinweise=v.hinweise or [], bestaetigung=v.bestaetigung, version=v.version)


@router.post("/objekte/{objekt_id}/vorschlag", response_model=Version)
async def vorschlag_senden(objekt_id: uuid.UUID, body: VorschlagIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.vorschlag_senden(s, objekt_id, werte, t, akteur(), erwartet=body.version, bestaetigt=body.bestaetigt,
                                        nicht_wahrgenommen=body.nicht_wahrgenommen)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.get("/objekte/{objekt_id}/slots", response_model=list[SlotOut])
async def slots(objekt_id: uuid.UUID, von: date, bis: date, ressource_id: uuid.UUID | None = None,
                s: AsyncSession = Depends(get_session)):
    if bis < von or (bis - von).days > 42:
        raise Abgelehnt("zeitraum", "Zeitraum: von ≤ bis, höchstens 42 Tage.", 422)
    werte, t = await _ctx(s)
    o = await s.get(Objekt, objekt_id)
    if o is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Objekt gibt es nicht.", 404)
    from app.db.models import Buchung

    eigene = set((await s.execute(select(Buchung.id).where(Buchung.objekt_id == o.id, Buchung.art == "erkundung",
                                                           Buchung.status.in_(("vorgeschlagen", "bestaetigt", "konflikt"))))).scalars())
    return [_slot(x) for x in await slots_fuer(s, o, werte, t, von=von, bis=bis, ohne_buchung=eigene, nur_erkunder=ressource_id)]


@router.post("/objekte/{objekt_id}/termin", response_model=Version)
async def termin_setzen(objekt_id: uuid.UUID, body: TerminIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.buchen(s, objekt_id, werte, t, akteur(), beginnt=body.beginnt, ressource_id=body.ressource_id,
                              erwartet=body.version, quelle="buero")
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.post("/objekte/{objekt_id}/absagen", response_model=Version)
async def absagen(objekt_id: uuid.UUID, body: AbsageIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.absagen(s, objekt_id, werte, t, akteur(), grund=body.grund, erwartet=body.version, mail=body.mail)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.post("/objekte/{objekt_id}/erkundung", response_model=Version)
async def erkundung(objekt_id: uuid.UUID, body: BefundIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.erkundung_erfassen(s, objekt_id, body.befund(), werte, t, akteur(), "buero", body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.post("/objekte/{objekt_id}/kein-zugang", response_model=Version)
async def kein_zugang(objekt_id: uuid.UUID, body: KeinZugangIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.kein_zugang(s, objekt_id, werte, t, akteur(), "buero", body.grund, body.art)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.post("/objekte/{objekt_id}/ohne-erkundung", response_model=Version, dependencies=[Depends(nur_admin)])
async def ohne_erkundung(objekt_id: uuid.UUID, body: StundenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.ohne_erkundung(s, objekt_id, body.aufwand_stunden, werte, t, akteur(), body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.post("/objekte/{objekt_id}/erkundung-noetig", response_model=Version)
async def erkundung_noetig(objekt_id: uuid.UUID, body: Version, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.erkundung_wieder_noetig(s, objekt_id, werte, t, akteur(), body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.post("/objekte/{objekt_id}/sperre", response_model=Version)
async def sperren(objekt_id: uuid.UUID, body: SperreIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.sperren(s, objekt_id, body.grund, werte, t, akteur(), body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.post("/objekte/{objekt_id}/entsperren", response_model=Version, dependencies=[Depends(nur_admin)])
async def entsperren(objekt_id: uuid.UUID, body: Version, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.entsperren(s, objekt_id, werte, t, akteur(), body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


@router.put("/objekte/{objekt_id}/mail-adresse", response_model=Version)
async def mail_adresse(objekt_id: uuid.UUID, body: AdresseIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.mail_adresse_aendern(s, objekt_id, body.adresse, werte, t, akteur(), body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


# --- Postausgang ------------------------------------------------------------------------------------
class PostausgangZeile(dto.MailOut):
    objekt_id: uuid.UUID | None
    adresse: str | None
    referenz: str | None


class PostausgangSeite(BaseModel):
    gesamt: int
    zaehler: dict[str, int]
    items: list[PostausgangZeile]


@router.get("/postausgang", response_model=PostausgangSeite)
async def postausgang(status: list[str] | None = Query(None), art: str | None = None, quelle: str | None = None,
                      limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                      s: AsyncSession = Depends(get_session)):
    from app.api.v1.routes import mail_out

    q = select(Postausgang, Objekt.strasse, Objekt.ort).outerjoin(Objekt, Objekt.id == Postausgang.objekt_id)
    zq = select(Postausgang.status, func.count()).group_by(Postausgang.status)
    if art:
        q, zq = q.where(Postausgang.art == art), zq.where(Postausgang.art == art)
    if quelle:
        q, zq = q.where(Postausgang.quelle == quelle), zq.where(Postausgang.quelle == quelle)
    zaehler = dict((await s.execute(zq)).all())
    if status:
        q = q.where(Postausgang.status.in_(status))
    gesamt = (await s.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    rows = (await s.execute(q.order_by(Postausgang.erstellt_am.desc()).limit(limit).offset(offset))).all()
    return PostausgangSeite(gesamt=gesamt, zaehler=zaehler, items=[
        PostausgangZeile(**mail_out(m).model_dump(), objekt_id=m.objekt_id, adresse=f"{st}, {ort}" if st else None,
                         referenz=referenz(m.objekt_id) if m.objekt_id else None)
        for m, st, ort in rows])


# --- Tageslinks -------------------------------------------------------------------------------------
class TageslinkOut(BaseModel):
    id: uuid.UUID
    tag: date
    gueltig_ab: datetime
    gueltig_bis: datetime
    gesperrt_am: datetime | None
    gesendet_am: datetime | None
    aenderungen: int = 0
    aktiv: bool
    termine: int
    link: str | None = None  # only right after issuing; never stored


class TageslinkIn(BaseModel):
    tag: date
    ersetzen: bool = False


@router.get("/erkunder/{rid}/tageslinks", response_model=list[TageslinkOut])
async def tageslinks(rid: uuid.UUID, tag: date | None = None, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    tz = ZoneInfo(werte["zeitzone"])
    q = select(Tageslink).where(Tageslink.ressource_id == rid).order_by(Tageslink.tag.desc(), Tageslink.gueltig_ab.desc()).limit(60)
    if tag:
        q = q.where(Tageslink.tag == tag)
    out = []
    for x in (await s.execute(q)).scalars():
        out.append(TageslinkOut(id=x.id, tag=x.tag, gueltig_ab=x.gueltig_ab, gueltig_bis=x.gueltig_bis, gesperrt_am=x.gesperrt_am,
                                gesendet_am=x.gesendet_am, aenderungen=x.aenderungen or 0, aktiv=x.gesperrt_am is None and x.gueltig_bis > t,
                                termine=len(await leiter.tageslink_termine(s, x, tz))))
    return out


@router.post("/erkunder/{rid}/tageslinks", response_model=TageslinkOut)
async def tageslink_ausstellen(rid: uuid.UUID, body: TageslinkIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        x, token = await leiter.tageslink_ausstellen(s, rid, body.tag, werte, t, akteur(), body.ersetzen)
        termine = len(await leiter.tageslink_termine(s, x, ZoneInfo(werte["zeitzone"])))
        return TageslinkOut(id=x.id, tag=x.tag, gueltig_ab=x.gueltig_ab, gueltig_bis=x.gueltig_bis, gesperrt_am=None,
                            gesendet_am=None, aktiv=True, termine=termine,
                            link=f"{werte['oeffentliche_url'].rstrip('/')}/t/{token}")


@router.post("/tageslinks/{tid}/sperren", status_code=204)
async def tageslink_sperren(tid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await leiter.tageslink_sperren(s, tid, t, akteur())


@router.get("/erkunder", response_model=list[dto.RessourceOut])
async def erkunder_liste(s: AsyncSession = Depends(get_session)):
    rows = (await s.execute(select(Ressource).where(Ressource.art == "erkunder").order_by(Ressource.name))).scalars()
    return [dto.RessourceOut(id=r.id, art=r.art, name=r.name, email=r.email, kalender_verbunden=bool(r.m365_kalender),
                             arbeitstage=r.arbeitstage, beginn_minute=r.beginn_minute, stunden_je_tag=r.stunden_je_tag,
                             aktiv=r.aktiv) for r in rows]


# --- Terminplan -------------------------------------------------------------------------------------
class PlanZeileOut(BaseModel):
    objekt_id: uuid.UUID
    adresse: str
    we: int
    empfaenger: str
    beginnt: datetime
    erkunder: str
    grund: str


class EntwurfOut(BaseModel):
    projekt: str
    kandidaten: int
    geplant: int
    mails: int
    anrufliste: int
    uebersprungen: list[dict]
    je_tag: dict[str, int]
    empfaenger_spitze: list[dict]
    erste_mail: datetime
    frist: date | None
    plan_hash: str
    gebuendelt: bool
    hinweise: list[str]
    plan: list[PlanZeileOut]


class EntwurfIn(BaseModel):
    projekt_id: uuid.UUID
    import_lauf_id: uuid.UUID | None = None  # only the objects this import run brought in (Erkundung)
    max_objekte: int = Field(500, ge=1, le=500)
    art: Literal["erkundung", "installation"] = "erkundung"


def _plan_modul(art: str):
    from app.vorgang import terminplan, terminplan_installation
    return terminplan_installation if art == "installation" else terminplan


class FreigabeIn(EntwurfIn):
    plan_hash: str


def _entwurf_out(e, art: str = "erkundung") -> EntwurfOut:
    UEBERSPRUNGEN = _plan_modul(art).UEBERSPRUNGEN
    return EntwurfOut(
        projekt=e.projekt, kandidaten=e.kandidaten, geplant=len(e.plan), mails=e.mails, anrufliste=len(e.anrufliste),
        uebersprungen=[{"grund": g, "anzahl": n, "satz": UEBERSPRUNGEN.get(g, g)} for g, n in e.uebersprungen.most_common()],
        je_tag={d.isoformat(): n for d, n in e.je_tag.items()},
        empfaenger_spitze=[{"empfaenger": m, "objekte": n} for m, n in e.empfaenger_spitze],
        erste_mail=e.erste_mail, frist=e.frist, plan_hash=e.plan_hash, gebuendelt=e.gebuendelt, hinweise=e.hinweise,
        plan=[PlanZeileOut(objekt_id=z.objekt_id, adresse=z.adresse, we=z.we, empfaenger=z.empfaenger, beginnt=z.slot.beginnt,
                           erkunder=z.slot.ressource_name, grund=z.slot.grund) for z in e.plan])


@router.post("/terminplan/entwurf", response_model=EntwurfOut)
async def terminplan_entwurf(body: EntwurfIn, s: AsyncSession = Depends(get_session)):
    werte, t = await _ctx(s)
    m = _plan_modul(body.art)
    extra = {"import_lauf_id": body.import_lauf_id} if body.art == "erkundung" else {}
    return _entwurf_out(await m.entwurf(s, body.projekt_id, werte, t, max_objekte=min(body.max_objekte, m.MAX_JE_LAUF), **extra), body.art)


@router.post("/terminplan/freigeben", dependencies=[Depends(nur_admin)])
async def terminplan_freigeben(body: FreigabeIn, s: AsyncSession = Depends(get_session)):
    m = _plan_modul(body.art)
    async with transaktion(s):
        werte, t = await _ctx(s)
        extra = {"import_lauf_id": body.import_lauf_id} if body.art == "erkundung" else {}
        r = await m.freigeben(s, body.projekt_id, werte, t, akteur(), plan_hash=body.plan_hash, max_objekte=min(body.max_objekte, m.MAX_JE_LAUF), **extra)
        return {"lauf": r.lauf, "angelegt": r.angelegt, "mails": r.mails, "anrufliste": r.anrufliste, "fehler": r.fehler}


@router.get("/terminplan/laeufe")
async def terminplan_laeufe(s: AsyncSession = Depends(get_session)):
    from app.vorgang import terminplan

    return await terminplan.laeufe(s)


class StornoIn(BaseModel):
    erwartet: int


@router.post("/terminplan/laeufe/{lauf}/vorschlaege-stornieren", dependencies=[Depends(nur_admin)])
async def terminplan_stornieren(lauf: str, body: StornoIn, s: AsyncSession = Depends(get_session)):
    from app.vorgang import terminplan

    async with transaktion(s):
        werte, t = await _ctx(s)
        return await terminplan.vorschlaege_stornieren(s, lauf, body.erwartet, werte, t, akteur())


@router.post("/terminplan/laeufe/{lauf}/stoppen", dependencies=[Depends(nur_admin)])
async def terminplan_stoppen(lauf: str, s: AsyncSession = Depends(get_session)):
    from app.vorgang import terminplan

    async with transaktion(s):
        werte, t = await _ctx(s)
        return await terminplan.stoppen(s, lauf, werte, t, akteur())


class DauerlaufIn(BaseModel):
    projekt_id: uuid.UUID
    an: bool
    art: Literal["erkundung", "installation"] = "erkundung"
    max_je_tag: int = Field(50, ge=1, le=500)
    horizont_tage: int = Field(21, ge=7, le=90)


@router.get("/terminplan/dauerlauf")
async def dauerlauf_lesen(art: Literal["erkundung", "installation"] = "erkundung", s: AsyncSession = Depends(get_session)):
    from app.vorgang import terminplan

    werte, _ = await _ctx(s)
    out = {}
    for pid, d in (werte.get(_dauer_schluessel(art)) or {}).items():
        prefix = f"{'inst-dauer' if art == 'installation' else 'dauer'}-{pid[:8]}-"
        out[pid] = {**d, "gueltig": await terminplan.freigabe_gueltig(s, d), "statistik": await terminplan.dauerlauf_statistik(s, prefix)}
    return out


def _dauer_schluessel(art: str) -> str:
    return "terminplan_nachschub_installation" if art == "installation" else "terminplan_nachschub"


@router.put("/terminplan/dauerlauf", dependencies=[Depends(nur_admin)])
async def dauerlauf_setzen(body: DauerlaufIn, s: AsyncSession = Depends(get_session)):
    """Switch „Terminplan laufend fortsetzen“ for one project. Each switch is logged with who approved it."""
    import json

    from app.db.models import Einstellungen
    from app.vorgang.basis import protokolliere

    async with transaktion(s):
        werte, t = await _ctx(s)
        row = await s.get(Einstellungen, 1, with_for_update=True)
        neu = json.loads(json.dumps(row.werte if row else {}))
        laeufe = neu.setdefault(_dauer_schluessel(body.art), {})
        key = str(body.projekt_id)
        vorher = laeufe.get(key)
        if body.an:
            laeufe[key] = {"max_je_tag": body.max_je_tag, "horizont_tage": body.horizont_tage, "freigegeben_von": akteur(),
                           "freigegeben_email": akteur_email(),
                           "seit": t.isoformat(), "letzter_lauf": (vorher or {}).get("letzter_lauf")}
        else:
            laeufe.pop(key, None)
        if row is None:
            s.add(Einstellungen(id=1, werte=neu, version=1))
        else:
            row.werte, row.version = neu, row.version + 1
        def kurz(d):  # the record's before/after are text
            return f"an · höchstens {d['max_je_tag']} je Tag · {d['horizont_tage']} Tage" if d else "aus"
        await protokolliere(s, t, "dauerlauf_geschaltet", akteur(), None, kurz(vorher), kurz(laeufe.get(key)), projekt_id=key,
                            terminart=body.art, einstellung=laeufe.get(key))
        return laeufe


class FristIn(BaseModel):
    frist: date | None


@router.put("/projekte/{projekt_id}/frist", dependencies=[Depends(nur_admin)])
async def frist_setzen(projekt_id: uuid.UUID, body: FristIn, s: AsyncSession = Depends(get_session)):
    from app.db.models import Projekt
    from app.vorgang.basis import protokolliere

    async with transaktion(s):
        _, t = await _ctx(s)
        p = await s.get(Projekt, projekt_id, with_for_update=True)
        if p is None:
            raise Abgelehnt("nicht_gefunden", "Dieses Gebiet gibt es nicht.", 404)
        vorher, p.frist = p.frist, body.frist
        await protokolliere(s, t, "frist_gesetzt", akteur(), None, str(vorher) if vorher else None,
                            str(body.frist) if body.frist else None, projekt=p.name)
        return {"frist": p.frist}


# --- Doppelbuchung, Abwesenheit -----------------------------------------------------------------------
class KonfliktIn(Version):
    buchung_id: uuid.UUID
    entscheidung: str = Field(pattern="^(behalten|absagen)$")


@router.post("/objekte/{objekt_id}/konflikt", response_model=Version)
async def konflikt(objekt_id: uuid.UUID, body: KonfliktIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        await aktionen.konflikt_loesen(s, objekt_id, body.buchung_id, body.entscheidung, werte, t, akteur(), body.version)
        return Version(version=(await s.get(Objekt, objekt_id)).version)


class AbwesenheitIn(BaseModel):
    von: date
    bis: date
    grund: str = Field("", max_length=200)


class AbwesenheitOut(BaseModel):
    id: uuid.UUID
    von: date
    bis: date
    grund: str | None


@router.get("/erkunder/{rid}/abwesenheiten", response_model=list[AbwesenheitOut])
async def abwesenheiten(rid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    from app.db.models import Abwesenheit

    rows = (await s.execute(select(Abwesenheit).where(Abwesenheit.ressource_id == rid).order_by(Abwesenheit.von.desc()))).scalars()
    return [AbwesenheitOut(id=a.id, von=a.von, bis=a.bis, grund=a.grund) for a in rows]


@router.post("/erkunder/{rid}/abwesenheiten/vorschau")
async def abwesenheit_vorschau(rid: uuid.UUID, body: AbwesenheitIn, s: AsyncSession = Depends(get_session)):
    werte, _ = await _ctx(s)
    f = await aktionen.abwesenheit_folgen(s, rid, body.von, body.bis, werte)
    return {"vorschlaege": len(f.vorschlaege), "bestaetigte": len(f.bestaetigte)}


@router.post("/erkunder/{rid}/abwesenheiten")
async def abwesenheit_anlegen(rid: uuid.UUID, body: AbwesenheitIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        f = await aktionen.abwesenheit_anlegen(s, rid, body.von, body.bis, body.grund.strip(), werte, t, akteur())
        return {"vorschlaege_ersetzt": len(f.vorschlaege), "termine_zu_klaeren": len(f.bestaetigte)}


# ------------------------------------------------------------------ cutover from Cockpit (audit 06 #1) ---

class UmstellungIn(BaseModel):
    stand: str


@router.get("/umstellung/altlinks", dependencies=[Depends(nur_admin)])
async def altlinks_folgen(s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    return await umstellung.folgen(s, t)


@router.post("/umstellung/altlinks", dependencies=[Depends(nur_admin)])
async def altlinks_senden(body: UmstellungIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        return await umstellung.senden(s, werte, t, akteur(), body.stand)
