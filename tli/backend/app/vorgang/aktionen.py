"""The survey (Erkundung) actions: propose, book, move, cancel, record, lock.

Each public function runs inside the caller's transaction and follows the governed order:
lock the object → check preconditions (raise `Abgelehnt`, nothing written) → write → re-read what was
written (postcondition) → protocol → recompute lage. Owner actions come through the booking link
(`akteur="kunde"`), office actions through the API (`akteur=<Mitarbeiter>`).

Cockpit bugs closed here (docs/paritaet): a lock really stops mails; a moved appointment always
notifies the owner; a cancellation releases the slot and is followed up; "kein Zugang" cancels the
booking and opens a Klärfall; a slot can never be booked twice (DB constraint, caught as `slot_vergeben`).
"""

from __future__ import annotations

import uuid
import dataclasses
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Abwesenheit, Buchung, Buchungslink, Erkundung, Klaerfall, Kontakt, Leiter, Objekt, Postausgang, PostausgangObjekt, Ressource,
)
from app.domain.aufwand import LEITUNGSWEGE, faustformel
from app.domain.ics import termin_ics
from app.planung.slots import Slot
from app.vorgang.basis import Abgelehnt, protokolliere, referenz, sperre_objekt, termin_text, token_hash
from app.vorgang.basis import neues_token
from app.vorgang.mails import MailObjekt, einreihen, empfaenger
from app.vorgang.planung import slots_fuer, vorschlag_fuer
from app.vorgang.zustand import aktualisiere_lage

ABGESCHLOSSEN = {"abgelehnt", "kontakt_ungueltig", "erledigt", "zugang_gescheitert"}


# --- helpers -----------------------------------------------------------------------------------
def links(werte: dict, token: str) -> tuple[str, str]:
    basis = werte["oeffentliche_url"].rstrip("/")
    return f"{basis}/b/{token}", f"{basis}/b/{token}?bestaetigen=1"


async def _neuer_link(s: AsyncSession, objekt_id: uuid.UUID, jetzt: datetime, tage: int,
                     entwerten: bool = True, art: str = "erkundung") -> tuple[str, datetime]:
    """A new link for the object. Only a new proposal retires the older links of the same kind (Cockpit R48);
    after a booking or a cancellation the owner's link keeps working and shows the current state."""
    if entwerten:
        await s.execute(update(Buchungslink).where(Buchungslink.objekt_id == objekt_id, Buchungslink.art == art,
                                                   Buchungslink.entwertet_am.is_(None)).values(entwertet_am=jetzt))
    token, h = neues_token()
    bis = jetzt + timedelta(days=tage)
    await s.execute(insert(Buchungslink).values(id=uuid.uuid4(), objekt_id=objekt_id, token_hash=h, erstellt_am=jetzt,
                                                gueltig_bis=bis, art=art))
    return token, bis


def antwort_bis(link_gueltig_bis: datetime, b: Buchung | None) -> datetime:
    """The date the mail asks for an answer by: the proposal is held only until reserviert_bis (Cockpit F27)."""
    return min(link_gueltig_bis, b.reserviert_bis) if b is not None and b.reserviert_bis else link_gueltig_bis


async def _buchung_anlegen(s: AsyncSession, objekt_id: uuid.UUID, slot: Slot, status: str, reserviert_bis: datetime | None) -> Buchung:
    bid = uuid.uuid4()
    if reserviert_bis is not None:
        reserviert_bis = min(reserviert_bis, slot.beginnt)  # never "held until" a day after the appointment itself
    try:
        async with s.begin_nested():
            await s.execute(insert(Buchung).values(
                id=bid, objekt_id=objekt_id, ressource_id=slot.ressource_id, art="erkundung", beginnt=slot.beginnt,
                endet=slot.endet, status=status, version=1, reserviert_bis=reserviert_bis))
    except IntegrityError:
        raise Abgelehnt("slot_vergeben", "Dieser Termin ist gerade vergeben worden. Bitte einen anderen wählen.") from None
    return await s.get(Buchung, bid)


async def _absagen(s: AsyncSession, b: Buchung, grund: str) -> None:
    b.status, b.abgesagt_grund, b.version = "abgesagt", grund, b.version + 1


async def _offene_vorschlaege(s: AsyncSession, objekt_id: uuid.UUID) -> list[Buchung]:
    return list((await s.execute(select(Buchung).where(
        Buchung.objekt_id == objekt_id, Buchung.art == "erkundung", Buchung.status.in_(("vorgeschlagen", "konflikt")),
    ).with_for_update())).scalars())


async def _bestaetigte(s: AsyncSession, objekt_id: uuid.UUID) -> list[Buchung]:
    return list((await s.execute(select(Buchung).where(
        Buchung.objekt_id == objekt_id, Buchung.art == "erkundung", Buchung.status == "bestaetigt",
    ).with_for_update())).scalars())


async def _leiter_setzen(s: AsyncSession, objekt_id: uuid.UUID, jetzt: datetime, abstand: int, neue_runde: bool) -> Leiter:
    l = await s.get(Leiter, (objekt_id, "erkundung"))
    if l is None:
        l = Leiter(objekt_id=objekt_id, art="erkundung", runde=1, stufe=0)
        s.add(l)
    elif neue_runde:
        l.runde += 1
    l.stufe, l.beendet, l.naechste_faellig, l.aktualisiert_am = 0, None, jetzt + timedelta(days=abstand), jetzt
    return l


