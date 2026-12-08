"""The clock: mail ladder, sending, day links. Each tick is idempotent and safe to run every minute.

Ladder per round (Cockpit lost control here — up to 12 mails per object):
  Anfrage → +2 Tage Erinnerung 1 → +2 Tage Erinnerung 2 → +2 Tage: next round (max `vorschlag_erneuern_max`)
  or the Anrufliste. Never more than `max_leitermails_je_runde` mails in one round.
A proposal that passed or whose reservation ran out is replaced by a new slot in the next reminder
("Ersatz"). Sending checks the rules again at the moment of sending (lock, bounce), keeps the send
window and the daily limit; confirmations and cancellations go out at once.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Buchung, Buchungslink, Klaerfall, Kontakt, Leiter, Objekt, Postausgang, PostausgangObjekt, Projekt, Ressource, Tageslink,
    Vorlage,
)
from app.vorgang import aktionen, installation, projekte
from app.vorgang.basis import Abgelehnt, neues_token, protokolliere, sperre_objekt, termin_text, token_hash
from app.vorgang.mails import LIMITIERT, RAUS, SOFORT, MailObjekt, einreihen
from app.vorgang.planung import vorschlag_fuer
from app.vorgang.zustand import ANTWORT_GRUENDE, aktualisiere_lage

def _anz(n: int, eins: str, viele: str) -> str:
    return f"{n} {eins if n == 1 else viele}"


ERINNERUNG = {"erkundung": {1: "erkundung_erinnerung_1", 2: "erkundung_erinnerung_2"},
              "installation": {1: "erinnerung_1", 2: "erinnerung_2"}}
ERSATZ = {"erkundung": "erkundung_ersatz", "installation": "ersatz"}


async def _zusatz_link(s: AsyncSession, objekt_id: uuid.UUID, jetzt: datetime, tage: int, art: str = "erkundung") -> str:
    """A further link for a reminder. Earlier links of this round stay valid (the owner may click an old mail)."""
    token, h = neues_token()
    await s.execute(insert(Buchungslink).values(id=uuid.uuid4(), objekt_id=objekt_id, token_hash=h, erstellt_am=jetzt,
                                                gueltig_bis=jetzt + timedelta(days=tage), art=art))
    return token


async def _beenden(s: AsyncSession, l: Leiter, grund: str, jetzt: datetime) -> None:
    l.beendet, l.naechste_faellig, l.aktualisiert_am = grund, None, jetzt


async def _ersatz(s: AsyncSession, o: Objekt, werte: dict, jetzt: datetime, art_termin: str) -> Buchung | None:
    """A new proposal in place of one that passed or ran out; None if nothing is free (the mail then asks to choose)."""
    ta = werte["terminart"][art_termin]
    frist = jetzt + timedelta(days=ta["antwortfrist_tage"]) if ta.get("antwortfrist_tage") else None
    try:
        if art_termin == "installation":
            await installation._sperre_planung(s)
            k = await installation.vorschlag_fuer(s, o, werte, jetzt)
            if k is None:
                return None
            sch, _ = await installation.schaetzung(s, o, werte)
            return await installation._anlegen(s, o, k, "vorgeschlagen", sch.stunden, frist)
        slot = await vorschlag_fuer(s, o, werte, jetzt)
        return await aktionen._buchung_anlegen(s, o.id, slot, "vorgeschlagen", frist) if slot else None
    except Abgelehnt:
        return None


@dataclass
class Faellig:
    """A reminder one object needs. `leiter_tick` bundles these per recipient into one mail."""
    art: str
    mail: MailObjekt
    frist: datetime
    schluessel: str


async def leiter_schritt(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime,
                         sammler: list[Faellig] | None = None, art_termin: str = "erkundung") -> str:
    """Advance one object's ladder by one step if it is due. Returns what happened (for the log/tests).
    With `sammler`, a reminder is handed back instead of being queued, so the caller can bundle it.
    The same ladder runs for the survey and for the installation (`art_termin`)."""
    o = await sperre_objekt(s, objekt_id)
    l = await s.get(Leiter, (objekt_id, art_termin), with_for_update=True)
    if l is None or l.beendet or l.naechste_faellig is None or l.naechste_faellig > jetzt:
        return "nicht_faellig"
    ta, v = werte["terminart"][art_termin], werte["versand"]
    inst = art_termin == "installation"
    # stop conditions, checked against current state, not the state when the ladder started
    if o.sperre:
        await _beenden(s, l, "sperre", jetzt)
        return "sperre"
    if await projekte.ruht(s, o.projekt_id):  # no new requests or reminders; existing appointments keep their mails
        await _beenden(s, l, "projekt_ruht", jetzt)
        await protokolliere(s, jetzt, "leitermail_nicht_gesendet_projekt_ruht", "System", o.id, vorher=f"stufe_{l.stufe}", nachher="beendet")
        return "projekt_ruht"
    if (o.installation_status if inst else o.erkundung_status) != "in_terminierung":
        await _beenden(s, l, "erledigt", jetzt)
        return "erledigt"
    if o.mail_unzustellbar:
        await _beenden(s, l, "unzustellbar", jetzt)
        return "unzustellbar"
    antwort = (await s.execute(select(func.count()).select_from(Klaerfall).where(
        Klaerfall.objekt_id == o.id, Klaerfall.offen.is_(True), Klaerfall.grund.in_(ANTWORT_GRUENDE | {"rueckruf"})))).scalar_one()
    if antwort:
        await _beenden(s, l, "antwort", jetzt)
        return "antwort"

    naechste = l.stufe + 1
    if naechste < min(v["max_leitermails_je_runde"], len(ERINNERUNG[art_termin]) + 1):  # an older stored value may be higher
        vorschlaege = list((await s.execute(select(Buchung).where(
            Buchung.objekt_id == o.id, Buchung.art == art_termin, Buchung.status.in_(("vorgeschlagen", "konflikt")))
            .with_for_update())).scalars())
        gueltig = next((b for b in vorschlaege if b.status == "vorgeschlagen" and b.beginnt > jetzt + timedelta(hours=12)
                        and (b.reserviert_bis is None or b.reserviert_bis > jetzt)), None)
        art = ERINNERUNG[art_termin][naechste]
        if gueltig is None:
            for b in vorschlaege:
                b.status, b.abgesagt_grund, b.version = "abgesagt", "abgelaufen", b.version + 1
            await s.flush()
            gueltig = await _ersatz(s, o, werte, jetzt, art_termin)
            art = ERSATZ[art_termin]
        token = await _zusatz_link(s, o.id, jetzt, ta["link_gueltig_tage"], art_termin)
        link, bestaetigen = aktionen.links(werte, token)
        tz = ZoneInfo(werte["zeitzone"])
        wann = None
        if gueltig is not None:
            wann = installation._text(gueltig, tz) if inst else termin_text(gueltig.beginnt, gueltig.endet, tz)
        f = Faellig(art, MailObjekt(o, link, wann, bestaetigen if gueltig else None),
                    aktionen.antwort_bis(jetzt + timedelta(days=ta["link_gueltig_tage"]), gueltig), f"{art}:{o.id}:{l.runde}:{naechste}")
        if sammler is None:
            await einreihen(s, f.art, [f.mail], werte, jetzt, schluessel=f.schluessel, frist=f.frist)
        else:
            sammler.append(f)
        l.stufe, l.naechste_faellig, l.aktualisiert_am = naechste, jetzt + timedelta(days=ta["stufen_abstand_tage"]), jetzt
        await protokolliere(s, jetzt, "erinnerung_eingereiht", "system", o.id, runde=l.runde, stufe=naechste, mail_art=art,
                            buchung_id=gueltig.id if gueltig else None)
        await s.flush()
        await aktualisiere_lage(s, [o.id], jetzt, werte["erstkontakt_ab_we"], "System")
        return art
    if werte["automatik"].get("vorschlag_erneuern", True) and l.runde <= werte["vorschlag_erneuern_max"]:
        if inst:
            await installation.vorschlag_senden(s, o.id, werte, jetzt, "system", erwartet=None, neue_runde=True)
        else:
            await aktionen.vorschlag_senden(s, o.id, werte, jetzt, "system", erwartet=None, bestaetigt=True, neue_runde=True)
        return "neue_runde"
    await _beenden(s, l, "am_limit", jetzt)
    was = "Installationstermin" if inst else "Erkundungstermin"
    await aktionen.klaerfall(s, o.id, "anrufen", f"{was}: keine Antwort nach {l.runde} Runde(n) mit je {v['max_leitermails_je_runde']} Mails – bitte anrufen.",
                             jetzt, terminart=art_termin)
    await protokolliere(s, jetzt, "leiter_am_limit", "system", o.id, runde=l.runde, terminart=art_termin)
    await s.flush()
    await aktualisiere_lage(s, [o.id], jetzt, werte["erstkontakt_ab_we"], "System")
    return "am_limit"


async def leiter_tick(sm, werte: dict, jetzt: datetime, limit: int = 300) -> dict[str, int]:
    """Due ladders, one transaction per recipient: everything one contact is due for today goes out as one
    mail per kind (Sammelmail, R31) — if the template has {{objektliste}}; otherwise one mail per object.
    A refused object is skipped (savepoint), the others of the same contact still go."""
    async with sm() as s:
        rows = (await s.execute(
            select(Leiter.objekt_id, Leiter.art, Kontakt.email).outerjoin(Kontakt, (Kontakt.objekt_id == Leiter.objekt_id) & (Kontakt.rolle == "haupt"))
            .where(Leiter.beendet.is_(None), Leiter.naechste_faellig <= jetzt).limit(limit))).all()
    gruppen: dict[str, list[tuple[uuid.UUID, str]]] = {}
    for oid, art_termin, email in rows:
        gruppen.setdefault((email or "").strip().lower() or f"ohne:{oid}", []).append((oid, art_termin))
    zaehler: dict[str, int] = {}
    for _, ids in gruppen.items():
        async with sm() as s, s.begin():
            sammler: list[Faellig] = []
            for oid, art_termin in ids:
                try:
                    async with s.begin_nested():
                        r = await leiter_schritt(s, oid, werte, jetzt, sammler, art_termin)
                except Abgelehnt as e:
                    r = f"abgelehnt:{e.code}"
                zaehler[r] = zaehler.get(r, 0) + 1
            for art in dict.fromkeys(f.art for f in sammler):
                teil = [f for f in sammler if f.art == art]
                buendeln = len(teil) > 1 and await _hat_objektliste(s, art)
                for g in ([teil] if buendeln else [[f] for f in teil]):
                    schluessel = g[0].schluessel if len(g) == 1 else f"{art}:sammel:" + hashlib.sha256(
                        "|".join(sorted(f.schluessel for f in g)).encode()).hexdigest()[:24]
                    await einreihen(s, art, [f.mail for f in g], werte, jetzt, schluessel=schluessel, frist=min(f.frist for f in g))
    return zaehler


async def _hat_objektliste(s: AsyncSession, art: str) -> bool:
    v = await s.get(Vorlage, art)
    return bool(v and "{{objektliste}}" in v.text)


def im_sendefenster(jetzt: datetime, werte: dict) -> bool:
    v = werte["versand"]
    t = jetzt.astimezone(ZoneInfo(werte["zeitzone"]))
    von, bis = (time.fromisoformat(v[k]) for k in ("fenster_von", "fenster_bis"))
    return t.isoweekday() in v["fenster_wochentage"] and von <= t.time() < bis


def naechstes_sendefenster(ab: datetime, werte: dict) -> datetime:
    """The first moment at or after `ab` when a mail may go out (send window, weekdays)."""
    v = werte["versand"]
    tz = ZoneInfo(werte["zeitzone"])
    von = time.fromisoformat(v["fenster_von"])
    t = ab.astimezone(tz)
    for _ in range(14):
        if im_sendefenster(t, werte):
            return t
        start = datetime.combine(t.date(), von, tz)
        if t < start and t.isoweekday() in v["fenster_wochentage"]:
            return start
        t = datetime.combine(t.date() + timedelta(days=1), von, tz)
    return t


async def versand_tick(s: AsyncSession, werte: dict, jetzt: datetime, echt: bool = False) -> dict[str, int]:
    """Rules are checked again right now. A mail that may go is marked `simuliert` — or, with Microsoft 365
    connected and switched on (`echt`), `sendet`: claimed for the mailbox, sent by app/vorgang/versand_m365.py.
    `gesendet_am` is then the moment it was released, not yet a proof."""
    raus = "sendet" if echt else "simuliert"
    tz = ZoneInfo(werte["zeitzone"])
    tag0 = datetime.combine(jetzt.astimezone(tz).date(), time.min, tz)
    heute = (await s.execute(select(func.count()).select_from(Postausgang).where(
        Postausgang.status.in_(RAUS), Postausgang.gesendet_am >= tag0,
        Postausgang.art.in_(LIMITIERT)))).scalar_one()
    rest = werte["versand"]["sendelimit_je_tag"] - heute
    fenster = im_sendefenster(jetzt, werte)
    mails = (await s.execute(select(Postausgang).where(
        Postausgang.status.in_(("wartet", "zurueckgestellt")), Postausgang.faellig_am <= jetzt)
        .order_by(Postausgang.faellig_am).with_for_update(skip_locked=True))).scalars().all()
    z = {raus: 0, "zurueckgestellt": 0, "ueberholt": 0, "blockiert": 0}
    geaendert: set[uuid.UUID] = set()
    for m in mails:
        objekte = (await s.execute(select(Objekt).join(PostausgangObjekt, PostausgangObjekt.objekt_id == Objekt.id)
                                   .where(PostausgangObjekt.postausgang_id == m.id))).scalars().all()
        geaendert |= {o.id for o in objekte}
        if m.art not in SOFORT and any(o.sperre for o in objekte):
            m.status, m.grund = "ueberholt", "Kontakt gesperrt – nicht gesendet."
        elif any(o.mail_unzustellbar for o in objekte) or not m.empfaenger:
            m.status, m.grund = "blockiert", "Keine zustellbare Mail-Adresse."
        elif m.art in SOFORT:
            m.status, m.gesendet_am, m.grund = raus, jetzt, None
        elif not fenster:
            m.status, m.grund = "zurueckgestellt", "Außerhalb des Sendefensters – geht im nächsten Fenster raus."
        elif m.art in LIMITIERT and rest <= 0:
            m.status, m.grund = "zurueckgestellt", "Tageslimit erreicht – geht morgen raus."
        else:
            m.status, m.gesendet_am, m.grund = raus, jetzt, None
            rest -= m.art in LIMITIERT
        z[m.status] = z.get(m.status, 0) + 1
    if geaendert:
        await s.flush()
        await aktualisiere_lage(s, list(geaendert), jetzt, werte["erstkontakt_ab_we"], "System")
    return z


# --- Tageslinks ------------------------------------------------------------------------------------
def tageslink_fenster(tag, tz: ZoneInfo) -> tuple[datetime, datetime]:
    return (datetime.combine(tag - timedelta(days=1), time(18), tz), datetime.combine(tag + timedelta(days=1), time(12), tz))


async def tageslink_ausstellen(s: AsyncSession, ressource_id: uuid.UUID, tag, werte: dict, jetzt: datetime, akteur: str,
                               ersetzen: bool = False) -> tuple[Tageslink, str]:
    r = await s.get(Ressource, ressource_id)
    if r is None or r.art != "erkunder" or not r.aktiv:
        raise Abgelehnt("nicht_gefunden", "Diesen aktiven Erkunder gibt es nicht.", 404)
    alt = (await s.execute(select(Tageslink).where(Tageslink.ressource_id == ressource_id, Tageslink.tag == tag,
                                                   Tageslink.gesperrt_am.is_(None)).with_for_update())).scalars().all()
    if alt and not ersetzen:
        raise Abgelehnt("tageslink_vorhanden", "Für diesen Tag gibt es schon einen Link. Neu ausstellen sperrt den alten – "
                        "auch den aus der Vorabendmail. Der Erkunder braucht dann den neuen Link.")
    for t in alt:
        t.gesperrt_am = jetzt
    tz = ZoneInfo(werte["zeitzone"])
    ab, bis = tageslink_fenster(tag, tz)
    token, h = neues_token()
    tid = uuid.uuid4()
    await s.execute(insert(Tageslink).values(id=tid, ressource_id=ressource_id, tag=tag, token_hash=h, gueltig_ab=ab, gueltig_bis=bis))
    await protokolliere(s, jetzt, "tageslink_ausgestellt", akteur, None, erkunder=r.name, tag=tag.isoformat(), ersetzt=len(alt))
    return await s.get(Tageslink, tid), token


async def tageslink_sperren(s: AsyncSession, tid: uuid.UUID, jetzt: datetime, akteur: str) -> None:
    t = await s.get(Tageslink, tid, with_for_update=True)
    if t is None:
        raise Abgelehnt("nicht_gefunden", "Diesen Link gibt es nicht.", 404)
    if t.gesperrt_am is None:
        t.gesperrt_am = jetzt
        await protokolliere(s, jetzt, "tageslink_gesperrt", akteur, None, tageslink_id=tid)


async def tageslink_aufloesen(s: AsyncSession, token: str, jetzt: datetime) -> Tageslink:
    t = (await s.execute(select(Tageslink).where(Tageslink.token_hash == token_hash(token)))).scalar_one_or_none()
    if t is None:
        raise Abgelehnt("link_ungueltig", "Dieser Link ist ungültig.", 404)
    if t.gesperrt_am is not None:
        raise Abgelehnt("gesperrt", "Dieser Link ist gesperrt. Bitte im Büro einen neuen anfordern.", 410)
    if not t.gueltig_ab <= jetzt < t.gueltig_bis:
        raise Abgelehnt("abgelaufen", "Dieser Link gilt nur vom Vorabend 18 Uhr bis zum Folgetag 12 Uhr.", 410)
    return t


async def tageslink_termine(s: AsyncSession, t: Tageslink, tz: ZoneInfo) -> list[Buchung]:
    tag0 = datetime.combine(t.tag, time.min, tz)
    return list((await s.execute(select(Buchung).where(
        Buchung.ressource_id == t.ressource_id, Buchung.art == "erkundung", Buchung.beginnt >= tag0,
        Buchung.beginnt < tag0 + timedelta(days=1), Buchung.status.in_(("bestaetigt", "erledigt", "konflikt")))
        .order_by(Buchung.beginnt))).scalars())


async def vorabend_tick(s: AsyncSession, werte: dict, jetzt: datetime) -> int:
    """From 18:00, issue tomorrow's link for every erkunder with appointments and queue it as a mail to them."""
    tz = ZoneInfo(werte["zeitzone"])
    lokal = jetzt.astimezone(tz)
    if lokal.hour < 18 or not werte["automatik"].get("tageslink_mail", True):
        return 0
    morgen = lokal.date() + timedelta(days=1)
    n = 0
    for r in (await s.execute(select(Ressource).where(Ressource.art == "erkunder", Ressource.aktiv.is_(True)))).scalars():
        schon = (await s.execute(select(func.count()).select_from(Tageslink).where(
            Tageslink.ressource_id == r.id, Tageslink.tag == morgen))).scalar_one()
        if schon:
            continue
        tag0 = datetime.combine(morgen, time.min, tz)
        termine = (await s.execute(select(func.count()).select_from(Buchung).where(
            Buchung.ressource_id == r.id, Buchung.status == "bestaetigt", Buchung.beginnt >= tag0,
            Buchung.beginnt < tag0 + timedelta(days=1)))).scalar_one()
        if not termine:
            continue
        t, token = await tageslink_ausstellen(s, r.id, morgen, werte, jetzt, "system")
        url = f"{werte['oeffentliche_url'].rstrip('/')}/t/{token}"
        await s.execute(insert(Postausgang).values(
            id=uuid.uuid4(), art="tageslink", objekt_id=None, empfaenger=r.email,
            betreff=f"Ihre Termine am {termin_text(tag0, tag0, tz).split(',')[0]}, {morgen:%d.%m.%Y} ({termine})",
            text=f"Hallo {r.name},\n\nmorgen haben Sie {_anz(termine, 'Erkundungstermin', 'Erkundungstermine')}. Alle Adressen und das Formular für die "
                 f"Ergebnisse finden Sie hier:\n\n{url}\n\nDer Link gilt bis morgen 12 Uhr. Bitte nicht weitergeben.",
            status="wartet" if r.email else "blockiert", grund=None if r.email else "Für den Erkunder ist keine Mail-Adresse hinterlegt.",
            erstellt_am=jetzt, faellig_am=jetzt, schluessel=f"tageslink:{t.id}", quelle="tli"))
        t.gesendet_am = jetzt if r.email else None
        t.gesendeter_stand = await _stand(s, t, tz) if r.email else None
        n += 1
    return n


