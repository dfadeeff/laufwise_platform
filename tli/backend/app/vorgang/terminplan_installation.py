"""Terminplan for the installation (audit 06 #10, spec 03 S9): the same shape as the survey plan — a draft that
writes nothing, a release that only goes through for the plan the admin saw, and the continuous run.

Each object goes through the single-object action `installation.vorschlag_senden`, so every rule of one proposal
(WE rule, half days, Trupp windows, Outlook busy times, access check) holds for the plan without a second copy.
The draft runs exactly that inside a savepoint and rolls it back: the dates it shows are the dates the release
books. Objects without a free Trupp are skipped, not mailed: a mass mail without a date helps nobody.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Einstellungen, Klaerfall, Leiter, Objekt, Projekt, Vorlage
from app.vorgang import aktionen, installation, projekte
from app.vorgang.basis import Abgelehnt, protokolliere
from app.vorgang.leiter import naechstes_sendefenster
from app.vorgang.mails import empfaenger
from app.vorgang.planung import _strasse
from app.vorgang.zustand import aktualisiere_lage

ART = "installation"
MAX_JE_LAUF = 200
SCHLUESSEL = "terminplan_nachschub_installation"

UEBERSPRUNGEN = {
    "leiter_laeuft_bereits": "Hat schon einen Installationsvorschlag – die Erinnerungen laufen.",
    "klaerfall_offen": "Ein Klärfall ist offen; erst klären.",
    "kontakt_gesperrt": "Kontakt gesperrt.",
    "kontakt_ist_keine_mailadresse": "Keine (zustellbare) Mail-Adresse – kommt auf die Anrufliste.",
    "kein_freier_trupp": "Im Planungszeitraum ist kein Trupp frei.",
    "nicht_moeglich": "Ein Vorschlag ist gerade nicht möglich (siehe Objekt).",
    "max_erreicht": "Obergrenze des Laufs erreicht – kommt beim nächsten Lauf dran.",
    "projekt_ruht": "Das Projekt ist abgeschlossen oder archiviert.",
}


@dataclass
class Zeile:
    objekt_id: uuid.UUID
    adresse: str
    we: int
    empfaenger: str
    slot: installation.Kandidat  # beginnt, ressource_name, grund — what the survey plan's PlanZeile.slot offers


@dataclass
class Entwurf:
    projekt: str
    kandidaten: int
    plan: list[Zeile]
    uebersprungen: Counter
    anrufliste: list[uuid.UUID]
    mails: int
    je_tag: dict[date, int]
    erste_mail: datetime
    plan_hash: str
    hinweise: list[str]
    fehler: list[str]
    frist: None = None
    gebuendelt: bool = False
    empfaenger_spitze: tuple = ()


def _mit_horizont(werte: dict, horizont_tage: int | None) -> dict:
    if not horizont_tage:
        return werte
    t = werte["installation_tag"]
    return {**werte, "installation_tag": {**t, "horizont_tage": min(t["horizont_tage"], horizont_tage)}}


async def _auswahl(s: AsyncSession, projekt_id: uuid.UUID, max_objekte: int):
    p = await s.get(Projekt, projekt_id)
    if p is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Projekt gibt es nicht.", 404)
    ids = list((await s.execute(select(Projekt.id).where(or_(Projekt.id == projekt_id, Projekt.haupt_id == projekt_id)))).scalars())
    os_ = (await s.execute(select(Objekt).where(
        Objekt.projekt_id.in_(ids), Objekt.installation_status.in_(("offen", "in_terminierung")),
        Objekt.vorgang_status.notin_(tuple(aktionen.ABGESCHLOSSEN))))).scalars().all()
    mit_klaerfall = set((await s.execute(select(Klaerfall.objekt_id).where(Klaerfall.offen.is_(True)))).scalars())
    ruhend = await projekte.ruhende_projekte(s)
    weg: Counter = Counter()
    kandidaten, anrufliste = [], []
    for o in sorted(os_, key=lambda o: (o.plz, _strasse(o.strasse), o.strasse, str(o.id))):  # Wegeplanung: street by street
        if o.projekt_id in ruhend:
            weg["projekt_ruht"] += 1
        elif o.installation_status == "in_terminierung":
            weg["leiter_laeuft_bereits"] += 1
        elif o.sperre:
            weg["kontakt_gesperrt"] += 1
        elif o.id in mit_klaerfall:
            weg["klaerfall_offen"] += 1
        else:
            email, _ = await empfaenger(s, o.id)
            if not email or o.mail_unzustellbar:
                if len(anrufliste) < max_objekte:
                    weg["kontakt_ist_keine_mailadresse"] += 1
                    anrufliste.append(o.id)
                else:
                    weg["max_erreicht"] += 1
            else:
                kandidaten.append((o, email.strip().lower()))
    return p, kandidaten, anrufliste, weg


async def _durchlauf(s: AsyncSession, projekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str,
                     max_objekte: int, lauf: str | None) -> Entwurf:
    """Propose to each candidate in turn, for real. The draft calls this inside a savepoint it rolls back."""
    p, kandidaten, anrufliste, weg = await _auswahl(s, projekt_id, max_objekte)
    plan: list[Zeile] = []
    fehler: list[str] = []
    for o, email in kandidaten:
        if len(plan) >= max_objekte:
            weg["max_erreicht"] += 1
            continue
        v = await installation.vorschau(s, o.id, werte, jetzt)
        if not v.moeglich:
            weg["nicht_moeglich"] += 1
            continue
        if v.vorschlag is None:
            weg["kein_freier_trupp"] += 1
            continue
        try:
            await installation.vorschlag_senden(s, o.id, werte, jetzt, akteur, erwartet=None)
        except Abgelehnt as x:
            fehler.append(f"{o.strasse}: {x}")
            continue
        if lauf:
            (await s.get(Leiter, (o.id, ART))).lauf = lauf
        plan.append(Zeile(o.id, f"{o.strasse}, {o.plz} {o.ort}", o.we, email, v.vorschlag))
    tz = ZoneInfo(werte["zeitzone"])
    je_tag: dict[date, int] = defaultdict(int)
    for z in plan:
        je_tag[z.slot.beginnt.astimezone(tz).date()] += 1
    version = await s.get(Einstellungen, 1)
    roh = json.dumps([[str(z.objekt_id), z.slot.beginnt.isoformat(), str(z.slot.ressource_id)] for z in plan]
                     + [version.version if version else 0, sorted(map(str, anrufliste))])
    hinweise = []
    v = await s.get(Vorlage, "erstanschreiben")
    if v is None or not v.freigegeben:
        hinweise.append("Die Vorlage „Erstanschreiben Installation“ ist nicht freigegeben: die Mails würden blockiert. Erst freigeben.")
    ta = werte["terminart"][ART]
    erste = naechstes_sendefenster(jetzt + timedelta(minutes=ta.get("erste_stufe_minuten") or 0), werte)
    return Entwurf(p.name, len(kandidaten), plan, weg, anrufliste, len(plan), dict(sorted(je_tag.items())), erste,
                   hashlib.sha256(roh.encode()).hexdigest()[:16], hinweise, fehler)


async def entwurf(s: AsyncSession, projekt_id: uuid.UUID, werte: dict, jetzt: datetime, *, max_objekte: int = MAX_JE_LAUF,
                  horizont_tage: int | None = None) -> Entwurf:
    """Writes nothing: the whole run happens inside a savepoint that is rolled back."""
    sp = await s.begin_nested()
    try:
        return await _durchlauf(s, projekt_id, _mit_horizont(werte, horizont_tage), jetzt, "Entwurf", max_objekte, None)
    finally:
        await sp.rollback()  # SQLAlchemy expires what changed inside it: nothing from the dry run looks real afterwards


@dataclass
class Ergebnis:
    lauf: str
    angelegt: int
    mails: int
    anrufliste: int
    fehler: list[str]


async def freigeben(s: AsyncSession, projekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *, plan_hash: str,
                    max_objekte: int = MAX_JE_LAUF, horizont_tage: int | None = None, lauf: str | None = None,
                    protokollart: str = "terminplan_freigegeben") -> Ergebnis:
    """Runs the plan for real; if it is not the plan the admin saw, raises and the caller's transaction rolls back."""
    await s.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"terminplan:{ART}:{projekt_id}"})
    lauf = lauf or f"inst-{uuid.uuid4().hex[:8]}"
    sp = await s.begin_nested()  # a refused release leaves nothing behind, whoever owns the outer transaction
    e = await _durchlauf(s, projekt_id, _mit_horizont(werte, horizont_tage), jetzt, akteur, max_objekte, lauf)
    if e.plan_hash != plan_hash or not (e.plan or e.anrufliste):
        await sp.rollback()
        if e.plan_hash != plan_hash:
            raise Abgelehnt("veraltet", "Seit dem Entwurf hat sich etwas geändert – bitte den Terminplan neu ansehen.")
        raise Abgelehnt("leer", "Der Entwurf schlägt für kein Objekt einen Termin vor.")
    await sp.commit()
    offen = set((await s.execute(select(Klaerfall.objekt_id).where(
        Klaerfall.objekt_id.in_(e.anrufliste), Klaerfall.offen.is_(True), Klaerfall.grund == "kein_mailkontakt"))).scalars())
    for oid in e.anrufliste:
        if oid not in offen:
            await aktionen.klaerfall(s, oid, "kein_mailkontakt", "Keine Mail-Adresse – bitte anrufen und einen Installationstermin vereinbaren.",
                                     jetzt, lauf=lauf)
            await protokolliere(s, jetzt, "anrufliste_kein_mailkontakt", akteur, oid, lauf=lauf)
    await protokolliere(s, jetzt, protokollart, akteur, None, terminart=ART, lauf=lauf, projekt_id=projekt_id,
                        angelegt=len(e.plan), mails=e.mails, anrufliste=len(e.anrufliste), plan_hash=plan_hash,
                        uebersprungen=dict(e.uebersprungen))
    await s.flush()
    await aktualisiere_lage(s, e.anrufliste, jetzt, werte["erstkontakt_ab_we"], akteur)
    return Ergebnis(lauf, len(e.plan), e.mails, len(e.anrufliste), e.fehler)