async def _leiter_beenden(s: AsyncSession, objekt_id: uuid.UUID, grund: str, jetzt: datetime) -> None:
    await s.execute(update(Leiter).where(Leiter.objekt_id == objekt_id, Leiter.beendet.is_(None))
                    .values(beendet=grund, naechste_faellig=None, aktualisiert_am=jetzt))


BESTAETIGUNGEN = ("erkundung_bestaetigung", "bestaetigung")


async def _wartende_mails_ueberholen(s: AsyncSession, objekt_id: uuid.UUID, grund: str, auch_blockierte: bool = False,
                                     behalten: tuple[str, ...] = ()) -> None:
    """Unsent mails of this object will never go out now. A blocked one only if a newer mail replaces it.
    `behalten`: kinds that still go out (the confirmation of an appointment that stays)."""
    ids = select(PostausgangObjekt.postausgang_id).where(PostausgangObjekt.objekt_id == objekt_id)
    stati = ("wartet", "zurueckgestellt") + (("blockiert",) if auch_blockierte else ())
    # a cancellation always goes out: it takes the appointment out of the owner's calendar
    await s.execute(update(Postausgang).where(Postausgang.id.in_(ids), Postausgang.status.in_(stati),
                                              Postausgang.art.not_in(("erkundung_storno", "storno") + behalten))
                    .values(status="ueberholt", grund=grund))


async def _klaerfaelle_schliessen(s: AsyncSession, objekt_id: uuid.UUID, jetzt: datetime, durch: str) -> int:
    r = await s.execute(update(Klaerfall).where(Klaerfall.objekt_id == objekt_id, Klaerfall.offen.is_(True))
                        .values(offen=False, erledigt_am=jetzt, erledigt_durch=durch, version=Klaerfall.version + 1))
    return r.rowcount or 0


MAX_WEITERE = 20


def weitere_anhaengen(k: Klaerfall, text: str | None, am: datetime, **mehr) -> None:
    """Fold another case of the same object and reason into `k` (audit 06 wave 4): one card, nothing lost."""
    d = dict(k.details or {})
    d["wiederholt"] = d.get("wiederholt", 0) + 1
    d["weitere"] = ([*(d.get("weitere") or []), {"text": text, "am": am.isoformat(), **mehr}])[-MAX_WEITERE:]
    k.details, k.version = d, k.version + 1


async def klaerfall(s: AsyncSession, objekt_id: uuid.UUID | None, grund: str, text: str, jetzt: datetime, **details) -> None:
    if objekt_id is not None:
        da = (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == objekt_id, Klaerfall.grund == grund, Klaerfall.offen)
                              .order_by(Klaerfall.erstellt_am).limit(1).with_for_update())).scalar_one_or_none()
        if da is not None:
            weitere_anhaengen(da, text, jetzt)
            return
    await s.execute(insert(Klaerfall).values(id=uuid.uuid4(), objekt_id=objekt_id, grund=grund, text=text, offen=True,
                                             erstellt_am=jetzt, details=details, quelle="tli"))


async def _lage(s: AsyncSession, o: Objekt, werte: dict, jetzt: datetime, durch: str) -> None:
    o.version += 1
    await s.flush()
    await aktualisiere_lage(s, [o.id], jetzt, werte["erstkontakt_ab_we"], durch)


def _ics(b: Buchung, o: Objekt, werte: dict, absage: bool = False) -> str:
    return termin_ics(b.kalender_uid or b.id, b.version, b.beginnt, b.endet, "Glasfaser: technische Auskundung",
                      f"{o.strasse}, {o.plz} {o.ort}", f"Referenz {referenz(o.id)}", absage,
                      werte["absender"].get("kontakt_email") or None)


# --- Vorschau + Terminvorschlag ------------------------------------------------------------------
@dataclass
class Vorschau:
    moeglich: bool
    satz: str
    empfaenger: str | None = None
    vorschlag: Slot | None = None
    bisher: str | None = None
    hinweise: list[str] | None = None
    bestaetigung: str | None = None  # a sentence the user must explicitly confirm
    version: int = 0