async def _stand(s: AsyncSession, t: Tageslink, tz: ZoneInfo) -> list[list[str]]:
    """The day as the Erkunder knows it: which visits at what time (a result being entered is no change)."""
    return [[str(b.id), b.beginnt.isoformat()] for b in await tageslink_termine(s, t, tz) if b.status in ("bestaetigt", "erledigt")]


async def aenderung_tick(s: AsyncSession, werte: dict, jetzt: datetime) -> int:
    """After the evening mail, a change to that day (new visit, cancelled, moved) goes to the Erkunder once,
    with what is new and what is gone; the link counts it (spec 05 S18: „n× Änderung gemeldet“)."""
    tz = ZoneInfo(werte["zeitzone"])
    n = 0
    for t in (await s.execute(select(Tageslink).where(Tageslink.gesendet_am.is_not(None), Tageslink.gesperrt_am.is_(None),
                                                      Tageslink.gueltig_bis > jetzt).with_for_update())).scalars().all():
        jetzt_stand = await _stand(s, t, tz)
        if t.gesendeter_stand is None:  # sent before this existed (e.g. by Cockpit): start from now, no mail
            t.gesendeter_stand = jetzt_stand
            continue
        alt = t.gesendeter_stand
        if jetzt_stand == alt:
            continue
        r = await s.get(Ressource, t.ressource_id)
        vorher, nachher = {i: z for i, z in alt}, {i: z for i, z in jetzt_stand}
        zeilen = []
        for i, z in jetzt_stand:
            if vorher.get(i) != z:
                o = await s.get(Objekt, (await s.get(Buchung, uuid.UUID(i))).objekt_id)
                zeilen.append(f"Neu: {datetime.fromisoformat(z).astimezone(tz):%H:%M} {o.strasse}, {o.plz} {o.ort}")
        for i, z in alt:
            if nachher.get(i) != z:
                b = await s.get(Buchung, uuid.UUID(i))
                o = await s.get(Objekt, b.objekt_id) if b else None
                zeilen.append(f"Entfällt: {datetime.fromisoformat(z).astimezone(tz):%H:%M} {o.strasse if o else ''}".rstrip())
        t.gesendeter_stand, t.aenderungen = jetzt_stand, (t.aenderungen or 0) + 1
        await s.execute(insert(Postausgang).values(
            id=uuid.uuid4(), art="tageslink_aenderung", objekt_id=None, empfaenger=r.email,
            betreff=f"Änderung: Ihre Termine am {t.tag:%d.%m.%Y} ({len(jetzt_stand)})",
            text=f"Hallo {r.name},\n\nfür Ihre Termine am {t.tag:%d.%m.%Y} hat sich etwas geändert:\n\n" + "\n".join(f"• {z}" for z in zeilen)
                 + f"\n\nJetzt sind es {len(jetzt_stand)} Termine. Der Link aus der Vorabendmail zeigt schon den neuen Stand.",
            status="wartet" if r.email else "blockiert", grund=None if r.email else "Für den Erkunder ist keine Mail-Adresse hinterlegt.",
            erstellt_am=jetzt, faellig_am=jetzt, schluessel=f"tageslink_aenderung:{t.id}:{t.aenderungen}", quelle="tli"))
        n += 1
    return n



