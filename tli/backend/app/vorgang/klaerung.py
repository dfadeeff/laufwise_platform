"""Block B: what the office works through — Klärfälle, the call list, the inbox, and „Heute“ (docs/paritaet/01).

Fixes against Cockpit, each with its finding number in 01 §5:
- every reason has a label here, unknown ones a generic text — never the raw code (5.3);
- oldest waiting first, also inside „überfällig“ (5.5);
- Klärfälle on locked objects are counted apart, not mixed into the queue (5.20);
- the call list groups one phone number into one call (5.17) and keeps every attempt (5.18);
- lists page through everything instead of stopping at 200 (5.6, 5.7);
- a name stored as the string „null“ is no name (5.4).
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Anruf, Buchung, Eingang, Klaerfall, Kontakt, Objekt, Postausgang, Projekt, Ressource, Vorlage
from app.domain.lage import LAGE_TEXT
from app.vorgang import aktionen
from app.vorgang import projekte
from app.vorgang.basis import Abgelehnt, protokolliere, sperre_objekt

UEBERFAELLIG_STUNDEN = 24


@dataclass(frozen=True)
class Grund:
    text: str
    anruf: int | None = None  # priority on the call list (0 first); None = not a call
    antwort: bool = False  # a reply from the owner waits to be read


GRUENDE: dict[str, Grund] = {
    "rueckruf": Grund("Rückruf erbeten", anruf=0),
    "anruf_nachfass": Grund("Termin unbestätigt – anrufen", anruf=0),
    "termin_tag_entfaellt": Grund("Termin fällt aus – bitte umbuchen", anruf=1),
    "erkunder_abwesend": Grund("Erkunder abwesend – Termin umbuchen", anruf=1),
    "feiertag": Grund("Termin liegt auf einem Feiertag – umbuchen", anruf=1),
    "einsatz_entfernt": Grund("Einsatzfenster entfernt – Termin umbuchen", anruf=1),
    "einsatz_geaendert": Grund("Einsatzfenster geändert – Termin umbuchen", anruf=1),
    "arbeitszeit_geaendert": Grund("Arbeitszeit geändert – Termin umbuchen", anruf=1),
    "vorschlag_nicht_fortsetzbar": Grund("Vorschlag nach der Sperre nicht mehr gültig – neuen Termin vereinbaren", anruf=1),
    "zustellung_fehlgeschlagen": Grund("Mail kam zurück – Adresse am Telefon klären", anruf=2),
    "erkundung_kein_zugang": Grund("Kein Zugang bei der Erkundung – neuen Termin klären", anruf=2),
    "absage_nachfass": Grund("Abgesagt – neuen Termin klären", anruf=3),
    "zugang_gescheitert": Grund("Installation ohne Zugang – neuen Termin vereinbaren", anruf=2),
    "trupp_abwesend": Grund("Trupp fällt aus – Installation umbuchen", anruf=1),
    "anrufen": Grund("Keine Antwort nach allen Erinnerungen – anrufen", anruf=3),
    "kein_mailkontakt": Grund("Keine Mail-Adresse – bitte anrufen", anruf=4),
    "antwort_lesen": Grund("Antwort eingegangen – bitte lesen", antwort=True),
    "sammelantwort_zuordnen": Grund("Antwort auf eine Sammelmail – Objekt zuordnen", antwort=True),
    "kalender_abgelehnt": Grund("Kalendereinladung abgelehnt", antwort=True),
    "doppelbuchung": Grund("Doppelbuchung aus dem Cockpit – entscheiden"),
    "kalender_abweichung": Grund("In Outlook von Hand geändert – übernehmen oder zurücksetzen"),
    "liste_termin_pruefen": Grund("Laut Liste schon erledigt – Termin prüfen"),
    "zusaetzliche_kontaktmail": Grund("Weitere Einladung an denselben Kontakt prüfen"),
    "versandkontakt_pruefen": Grund("Versandkontakt prüfen – passt nicht zur Adresse"),
    "m365_zeile_unklar": Grund("Excel-Liste: Zeile nicht eindeutig – Termin von Hand eintragen"),
    "open_review": Grund("Objekt bitte prüfen"),
    "kontakt_sperre": Grund("Zusage trotz Kontaktsperre – nicht gebucht, bitte prüfen"),
}


def grund_text(grund: str) -> str:
    g = GRUENDE.get(grund)
    return g.text if g else "Klärfall – bitte ansehen"


def _name(k: Kontakt | None) -> str | None:
    if k is None:
        return None
    for x in (k.name, k.firma):
        if x and x.strip() and x.strip().lower() not in ("null", "none", "-"):
            return x.strip()
    return None


def telefon_norm(t: str | None) -> str | None:
    """Digits and a leading +, so „0208 / 87 69 47“ and „020887 6947“ are one number."""
    if not t:
        return None
    t = t.strip()
    d = re.sub(r"[^\d+]", "", t)
    d = d[0] + d[1:].replace("+", "") if d else d
    return d if len(re.sub(r"\D", "", d)) >= 4 else None


async def projekt_menge(s: AsyncSession, projekt_id: uuid.UUID | None) -> list[uuid.UUID] | None:
    if projekt_id is None:
        return None
    kinder = (await s.execute(select(Projekt.id).where(Projekt.haupt_id == projekt_id))).scalars().all()
    return [projekt_id, *kinder]


# --- Klärfälle --------------------------------------------------------------------------------------
@dataclass
class Fall:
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
    sammel_objekte: list[dict] = field(default_factory=list)
    wiederholt: int = 0  # same case again on this object, folded in (audit 06 wave 4)


def _sortierung(f: Fall) -> tuple:
    # overdue first; inside each group the one waiting longest first (Cockpit had it backwards)
    return (not f.ueberfaellig, -f.wartet_stunden, str(f.id))


async def faelle(s: AsyncSession, jetzt: datetime, *, projekt_id: uuid.UUID | None = None, grund: str | None = None,
                 ansicht: str = "offen", objekt_id: uuid.UUID | None = None, ohne_anrufe: bool = False) -> list[Fall]:
    """`ansicht`: offen (not snoozed, object not locked) | zurueckgestellt | gesperrt | erkundet (the survey is
    already done — Cockpit left 134 such cases open) | alle_offen."""
    q = (select(Klaerfall, Objekt, Kontakt, Eingang.text)
         .outerjoin(Objekt, Objekt.id == Klaerfall.objekt_id)
         .outerjoin(Kontakt, (Kontakt.objekt_id == Objekt.id) & (Kontakt.rolle == "haupt"))
         .outerjoin(Eingang, Eingang.id == Klaerfall.nachricht_id)
         .where(Klaerfall.offen.is_(True)))
    if (ids := await projekt_menge(s, projekt_id)) is not None:
        q = q.where(Objekt.projekt_id.in_(ids))
    if grund:
        q = q.where(Klaerfall.grund == grund)
    if objekt_id:
        q = q.where(Klaerfall.objekt_id == objekt_id)
    if ohne_anrufe:  # what Heute calls „Antworten entscheiden“; the calls have their own list
        q = q.where(Klaerfall.grund.not_in([g for g, x in GRUENDE.items() if x.anruf is not None]))
    zurueck = and_(Klaerfall.zurueck_bis.is_not(None), Klaerfall.zurueck_bis > jetzt)
    gesperrt = Objekt.sperre.is_not(None)
    if ansicht == "offen":
        q = q.where(~zurueck, or_(Objekt.id.is_(None), ~gesperrt))
    elif ansicht == "zurueckgestellt":
        q = q.where(zurueck)
    elif ansicht == "gesperrt":
        q = q.where(gesperrt)
    elif ansicht == "erkundet":
        q = q.where(~zurueck, Objekt.erkundung_status.in_(("erkundet", "nicht_noetig")))
    # a resting project keeps its old cases to itself; new ones (after it went to rest) still count everywhere
    ruhend = await projekte.ruhend_seit(s) if projekt_id is None else {}
    out = []
    for k, o, kt, antwort in (await s.execute(q)).all():
        if o is not None and o.projekt_id in ruhend and k.erstellt_am < ruhend[o.projekt_id]:
            continue
        stunden = int((jetzt - k.erstellt_am).total_seconds() // 3600)
        out.append(Fall(
            id=k.id, version=k.version, objekt_id=k.objekt_id, grund=k.grund, grund_text=grund_text(k.grund),
            text=k.text, erstellt_am=k.erstellt_am, wartet_stunden=stunden, ueberfaellig=stunden >= UEBERFAELLIG_STUNDEN,
            zurueck_bis=k.zurueck_bis, adresse=f"{o.strasse}, {o.plz} {o.ort}" if o else None, we=o.we if o else None,
            lage_text=LAGE_TEXT.get(o.lage) if o else None, sperre=o.sperre if o else None, kontakt=_name(kt),
            telefon=kt.telefon if kt else None, email=kt.email if kt else None, nachricht_id=k.nachricht_id,
            antwort_auszug=(antwort or "").strip()[:280] or None, sammel_objekte=(k.details or {}).get("sammel_objekte", []), wiederholt=(k.details or {}).get("wiederholt", 0),
        ))
    out.sort(key=_sortierung)
    return out


async def _fall_sperren(s: AsyncSession, fall_id: uuid.UUID, version: int | None) -> Klaerfall:
    k = (await s.execute(select(Klaerfall).where(Klaerfall.id == fall_id).with_for_update())).scalar_one_or_none()
    if k is None:
        raise Abgelehnt("nicht_gefunden", "Diesen Klärfall gibt es nicht mehr.", 404)
    if not k.offen:
        raise Abgelehnt("schon_erledigt", "Dieser Klärfall ist schon erledigt.")
    if version is not None and k.version != version:
        raise Abgelehnt("veraltet", "Der Klärfall wurde inzwischen geändert. Bitte neu laden – nichts wurde überschrieben.")
    return k


async def erledigen(s: AsyncSession, versionen: dict[uuid.UUID, int], grund: str, werte: dict, jetzt: datetime, akteur: str) -> int:
    """Close one or many with one reason. All or nothing: one changed case refuses the whole batch."""
    if not grund.strip():
        raise aktionen.Feldfehler({"grund": "Bitte einen Abschlussgrund angeben."})
    objekte = set()
    for fid in sorted(versionen, key=str):  # fixed order: two batches never deadlock
        k = await _fall_sperren(s, fid, versionen[fid])
        k.offen, k.erledigt_am, k.erledigt_durch, k.version = False, jetzt, akteur, k.version + 1
        k.details = {**(k.details or {}), "abschluss": grund.strip()}
        await protokolliere(s, jetzt, "klaerfall_erledigt", akteur, k.objekt_id, k.grund, None, grund=grund.strip(), klaerfall_id=k.id)
        if k.objekt_id:
            objekte.add(k.objekt_id)
    await s.flush()
    for oid in objekte:
        await aktionen._lage(s, await s.get(Objekt, oid), werte, jetzt, akteur)
    return len(versionen)


async def zurueckstellen(s: AsyncSession, fall_id: uuid.UUID, version: int, tage: int, jetzt: datetime, akteur: str,
                         tz: ZoneInfo) -> datetime:
    if tage not in (1, 3, 7):
        raise aktionen.Feldfehler({"tage": "1, 3 oder 7 Tage."})
    k = await _fall_sperren(s, fall_id, version)
    bis = datetime.combine(jetzt.astimezone(tz).date() + timedelta(days=tage), time(7, 0), tz)
    k.zurueck_bis, k.version = bis, k.version + 1
    await protokolliere(s, jetzt, "klaerfall_zurueckgestellt", akteur, k.objekt_id, None, bis.isoformat(), tage=tage, klaerfall_id=k.id)
    return bis


async def vorgang_ablehnen(s: AsyncSession, objekt_id: uuid.UUID, grund: str, werte: dict, jetzt: datetime, akteur: str,
                           erwartet: int | None) -> None:
    """The owner does not want it. No more mails; open proposals are withdrawn; open cases close.
    A confirmed appointment must be cancelled first, so the owner is told."""
    if not grund.strip():
        raise aktionen.Feldfehler({"grund": "Bitte begründen, warum der Vorgang abgelehnt wird."})
    o = await sperre_objekt(s, objekt_id, erwartet)
    if o.vorgang_status in aktionen.ABGESCHLOSSEN:
        raise Abgelehnt("abgeschlossen", "Der Vorgang ist schon abgeschlossen.")
    lebend = (await s.execute(select(Buchung).where(Buchung.objekt_id == o.id, Buchung.status.in_(
        ("vorgeschlagen", "konflikt", "bestaetigt"))).with_for_update())).scalars().all()  # survey and installation
    if any(b.status == "bestaetigt" or b.status_vor_konflikt == "bestaetigt" for b in lebend):
        raise Abgelehnt("termin_steht", "Es steht noch ein bestätigter Termin. Bitte erst absagen – dann bekommt der Eigentümer Bescheid.")
    for b in lebend:
        await aktionen._absagen(s, b, "vorgang_abgelehnt")
    await aktionen._leiter_beenden(s, o.id, "abgelehnt", jetzt)
    await aktionen._wartende_mails_ueberholen(s, o.id, "Vorgang abgelehnt.", auch_blockierte=True)
    vorher = o.vorgang_status
    o.vorgang_status = "abgelehnt"
    if o.erkundung_status == "in_terminierung":
        o.erkundung_status = "offen"
    await aktionen._klaerfaelle_schliessen(s, o.id, jetzt, akteur)
    await protokolliere(s, jetzt, "vorgang_abgelehnt", akteur, o.id, vorher, "abgelehnt", grund=grund.strip())
    await aktionen._lage(s, o, werte, jetzt, akteur)


async def sammelantwort_zuordnen(s: AsyncSession, fall_id: uuid.UUID, version: int, objekt_ids: list[uuid.UUID], werte: dict,
                                 jetzt: datetime, akteur: str) -> int:
    """A reply to a Sammelmail: the office says which objects it is about. Each of them gets its own
    „bitte lesen“ case linked to the reply, and its reminders stop."""
    if not objekt_ids:
        raise aktionen.Feldfehler({"objekt_ids": "Mindestens ein Objekt wählen."})
    k = await _fall_sperren(s, fall_id, version)
    if k.grund != "sammelantwort_zuordnen":
        raise Abgelehnt("falscher_fall", "Nur eine Antwort auf eine Sammelmail wird so zugeordnet.")
    for oid in sorted(set(objekt_ids), key=str):
        o = await sperre_objekt(s, oid)
        await aktionen._leiter_beenden(s, o.id, "antwort", jetzt)
        await s.execute(Klaerfall.__table__.insert().values(
            id=uuid.uuid4(), objekt_id=o.id, grund="antwort_lesen", text="Antwort auf eine Sammelmail", offen=True,
            erstellt_am=jetzt, details={"aus_sammelfall": str(k.id)}, quelle="tli", version=1, nachricht_id=k.nachricht_id))
        await aktionen._lage(s, o, werte, jetzt, akteur)
    k.offen, k.erledigt_am, k.erledigt_durch, k.version = False, jetzt, akteur, k.version + 1
    await protokolliere(s, jetzt, "sammelantwort_zugeordnet", akteur, k.objekt_id, objekte=[str(x) for x in objekt_ids], klaerfall_id=k.id)
    if k.objekt_id and k.objekt_id not in objekt_ids:
        await aktionen._lage(s, await s.get(Objekt, k.objekt_id), werte, jetzt, akteur)
    return len(set(objekt_ids))


# --- Anrufliste -------------------------------------------------------------------------------------
ERGEBNISSE = {"erreicht": "Erreicht", "nicht_erreicht": "Nicht erreicht", "mailbox": "Mailbox", "falsche_nummer": "Falsche Nummer"}


@dataclass
class AnrufEintrag:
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


@dataclass
class AnrufGruppe:
    telefon: str | None
    kontakt: str | None
    eintraege: list[AnrufEintrag]


async def anrufliste(s: AsyncSession, jetzt: datetime, projekt_id: uuid.UUID | None = None) -> list[AnrufGruppe]:
    """Anrufbar: open, not snoozed, object not locked, a call reason. One line per object (its most
    urgent reason), one card per phone number — a Hausverwaltung with five houses is one call."""
    anrufgruende = [g for g, x in GRUENDE.items() if x.anruf is not None]
    # a resting project: faelle() already drops its cases from before the rest, as in Klärfälle and on Heute
    rows = [f for f in await faelle(s, jetzt, projekt_id=projekt_id) if f.grund in anrufgruende and f.objekt_id]
    je_objekt: dict[uuid.UUID, Fall] = {}
    for f in rows:
        alt = je_objekt.get(f.objekt_id)
        if alt is None or (GRUENDE[f.grund].anruf, -f.wartet_stunden) < (GRUENDE[alt.grund].anruf, -alt.wartet_stunden):
            je_objekt[f.objekt_id] = f
    if not je_objekt:
        return []
    termine = dict((await s.execute(select(Buchung.objekt_id, func.min(Buchung.beginnt)).where(
        Buchung.objekt_id.in_(je_objekt), Buchung.status == "bestaetigt", Buchung.beginnt > jetzt).group_by(Buchung.objekt_id))).all())
    versuche: dict[uuid.UUID, list[Anruf]] = {}
    for a in (await s.execute(select(Anruf).where(Anruf.objekt_id.in_(je_objekt)).order_by(Anruf.zeit))).scalars():
        versuche.setdefault(a.objekt_id, []).append(a)
    gruppen: dict[str, AnrufGruppe] = {}
    for oid, f in je_objekt.items():
        v = versuche.get(oid, [])
        e = AnrufEintrag(oid, f.adresse or "", f.we or 0, f.grund_text, GRUENDE[f.grund].anruf, termine.get(oid), f.wartet_stunden,
                         f.lage_text, len(v), v[-1].zeit if v else None, v[-1].ergebnis if v else None)
        nr = telefon_norm(f.telefon)
        key = nr or f"ohne:{oid}"
        g = gruppen.setdefault(key, AnrufGruppe(nr, f.kontakt, []))
        g.eintraege.append(e)
    for g in gruppen.values():
        g.eintraege.sort(key=lambda e: (e.prioritaet, e.termin_am or datetime.max.replace(tzinfo=jetzt.tzinfo), -e.wartet_stunden))
    return sorted(gruppen.values(), key=lambda g: (g.telefon is None, g.eintraege[0].prioritaet,
                                                   g.eintraege[0].termin_am or datetime.max.replace(tzinfo=jetzt.tzinfo),
                                                   -max(e.wartet_stunden for e in g.eintraege)))


async def anruf_erfassen(s: AsyncSession, objekt_ids: list[uuid.UUID], ergebnis: str, notiz: str, werte: dict, jetzt: datetime,
                         akteur: str) -> dict:
    """One call, logged for every object it was about. Not reached / mailbox: the call cases go off the
    list until the next workday morning. Wrong number: the address must be fixed, the case stays."""
    if ergebnis not in ERGEBNISSE:
        raise aktionen.Feldfehler({"ergebnis": "Unbekanntes Ergebnis."})
    if not objekt_ids:
        raise aktionen.Feldfehler({"objekt_ids": "Kein Objekt gewählt."})
    tz = ZoneInfo(werte["zeitzone"])
    morgen = jetzt.astimezone(tz).date() + timedelta(days=1)
    while morgen.isoweekday() > 5:
        morgen += timedelta(days=1)
    wieder = datetime.combine(morgen, time(7, 0), tz)
    anrufgruende = [g for g, x in GRUENDE.items() if x.anruf is not None]
    zurueck = 0
    for oid in sorted(set(objekt_ids), key=str):
        o = await sperre_objekt(s, oid)
        tel = (await s.execute(select(Kontakt.telefon).where(Kontakt.objekt_id == o.id, Kontakt.rolle == "haupt"))).scalar()
        s.add(Anruf(id=uuid.uuid4(), objekt_id=o.id, zeit=jetzt, telefon=tel, ergebnis=ergebnis, notiz=notiz.strip() or None, akteur=akteur))
        if ergebnis in ("nicht_erreicht", "mailbox"):
            r = await s.execute(update(Klaerfall).where(
                Klaerfall.objekt_id == o.id, Klaerfall.offen.is_(True), Klaerfall.grund.in_(anrufgruende))
                .values(zurueck_bis=wieder, version=Klaerfall.version + 1))
            zurueck += r.rowcount or 0
        await protokolliere(s, jetzt, "anruf", akteur, o.id, None, ergebnis, notiz=notiz.strip() or None)
    return {"wieder_am": wieder if zurueck else None, "objekte": len(set(objekt_ids))}


# --- Posteingang ------------------------------------------------------------------------------------
KLASSEN = {"reply": "Antwort", "calendar_reply": "Kalender", "auto_reply": "Automatische Antwort", "bounce": "Unzustellbar",
           "intern": "Intern", "quarantaene": "Quarantäne"}
ZUORDNUNGEN = {"in_reply_to": "über In-Reply-To", "references": "über References", "booking_token": "über den Buchungslink",
               "calendar_uid": "über den Kalendereintrag", "dsn": "über die Unzustellbar-Meldung", "none": "nichts gefunden",
               "von_hand": "von Hand zugeordnet"}


def _eingang_filter(q, filter: str | None):
    if filter in KLASSEN:
        return q.where(Eingang.klassifikation == filter)
    if filter == "unzugeordnet":
        return q.where(Eingang.objekt_id.is_(None), Eingang.sichtung.is_(None))
    if filter == "kein_objekt":
        return q.where(Eingang.sichtung == "kein_objekt")
    return q


async def posteingang(s: AsyncSession, jetzt: datetime, *, filter: str | None, q: str | None, projekt_id: uuid.UUID | None,
                      limit: int, offset: int) -> dict:
    basis = select(Eingang, Objekt).outerjoin(Objekt, Objekt.id == Eingang.objekt_id)
    if (ids := await projekt_menge(s, projekt_id)) is not None:
        # an unassigned mail belongs to no project, so it stays visible in every project
        basis = basis.where(or_(Objekt.projekt_id.in_(ids), Eingang.objekt_id.is_(None)))
    if q and q.strip():
        like = f"%{q.strip()}%"
        basis = basis.where(or_(Eingang.betreff.ilike(like), Eingang.absender.ilike(like), Eingang.text.ilike(like), Objekt.strasse.ilike(like)))
    gefiltert = _eingang_filter(basis, filter)
    gesamt = (await s.execute(select(func.count()).select_from(gefiltert.subquery()))).scalar_one()
    rows = (await s.execute(gefiltert.order_by(Eingang.empfangen_am.desc()).limit(limit).offset(offset))).all()
    zaehler = {}
    for k in [*KLASSEN, "unzugeordnet", "kein_objekt"]:
        zaehler[k] = (await s.execute(select(func.count()).select_from(_eingang_filter(basis, k).subquery()))).scalar_one()
    zaehler["alle"] = (await s.execute(select(func.count()).select_from(basis.subquery()))).scalar_one()
    return {"gesamt": gesamt, "zaehler": zaehler, "items": rows}


async def eingang_sichten(s: AsyncSession, eingang_id: uuid.UUID, version: int, aktion: str, objekt_id: uuid.UUID | None,
                          werte: dict, jetzt: datetime, akteur: str) -> None:
    """Assign an unassigned mail by hand. A reply opens a „bitte lesen“ case and stops the reminders;
    an out-of-office note only shows at the object. Or file it as „gehört zu keinem Objekt“."""
    m = (await s.execute(select(Eingang).where(Eingang.id == eingang_id).with_for_update())).scalar_one_or_none()
    if m is None:
        raise Abgelehnt("nicht_gefunden", "Diese Nachricht gibt es nicht.", 404)
    if m.version != version:
        raise Abgelehnt("veraltet", "Die Nachricht wurde inzwischen zugeordnet. Bitte neu laden.")
    if aktion == "kein_objekt":
        if m.objekt_id is not None:
            raise Abgelehnt("schon_zugeordnet", "Die Nachricht gehört schon zu einem Objekt.")
        m.sichtung, m.gesichtet_am, m.gesichtet_durch, m.version = "kein_objekt", jetzt, akteur, m.version + 1
        await protokolliere(s, jetzt, "eingang_kein_objekt", akteur, None, eingang_id=m.id)
        return
    if aktion != "zuordnen" or objekt_id is None:
        raise aktionen.Feldfehler({"objekt_id": "Bitte ein Objekt wählen."})
    if m.objekt_id is not None:
        raise Abgelehnt("schon_zugeordnet", "Die Nachricht gehört schon zu einem Objekt.")
    o = await sperre_objekt(s, objekt_id)
    m.objekt_id, m.zuordnung, m.sichtung = o.id, "von_hand", "zugeordnet"
    m.gesichtet_am, m.gesichtet_durch, m.version = jetzt, akteur, m.version + 1
    await eingang_wirkung(s, m, o, werte, jetzt, akteur, "von Hand zugeordnet")
    await protokolliere(s, jetzt, "eingang_zugeordnet", akteur, o.id, eingang_id=m.id, klassifikation=m.klassifikation)


async def eingang_wirkung(s: AsyncSession, m: Eingang, o: Objekt, werte: dict, jetzt: datetime, akteur: str, wie: str) -> None:
    """What a mail does to its object — the same whether the mailbox (stage 4) or a person assigned it.
    A reply stops the reminders and opens „bitte lesen“; a bounce marks the address undeliverable and puts
    the object on the call list; an out-of-office note only shows at the object."""
    if m.klassifikation in ("reply", "calendar_reply", "intern", "quarantaene"):
        await aktionen._leiter_beenden(s, o.id, "antwort", jetzt)
        await s.execute(Klaerfall.__table__.insert().values(
            id=uuid.uuid4(), objekt_id=o.id, grund="antwort_lesen", text=f"Antwort ({wie})", offen=True,
            erstellt_am=jetzt, details={}, quelle="tli", version=1, nachricht_id=m.id))
    elif m.klassifikation == "bounce":
        o.mail_unzustellbar = True
        await aktionen._leiter_beenden(s, o.id, "unzustellbar", jetzt)
        await aktionen.klaerfall(s, o.id, "zustellung_fehlgeschlagen", f"Mail kam zurück ({wie}).", jetzt)
    await aktionen._lage(s, o, werte, jetzt, akteur)


# --- Heute ------------------------------------------------------------------------------------------
GENUTZTE_VORLAGEN = {"erkundung_anfrage": "Anfrage", "erkundung_erinnerung_1": "1. Erinnerung", "erkundung_erinnerung_2": "2. Erinnerung",
                     "erkundung_ersatz": "Ersatzvorschlag", "erkundung_bestaetigung": "Bestätigung", "erkundung_storno": "Absage",
                     "erkundung_zweite_runde": "Zweite Runde"}


async def heute(s: AsyncSession, werte: dict, jetzt: datetime, projekt_id: uuid.UUID | None, worker_an: bool) -> dict:
    tz = ZoneInfo(werte["zeitzone"])
    tag0 = datetime.combine(jetzt.astimezone(tz).date(), time.min, tz)
    ids = await projekt_menge(s, projekt_id)

    offen = await faelle(s, jetzt, projekt_id=projekt_id)
    anrufgruende = {g for g, x in GRUENDE.items() if x.anruf is not None}
    antworten = [f for f in offen if f.grund not in anrufgruende]
    anrufe = await anrufliste(s, jetzt, projekt_id)
    gesperrt = len(await faelle(s, jetzt, projekt_id=projekt_id, ansicht="gesperrt"))
    zurueck = len(await faelle(s, jetzt, projekt_id=projekt_id, ansicht="zurueckgestellt"))
    offen = len(await faelle(s, jetzt, projekt_id=projekt_id, ansicht="offen"))

    def im_projekt(q):
        return q.where(Objekt.projekt_id.in_(ids)) if ids is not None else q

    # Erkundungen: today, tomorrow, and past ones without a result
    erk = im_projekt(select(Buchung, Objekt, Ressource.name, Ressource.mobil).join(Objekt, Objekt.id == Buchung.objekt_id)
                     .join(Ressource, Ressource.id == Buchung.ressource_id)
                     .where(Buchung.art == "erkundung", Buchung.status == "bestaetigt",
                            Buchung.beginnt >= tag0, Buchung.beginnt < tag0 + timedelta(days=1)).order_by(Buchung.beginnt))
    heute_erk = [{"objekt_id": o.id, "beginnt": b.beginnt, "endet": b.endet, "adresse": f"{o.strasse}, {o.plz} {o.ort}",
                  "we": o.we, "erkunder": name, "mobil": mobil, "ergebnis": o.erkundung_ergebnis} for b, o, name, mobil in (await s.execute(erk)).all()]
    # installations today (audit 06 #13): the office reports done / no access right from here
    ins = im_projekt(select(Buchung, Objekt, Ressource.name).join(Objekt, Objekt.id == Buchung.objekt_id)
                     .join(Ressource, Ressource.id == Buchung.ressource_id)
                     .where(Buchung.art == "installation", Buchung.status.in_(("bestaetigt", "erledigt")),
                            Buchung.beginnt >= tag0, Buchung.beginnt < tag0 + timedelta(days=1)).order_by(Buchung.beginnt))
    heute_ins = [{"objekt_id": o.id, "beginnt": b.beginnt, "endet": b.endet, "adresse": f"{o.strasse}, {o.plz} {o.ort}",
                  "we": o.we, "trupp": name, "erledigt": b.status == "erledigt"} for b, o, name in (await s.execute(ins)).all()]
    fehlende = (await s.execute(im_projekt(select(func.count()).select_from(Buchung).join(Objekt, Objekt.id == Buchung.objekt_id)
                .where(Buchung.art == "erkundung", Buchung.status == "bestaetigt", Buchung.endet < jetzt,
                       Objekt.erkundung_ergebnis.notin_(("erfasst", "kein_zugang")))))).scalar_one()
    morgen = (await s.execute(im_projekt(select(func.count()).select_from(Buchung).join(Objekt, Objekt.id == Buchung.objekt_id)
              .where(Buchung.art == "erkundung", Buchung.status == "bestaetigt",
                     Buchung.beginnt >= tag0 + timedelta(days=1), Buchung.beginnt < tag0 + timedelta(days=2))))).scalar_one()

    # inbox without an object (global on purpose: such a mail has no project yet)
    unz = select(Eingang.empfangen_am).where(Eingang.objekt_id.is_(None), Eingang.sichtung.is_(None))
    unz_liste = list((await s.execute(unz)).scalars())
    aelteste = max(((jetzt - t).days for t in unz_liste), default=None)

    # Fehlt noch
    fehlt: list[dict] = []
    nicht_frei = sorted((await s.execute(select(Vorlage.art).where(
        Vorlage.art.in_(list(GENUTZTE_VORLAGEN)), Vorlage.freigegeben.is_(False)))).scalars(), key=list(GENUTZTE_VORLAGEN).index)
    if nicht_frei:
        fehlt.append({"code": "vorlagen", "satz": ("1 Vorlage ist nicht freigegeben – Mails dieser Art werden blockiert: " if len(nicht_frei) == 1 else f"{len(nicht_frei)} Vorlagen sind nicht freigegeben – Mails dieser Art werden blockiert: ")
                      + ", ".join(GENUTZTE_VORLAGEN[a] for a in nicht_frei) + ".", "ziel": None})
    blockiert = (await s.execute(select(func.count()).select_from(Postausgang).where(Postausgang.status == "blockiert",
                 Postausgang.quelle == "tli"))).scalar_one()
    if blockiert:
        fehlt.append({"code": "blockiert", "satz": ("1 Mail im Postausgang ist blockiert." if blockiert == 1 else f"{blockiert} Mails im Postausgang sind blockiert."), "ziel": "/postausgang?status=blockiert"})
    aushang_fehlt = (await s.execute(im_projekt(select(func.count()).select_from(Buchung).join(Objekt, Objekt.id == Buchung.objekt_id)
                     .where(Buchung.art == "installation", Buchung.status == "bestaetigt", Buchung.ausgehaengt_am.is_(None),
                            Buchung.beginnt >= tag0, Buchung.beginnt < tag0 + timedelta(days=11))))).scalar_one()
    if aushang_fehlt:
        fehlt.append({"code": "aushang", "satz": ("1 Aushang für eine Installation der nächsten 10 Tage hängt noch nicht." if aushang_fehlt == 1 else f"{aushang_fehlt} Aushänge für Installationen der nächsten 10 Tage hängen noch nicht."),
                      "ziel": "/aushang"})
    inst_ohne_hinweis = sorted((await s.execute(select(Vorlage.art).where(
        Vorlage.art.in_(("erstanschreiben", "bestaetigung")),
        ~Vorlage.text.ilike("%keine%Kosten%")))).scalars())
    if inst_ohne_hinweis:
        fehlt.append({"code": "mieterhinweis", "satz": "Die Installations-Vorlagen sagen nicht, dass für Mieter keine Verträge und Kosten "
                      "entstehen (Kundenwunsch). Bitte ergänzen.", "ziel": "/einstellungen/vorlagen?art=" + inst_ohne_hinweis[0]})
    m365 = werte.get("m365", {})
    pruefung = werte.get("m365_pruefung") or {}
    if pruefung.get("grund") == "graph_fehler":
        fehlt.append({"code": "m365_fehler", "satz": "Die letzte Prüfung der Microsoft-365-Verbindung ist fehlgeschlagen: "
                      + (pruefung.get("meldung") or "") , "ziel": "/einstellungen/versand"})
    if m365.get("versand") and not m365.get("empfang"):
        fehlt.append({"code": "posteingang_aus", "satz": "Mails gehen wirklich hinaus, aber der Posteingang termin@ wird nicht gelesen: "
                      "Antworten der Eigentümer erscheinen nicht als Klärfall.", "ziel": "/einstellungen/versand"})
    if not worker_an:
        fehlt.append({"code": "automatik_aus", "satz": "Die Automatik ist aus: Erinnerungen, Versand und Tageslinks laufen nur von Hand.",
                      "ziel": None})
    wartet = (await s.execute(select(func.count()).select_from(Postausgang).where(Postausgang.status == "wartet"))).scalar_one()
    from app.db.models import SupportMeldung
    support_offen = (await s.execute(select(func.count()).select_from(SupportMeldung).where(SupportMeldung.status != "geloest"))).scalar_one()

    from app.db.models import AssistentFreigabe, ExcelKonflikt
    excel_fragen = (await s.execute(select(func.count()).select_from(ExcelKonflikt).where(ExcelKonflikt.status == "offen"))).scalar_one()
    assistent_offen = (await s.execute(select(func.count()).select_from(AssistentFreigabe).where(
        AssistentFreigabe.status == "offen", AssistentFreigabe.gilt_bis > jetzt))).scalar_one()

    woche0 = tag0 - timedelta(days=jetzt.astimezone(tz).weekday())
    zusagen_woche = (await s.execute(im_projekt(select(func.count()).select_from(Buchung).join(Objekt, Objekt.id == Buchung.objekt_id)
                     .where(Buchung.art == "erkundung", Buchung.status == "bestaetigt",
                            Buchung.beginnt >= woche0, Buchung.beginnt < woche0 + timedelta(days=7))))).scalar_one()
    return {
        "datum": tag0.date(), "stand": jetzt,
        "antworten": antworten[:5], "antworten_gesamt": len(antworten),
        "anrufe": anrufe[:5], "anrufe_gesamt": sum(len(g.eintraege) for g in anrufe),
        "anrufe_ohne_telefon": sum(len(g.eintraege) for g in anrufe if g.telefon is None),
        "klaerfaelle_offen": offen, "klaerfaelle_gesperrt": gesperrt, "klaerfaelle_zurueckgestellt": zurueck,
        "erkundungen_heute": heute_erk, "installationen_heute": heute_ins, "erkundungen_morgen": morgen, "ergebnisse_fehlen": fehlende,
        "unzugeordnet": len(unz_liste), "unzugeordnet_aelteste_tage": aelteste,
        "unzugeordnet_aelter_drei_tage": sum(1 for t in unz_liste if (jetzt - t).days > 3),
        "fehlt": fehlt, "postausgang_wartet": wartet, "zusagen_woche": zusagen_woche, "support_offen": support_offen,
        "excel_fragen": excel_fragen, "assistent_offen": assistent_offen,
    }


async def verlauf(s: AsyncSession, objekt_id: uuid.UUID) -> list[dict]:
    """Inbound mail, outbound mail and calls of one object, newest first."""
    from app.db.models import PostausgangObjekt

    ein = (await s.execute(select(Eingang).where(Eingang.objekt_id == objekt_id))).scalars().all()
    aus = (await s.execute(select(Postausgang).join(PostausgangObjekt, PostausgangObjekt.postausgang_id == Postausgang.id)
                           .where(PostausgangObjekt.objekt_id == objekt_id))).scalars().all()
    anr = (await s.execute(select(Anruf).where(Anruf.objekt_id == objekt_id))).scalars().all()
    out = [{"zeit": m.empfangen_am, "richtung": "ein", "art": m.klassifikation, "titel": m.betreff or "(ohne Betreff)",
            "wer": m.absender, "text": m.text, "id": m.id} for m in ein]
    out += [{"zeit": m.gesendet_am or m.erstellt_am, "richtung": "aus", "art": m.art, "titel": m.betreff or m.art,
             "wer": m.empfaenger, "text": m.text, "id": m.id, "status": m.status} for m in aus]
    out += [{"zeit": a.zeit, "richtung": "anruf", "art": a.ergebnis, "titel": ERGEBNISSE[a.ergebnis], "wer": a.akteur,
             "text": a.notiz, "id": a.id} for a in anr]
    return sorted(out, key=lambda x: x["zeit"], reverse=True)


# --- doppelte Klärfälle (audit 06 wave 4) ------------------------------------------------------------
async def _doppelgruppen(s: AsyncSession) -> list[list[Klaerfall]]:
    paare = (await s.execute(select(Klaerfall.objekt_id, Klaerfall.grund).where(Klaerfall.offen, Klaerfall.objekt_id.is_not(None))
                             .group_by(Klaerfall.objekt_id, Klaerfall.grund).having(func.count() > 1))).all()
    gruppen = []
    for oid, grund in paare:
        gruppen.append(list((await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == oid, Klaerfall.grund == grund, Klaerfall.offen)
                                             .order_by(Klaerfall.erstellt_am, Klaerfall.id))).scalars()))
    return gruppen


def _stand(gruppen: list[list[Klaerfall]]) -> str:
    import hashlib
    return hashlib.sha256("|".join(sorted(f"{k.id}:{k.version}" for g in gruppen for k in g)).encode()).hexdigest()[:16]


async def doppelte(s: AsyncSession) -> dict:
    """Open cases that repeat on one object with the same reason (Cockpit left 46). Reads only."""
    g = await _doppelgruppen(s)
    return {"objekte": len(g), "faelle": sum(len(x) - 1 for x in g), "stand": _stand(g) if g else None}


async def zusammenfuehren(s: AsyncSession, stand: str, jetzt: datetime, akteur: str) -> int:
    """Keep the oldest case of each group, fold the others into it and close them. Refused if the groups changed."""
    from app.vorgang.aktionen import weitere_anhaengen
    g = await _doppelgruppen(s)
    if not g or _stand(g) != stand:
        raise Abgelehnt("veraltet", "Inzwischen hat sich an den Klärfällen etwas geändert. Bitte neu laden.")
    n = 0
    for erste, *rest in g:
        for k in rest:
            weitere_anhaengen(erste, k.text, k.erstellt_am, quelle=k.quelle)
            k.offen, k.erledigt_am, k.erledigt_durch = False, jetzt, akteur
            k.details, k.version = {**(k.details or {}), "zusammengefuehrt_in": str(erste.id)}, k.version + 1
            n += 1
        await protokolliere(s, jetzt, "klaerfaelle_zusammengefuehrt", akteur, erste.objekt_id, f"{len(rest) + 1} Fälle", "1 Fall",
                            grund=erste.grund)
    return n