async def vorschau(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, nicht_wahrgenommen: bool = False) -> Vorschau:
    o = await s.get(Objekt, objekt_id)
    if o is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Objekt gibt es nicht.", 404)
    tz = ZoneInfo(werte["zeitzone"])
    adresse, _ = await empfaenger(s, o.id)
    if o.vorgang_status in ABGESCHLOSSEN:
        return Vorschau(False, "Der Vorgang ist abgeschlossen und nimmt keinen Termin mehr an.", version=o.version)
    if o.sperre:
        return Vorschau(False, f"Der Kontakt ist gesperrt ({o.sperre_text or o.sperre}). Erst die Sperre aufheben.", version=o.version)
    if o.erkundung_status in ("erkundet", "nicht_noetig"):
        return Vorschau(False, "Die Erkundung ist schon erledigt.", version=o.version)
    if not adresse:
        return Vorschau(False, "Für dieses Objekt ist keine Mail-Adresse hinterlegt. Bitte zuerst eine eintragen.", version=o.version)
    if o.mail_unzustellbar:
        return Vorschau(False, "An diese Adresse kam die letzte Mail nicht an. Bitte erst die Mail-Adresse ändern.", version=o.version)
    bestaetigte = [b for b in await _bestaetigte(s, o.id)]
    if bestaetigte and not nicht_wahrgenommen:
        return Vorschau(False, "Es gibt schon einen bestätigten Termin. Umbuchen statt neu vorschlagen.", version=o.version)
    if nicht_wahrgenommen and not any(b.beginnt <= jetzt for b in bestaetigte):
        return Vorschau(False, "Es gibt keinen vergangenen bestätigten Termin, der nicht wahrgenommen wurde.", version=o.version)
    alt = await _offene_vorschlaege(s, o.id)
    ersetzt = {b.id for b in alt} | ({b.id for b in bestaetigte} if nicht_wahrgenommen else set())
    slot = await vorschlag_fuer(s, o, werte, jetzt, ohne_buchung=ersetzt)
    hinweise = []
    if slot is None:
        hinweise.append("Kein freier Erkunder-Termin im Horizont. Die Mail bittet, selbst einen Termin zu wählen.")
    if alt:
        hinweise.append("Der bisherige Vorschlag wird storniert; sein Link gilt nicht mehr.")
    offen = (await s.execute(select(Klaerfall.grund).where(Klaerfall.objekt_id == o.id, Klaerfall.offen.is_(True)))).scalars().all()
    bestaetigung = None
    if o.we < werte["erstkontakt_ab_we"]:
        bestaetigung = f"Das Objekt hat {o.we} WE, angeschrieben wird sonst erst ab {werte['erstkontakt_ab_we']} WE."
    elif offen:
        bestaetigung = "Zu diesem Objekt ist ein Klärfall offen. Trotzdem eine neue Anfrage senden?"
    return Vorschau(
        True, "Genau eine Mail mit einem neuen Terminvorschlag.", adresse, slot,
        termin_text(alt[0].beginnt, alt[0].endet, tz) if alt else None, hinweise, bestaetigung, o.version)


async def vorschlag_senden(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *,
                           erwartet: int, bestaetigt: bool = False, nicht_wahrgenommen: bool = False,
                           neue_runde: bool = True) -> Buchung | None:
    o = await sperre_objekt(s, objekt_id, erwartet)
    v = await vorschau(s, objekt_id, werte, jetzt, nicht_wahrgenommen)
    if not v.moeglich:
        raise Abgelehnt("nicht_moeglich", v.satz)
    if v.bestaetigung and not bestaetigt:
        raise Abgelehnt("bestaetigung_noetig", v.bestaetigung)
    ta = werte["terminart"]["erkundung"]
    if nicht_wahrgenommen:
        for b in await _bestaetigte(s, o.id):
            if b.beginnt <= jetzt:
                await _absagen(s, b, "nicht_wahrgenommen")
    for b in await _offene_vorschlaege(s, o.id):
        await _absagen(s, b, "ersetzt")
    await _wartende_mails_ueberholen(s, o.id, "Durch einen neuen Vorschlag ersetzt.", auch_blockierte=True)
    token, gueltig_bis = await _neuer_link(s, o.id, jetzt, ta["link_gueltig_tage"])
    buchung = None
    if v.vorschlag:
        buchung = await _buchung_anlegen(s, o.id, v.vorschlag, "vorgeschlagen",
                                         jetzt + timedelta(days=ta["antwortfrist_tage"]) if ta["antwortfrist_tage"] else None)
    vorher = o.erkundung_status
    o.erkundung_status, o.erkundung_ergebnis = "in_terminierung", "offen"
    leiter = await _leiter_setzen(s, o.id, jetzt, ta["stufen_abstand_tage"], neue_runde)
    link, bestaetigen = links(werte, token)
    tz = ZoneInfo(werte["zeitzone"])
    art = "erkundung_zweite_runde" if leiter.runde > 1 and not nicht_wahrgenommen else "erkundung_anfrage"
    mail = await einreihen(
        s, art, [MailObjekt(o, link, termin_text(buchung.beginnt, buchung.endet, tz) if buchung else None,
                            bestaetigen if buchung else None)],
        werte, jetzt, schluessel=f"{art}:{o.id}:{leiter.runde}:{buchung.id if buchung else jetzt.isoformat()}",
        frist=antwort_bis(gueltig_bis, buchung), faellig_am=jetzt + timedelta(minutes=ta.get("erste_stufe_minuten") or 0),
    )
    # postcondition: what we claim exists really exists
    if buchung is not None and (await s.get(Buchung, buchung.id)).status != "vorgeschlagen":
        raise Abgelehnt("postcondition", "Der Vorschlag wurde nicht gespeichert.", 500)
    await protokolliere(s, jetzt, "erkundung_angefragt", akteur, o.id, vorher, "in_terminierung",
                        buchung_id=buchung.id if buchung else None, link_gueltig_bis=gueltig_bis, runde=leiter.runde,
                        mail_id=mail.id, mail_status=mail.status, nicht_wahrgenommen=nicht_wahrgenommen)
    await _lage(s, o, werte, jetzt, akteur)
    return buchung


# --- Eigentümer über den Link --------------------------------------------------------------------
async def link_aufloesen(s: AsyncSession, token: str, jetzt: datetime) -> Buchungslink:
    l = (await s.execute(select(Buchungslink).where(Buchungslink.token_hash == token_hash(token)))).scalar_one_or_none()
    if l is None:
        raise Abgelehnt("link_unbekannt", "Diesen Link kennen wir nicht. Bitte prüfen Sie, ob er vollständig kopiert wurde.", 404)
    if l.entwertet_am is not None:
        raise Abgelehnt("link_ungueltig", "Dieser Link gilt nicht mehr. Sie haben inzwischen eine neuere Mail von uns erhalten – bitte nutzen Sie den Link darin.", 410)
    if l.gueltig_bis <= jetzt:
        raise Abgelehnt("link_abgelaufen", "Dieser Link ist abgelaufen. Bitte antworten Sie auf unsere Mail, wir melden uns mit einem neuen Termin.", 410)
    return l