async def dauerlauf_tick(sm, werte: dict, jetzt: datetime) -> dict:
    """Weekdays from 08:00, once per day and project: the next N released objects (R47–R50), settings key
    `terminplan_nachschub_installation = {projekt_id: {max_je_tag, horizont_tage, freigegeben_von, seit, letzter_lauf}}`."""
    lokal = jetzt.astimezone(ZoneInfo(werte["zeitzone"]))
    out: dict = {}
    if lokal.isoweekday() > 5 or lokal.hour < 8:
        return out
    for pid, d in (werte.get(SCHLUESSEL) or {}).items():
        if d.get("letzter_lauf") == lokal.date().isoformat():
            continue
        async with sm() as s, s.begin():
            try:
                from app.vorgang.terminplan import freigabe_gueltig
                if not await freigabe_gueltig(s, d):
                    raise Abgelehnt("freigabe_ungueltig", "Wer das Fortsetzen freigegeben hat, ist kein Admin mehr.")
                e = await entwurf(s, uuid.UUID(pid), werte, jetzt, max_objekte=d["max_je_tag"], horizont_tage=d["horizont_tage"])
                if e.plan or e.anrufliste:
                    r = await freigeben(s, uuid.UUID(pid), werte, jetzt, f"Dauerlauf (freigegeben von {d['freigegeben_von']})",
                                        plan_hash=e.plan_hash, max_objekte=d["max_je_tag"], horizont_tage=d["horizont_tage"],
                                        lauf=f"inst-dauer-{pid[:8]}-{lokal:%Y%m%d}", protokollart="terminplan_fortgesetzt")
                    out[pid] = r.angelegt
                else:
                    out[pid] = 0
            except Abgelehnt as ex:
                out[pid] = ex.code
        async with sm() as s, s.begin():  # marked even after a refusal: once a day, not once a minute
            row = await s.get(Einstellungen, 1, with_for_update=True)
            if row is not None:
                neu = json.loads(json.dumps(row.werte))
                eintrag = neu.setdefault(SCHLUESSEL, {}).get(pid)
                if eintrag is not None:
                    eintrag["letzter_lauf"] = lokal.date().isoformat()
                    row.werte = neu
    return out
