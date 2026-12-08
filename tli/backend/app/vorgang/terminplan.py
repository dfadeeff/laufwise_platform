"""Terminplan: first contact for a whole project, as a dry run first and then released (docs/paritaet/03 S9, R27–R56).

`entwurf` writes nothing. It picks the candidates, gives each one a slot (one after the other, so two objects
never get the same slot and a street is visited on one day), and explains every object it skips.
`freigeben` recomputes the plan inside the transaction and refuses if it differs from the one the user saw
(`plan_hash`), so nobody approves one plan and sends another. Objects of the same contact get one mail
(Sammelmail, each object with its own link); objects without an address go to the Anrufliste.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Einstellungen, Klaerfall, Kontakt, Leiter, Objekt, Postausgang, PostausgangObjekt, Projekt, Vorlage
from app.planung.slots import Belegung, Slot, bester_vorschlag, freie_slots, werktage_spaeter
from app.vorgang import aktionen, projekte
from app.vorgang.basis import Abgelehnt, protokolliere, termin_text
from app.vorgang.leiter import naechstes_sendefenster
from app.vorgang.mails import RAUS, MailObjekt, einreihen
from app.vorgang.planung import _strasse, belegungen, erkunder, erster_tag, feiertage, frist_fuer, mit_outlook
from app.vorgang.zustand import aktualisiere_lage

MAX_JE_LAUF = 500

UEBERSPRUNGEN = {
    "vorgang_laeuft_bereits": "Es läuft bereits ein Vorgang.",
    "leiter_laeuft_bereits": "Wurde schon angeschrieben – die Erinnerungen laufen oder sind beendet.",
    "klaerfall_offen": "Ein Klärfall ist offen; erst klären.",
    "kontakt_gesperrt": "Kontakt gesperrt.",
    "weniger_we_als_erstkontakt_ab_we": "Weniger Wohneinheiten als „Erstkontakt ab WE“.",
    "kontakt_ist_keine_mailadresse": "Keine (zustellbare) Mail-Adresse – kommt auf die Anrufliste.",
    "kein_erkunder_eingeteilt": "Für dieses Teilgebiet ist kein Erkunder eingeteilt (Team → Einsatzfenster).",
    "kein_freier_slot": "Die eingeteilten Erkunder haben keinen freien Termin mehr.",
    "terminfenster_vergangen": "„Terminiert bis“ ist vorbei.",
    "max_erreicht": "Obergrenze des Laufs erreicht – kommt beim nächsten Lauf dran.",
    "projekt_ruht": "Das Projekt ist abgeschlossen oder archiviert.",
}


@dataclass
class PlanZeile:
    objekt_id: uuid.UUID
    adresse: str
    we: int
    empfaenger: str
    slot: Slot


@dataclass
class Entwurf:
    projekt: str
    kandidaten: int
    plan: list[PlanZeile]
    uebersprungen: Counter
    anrufliste: list[uuid.UUID]
    mails: int
    je_tag: dict[date, int]
    empfaenger_spitze: list[tuple[str, int]]
    erste_mail: datetime
    frist: date | None
    plan_hash: str
    gebuendelt: bool
    hinweise: list[str] = field(default_factory=list)


async def projekt_ids(s: AsyncSession, projekt_id: uuid.UUID) -> list[uuid.UUID]:
    kinder = (await s.execute(select(Projekt.id).where(Projekt.haupt_id == projekt_id))).scalars().all()
    return [projekt_id, *kinder]


async def _buendeln(s: AsyncSession, art: str) -> bool:
    """A Sammelmail needs {{objektliste}} in the template; otherwise every object gets its own mail."""
    v = await s.get(Vorlage, art)
    return bool(v and "{{objektliste}}" in v.text)


async def entwurf(s: AsyncSession, projekt_id: uuid.UUID, werte: dict, jetzt: datetime, *, max_objekte: int = MAX_JE_LAUF,
                  horizont_tage: int | None = None, import_lauf_id: uuid.UUID | None = None) -> Entwurf:
    p = await s.get(Projekt, projekt_id)
    if p is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Gebiet gibt es nicht.", 404)
    tz = ZoneInfo(werte["zeitzone"])
    ta = werte["terminart"]["erkundung"]
    ids = await projekt_ids(s, projekt_id)
    rows = (await s.execute(
        select(Objekt, Kontakt.email).outerjoin(Kontakt, (Kontakt.objekt_id == Objekt.id) & (Kontakt.rolle == "haupt"))
        .where(Objekt.projekt_id.in_(ids), Objekt.erkundung_status.notin_(("erkundet", "nicht_noetig")),
               Objekt.vorgang_status.notin_(tuple(aktionen.ABGESCHLOSSEN)),
               *([Objekt.import_lauf_id == import_lauf_id] if import_lauf_id else []))
    )).all()
    mit_leiter = set((await s.execute(select(Leiter.objekt_id).where(Leiter.art == "erkundung"))).scalars())
    mit_mail = set((await s.execute(select(PostausgangObjekt.objekt_id).join(Postausgang).where(
        Postausgang.status.in_((*RAUS, "wartet", "zurueckgestellt"))))).scalars())
    mit_klaerfall = set((await s.execute(select(Klaerfall.objekt_id).where(Klaerfall.offen.is_(True)))).scalars())

    ruhend = await projekte.ruhende_projekte(s)
    uebersprungen: Counter = Counter()
    kandidaten, anrufliste = [], []
    for o, email in rows:
        if o.projekt_id in ruhend:
            uebersprungen["projekt_ruht"] += 1
        elif o.erkundung_status != "offen":
            uebersprungen["vorgang_laeuft_bereits"] += 1
        elif o.sperre:
            uebersprungen["kontakt_gesperrt"] += 1
        elif o.we < werte["erstkontakt_ab_we"]:
            uebersprungen["weniger_we_als_erstkontakt_ab_we"] += 1
        elif o.id in mit_klaerfall:
            uebersprungen["klaerfall_offen"] += 1
        elif o.id in mit_leiter or o.id in mit_mail:
            uebersprungen["leiter_laeuft_bereits"] += 1
        elif not email or o.mail_unzustellbar:
            # also capped per run: a list of thousands of calls on one day helps nobody
            if len(anrufliste) < max_objekte:
                uebersprungen["kontakt_ist_keine_mailadresse"] += 1
                anrufliste.append(o.id)
            else:
                uebersprungen["max_erreicht"] += 1
        else:
            kandidaten.append((o, email.strip().lower()))
    # Wegeplanung: by area and street, so neighbours land on the same day (R34)
    kandidaten.sort(key=lambda x: (x[0].plz, _strasse(x[0].strasse), x[0].strasse))

    ft = await feiertage(s)
    heute = jetzt.astimezone(tz).date()
    von = werktage_spaeter(erster_tag(jetzt, werte, tz, True), werte["fruehester_termin_werktage"], ft)
    bis = heute + timedelta(days=horizont_tage or werte["buchungsseite_horizont_tage"])
    frist = await frist_fuer(s, projekt_id)
    if frist is not None:
        bis = min(bis, frist)
    leute = await erkunder(s)
    belegt = await belegungen(s, datetime.combine(von, datetime.min.time(), tz),
                              datetime.combine(bis + timedelta(days=1), datetime.min.time(), tz))
    leute, belegt = await mit_outlook(s, werte, jetzt, leute, belegt)
    eingeteilt = {pid for e in leute for f in e.fenster for pid in f.projekt_ids}
    plan: list[PlanZeile] = []
    for o, email in kandidaten:
        if len(plan) >= max_objekte:
            uebersprungen["max_erreicht"] += 1
            continue
        if bis < von:
            uebersprungen["terminfenster_vergangen"] += 1
            continue
        if o.projekt_id not in eingeteilt:
            uebersprungen["kein_erkunder_eingeteilt"] += 1
            continue
        frei = freie_slots(leute, o.projekt_id, von, bis, dauer=ta["dauer_minuten"], puffer=ta.get("puffer_minuten") or 0,
                           belegt=belegt, feiertage=ft, tz=tz, nicht_vor=jetzt)
        slot = bester_vorschlag(frei, belegt, o.plz, _strasse(o.strasse), werte["wegeplanung_tage"])
        if slot is None:
            uebersprungen["kein_freier_slot"] += 1
            continue
        belegt.append(Belegung(slot.ressource_id, slot.beginnt, slot.endet, o.plz, _strasse(o.strasse)))
        plan.append(PlanZeile(o.id, f"{o.strasse}, {o.plz} {o.ort}", o.we, email, slot))

    gebuendelt = await _buendeln(s, "erkundung_anfrage")
    je_empfaenger = Counter(z.empfaenger for z in plan)
    mails = len(je_empfaenger) if gebuendelt else len(plan)
    je_tag: dict[date, int] = defaultdict(int)
    for z in plan:
        je_tag[z.slot.beginnt.astimezone(tz).date()] += 1
    version = (await s.get(Einstellungen, 1))
    roh = json.dumps([[str(z.objekt_id), z.slot.beginnt.isoformat(), str(z.slot.ressource_id)] for z in plan]
                     + [version.version if version else 0, str(frist), sorted(map(str, anrufliste))])
    hinweise = []
    if not gebuendelt and len(je_empfaenger) < len(plan):
        hinweise.append("Die Vorlage „Anfrage Erkundung“ hat keine {{objektliste}}: Kontakte mit mehreren Objekten "
                        "bekommen je Objekt eine eigene Mail.")
    v = await s.get(Vorlage, "erkundung_anfrage")
    if v is None or not v.freigegeben:
        hinweise.append("Die Vorlage „Anfrage Erkundung“ ist nicht freigegeben: die Mails würden blockiert. Erst freigeben.")
    return Entwurf(
        projekt=p.name, kandidaten=len(kandidaten), plan=plan, uebersprungen=uebersprungen, anrufliste=anrufliste,
        mails=mails, je_tag=dict(sorted(je_tag.items())), empfaenger_spitze=[x for x in je_empfaenger.most_common(5) if x[1] > 1],
        erste_mail=naechstes_sendefenster(jetzt + timedelta(minutes=ta.get("erste_stufe_minuten") or 0), werte), frist=frist,
        plan_hash=hashlib.sha256(roh.encode()).hexdigest()[:16], gebuendelt=gebuendelt, hinweise=hinweise)


@dataclass
class Ergebnis:
    lauf: str
    angelegt: int
    mails: int
    anrufliste: int
    fehler: list[str]


async def freigeben(s: AsyncSession, projekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *, plan_hash: str,
                    max_objekte: int = MAX_JE_LAUF, horizont_tage: int | None = None, lauf: str | None = None,
                    import_lauf_id: uuid.UUID | None = None, protokollart: str = "terminplan_freigegeben") -> Ergebnis:
    # one Terminplan per project at a time; a second click waits and then finds the plan changed
    await s.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"terminplan:{projekt_id}"})
    e = await entwurf(s, projekt_id, werte, jetzt, max_objekte=max_objekte, horizont_tage=horizont_tage, import_lauf_id=import_lauf_id)
    if e.plan_hash != plan_hash:
        raise Abgelehnt("veraltet", "Seit dem Entwurf hat sich etwas geändert – bitte den Terminplan neu ansehen.")
    if not e.plan and not e.anrufliste:
        raise Abgelehnt("leer", "Der Entwurf schlägt für kein Objekt einen Termin vor.")
    lauf = lauf or f"plan-{uuid.uuid4().hex[:8]}"
    ta = werte["terminart"]["erkundung"]
    tz = ZoneInfo(werte["zeitzone"])
    fehler: list[str] = []
    je_empfaenger: dict[str, list[MailObjekt]] = defaultdict(list)
    fristen: dict[str, datetime] = {}
    beruehrt: list[uuid.UUID] = []
    for z in e.plan:
        o = await aktionen.sperre_objekt(s, z.objekt_id)
        try:
            b = await aktionen._buchung_anlegen(s, o.id, z.slot, "vorgeschlagen",
                                                jetzt + timedelta(days=ta["antwortfrist_tage"]) if ta["antwortfrist_tage"] else None)
        except Abgelehnt:
            fehler.append(f"{z.adresse}: Termin war inzwischen vergeben.")
            continue
        token, gueltig_bis = await aktionen._neuer_link(s, o.id, jetzt, ta["link_gueltig_tage"])
        o.erkundung_status, o.erkundung_ergebnis, o.version = "in_terminierung", "offen", o.version + 1
        l = await aktionen._leiter_setzen(s, o.id, jetzt, ta["stufen_abstand_tage"], neue_runde=False)
        l.lauf = lauf
        link, bestaetigen = aktionen.links(werte, token)
        je_empfaenger[z.empfaenger].append(MailObjekt(o, link, termin_text(b.beginnt, b.endet, tz), bestaetigen))
        frist_o = aktionen.antwort_bis(gueltig_bis, b)
        fristen[z.empfaenger] = min(fristen.get(z.empfaenger, frist_o), frist_o)
        await protokolliere(s, jetzt, "erkundung_angefragt", akteur, o.id, "offen", "in_terminierung", buchung_id=b.id,
                            lauf=lauf, link_gueltig_bis=gueltig_bis, grund=z.slot.grund)
        beruehrt.append(o.id)
    await s.flush()
    mails = 0
    faellig = jetzt + timedelta(minutes=ta.get("erste_stufe_minuten") or 0)
    for empfaenger, liste in je_empfaenger.items():
        gruppen = [liste] if e.gebuendelt else [[m] for m in liste]
        for g in gruppen:
            await einreihen(s, "erkundung_anfrage", g, werte, jetzt, frist=fristen[empfaenger], faellig_am=faellig,
                            schluessel=f"erkundung_anfrage:{lauf}:{g[0].objekt.id}")
            mails += 1
    # no address: the Anrufliste, once (Cockpit: anrufliste_kein_mailkontakt)
    offen = set((await s.execute(select(Klaerfall.objekt_id).where(
        Klaerfall.objekt_id.in_(e.anrufliste), Klaerfall.offen.is_(True), Klaerfall.grund == "kein_mailkontakt"))).scalars())
    for oid in e.anrufliste:
        if oid not in offen:
            await aktionen.klaerfall(s, oid, "kein_mailkontakt", "Keine Mail-Adresse – bitte anrufen und einen Termin vereinbaren.", jetzt, lauf=lauf)
            await protokolliere(s, jetzt, "anrufliste_kein_mailkontakt", akteur, oid, lauf=lauf)
            beruehrt.append(oid)
    await protokolliere(s, jetzt, protokollart, akteur, None, lauf=lauf, projekt_id=projekt_id, import_lauf_id=import_lauf_id,
                        angelegt=len(e.plan) - len(fehler), mails=mails, anrufliste=len(e.anrufliste), plan_hash=plan_hash,
                        uebersprungen=dict(e.uebersprungen))
    await s.flush()
    await aktualisiere_lage(s, beruehrt, jetzt, werte["erstkontakt_ab_we"], akteur)
    return Ergebnis(lauf, len(e.plan) - len(fehler), mails, len(e.anrufliste), fehler)


# --- Läufe: stoppen, offene Vorschläge stornieren (audit 06 #23) ----------------------------------------------
TERMINART = {"erkundung": "Erkundung", "installation": "Installation"}


async def laeufe(s: AsyncSession) -> list[dict]:
    """Every run with a readable head („Erkundung · Projekt Duisburg · Freigabe vom 18.11.2026“), how many objects
    still run, and for a stopped run what is left: open proposals and mails that were already out."""
    from app.db.models import Buchung, Protokoll
    from app.vorgang.mails import RAUS

    rows = (await s.execute(select(Leiter.lauf, Leiter.art, Leiter.objekt_id, Leiter.beendet, Leiter.aktualisiert_am)
                            .where(Leiter.lauf.is_not(None)))).all()
    if not rows:
        return []
    freigaben = {}
    for p in (await s.execute(select(Protokoll).where(Protokoll.art.in_(("terminplan_freigegeben", "terminplan_fortgesetzt"))))).scalars():
        if (p.details or {}).get("lauf"):
            freigaben[p.details["lauf"]] = p
    objekte = {o.id: o for o in (await s.execute(select(Objekt).where(Objekt.id.in_({r.objekt_id for r in rows})))).scalars()}
    projekte = {p.id: p.name for p in (await s.execute(select(Projekt))).scalars()}
    gruppen: dict[str, list] = {}
    for r in rows:
        gruppen.setdefault(r.lauf, []).append(r)
    out = []
    for lauf, rs in gruppen.items():
        art = rs[0].art
        ids = [r.objekt_id for r in rs]
        gestoppt = [r for r in rs if r.beendet == "gestoppt"]
        f = freigaben.get(lauf)
        namen = sorted({projekte.get(objekte[i].projekt_id, "?") for i in ids if i in objekte})
        if lauf.startswith("einzeln-") and ids[0] in objekte:
            titel = f"Einzelner Vorschlag · {TERMINART.get(art, art)} · {objekte[ids[0]].strasse}"
        else:
            titel = (f"{TERMINART.get(art, art)} · Projekt {', '.join(namen)}"
                     + (f" · {'Laufend fortgesetzt' if lauf.startswith('dauer-') else 'Freigabe'} vom {f.zeit:%d.%m.%Y}" if f else ""))
        offen = (await s.execute(select(func.count()).select_from(Buchung).where(
            Buchung.objekt_id.in_([r.objekt_id for r in gestoppt]), Buchung.art == art, Buchung.status == "vorgeschlagen"))).scalar_one() \
            if gestoppt else 0
        draussen = (await s.execute(select(func.count(func.distinct(Postausgang.id))).select_from(Postausgang).join(PostausgangObjekt).where(
            PostausgangObjekt.objekt_id.in_(ids), Postausgang.art.like(f"{art}%"), Postausgang.status.in_(RAUS)))).scalar_one()
        out.append({"lauf": lauf, "nr": lauf[-6:], "terminart": art, "titel": titel, "objekte": len(ids),
                    "aktiv": sum(r.beendet is None for r in rs), "seit": min(r.aktualisiert_am for r in rs),
                    "freigegeben_von": f.akteur if f else None, "gestoppt": len(gestoppt),
                    "gestoppt_am": max(r.aktualisiert_am for r in gestoppt) if gestoppt else None,
                    "offene_vorschlaege": offen, "mails_draussen": draussen})
    return sorted(out, key=lambda x: x["seit"], reverse=True)


async def _dauerlauf_beenden(s: AsyncSession, art: str, projekt_ids: set, jetzt: datetime, akteur: str) -> list[str]:
    """Stopping a run ends „laufend fortsetzen“ for its projects — otherwise the next morning would start them again."""
    import json

    from app.db.models import Einstellungen
    schluessel = "terminplan_nachschub_installation" if art == "installation" else "terminplan_nachschub"
    row = await s.get(Einstellungen, 1, with_for_update=True)
    werte = json.loads(json.dumps(row.werte if row else {}))
    laufend = werte.get(schluessel) or {}
    weg = [pid for pid in laufend if uuid.UUID(pid) in projekt_ids]
    if not weg:
        return []
    for pid in weg:
        laufend.pop(pid)
        await protokolliere(s, jetzt, "dauerlauf_geschaltet", akteur, None, "an", "aus (Terminplan gestoppt)", projekt_id=pid, terminart=art)
    werte[schluessel] = laufend
    row.werte, row.version = werte, row.version + 1
    namen = {p.id: p.name for p in (await s.execute(select(Projekt).where(Projekt.id.in_([uuid.UUID(p) for p in weg])))).scalars()}
    return sorted(namen.values())


async def stoppen(s: AsyncSession, lauf: str, werte: dict, jetzt: datetime, akteur: str) -> dict:
    """No further requests or reminders for the run (R53). Mails already out stay out; proposals stay valid."""
    rows = (await s.execute(select(Leiter.objekt_id, Leiter.art).where(Leiter.lauf == lauf, Leiter.beendet.is_(None))
                            .with_for_update())).all()
    ids = [r.objekt_id for r in rows]
    if not ids:
        raise Abgelehnt("nichts_zu_stoppen", "Dieser Lauf hat keine laufenden Erinnerungen mehr.")
    await s.execute(update(Leiter).where(Leiter.lauf == lauf, Leiter.beendet.is_(None))
                    .values(beendet="gestoppt", naechste_faellig=None, aktualisiert_am=jetzt))
    angehalten = 0
    for oid in ids:
        r = await s.execute(update(Postausgang).where(
            Postausgang.id.in_(select(PostausgangObjekt.postausgang_id).where(PostausgangObjekt.objekt_id == oid)),
            Postausgang.status.in_(("wartet", "zurueckgestellt"))).values(status="ueberholt", grund="Terminplan gestoppt."))
        angehalten += r.rowcount or 0
    beendet = []
    if not lauf.startswith("einzeln-"):
        pids = set((await s.execute(select(Objekt.projekt_id).where(Objekt.id.in_(ids)))).scalars())
        beendet = await _dauerlauf_beenden(s, rows[0].art, pids, jetzt, akteur)
    await protokolliere(s, jetzt, "terminplan_gestoppt", akteur, None, lauf=lauf, objekte=len(ids), mails_angehalten=angehalten,
                        dauerlauf_beendet=beendet)
    await s.flush()
    await aktualisiere_lage(s, ids, jetzt, werte["erstkontakt_ab_we"], akteur)
    return {"gestoppt": len(ids), "mails_angehalten": angehalten, "dauerlauf_beendet": beendet}


async def vorschlaege_stornieren(s: AsyncSession, lauf: str, erwartet: int, werte: dict, jetzt: datetime, akteur: str) -> dict:
    """The open proposals of a stopped run: slots free again, their links dead, no mail. An object that never had a
    mail out goes back to „offen“ and can join a new plan. `erwartet` guards against a change since the list was read."""
    from app.db.models import Buchung, Buchungslink
    from app.vorgang.mails import RAUS

    rows = (await s.execute(select(Leiter).where(Leiter.lauf == lauf))).scalars().all()
    if not rows:
        raise Abgelehnt("nicht_gefunden", "Diesen Terminplan gibt es nicht.", 404)
    gestoppt = [r for r in rows if r.beendet == "gestoppt"]
    if not gestoppt:
        raise Abgelehnt("lauf_nicht_gestoppt", "Erst den Terminplan stoppen, dann die offenen Vorschläge stornieren.")
    art = rows[0].art
    ids = [r.objekt_id for r in gestoppt]
    vorschlaege = (await s.execute(select(Buchung).where(Buchung.objekt_id.in_(ids), Buchung.art == art,
                                                         Buchung.status == "vorgeschlagen").with_for_update())).scalars().all()
    if len(vorschlaege) != erwartet:
        raise Abgelehnt("vorschlaege_geaendert", f"Inzwischen sind es {len(vorschlaege)} offene Vorschläge. Bitte neu laden.")
    zurueck = 0
    for oid in sorted({b.objekt_id for b in vorschlaege}, key=str):
        o = await s.get(Objekt, oid, with_for_update=True)
        for b in [b for b in vorschlaege if b.objekt_id == oid]:
            b.status, b.abgesagt_grund, b.version = "abgesagt", "terminplan_storniert", b.version + 1
        await s.execute(update(Buchungslink).where(Buchungslink.objekt_id == oid, Buchungslink.art == art,
                                                   Buchungslink.entwertet_am.is_(None)).values(entwertet_am=jetzt))
        draussen = (await s.execute(select(Postausgang.id).join(PostausgangObjekt).where(
            PostausgangObjekt.objekt_id == oid, Postausgang.status.in_(RAUS)).limit(1))).first()
        status_feld = "installation_status" if art == "installation" else "erkundung_status"
        if not draussen and getattr(o, status_feld) == "in_terminierung":
            setattr(o, status_feld, "offen")
            o.version += 1
            zurueck += 1
    await protokolliere(s, jetzt, "terminplan_vorschlaege_storniert", akteur, None, lauf=lauf, storniert=len(vorschlaege),
                        zurueck_auf_neu=zurueck)
    await s.flush()
    await aktualisiere_lage(s, ids, jetzt, werte["erstkontakt_ab_we"], akteur)
    return {"storniert": len(vorschlaege), "links_entwertet": len({b.objekt_id for b in vorschlaege}), "zurueck_auf_neu": zurueck}


async def freigabe_gueltig(s: AsyncSession, d: dict) -> bool:
    """„Laufend fortsetzen“ stands on one admin's approval; it holds only while that person is still an active admin.
    Without login (local mode) there is nobody to check."""
    from app.db.models import Benutzer

    if not d.get("freigegeben_email"):
        return True
    u = (await s.execute(select(Benutzer).where(Benutzer.email == d["freigegeben_email"]))).scalar_one_or_none()
    return u is not None and u.aktiv and u.rolle == "admin"


async def dauerlauf_statistik(s: AsyncSession, prefix: str) -> dict:
    """What „laufend fortsetzen“ has done so far for one project: objects started, still running, booked, answered, stopped."""
    rows = (await s.execute(select(Leiter.beendet, func.count()).where(Leiter.lauf.like(f"{prefix}%")).group_by(Leiter.beendet))).all()
    n = dict(rows)
    tage = (await s.execute(select(func.count(func.distinct(Leiter.lauf))).where(Leiter.lauf.like(f"{prefix}%")))).scalar_one()
    return {"tage": tage, "objekte": sum(n.values()), "laufen": n.get(None, 0), "gebucht": n.get("gebucht", 0),
            "antwort": n.get("antwort", 0), "gestoppt": n.get("gestoppt", 0)}


# --- Laufend fortsetzen (Dauerlauf) -------------------------------------------------------------------
async def dauerlauf_tick(sm, werte: dict, jetzt: datetime) -> dict:
    """Weekdays from 08:00, once per day and project: the next N owners (R47–R50). Settings key
    `terminplan_nachschub = {projekt_id: {max_je_tag, horizont_tage, freigegeben_von, seit, letzter_lauf}}`."""
    tz = ZoneInfo(werte["zeitzone"])
    lokal = jetzt.astimezone(tz)
    out = {}
    if lokal.isoweekday() > 5 or lokal.hour < 8:
        return out
    for pid, d in (werte.get("terminplan_nachschub") or {}).items():
        if d.get("letzter_lauf") == lokal.date().isoformat():
            continue
        async with sm() as s, s.begin():
            try:
                if not await freigabe_gueltig(s, d):
                    raise Abgelehnt("freigabe_ungueltig", "Wer das Fortsetzen freigegeben hat, ist kein Admin mehr.")
                e = await entwurf(s, uuid.UUID(pid), werte, jetzt, max_objekte=d["max_je_tag"], horizont_tage=d["horizont_tage"])
                if e.plan or e.anrufliste:
                    r = await freigeben(s, uuid.UUID(pid), werte, jetzt, f"Dauerlauf (freigegeben von {d['freigegeben_von']})",
                                        plan_hash=e.plan_hash, max_objekte=d["max_je_tag"], horizont_tage=d["horizont_tage"],
                                        lauf=f"dauer-{pid[:8]}-{lokal:%Y%m%d}", protokollart="terminplan_fortgesetzt")
                    out[pid] = r.angelegt
                else:
                    out[pid] = 0
            except Abgelehnt as ex:
                out[pid] = ex.code
            row = await s.get(Einstellungen, 1, with_for_update=True)
            neu = json.loads(json.dumps(row.werte))
            neu.setdefault("terminplan_nachschub", {}).setdefault(pid, dict(d))["letzter_lauf"] = lokal.date().isoformat()
            row.werte = neu
    return out