async def buchen(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *,
                 beginnt: datetime | None = None, ressource_id: uuid.UUID | None = None,
                 erwartet: int | None = None, quelle: str = "link") -> Buchung:
    """Confirm the proposal (no slot given) or book/move to a chosen slot. Works for a first booking and a
    rebooking alike; the owner always gets a confirmation mail with the calendar entry."""
    o = await sperre_objekt(s, objekt_id, erwartet)
    if o.vorgang_status in ABGESCHLOSSEN:
        raise Abgelehnt("abgeschlossen", "Dieser Vorgang ist abgeschlossen und nimmt keinen Termin mehr an.")
    if o.sperre:
        raise Abgelehnt("gesperrt", "Ein Termin ist zurzeit nicht buchbar. Wir melden uns bei Ihnen.")
    if o.erkundung_status in ("erkundet", "nicht_noetig"):
        raise Abgelehnt("erledigt", "Die Erkundung für dieses Objekt ist bereits erledigt.")
    vorschlaege = await _offene_vorschlaege(s, o.id)
    bestaetigte = await _bestaetigte(s, o.id)
    tz = ZoneInfo(werte["zeitzone"])
    if beginnt is None:
        kandidat = next((b for b in vorschlaege if b.status == "vorgeschlagen" and b.beginnt > jetzt), None)
        if kandidat is None:
            raise Abgelehnt("kein_vorschlag", "Der vorgeschlagene Termin ist nicht mehr frei. Bitte wählen Sie einen anderen Termin.")
        kandidat.status, kandidat.version, kandidat.reserviert_bis = "bestaetigt", kandidat.version + 1, None
        neu, alt = kandidat, None
    else:
        ersetzt = {b.id for b in vorschlaege} | {b.id for b in bestaetigte}
        frei = await slots_fuer(s, o, werte, jetzt, von=beginnt.astimezone(tz).date(), bis=beginnt.astimezone(tz).date(),
                                ohne_buchung=ersetzt, nur_erkunder=ressource_id)
        slot = next((x for x in frei if x.beginnt == beginnt and (ressource_id is None or x.ressource_id == ressource_id)), None)
        if slot is None:
            raise Abgelehnt("slot_vergeben", "Dieser Termin ist nicht mehr frei. Bitte wählen Sie einen anderen.")
        # an inherited double booking that the owner had confirmed counts as the old appointment too
        alt = bestaetigte[0] if bestaetigte else next(
            (b for b in vorschlaege if b.status == "konflikt" and b.status_vor_konflikt == "bestaetigt"), None)
        for b in vorschlaege + bestaetigte:
            await _absagen(s, b, "umgebucht" if b.status == "bestaetigt" else "ersetzt")
        await s.flush()
        neu = await _buchung_anlegen(s, o.id, slot, "bestaetigt", None)
        if alt is not None:  # the owner's calendar moves the event it already has
            neu.kalender_uid = alt.kalender_uid or str(alt.id)
    vorher = o.erkundung_status
    o.erkundung_status, o.erkundung_ergebnis = "terminiert", "offen"
    await _leiter_beenden(s, o.id, "gebucht", jetzt)
    await _wartende_mails_ueberholen(s, o.id, "Termin ist gebucht.")
    geschlossen = await _klaerfaelle_schliessen(s, o.id, jetzt, "Eigentümer über den Link" if akteur == "kunde" else akteur)
    token, _ = await _neuer_link(s, o.id, jetzt, werte["terminart"]["erkundung"]["link_gueltig_tage"] + 60, entwerten=False)
    link, _ = links(werte, token)
    await s.flush()
    mail = await einreihen(s, "erkundung_bestaetigung", [MailObjekt(o, link)], werte, jetzt,
                           schluessel=f"bestaetigung:{neu.id}:{neu.version}", termin=(neu.beginnt, neu.endet),
                           ics=_ics(neu, o, werte))
    if (await s.get(Buchung, neu.id)).status != "bestaetigt":
        raise Abgelehnt("postcondition", "Der Termin wurde nicht bestätigt.", 500)
    art = "buchung_umgebucht" if alt else "buchung_bestaetigt"
    await protokolliere(s, jetzt, art, akteur, o.id, vorher, "terminiert", buchung_id=neu.id,
                        termin=neu.beginnt, termin_alt=alt.beginnt if alt else None, quelle=quelle,
                        klaerfaelle_erledigt=geschlossen, mail_id=mail.id)
    await _lage(s, o, werte, jetzt, "Eigentümer über den Link" if akteur == "kunde" else akteur)
    return neu