async def abendmail_tick(s: AsyncSession, werte: dict, jetzt: datetime) -> int:
    """From 18:00, after an Erkunder's last appointment of the day: one mail listing the visits that still
    have no result, with a fresh day link to enter them (05 S4/S20). Once per Erkunder and day."""
    tz = ZoneInfo(werte["zeitzone"])
    lokal = jetzt.astimezone(tz)
    if lokal.hour < 18 or not werte["automatik"].get("erkunder_abendmail", True):
        return 0
    tag0 = datetime.combine(lokal.date(), time.min, tz)
    n = 0
    for r in (await s.execute(select(Ressource).where(Ressource.art == "erkunder", Ressource.aktiv.is_(True)))).scalars():
        schluessel = f"abendmail:{r.id}:{lokal.date().isoformat()}"
        if (await s.execute(select(Postausgang.id).where(Postausgang.schluessel == schluessel))).first():
            continue
        termine = list((await s.execute(select(Buchung, Objekt).join(Objekt, Objekt.id == Buchung.objekt_id).where(
            Buchung.ressource_id == r.id, Buchung.art == "erkundung", Buchung.beginnt >= tag0,
            Buchung.beginnt < tag0 + timedelta(days=1), Buchung.status.in_(("bestaetigt", "erledigt")))
            .order_by(Buchung.beginnt))).all())
        if not termine or max(b.endet for b, _ in termine) > jetzt:
            continue  # nothing today, or the last visit is not over yet
        fehlt = [(b, o) for b, o in termine if b.status == "bestaetigt" and o.erkundung_ergebnis not in ("erfasst", "kein_zugang")]
        if not fehlt:
            continue
        _, token = await tageslink_ausstellen(s, r.id, lokal.date(), werte, jetzt, "system", ersetzen=True)
        url = f"{werte['oeffentliche_url'].rstrip('/')}/t/{token}"
        zeilen = "\n".join(f"• {b.beginnt.astimezone(tz):%H:%M} {o.strasse}, {o.plz} {o.ort}" for b, o in fehlt)
        await s.execute(insert(Postausgang).values(
            id=uuid.uuid4(), art="erkunder_abendmail", objekt_id=None, empfaenger=r.email,
            betreff=f"Heute {'fehlt' if len(fehlt) == 1 else 'fehlen'} noch {_anz(len(fehlt), 'Ergebnis', 'Ergebnisse')}",
            text=f"Hallo {r.name},\n\nfür diese Besuche von heute fehlt noch das Ergebnis:\n\n{zeilen}\n\n"
                 f"Bitte hier eintragen (gilt bis morgen 12 Uhr; der Link von heute früh gilt nicht mehr):\n{url}",
            status="wartet" if r.email else "blockiert", grund=None if r.email else "Für den Erkunder ist keine Mail-Adresse hinterlegt.",
            erstellt_am=jetzt, faellig_am=jetzt, schluessel=schluessel, quelle="tli"))
        n += 1
    return n