async def absagen(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *,
                  grund: str, erwartet: int | None = None, mail: bool = True) -> None:
    o = await sperre_objekt(s, objekt_id, erwartet)
    _nicht_erledigt(o)
    betroffen = await _bestaetigte(s, o.id) + await _offene_vorschlaege(s, o.id)
    if not betroffen:
        raise Abgelehnt("kein_termin", "Es gibt keinen Termin, der abgesagt werden könnte.")
    war_bestaetigt = next((b for b in betroffen if b.status == "bestaetigt"), None)
    for b in betroffen:
        await _absagen(s, b, grund)
    vorher = o.erkundung_status
    o.erkundung_status = "offen"
    await _leiter_beenden(s, o.id, "abgesagt", jetzt)
    await _wartende_mails_ueberholen(s, o.id, "Termin wurde abgesagt.")
    await s.flush()
    if mail and war_bestaetigt:
        token, _ = await _neuer_link(s, o.id, jetzt, werte["terminart"]["erkundung"]["link_gueltig_tage"], entwerten=False)
        await einreihen(s, "erkundung_storno", [MailObjekt(o, links(werte, token)[0])], werte, jetzt,
                        schluessel=f"storno:{war_bestaetigt.id}", termin=(war_bestaetigt.beginnt, war_bestaetigt.endet),
                        ics=_ics(war_bestaetigt, o, werte, absage=True))
    # A cancellation is never the end of the story: someone follows up (Cockpit left these silent).
    await klaerfall(s, o.id, "absage_nachfass", f"Termin abgesagt ({grund}) – neuen Termin klären.", jetzt)
    await protokolliere(s, jetzt, "erkundung_storniert", akteur, o.id, vorher, "offen", grund=grund,
                        buchungen=[str(b.id) for b in betroffen])
    await _lage(s, o, werte, jetzt, akteur)


def _nicht_erledigt(o: Objekt) -> None:
    if o.erkundung_status in ("erkundet", "nicht_noetig"):
        raise Abgelehnt("erledigt", "Die Erkundung für dieses Haus ist schon erledigt.")


async def storno_mail(s: AsyncSession, o: Objekt, b: Buchung, werte: dict, jetzt: datetime) -> None:
    """Tell the owner a confirmed appointment is off, with the calendar cancellation."""
    token, _ = await _neuer_link(s, o.id, jetzt, werte["terminart"]["erkundung"]["link_gueltig_tage"], entwerten=False)
    await s.flush()
    await einreihen(s, "erkundung_storno", [MailObjekt(o, links(werte, token)[0])], werte, jetzt,
                    schluessel=f"storno:{b.id}", termin=(b.beginnt, b.endet), ics=_ics(b, o, werte, absage=True))


async def rueckruf(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, nachricht: str | None) -> None:
    o = await sperre_objekt(s, objekt_id)
    _nicht_erledigt(o)
    for b in await _offene_vorschlaege(s, o.id):
        await _absagen(s, b, "rueckruf_gewuenscht")
    await _leiter_beenden(s, o.id, "rueckruf", jetzt)
    await _wartende_mails_ueberholen(s, o.id, "Eigentümer möchte angerufen werden.", behalten=BESTAETIGUNGEN)
    await klaerfall(s, o.id, "rueckruf", "Kein Termin passt. Bitte zurückrufen." + (f" Nachricht: {nachricht}" if nachricht else ""), jetzt)
    await protokolliere(s, jetzt, "tour_rueckruf", "kunde", o.id, nachricht=nachricht)
    await _lage(s, o, werte, jetzt, "Eigentümer über den Link")


# --- Erkundung erfassen ----------------------------------------------------------------------------
@dataclass
class Befund:
    leitungsweg: str
    geschosse: int
    we_bestaetigt: int
    aufwand_stunden: float | None  # None: the server's suggestion (experience table, else rule of thumb)
    zugang_keller: bool = False
    zugang_treppenhaus: bool = False
    zugang_wohnung: bool = False
    eigentuemer_art: str = "unbekannt"
    notiz: str | None = None

    def pruefe(self) -> dict[str, str]:
        f = {}
        if self.leitungsweg not in LEITUNGSWEGE:
            f["leitungsweg"] = "Bitte den Leitungsweg wählen."
        if not 1 <= self.geschosse <= 60:
            f["geschosse"] = "Bitte die Zahl der Geschosse angeben (1 bis 60)."
        if not 0 <= self.we_bestaetigt <= 999:
            f["we_bestaetigt"] = "Bitte die Zahl der Wohneinheiten angeben (0 bis 999)."
        if self.aufwand_stunden is not None and not 0 < self.aufwand_stunden <= 1000:
            f["aufwand_stunden"] = "Bitte die Personenstunden angeben: mehr als 0 und höchstens 1000, z. B. 6,5."
        if self.eigentuemer_art not in ("privat", "weg", "hausverwaltung", "unternehmen", "unbekannt"):
            f["eigentuemer_art"] = "Unbekannte Eigentümerart."
        if self.notiz and len(self.notiz) > 2000:
            f["notiz"] = "Höchstens 2000 Zeichen."
        return f


class Feldfehler(Abgelehnt):
    def __init__(self, felder: dict[str, str]) -> None:
        super().__init__("ungueltig", "Bitte die markierten Felder prüfen.", 422)
        self.felder = felder


async def erkundung_erfassen(s: AsyncSession, objekt_id: uuid.UUID, befund: Befund, werte: dict, jetzt: datetime,
                             akteur: str, ueber: str, erwartet: int | None = None) -> Erkundung:
    if fehler := befund.pruefe():
        raise Feldfehler(fehler)
    o = await sperre_objekt(s, objekt_id, erwartet)
    from app.vorgang.erfahrung import systemwert

    vorschlag = await systemwert(s, befund.we_bestaetigt, befund.leitungsweg, befund.geschosse, werte)
    if befund.aufwand_stunden is None:
        befund = dataclasses.replace(befund, aufwand_stunden=vorschlag.stunden)
    eid = uuid.uuid4()
    await s.execute(insert(Erkundung).values(
        id=eid, objekt_id=o.id, erfasst_am=jetzt, leitungsweg=befund.leitungsweg, geschosse=befund.geschosse,
        we_bestaetigt=befund.we_bestaetigt, aufwand_stunden=befund.aufwand_stunden, notiz=befund.notiz,
        zugang_keller=befund.zugang_keller, zugang_treppenhaus=befund.zugang_treppenhaus, zugang_wohnung=befund.zugang_wohnung,
        eigentuemer_art=befund.eigentuemer_art, aufwand_vorschlag=vorschlag.stunden, aufwand_vorschlag_quelle=vorschlag.quelle,
        erfasst_ueber=ueber, erfasst_von=akteur))
    tz = ZoneInfo(werte["zeitzone"])
    for b in await _bestaetigte(s, o.id):
        if b.beginnt.astimezone(tz).date() <= jetzt.astimezone(tz).date():
            b.status, b.version = "erledigt", b.version + 1
        else:  # recorded before a later appointment: it is not needed any more, and the owner hears so
            await _absagen(s, b, "schon_erkundet")
            await storno_mail(s, o, b, werte, jetzt)
    for b in await _offene_vorschlaege(s, o.id):
        await _absagen(s, b, "schon_erkundet")
    vorher = o.erkundung_status
    o.erkundung_status, o.erkundung_ergebnis = "erkundet", "erfasst"
    if befund.eigentuemer_art != "unbekannt":
        o.eigentuemer_art = befund.eigentuemer_art
    await _leiter_beenden(s, o.id, "erkundet", jetzt)
    await protokolliere(s, jetzt, "erkundung_erfasst", akteur, o.id, vorher, "erkundet", erfasst_ueber=ueber,
                        leitungsweg=befund.leitungsweg, geschosse=befund.geschosse, we_bestaetigt=befund.we_bestaetigt,
                        aufwand_personenstunden=befund.aufwand_stunden, aufwand_vorschlag=vorschlag.stunden)
    await _lage(s, o, werte, jetzt, akteur)
    return await s.get(Erkundung, eid)


async def kein_zugang(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, ueber: str,
                      grund: str, art: str = "kein_zugang") -> None:
    o = await sperre_objekt(s, objekt_id)
    termine = [b for b in await _bestaetigte(s, o.id) if b.beginnt <= jetzt + timedelta(hours=12)]
    if not termine:
        raise Abgelehnt("kein_termin", "Es gibt keinen heutigen oder vergangenen bestätigten Termin für dieses Objekt.")
    for b in termine:
        await _absagen(s, b, art)
    vorher = o.erkundung_status
    o.erkundung_status, o.erkundung_ergebnis = "offen", "kein_zugang"
    label = "Niemand angetroffen" if art == "niemand_angetroffen" else "Kein Zugang"
    await klaerfall(s, o.id, "erkundung_kein_zugang", f"{label} bei der Erkundung – neuen Termin klären." + (f" „{grund}“" if grund else ""),
                    jetzt, buchung_id=str(termine[0].id))
    await protokolliere(s, jetzt, "erkundung_kein_zugang", akteur, o.id, vorher, "offen", grund=grund, variante=art, erfasst_ueber=ueber)
    await _lage(s, o, werte, jetzt, akteur)


async def ohne_erkundung(s: AsyncSession, objekt_id: uuid.UUID, stunden: float, werte: dict, jetzt: datetime, akteur: str,
                         erwartet: int | None = None) -> None:
    if not 0 < stunden <= 1000:
        raise Feldfehler({"aufwand_stunden": "Bitte die Personenstunden angeben: mehr als 0 und höchstens 1000."})
    o = await sperre_objekt(s, objekt_id, erwartet)
    if o.erkundung_ergebnis == "erfasst":
        raise Abgelehnt("schon_erfasst", "Die Erkundung ist schon erfasst.")
    bestaetigte = [b for b in await _bestaetigte(s, o.id) if b.beginnt > jetzt]
    for b in await _offene_vorschlaege(s, o.id) + await _bestaetigte(s, o.id):
        await _absagen(s, b, "ohne_erkundung")
    vorher = o.erkundung_status
    o.erkundung_status, o.erkundung_ergebnis = "nicht_noetig", "nicht_noetig"
    await _leiter_beenden(s, o.id, "nicht_noetig", jetzt)
    await _wartende_mails_ueberholen(s, o.id, "Ohne Erkundung freigegeben.")
    for b in bestaetigte:
        await storno_mail(s, o, b, werte, jetzt)
    await protokolliere(s, jetzt, "erkundung_nicht_noetig", akteur, o.id, vorher, "nicht_noetig", aufwand_personenstunden=stunden)
    await _lage(s, o, werte, jetzt, akteur)


async def erkundung_wieder_noetig(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str,
                                  erwartet: int | None = None) -> None:
    o = await sperre_objekt(s, objekt_id, erwartet)
    if o.erkundung_status != "nicht_noetig":
        raise Abgelehnt("nicht_moeglich", "Die Erkundung ist nicht als „nicht nötig“ markiert.")
    o.erkundung_status, o.erkundung_ergebnis = "offen", "offen"
    await protokolliere(s, jetzt, "erkundung_wieder_noetig", akteur, o.id, "nicht_noetig", "offen")
    await _lage(s, o, werte, jetzt, akteur)