async def nachfass_tick(s: AsyncSession, werte: dict, jetzt: datetime) -> int:
    """„Anruf vor dem Termin“: a survey proposal still unanswered `anruf_vorlauf_tage` before its date goes on the
    call list, once per proposal. 0 switches it off."""
    tage = werte.get("anruf_vorlauf_tage") or 0
    if not tage:
        return 0
    kandidaten = (await s.execute(
        select(Buchung).join(Objekt, Objekt.id == Buchung.objekt_id).join(Projekt, Projekt.id == Objekt.projekt_id).where(
            Buchung.art == "erkundung", Buchung.status == "vorgeschlagen", Buchung.beginnt > jetzt,
            Buchung.beginnt <= jetzt + timedelta(days=tage), Objekt.sperre.is_(None), Projekt.status == "aktiv",
            Objekt.vorgang_status.not_in(tuple(aktionen.ABGESCHLOSSEN))))).scalars().all()
    n = 0
    for b in kandidaten:
        schon = (await s.execute(select(Klaerfall.id).where(
            Klaerfall.objekt_id == b.objekt_id, Klaerfall.grund == "anruf_nachfass",
            Klaerfall.details["buchung_id"].as_string() == str(b.id)).limit(1))).scalar_one_or_none()
        if schon:
            continue
        tz = ZoneInfo(werte["zeitzone"])
        await aktionen.klaerfall(s, b.objekt_id, "anruf_nachfass",
                                 f"Vorschlag {termin_text(b.beginnt, b.endet, tz)} ist noch unbestätigt – bitte anrufen.",
                                 jetzt, buchung_id=str(b.id))
        await protokolliere(s, jetzt, "anruf_nachfass_eroeffnet", "system", b.objekt_id, buchung_id=str(b.id))
        n += 1
    return n


async def lage_tick(s: AsyncSession, werte: dict, jetzt: datetime) -> int:
    """A proposal whose time or reservation passed changes what an object is waiting for, but nothing writes the
    object then. Recompute those of the last two days; returns how many objects changed their Lage."""
    seit = jetzt - timedelta(days=2)
    ids = (await s.execute(select(Buchung.objekt_id).where(
        Buchung.status.in_(("vorgeschlagen", "konflikt")),
        ((Buchung.beginnt > seit) & (Buchung.beginnt <= jetzt))
        | ((Buchung.reserviert_bis > seit) & (Buchung.reserviert_bis <= jetzt))).distinct())).scalars().all()
    if not ids:
        return 0
    return len(await aktualisiere_lage(s, list(ids), jetzt, werte["erstkontakt_ab_we"], "system"))