# --- Sperre + Kontakt ------------------------------------------------------------------------------
async def sperren(s: AsyncSession, objekt_id: uuid.UUID, grund: str, werte: dict, jetzt: datetime, akteur: str,
                  erwartet: int | None = None, *, sperre: str = "von_hand", quelle: str = "hand") -> None:
    if not grund.strip():
        raise Feldfehler({"grund": "Bitte einen Grund angeben."})
    o = await sperre_objekt(s, objekt_id, erwartet)
    if o.sperre:
        raise Abgelehnt("schon_gesperrt", "Der Kontakt ist schon gesperrt.")
    o.sperre, o.sperre_text, o.sperre_quelle = sperre, grund.strip(), quelle
    await _leiter_beenden(s, o.id, "sperre", jetzt)
    await _wartende_mails_ueberholen(s, o.id, "Kontakt gesperrt.", behalten=BESTAETIGUNGEN)
    # Open proposals stay reserved; the link answers "zurzeit nicht buchbar" while the lock holds.
    await protokolliere(s, jetzt, "kontakt_sperre_gesetzt", akteur, o.id, "frei", sperre, grund=grund.strip())
    await _lage(s, o, werte, jetzt, akteur)


async def entsperren(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str,
                     erwartet: int | None = None) -> None:
    o = await sperre_objekt(s, objekt_id, erwartet)
    if not o.sperre:
        raise Abgelehnt("nicht_gesperrt", "Der Kontakt ist nicht gesperrt.")
    vorher = o.sperre
    o.sperre = o.sperre_text = o.sperre_quelle = None
    await protokolliere(s, jetzt, "kontakt_sperre_aufgehoben", akteur, o.id, vorher, "frei")
    await _lage(s, o, werte, jetzt, akteur)


async def mail_adresse_aendern(s: AsyncSession, objekt_id: uuid.UUID, adresse: str, werte: dict, jetzt: datetime,
                               akteur: str, erwartet: int | None = None) -> str | None:
    adresse = adresse.strip()
    if "@" not in adresse or " " in adresse or "." not in adresse.split("@")[-1]:
        raise Feldfehler({"adresse": "Das ist keine gültige Mail-Adresse."})
    o = await sperre_objekt(s, objekt_id, erwartet)
    k = (await s.execute(select(Kontakt).where(Kontakt.objekt_id == o.id, Kontakt.rolle == "haupt"))).scalar_one_or_none()
    if k is None:
        k = Kontakt(id=uuid.uuid4(), objekt_id=o.id, rolle="haupt")
        s.add(k)
    alt, k.email = k.email, adresse
    o.mail_unzustellbar = False
    ids = select(PostausgangObjekt.postausgang_id).where(PostausgangObjekt.objekt_id == o.id)
    await s.execute(update(Postausgang).where(Postausgang.id.in_(ids), Postausgang.status.in_(("wartet", "zurueckgestellt", "blockiert")),
                                              Postausgang.empfaenger.is_distinct_from(adresse)).values(empfaenger=adresse))
    # a mail blocked only for lack of an address can go now (one blocked by its template stays blocked)
    await s.execute(update(Postausgang).where(Postausgang.id.in_(ids), Postausgang.status == "blockiert",
                                              Postausgang.text.is_not(None), Postausgang.grund.like("%keine Mail-Adresse%"))
                    .values(status="wartet", grund=None))
    await protokolliere(s, jetzt, "kontakt_adresse_geaendert", akteur, o.id, alt, adresse)
    await _lage(s, o, werte, jetzt, akteur)
    return alt


async def ressource_name(s: AsyncSession, rid: uuid.UUID) -> str:
    r = await s.get(Ressource, rid)
    return r.name if r else "—"


# --- geerbte Doppelbuchungen -----------------------------------------------------------------------
async def konflikt_loesen(s: AsyncSession, objekt_id: uuid.UUID, buchung_id: uuid.UUID, entscheidung: str, werte: dict,
                          jetzt: datetime, akteur: str, erwartet: int | None = None) -> None:
    """An inherited double booking (Cockpit). `behalten` makes it live again — only if the slot is free now
    (the database decides); `absagen` cancels it and tells the owner if it had been confirmed. Moving it to
    another time is the ordinary „Termin festlegen“."""
    o = await sperre_objekt(s, objekt_id, erwartet)
    b = (await s.execute(select(Buchung).where(Buchung.id == buchung_id, Buchung.objekt_id == o.id).with_for_update())).scalar_one_or_none()
    if b is None or b.status != "konflikt":
        raise Abgelehnt("kein_konflikt", "Dieser Termin ist keine offene Doppelbuchung.")
    war = b.status_vor_konflikt or "vorgeschlagen"
    if entscheidung == "behalten":
        try:
            async with s.begin_nested():
                b.status, b.version = war, b.version + 1
                await s.flush()
        except IntegrityError:
            raise Abgelehnt("slot_vergeben", "Der andere Termin in dieser Zeit steht noch. Erst ihn verlegen oder absagen – "
                            "oder diesen Termin verlegen.") from None
        b.status_vor_konflikt = None
        if war == "bestaetigt":
            o.erkundung_status = "terminiert"
    elif entscheidung == "absagen":
        b.status, b.abgesagt_grund, b.version = "abgesagt", "doppelbuchung", b.version + 1
        if war == "bestaetigt" and b.beginnt > jetzt:
            token, _ = await _neuer_link(s, o.id, jetzt, werte["terminart"]["erkundung"]["link_gueltig_tage"], entwerten=False)
            await s.flush()
            await einreihen(s, "erkundung_storno", [MailObjekt(o, links(werte, token)[0])], werte, jetzt,
                            schluessel=f"storno:{b.id}", termin=(b.beginnt, b.endet), ics=_ics(b, o, werte, absage=True))
            await klaerfall(s, o.id, "absage_nachfass", "Doppelbuchung abgesagt – neuen Termin klären.", jetzt)
        lebt = (await s.execute(select(Buchung.id).where(Buchung.objekt_id == o.id, Buchung.art == "erkundung",
                                                         Buchung.status.in_(("bestaetigt", "vorgeschlagen"))))).first()
        if not lebt and o.erkundung_status in ("terminiert", "in_terminierung"):
            o.erkundung_status = "offen"
    else:
        raise Abgelehnt("ungueltig", "Entscheidung muss „behalten“ oder „absagen“ sein.", 422)
    await s.execute(update(Klaerfall).where(Klaerfall.objekt_id == o.id, Klaerfall.offen.is_(True), Klaerfall.grund == "doppelbuchung")
                    .values(offen=False, erledigt_am=jetzt, erledigt_durch=akteur))
    await protokolliere(s, jetzt, "doppelbuchung_geloest", akteur, o.id, "konflikt", b.status, buchung_id=b.id, entscheidung=entscheidung)
    await _lage(s, o, werte, jetzt, akteur)


# --- Abwesenheit eines Erkunders -------------------------------------------------------------------
@dataclass
class AbwesenheitFolgen:
    vorschlaege: list[tuple[uuid.UUID, datetime]]  # (objekt, termin): get a new proposal automatically
    bestaetigte: list[tuple[uuid.UUID, datetime]]  # (objekt, termin): the owner agreed — a human rebooks


async def abwesenheit_folgen(s: AsyncSession, ressource_id: uuid.UUID, von, bis, werte: dict) -> AbwesenheitFolgen:
    tz = ZoneInfo(werte["zeitzone"])
    a = datetime.combine(von, datetime.min.time(), tz)
    e = datetime.combine(bis + timedelta(days=1), datetime.min.time(), tz)
    rows = (await s.execute(select(Buchung).where(Buchung.ressource_id == ressource_id, Buchung.beginnt < e, Buchung.endet > a,
                                                  Buchung.status.in_(("vorgeschlagen", "bestaetigt"))))).scalars().all()
    # an installation over several days is hit only if one of its working days falls into the absence
    rows = [b for b in rows if not b.tage or any(von.isoformat() <= d <= bis.isoformat() for d in b.tage)]
    return AbwesenheitFolgen([(b.objekt_id, b.beginnt) for b in rows if b.status == "vorgeschlagen"],
                             [(b.objekt_id, b.beginnt) for b in rows if b.status == "bestaetigt"])


async def termine_entziehen(s: AsyncSession, f: AbwesenheitFolgen, grund: str, ursache, werte: dict, jetzt: datetime, akteur: str) -> None:
    """A slot is no longer available (absence, holiday, removed working window). Must run after the change is
    flushed, so a new proposal cannot land on the same slot. Open proposals get a new one (one mail each);
    confirmed appointments become a Klärfall – the owner agreed to a time, only a person may move it."""
    from app.vorgang import installation  # installation builds on this module

    tz = ZoneInfo(werte["zeitzone"])
    for oid, termin in f.vorschlaege:
        o = await s.get(Objekt, oid)
        art = (await s.execute(select(Buchung.art).where(Buchung.objekt_id == oid, Buchung.beginnt == termin).limit(1))).scalar()
        try:
            async with s.begin_nested():
                if art == "installation":
                    await installation.vorschlag_senden(s, oid, werte, jetzt, akteur, erwartet=None, neue_runde=False)
                else:
                    await vorschlag_senden(s, oid, werte, jetzt, akteur, erwartet=None, bestaetigt=True, neue_runde=False)
        except Abgelehnt as e:
            await klaerfall(s, oid, grund, f"{ursache(termin.astimezone(tz))}; neuer Vorschlag ging nicht: {e.satz}", jetzt)
            await _lage(s, o, werte, jetzt, akteur)
    for oid, termin in f.bestaetigte:
        await klaerfall(s, oid, grund, f"{ursache(termin.astimezone(tz))} – bestätigten Termin mit dem Eigentümer umbuchen.", jetzt)
        await _lage(s, await s.get(Objekt, oid), werte, jetzt, akteur)


async def abwesenheit_anlegen(s: AsyncSession, ressource_id: uuid.UUID, von, bis, grund: str, werte: dict, jetzt: datetime,
                              akteur: str) -> AbwesenheitFolgen:
    """Cockpit let 38 bookings stand on a sick day. Here: open proposals in the period get a new one
    (one mail each), confirmed appointments become a Klärfall for the office to rebook with the owner."""
    if bis < von:
        raise Feldfehler({"bis": "„Bis“ liegt vor „von“."})
    r = await s.get(Ressource, ressource_id)
    if r is None:
        raise Abgelehnt("nicht_gefunden", "Diesen Erkunder oder Trupp gibt es nicht.", 404)
    f = await abwesenheit_folgen(s, ressource_id, von, bis, werte)
    await s.execute(insert(Abwesenheit).values(id=uuid.uuid4(), ressource_id=ressource_id, von=von, bis=bis, grund=grund or None))
    await s.flush()
    await termine_entziehen(s, f, "trupp_abwesend" if r.art == "trupp" else "erkunder_abwesend",
                            lambda t: f"{r.name} ist am {t:%d.%m.%Y} abwesend", werte, jetzt, akteur)
    await protokolliere(s, jetzt, "erkunder_abwesenheit_angelegt", akteur, None, erkunder=r.name, von=von.isoformat(),
                        bis=bis.isoformat(), grund=grund, vorschlaege_ersetzt=len(f.vorschlaege), termine_zu_klaeren=len(f.bestaetigte))
    return f
