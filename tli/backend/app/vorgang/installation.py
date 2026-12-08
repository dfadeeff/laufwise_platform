"""The installation (NE4) actions: release, propose, book, move, cancel, report back (stage 2).

Same governed order as the survey (aktionen.py): lock → precondition → write → re-read → protocol → lage.
Every write that takes Trupp time first takes one advisory lock, so two proposals can never both squeeze
into the last 4 WE of a Trupp-Tag; the overlap constraint on `buchung` guards the times themselves.

Customer requirements closed here (Bot Optimierung §13–§15, Standard V1 §6/§7):
- Installation starts only for released objects (Cockpit: „Installation freigeben“), by default only surveyed ones.
- Two objects a day in fixed half days; large objects take whole or several working days (planung/installation.py).
- Access check before the final confirmation: where the line runs through the flats (Wohnungssteiger), the
  booking is refused until someone confirms that all affected flats are accessible. Cockpit had no such check.
- The Trupp reports back „erledigt“ (with real hours, which the effort estimate learns from) or
  „kein Zugang“ (→ new date needed, Klärfall).
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Abwesenheit, Buchung, Erkundung, Klaerfall, Leiter, Objekt, Projekt, Ressource
from app.domain.aufwand import Schaetzung, faustformel, vorlaeufig
from app.domain.ics import termin_ics
from app.planung.installation import Bedarf, Belegt, Kandidat, Regeln, Trupp, bester, kandidaten, umfang
from app.planung.slots import Fenster, werktage_spaeter
from app.vorgang import aktionen
from app.vorgang.basis import MONAT, WOCHENTAG, Abgelehnt, protokolliere, referenz, sperre_objekt
from app.vorgang.mails import MailObjekt, einreihen, empfaenger
from app.vorgang.planung import _strasse, feiertage, mit_outlook
from app.vorgang.zustand import aktualisiere_lage

ART = "installation"
LIVE = ("vorgeschlagen", "bestaetigt", "konflikt")
PLANBAR = ("offen", "in_terminierung", "zugang_gescheitert")
STATUS_TEXT = {
    "gesperrt": "Wartet auf Freigabe", "offen": "Offen", "in_terminierung": "Termin angefragt", "terminiert": "Termin steht",
    "erledigt": "Installiert", "zugang_gescheitert": "Kein Zugang – neuer Termin nötig",
}
PLANUNGS_SPERRE = 7401  # pg advisory lock: one writer at a time decides on Trupp-Tag capacity


# --- reading -----------------------------------------------------------------------------------------
def _minute(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def regeln(werte: dict) -> Regeln:
    t, k, w = werte["installation_tag"], werte["kapazitaet"], werte["we_regel"]
    halbtage = ((_minute(t["beginn"]), _minute(t["teilung"])), (_minute(t["teilung"]), _minute(t["ende"])))
    return Regeln(personen_je_trupp=k["personen_je_trupp"], stunden_je_tag=float(k["stunden_je_tag"]),
                  max_objekte_je_tag=min(k["max_objekte_je_einsatztag"], len(halbtage)),
                  max_we_je_tag=w["max_pro_trupp_tag"], alleine_ab_we=w["exklusiv_ab_we"], halbtage=halbtage)



def tz_von(werte: dict):
    from zoneinfo import ZoneInfo
    return ZoneInfo(werte["zeitzone"])


def dauer_text(beginnt: datetime, endet: datetime, tage: list | None) -> str:
    """{{dauer}} for installation mails: several days → „N Arbeitstage“, a full day → „1 Arbeitstag“, else hours."""
    if tage and len(tage) > 1:
        return f"{len(tage)} Arbeitstage"
    stunden = round((endet - beginnt).total_seconds() / 3600)
    return "1 Arbeitstag" if stunden >= 8 else f"etwa {max(stunden, 1)} Stunde{'n' if stunden != 1 else ''}"


def zeitraum_text(beginnt: datetime, tage: list | None, tz) -> str:
    """{{zeitraum}}: the day, or first to last day of a multi-day installation."""
    erster = beginnt.astimezone(tz).date()
    letzter = date.fromisoformat(tage[-1]) if tage and len(tage) > 1 else erster
    if letzter == erster:
        return f"{WOCHENTAG[erster.weekday()]}, {erster.day}. {MONAT[erster.month - 1]} {erster.year}"
    return (f"{WOCHENTAG[erster.weekday()]}, {erster.day}. {MONAT[erster.month - 1]}, bis "
            f"{WOCHENTAG[letzter.weekday()]}, {letzter.day}. {MONAT[letzter.month - 1]} {letzter.year}")

async def letzte_erkundung(s: AsyncSession, objekt_id: uuid.UUID) -> Erkundung | None:
    return (await s.execute(select(Erkundung).where(Erkundung.objekt_id == objekt_id)
                            .order_by(Erkundung.erfasst_am.desc()).limit(1))).scalar_one_or_none()


async def schaetzung(s: AsyncSession, o: Objekt, werte: dict) -> tuple[Schaetzung, Erkundung | None]:
    """Person-hours: what the surveyor entered > a released experience cell > the rule of thumb > provisional by WE."""
    from app.vorgang.erfahrung import systemwert

    e = await letzte_erkundung(s, o.id)
    if e and e.aufwand_stunden:
        return Schaetzung(float(e.aufwand_stunden), "erkundung"), e
    if e and e.leitungsweg and e.we_bestaetigt:
        return await systemwert(s, e.we_bestaetigt, e.leitungsweg, e.geschosse, werte), e
    return vorlaeufig(o.we, werte["aufwand"]), e


def zugang_noetig(e: Erkundung | None) -> bool:
    """Optimierung §4B/§15: a riser through the flats fails if one flat on the way is closed."""
    return bool(e and e.leitungsweg == "wohnungssteiger")


async def trupps(s: AsyncSession, nur: uuid.UUID | None = None) -> list[Trupp]:
    q = select(Ressource).where(Ressource.art == "trupp", Ressource.aktiv.is_(True)).order_by(Ressource.name)
    if nur:
        q = q.where(Ressource.id == nur)
    rs = (await s.execute(q)).scalars().all()
    weg = (await s.execute(select(Abwesenheit).where(Abwesenheit.ressource_id.in_([r.id for r in rs])))).scalars().all()
    out = []
    for r in rs:
        tage = frozenset(7 if t == 0 else t for t in r.arbeitstage)
        # Trupps work for every released object; which objects are plannable is decided by installation_status.
        alle = Fenster(date.min, None, tage, 0, 1440, frozenset({_ALLE}))
        out.append(Trupp(r.id, r.name, tage, (alle,), tuple((a.von, a.bis) for a in weg if a.ressource_id == r.id)))
    return out


_ALLE = uuid.UUID(int=0)  # the project id every Trupp window covers


def halb_von(b: Buchung, r: Regeln, tz: ZoneInfo) -> int | None:
    if b.tage and len(b.tage) > 1:
        return None
    v, e = b.beginnt.astimezone(tz), b.endet.astimezone(tz)
    span = (v.hour * 60 + v.minute, e.hour * 60 + e.minute)
    return r.halbtage.index(span) if span in r.halbtage else None


async def belegt(s: AsyncSession, von: date, bis: date, werte: dict, ohne: set[uuid.UUID] = frozenset()) -> list[Belegt]:
    tz, r = ZoneInfo(werte["zeitzone"]), regeln(werte)
    rows = (await s.execute(
        select(Buchung, Objekt.we, Objekt.plz, Objekt.strasse).join(Objekt, Objekt.id == Buchung.objekt_id)
        .where(Buchung.art == ART, Buchung.status.in_(LIVE + ("erledigt",)),
               Buchung.beginnt < datetime.combine(bis + timedelta(days=1), time(), tz),
               Buchung.endet > datetime.combine(von, time(), tz)))).all()
    out = []
    for b, we, plz, strasse in rows:
        if b.id in ohne:
            continue
        tage = [date.fromisoformat(d) for d in (b.tage or [b.beginnt.astimezone(tz).date().isoformat()])]
        h = halb_von(b, r, tz)
        for d in tage:
            out.append(Belegt(b.ressource_id, d, h, we, b.personenstunden or 0.0, plz, _strasse(strasse)))
    return out


def _bedarf(o: Objekt, sch: Schaetzung) -> Bedarf:
    return Bedarf(_ALLE, o.we, sch.stunden, o.plz, _strasse(o.strasse))


async def zeitraum(s: AsyncSession, werte: dict, jetzt: datetime) -> tuple[date, date, set[date]]:
    tz = ZoneInfo(werte["zeitzone"])
    ft = await feiertage(s)
    heute = jetzt.astimezone(tz).date()
    t = werte["installation_tag"]
    return werktage_spaeter(heute, t["vorlauf_werktage"], ft), heute + timedelta(days=t["horizont_tage"]), ft


async def kandidaten_fuer(s: AsyncSession, o: Objekt, werte: dict, jetzt: datetime, *, von: date | None = None,
                          bis: date | None = None, ohne: set[uuid.UUID] = frozenset(),
                          nur_trupp: uuid.UUID | None = None) -> list[Kandidat]:
    frueh, spaet, ft = await zeitraum(s, werte, jetzt)
    von, bis = max(von or frueh, frueh), min(bis or spaet, spaet)
    if bis < von:
        return []
    sch, _ = await schaetzung(s, o, werte)
    tz = ZoneInfo(werte["zeitzone"])
    # a chain may run past `bis`; read the bookings far enough to see it
    beleg = await belegt(s, von, bis + timedelta(days=31), werte, ohne)
    ts, _ = await mit_outlook(s, werte, jetzt, await trupps(s, nur_trupp))
    return kandidaten(ts, _bedarf(o, sch), von, bis, beleg, ft, regeln(werte), tz)


async def vorschlag_fuer(s: AsyncSession, o: Objekt, werte: dict, jetzt: datetime,
                         ohne: set[uuid.UUID] = frozenset()) -> Kandidat | None:
    ks = await kandidaten_fuer(s, o, werte, jetzt, ohne=ohne)
    if not ks:
        return None
    sch, _ = await schaetzung(s, o, werte)
    beleg = await belegt(s, ks[0].tage[0], ks[0].tage[0] + timedelta(days=werte["wegeplanung_tage"] + 31), werte, ohne)
    return bester(ks, beleg, _bedarf(o, sch), werte["wegeplanung_tage"])


def termin_text(k_beginnt: datetime, k_endet: datetime, tage: list[date] | tuple[date, ...] | None, tz: ZoneInfo) -> str:
    """„Dienstag, 9. März 2027, 09:00–14:00 Uhr“ or, over several days,
    „Donnerstag, 4. März bis Dienstag, 9. März 2027, jeweils 09:00–19:00 Uhr (3 Arbeitstage)“."""
    b, e = k_beginnt.astimezone(tz), k_endet.astimezone(tz)
    if not tage or len(tage) == 1:
        return f"{WOCHENTAG[b.weekday()]}, {b.day}. {MONAT[b.month - 1]} {b.year}, {b:%H:%M}–{e:%H:%M} Uhr"
    erst = f"{WOCHENTAG[b.weekday()]}, {b.day}. {MONAT[b.month - 1]}" + (f" {b.year}" if b.year != e.year else "")
    return (f"{erst} bis {WOCHENTAG[e.weekday()]}, {e.day}. {MONAT[e.month - 1]} {e.year}, jeweils {b:%H:%M}–{e:%H:%M} Uhr "
            f"({len(tage)} Arbeitstage)")


def _text(b: Buchung, tz: ZoneInfo) -> str:
    return termin_text(b.beginnt, b.endet, [date.fromisoformat(d) for d in (b.tage or [])], tz)


def _ics(b: Buchung, o: Objekt, werte: dict, absage: bool = False) -> str:
    return termin_ics(b.kalender_uid or b.id, b.version, b.beginnt, b.endet, "Glasfaser: Inhouse-Verkabelung",
                      f"{o.strasse}, {o.plz} {o.ort}", f"Referenz {referenz(o.id)}", absage,
                      werte["absender"].get("kontakt_email") or None)


async def _sperre_planung(s: AsyncSession) -> None:
    await s.execute(text("select pg_advisory_xact_lock(:k)"), {"k": PLANUNGS_SPERRE})


async def _anlegen(s: AsyncSession, o: Objekt, k: Kandidat, status: str, stunden: float, reserviert_bis: datetime | None) -> Buchung:
    bid = uuid.uuid4()
    if reserviert_bis is not None:
        reserviert_bis = min(reserviert_bis, k.beginnt)
    try:
        async with s.begin_nested():
            s.add(Buchung(id=bid, objekt_id=o.id, ressource_id=k.ressource_id, art=ART, beginnt=k.beginnt, endet=k.endet,
                          status=status, version=1, reserviert_bis=reserviert_bis, tage=[d.isoformat() for d in k.tage],
                          personenstunden=stunden))
            await s.flush()
    except IntegrityError:
        raise Abgelehnt("slot_vergeben", "Dieser Termin ist gerade vergeben worden. Bitte einen anderen wählen.") from None
    return await s.get(Buchung, bid)


async def _buchungen(s: AsyncSession, objekt_id: uuid.UUID, stati: tuple[str, ...]) -> list[Buchung]:
    return list((await s.execute(select(Buchung).where(Buchung.objekt_id == objekt_id, Buchung.art == ART,
                                                       Buchung.status.in_(stati)).with_for_update())).scalars())


async def _leiter(s: AsyncSession, objekt_id: uuid.UUID, jetzt: datetime, abstand: int, neue_runde: bool) -> Leiter:
    l = await s.get(Leiter, (objekt_id, ART))
    if l is None:
        l = Leiter(objekt_id=objekt_id, art=ART, runde=1, stufe=0)
        s.add(l)
    elif neue_runde:
        l.runde += 1
    l.stufe, l.beendet, l.naechste_faellig, l.aktualisiert_am = 0, None, jetzt + timedelta(days=abstand), jetzt
    return l


async def _leiter_beenden(s: AsyncSession, objekt_id: uuid.UUID, grund: str, jetzt: datetime) -> None:
    await s.execute(update(Leiter).where(Leiter.objekt_id == objekt_id, Leiter.art == ART, Leiter.beendet.is_(None))
                    .values(beendet=grund, naechste_faellig=None, aktualisiert_am=jetzt))


# --- Freigabe ----------------------------------------------------------------------------------------
@dataclass
class FreigabeFolgen:
    frei: int
    davon_ohne_erkundung: int
    warten_auf_erkundung: int
    schon_frei: int
    stand: str


async def _projekt_ids(s: AsyncSession, projekt_id: uuid.UUID) -> list[uuid.UUID]:
    if await s.get(Projekt, projekt_id) is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Projekt gibt es nicht.", 404)
    return list((await s.execute(select(Projekt.id).where(or_(Projekt.id == projekt_id, Projekt.haupt_id == projekt_id)))).scalars())


async def strassen(s: AsyncSession, projekt_id: uuid.UUID) -> list[dict]:
    """For the „Einzelne Straßen“ choice: street, objects, surveyed, released."""
    ids = await _projekt_ids(s, projekt_id)
    rows = (await s.execute(select(Objekt.strasse, Objekt.erkundung_status, Objekt.installation_status)
                            .where(Objekt.projekt_id.in_(ids)))).all()
    agg: dict[str, dict] = {}
    for strasse, es, ins in rows:
        a = agg.setdefault(_strasse(strasse), {"strasse": _strasse(strasse), "objekte": 0, "erkundet": 0, "freigegeben": 0})
        a["objekte"] += 1
        a["erkundet"] += es in ("erkundet", "nicht_noetig")
        a["freigegeben"] += ins != "gesperrt"
    return sorted(agg.values(), key=lambda a: a["strasse"])


async def _freigabe_kandidaten(s: AsyncSession, projekt_id: uuid.UUID, auswahl: list[str] | None) -> list[Objekt]:
    ids = await _projekt_ids(s, projekt_id)
    os_ = (await s.execute(select(Objekt).where(Objekt.projekt_id.in_(ids), Objekt.vorgang_status.notin_(aktionen.ABGESCHLOSSEN))
                           .order_by(Objekt.id))).scalars().all()
    if auswahl is not None:
        if not auswahl:
            raise Abgelehnt("auswahl_leer", "Bitte mindestens eine Straße wählen.")
        w = set(auswahl)
        os_ = [o for o in os_ if _strasse(o.strasse) in w]
    return list(os_)


def _teilen(os_: list[Objekt], ohne_erkundung: bool) -> tuple[list[Objekt], list[Objekt], list[Objekt], int]:
    erkundet = [o for o in os_ if o.installation_status == "gesperrt" and o.erkundung_status in ("erkundet", "nicht_noetig")]
    rest = [o for o in os_ if o.installation_status == "gesperrt" and o.erkundung_status not in ("erkundet", "nicht_noetig")]
    schon = sum(o.installation_status != "gesperrt" for o in os_)
    return erkundet, (rest if ohne_erkundung else []), ([] if ohne_erkundung else rest), schon


async def freigabe_folgen(s: AsyncSession, projekt_id: uuid.UUID, auswahl: list[str] | None, ohne_erkundung: bool) -> FreigabeFolgen:
    os_ = await _freigabe_kandidaten(s, projekt_id, auswahl)
    erk, ohne, warten, schon = _teilen(os_, ohne_erkundung)
    stand = hashlib.sha256("|".join(sorted(str(o.id) for o in erk + ohne)).encode()).hexdigest()[:16]
    return FreigabeFolgen(len(erk) + len(ohne), len(ohne), len(warten), schon, stand)


async def freigeben(s: AsyncSession, projekt_id: uuid.UUID, auswahl: list[str] | None, ohne_erkundung: bool, stand: str,
                    werte: dict, jetzt: datetime, akteur: str) -> FreigabeFolgen:
    f = await freigabe_folgen(s, projekt_id, auswahl, ohne_erkundung)
    if f.stand != stand:
        raise Abgelehnt("folgen_geaendert", "Seit der Vorschau hat sich etwas geändert. Bitte die Zahlen neu ansehen.", 409)
    if f.frei == 0:
        raise Abgelehnt("nichts_freizugeben", "Es gibt nichts freizugeben: alle gewählten Objekte sind schon frei oder warten auf die Erkundung.")
    os_ = await _freigabe_kandidaten(s, projekt_id, auswahl)
    erk, ohne, _, _ = _teilen(os_, ohne_erkundung)
    ids = [o.id for o in erk + ohne]
    await s.execute(update(Objekt).where(Objekt.id.in_(ids), Objekt.installation_status == "gesperrt")
                    .values(installation_status="offen", installation_freigegeben_am=jetzt, version=Objekt.version + 1))
    n = (await s.execute(select(func.count()).select_from(Objekt).where(Objekt.id.in_(ids), Objekt.installation_status == "offen"))).scalar_one()
    if n != f.frei:
        raise Abgelehnt("postcondition", "Die Freigabe wurde nicht vollständig gespeichert.", 500)
    await aktualisiere_lage(s, ids, jetzt, werte["erstkontakt_ab_we"], akteur)
    p = await s.get(Projekt, projekt_id)
    await protokolliere(s, jetzt, "installation_freigegeben", akteur, None, None, None, projekt=p.name, projekt_id=projekt_id,
                        objekte=n, ohne_erkundung=f.davon_ohne_erkundung, strassen=auswahl)
    return f


# --- Vorschlag ---------------------------------------------------------------------------------------
@dataclass
class Vorschau:
    moeglich: bool
    satz: str
    empfaenger: str | None = None
    vorschlag: Kandidat | None = None
    vorschlag_text: str | None = None
    personenstunden: float | None = None
    quelle: str | None = None
    umfang: str | None = None
    zugang_noetig: bool = False
    hinweise: list[str] | None = None
    version: int = 0


def _umfang_text(art: str, n: int) -> str:
    return {"halb": "ein halber Trupp-Tag", "tag": "ein ganzer Trupp-Tag"}.get(art, f"{n} Trupp-Tage")


async def vorschau(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime) -> Vorschau:
    o = await s.get(Objekt, objekt_id)
    if o is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Objekt gibt es nicht.", 404)
    tz = ZoneInfo(werte["zeitzone"])
    adresse, _ = await empfaenger(s, o.id)
    sch, e = await schaetzung(s, o, werte)
    art, n = umfang(_bedarf(o, sch), regeln(werte))
    basis = dict(personenstunden=sch.stunden, quelle=sch.quelle, umfang=_umfang_text(art, n), zugang_noetig=zugang_noetig(e), version=o.version)
    if o.installation_status == "gesperrt":
        return Vorschau(False, "Das Objekt ist noch nicht für die Installation freigegeben.", **basis)
    if o.installation_status in ("erledigt", "terminiert"):
        return Vorschau(False, "Die Installation ist schon erledigt." if o.installation_status == "erledigt"
                        else "Es gibt schon einen bestätigten Installationstermin. Umbuchen statt neu vorschlagen.", **basis)
    if o.vorgang_status in aktionen.ABGESCHLOSSEN:
        return Vorschau(False, "Der Vorgang ist abgeschlossen und nimmt keinen Termin mehr an.", **basis)
    if o.sperre:
        return Vorschau(False, f"Der Kontakt ist gesperrt ({o.sperre_text or o.sperre}). Erst die Sperre aufheben.", **basis)
    if not adresse:
        return Vorschau(False, "Für dieses Objekt ist keine Mail-Adresse hinterlegt. Bitte zuerst eine eintragen.", **basis)
    if o.mail_unzustellbar:
        return Vorschau(False, "An diese Adresse kam die letzte Mail nicht an. Bitte erst die Mail-Adresse ändern.", **basis)
    if not await trupps(s):
        return Vorschau(False, "Es ist kein Trupp im Einsatz. Bitte unter Team einen Trupp anlegen.", **basis)
    alt = await _buchungen(s, o.id, ("vorgeschlagen", "konflikt"))
    k = await vorschlag_fuer(s, o, werte, jetzt, ohne={b.id for b in alt})
    hinweise = []
    if k is None:
        hinweise.append("Im Planungszeitraum ist kein Trupp frei. Die Mail bittet, selbst einen Termin zu wählen.")
    if alt:
        hinweise.append("Der bisherige Vorschlag wird storniert; sein Link gilt nicht mehr.")
    if sch.quelle == "vorlaeufig":
        hinweise.append("Ohne Erkundung ist der Aufwand nur nach WE geschätzt.")
    if zugang_noetig(e):
        hinweise.append("Leitung durch die Wohnungen: Der Termin wird erst fest, wenn der Zugang zu allen betroffenen Wohnungen bestätigt ist.")
    return Vorschau(True, "Genau eine Mail mit einem Installationstermin.", adresse, k,
                    termin_text(k.beginnt, k.endet, k.tage, tz) if k else None, hinweise=hinweise, **basis)


async def vorschlag_senden(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *,
                           erwartet: int | None, neue_runde: bool = True) -> Buchung | None:
    o = await sperre_objekt(s, objekt_id, erwartet)
    await _sperre_planung(s)
    v = await vorschau(s, objekt_id, werte, jetzt)
    if not v.moeglich:
        raise Abgelehnt("nicht_moeglich", v.satz)
    ta = werte["terminart"][ART]
    tz = ZoneInfo(werte["zeitzone"])
    for b in await _buchungen(s, o.id, ("vorgeschlagen", "konflikt")):
        b.status, b.abgesagt_grund, b.version = "abgesagt", "ersetzt", b.version + 1
    await aktionen._wartende_mails_ueberholen(s, o.id, "Durch einen neuen Installationsvorschlag ersetzt.", auch_blockierte=True)
    await s.flush()
    token, gueltig_bis = await aktionen._neuer_link(s, o.id, jetzt, ta["link_gueltig_tage"], art=ART)
    buchung = None
    if v.vorschlag:
        frist = jetzt + timedelta(days=ta["antwortfrist_tage"]) if ta.get("antwortfrist_tage") else None
        buchung = await _anlegen(s, o, v.vorschlag, "vorgeschlagen", v.personenstunden, frist)
    vorher = o.installation_status
    o.installation_status = "in_terminierung"
    leiter = await _leiter(s, o.id, jetzt, ta["stufen_abstand_tage"], neue_runde)
    link, bestaetigen = aktionen.links(werte, token)
    mail = await einreihen(
        s, "erstanschreiben", [MailObjekt(o, link, _text(buchung, tz) if buchung else None, bestaetigen if buchung else None)],
        werte, jetzt, schluessel=f"erstanschreiben:{o.id}:{leiter.runde}:{buchung.id if buchung else jetzt.isoformat()}",
        frist=aktionen.antwort_bis(gueltig_bis, buchung), faellig_am=jetzt + timedelta(minutes=ta.get("erste_stufe_minuten") or 0),
        dauer_text=dauer_text(buchung.beginnt, buchung.endet, buchung.tage) if buchung else None)
    if buchung is not None and (await s.get(Buchung, buchung.id)).status != "vorgeschlagen":
        raise Abgelehnt("postcondition", "Der Vorschlag wurde nicht gespeichert.", 500)
    await protokolliere(s, jetzt, "installation_angefragt", akteur, o.id, vorher, "in_terminierung",
                        buchung_id=buchung.id if buchung else None, termin=buchung.beginnt if buchung else None,
                        trupp=v.vorschlag.ressource_name if v.vorschlag else None, grund=v.vorschlag.grund if v.vorschlag else None,
                        personenstunden=v.personenstunden, runde=leiter.runde, mail_id=mail.id, mail_status=mail.status)
    await aktionen._lage(s, o, werte, jetzt, akteur)
    return buchung


# --- Buchen, Umbuchen, Absagen -----------------------------------------------------------------------
async def buchen(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *,
                 tag: date | None = None, halb: int | None = None, ressource_id: uuid.UUID | None = None,
                 zugang: bool = False, erwartet: int | None = None, quelle: str = "link") -> Buchung:
    """Confirm the proposal (no day given) or book/move to a chosen place. The owner gets a confirmation with
    the calendar entry; where the line runs through the flats, the access must be confirmed first."""
    o = await sperre_objekt(s, objekt_id, erwartet)
    await _sperre_planung(s)
    if o.installation_status not in PLANBAR + ("terminiert",):
        raise Abgelehnt("nicht_planbar", "Die Installation ist schon erledigt." if o.installation_status == "erledigt"
                        else "Das Objekt ist noch nicht für die Installation freigegeben.")
    if o.vorgang_status in aktionen.ABGESCHLOSSEN:
        raise Abgelehnt("abgeschlossen", "Dieser Vorgang ist abgeschlossen und nimmt keinen Termin mehr an.")
    if o.sperre:
        raise Abgelehnt("gesperrt", "Ein Termin ist zurzeit nicht buchbar. Wir melden uns bei Ihnen.")
    sch, e = await schaetzung(s, o, werte)
    if zugang_noetig(e) and not zugang:
        raise Abgelehnt("zugang_noetig", "In diesem Haus führt die Leitung durch die Wohnungen. Bitte bestätigen Sie, dass alle "
                        "betroffenen Wohnungen vom Erdgeschoss bis zum obersten Geschoss an dem Termin zugänglich sind.")
    tz = ZoneInfo(werte["zeitzone"])
    vorschlaege = await _buchungen(s, o.id, ("vorgeschlagen", "konflikt"))
    bestaetigte = await _buchungen(s, o.id, ("bestaetigt",))
    if tag is None:
        neu = next((b for b in vorschlaege if b.status == "vorgeschlagen" and b.beginnt > jetzt
                    and (b.reserviert_bis is None or b.reserviert_bis > jetzt)), None)
        if neu is None:
            raise Abgelehnt("kein_vorschlag", "Der vorgeschlagene Termin ist nicht mehr frei. Bitte wählen Sie einen anderen Termin.")
        neu.status, neu.version, neu.reserviert_bis = "bestaetigt", neu.version + 1, None
        alt = None
    else:
        eigene = {b.id for b in vorschlaege + bestaetigte}
        ks = await kandidaten_fuer(s, o, werte, jetzt, von=tag, bis=tag, ohne=eigene, nur_trupp=ressource_id)
        k = next((x for x in ks if x.tage[0] == tag and x.halb == halb and (ressource_id is None or x.ressource_id == ressource_id)), None)
        if k is None:
            raise Abgelehnt("slot_vergeben", "Dieser Termin ist nicht mehr frei. Bitte wählen Sie einen anderen.")
        alt = bestaetigte[0] if bestaetigte else None
        for b in vorschlaege + bestaetigte:
            b.status, b.abgesagt_grund, b.version = "abgesagt", "umgebucht" if b.status == "bestaetigt" else "ersetzt", b.version + 1
        await s.flush()
        neu = await _anlegen(s, o, k, "bestaetigt", sch.stunden, None)
        if alt is not None:  # the owner's calendar moves the event it already has
            neu.kalender_uid = alt.kalender_uid or str(alt.id)
    if zugang:
        neu.zugang_bestaetigt_am, neu.zugang_bestaetigt_von = jetzt, "Eigentümer über den Link" if akteur == "kunde" else akteur
    vorher = o.installation_status
    o.installation_status = "terminiert"
    await _leiter_beenden(s, o.id, "gebucht", jetzt)
    await aktionen._wartende_mails_ueberholen(s, o.id, "Installationstermin ist gebucht.")
    durch = "Eigentümer über den Link" if akteur == "kunde" else akteur
    geschlossen = await aktionen._klaerfaelle_schliessen(s, o.id, jetzt, durch)
    token, _ = await aktionen._neuer_link(s, o.id, jetzt, werte["terminart"][ART]["link_gueltig_tage"] + 60, entwerten=False, art=ART)
    await s.flush()
    from app.vorgang.aushang import anhaenge_bestaetigung  # aushang builds on this module

    mail = await einreihen(s, "bestaetigung", [MailObjekt(o, aktionen.links(werte, token)[0])], werte, jetzt,
                           schluessel=f"bestaetigung:{neu.id}:{neu.version}", termin=(neu.beginnt, neu.endet), ics=_ics(neu, o, werte),
                           dauer_text=dauer_text(neu.beginnt, neu.endet, neu.tage), zeitraum_text=zeitraum_text(neu.beginnt, neu.tage, tz_von(werte)),
                           anhaenge=await anhaenge_bestaetigung(s, o, neu, werte))
    if (await s.get(Buchung, neu.id)).status != "bestaetigt":
        raise Abgelehnt("postcondition", "Der Termin wurde nicht bestätigt.", 500)
    await protokolliere(s, jetzt, "installation_umgebucht" if alt else "installation_bestaetigt", akteur, o.id, vorher, "terminiert",
                        buchung_id=neu.id, termin=neu.beginnt, termin_alt=alt.beginnt if alt else None, quelle=quelle,
                        zugang_bestaetigt=bool(zugang), klaerfaelle_erledigt=geschlossen, mail_id=mail.id, termin_text=_text(neu, tz))
    await aktionen._lage(s, o, werte, jetzt, durch)
    return neu


async def absagen(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *,
                  grund: str, erwartet: int | None = None) -> None:
    o = await sperre_objekt(s, objekt_id, erwartet)
    betroffen = await _buchungen(s, o.id, ("bestaetigt", "vorgeschlagen", "konflikt"))
    if not betroffen:
        raise Abgelehnt("kein_termin", "Es gibt keinen Installationstermin, der abgesagt werden könnte.")
    war = next((b for b in betroffen if b.status == "bestaetigt"), None)
    for b in betroffen:
        b.status, b.abgesagt_grund, b.version = "abgesagt", grund, b.version + 1
    vorher = o.installation_status
    o.installation_status = "offen"
    await _leiter_beenden(s, o.id, "abgesagt", jetzt)
    await aktionen._wartende_mails_ueberholen(s, o.id, "Installationstermin wurde abgesagt.")
    await s.flush()
    if war:
        token, _ = await aktionen._neuer_link(s, o.id, jetzt, werte["terminart"][ART]["link_gueltig_tage"], entwerten=False, art=ART)
        await einreihen(s, "storno", [MailObjekt(o, aktionen.links(werte, token)[0])], werte, jetzt,
                        schluessel=f"storno:{war.id}", termin=(war.beginnt, war.endet), ics=_ics(war, o, werte, absage=True),
                        dauer_text=dauer_text(war.beginnt, war.endet, war.tage), zeitraum_text=zeitraum_text(war.beginnt, war.tage, tz_von(werte)))
    await aktionen.klaerfall(s, o.id, "absage_nachfass", f"Installationstermin abgesagt ({grund}) – neuen Termin klären.", jetzt, art=ART)
    await protokolliere(s, jetzt, "installation_storniert", akteur, o.id, vorher, "offen", grund=grund,
                        buchungen=[str(b.id) for b in betroffen])
    await aktionen._lage(s, o, werte, jetzt, akteur)


async def rueckruf(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, nachricht: str | None) -> None:
    o = await sperre_objekt(s, objekt_id)
    for b in await _buchungen(s, o.id, ("vorgeschlagen", "konflikt")):
        b.status, b.abgesagt_grund, b.version = "abgesagt", "rueckruf_gewuenscht", b.version + 1
    await _leiter_beenden(s, o.id, "rueckruf", jetzt)
    await aktionen._wartende_mails_ueberholen(s, o.id, "Eigentümer möchte angerufen werden.", behalten=aktionen.BESTAETIGUNGEN)
    await aktionen.klaerfall(s, o.id, "rueckruf", "Kein Installationstermin passt. Bitte zurückrufen."
                             + (f" Nachricht: {nachricht}" if nachricht else ""), jetzt, art=ART)
    await protokolliere(s, jetzt, "tour_rueckruf", "kunde", o.id, terminart=ART, nachricht=nachricht)
    await aktionen._lage(s, o, werte, jetzt, "Eigentümer über den Link")


# --- Rückmeldung des Trupps --------------------------------------------------------------------------
async def _laufender_termin(s: AsyncSession, o: Objekt) -> Buchung:
    b = next(iter(await _buchungen(s, o.id, ("bestaetigt",))), None)
    if b is None:
        raise Abgelehnt("kein_termin", "Es gibt keinen bestätigten Installationstermin für dieses Objekt.")
    return b


async def erledigt_melden(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *,
                          personenstunden: float | None, personen: int | None, erwartet: int | None, vorzeitig: bool = False) -> Buchung:
    o = await sperre_objekt(s, objekt_id, erwartet)
    b = await _laufender_termin(s, o)
    if b.beginnt > jetzt and not vorzeitig:
        tz = ZoneInfo(werte["zeitzone"])
        raise Abgelehnt("bestaetigung_noetig", f"Der Termin ist erst am {_text(b, tz)}. Trotzdem als erledigt melden?")
    felder = {}
    if personenstunden is not None and not (0 < personenstunden <= 1000):
        felder["personenstunden"] = "Bitte eine Zahl größer 0 und höchstens 1000."
    if personen is not None and not (1 <= personen <= 20):
        felder["personen"] = "Bitte 1 bis 20 Personen."
    if felder:
        raise aktionen.Feldfehler(felder)
    b.status, b.version = "erledigt", b.version + 1
    b.rueckmeldung = {"ergebnis": "erledigt", "personenstunden": personenstunden, "personen": personen,
                      "am": jetzt.isoformat(), "von": akteur}
    vorher = o.installation_status
    o.installation_status = "erledigt"
    await s.flush()
    if (await s.get(Buchung, b.id)).status != "erledigt":
        raise Abgelehnt("postcondition", "Die Rückmeldung wurde nicht gespeichert.", 500)
    await protokolliere(s, jetzt, "installation_erledigt", akteur, o.id, vorher, "erledigt", buchung_id=b.id,
                        personenstunden_ist=personenstunden, personenstunden_plan=b.personenstunden, personen=personen)
    await aktionen._lage(s, o, werte, jetzt, akteur)
    return b


async def zugang_gescheitert(s: AsyncSession, objekt_id: uuid.UUID, werte: dict, jetzt: datetime, akteur: str, *,
                             begruendung: str, erwartet: int | None) -> None:
    """Optimierung §14 „Nicht zugänglich“ → „Alternativtermin erforderlich“: the date is spent, a person finds a new one."""
    if not (begruendung or "").strip():
        raise aktionen.Feldfehler({"begruendung": "Bitte kurz sagen, woran es scheiterte (z. B. Wohnung 1. OG nicht geöffnet)."})
    o = await sperre_objekt(s, objekt_id, erwartet)
    b = await _laufender_termin(s, o)
    b.status, b.abgesagt_grund, b.version = "abgesagt", "zugang_gescheitert", b.version + 1
    b.rueckmeldung = {"ergebnis": "zugang_gescheitert", "begruendung": begruendung.strip(), "am": jetzt.isoformat(), "von": akteur}
    vorher = o.installation_status
    o.installation_status = "zugang_gescheitert"
    await aktionen.klaerfall(s, o.id, "zugang_gescheitert", f"Installation ohne Zugang: {begruendung.strip()} – neuen Termin vereinbaren.",
                             jetzt, art=ART, buchung_id=str(b.id))
    await protokolliere(s, jetzt, "installation_kein_zugang", akteur, o.id, vorher, "zugang_gescheitert", buchung_id=b.id,
                        begruendung=begruendung.strip())
    await aktionen._lage(s, o, werte, jetzt, akteur)


# --- Plan der Trupps ---------------------------------------------------------------------------------
async def plan(s: AsyncSession, werte: dict, jetzt: datetime, von: date, bis: date) -> dict:
    """Every Trupp-Tag in the period: what is booked in which half, WE and hours used, and why a day is off."""
    tz, r = ZoneInfo(werte["zeitzone"]), regeln(werte)
    ft = set(await feiertage(s))
    ts = await trupps(s)
    rows = (await s.execute(
        select(Buchung, Objekt).join(Objekt, Objekt.id == Buchung.objekt_id)
        .where(Buchung.art == ART, Buchung.status.in_(LIVE + ("erledigt",)),
               Buchung.beginnt < datetime.combine(bis + timedelta(days=1), time(), tz),
               Buchung.endet > datetime.combine(von, time(), tz)))).all()
    je: dict[tuple[uuid.UUID, date], list[dict]] = {}
    for b, o in rows:
        tage = [date.fromisoformat(d) for d in (b.tage or [b.beginnt.astimezone(tz).date().isoformat()])]
        for i, d in enumerate(tage):
            je.setdefault((b.ressource_id, d), []).append({
                "buchung_id": b.id, "objekt_id": o.id, "adresse": f"{o.strasse}, {o.plz} {o.ort}", "we": o.we, "status": b.status,
                "halb": halb_von(b, r, tz), "beginnt": b.beginnt, "endet": b.endet, "tag": i + 1, "tage": len(tage),
                "personenstunden": b.personenstunden, "zugang_bestaetigt": b.zugang_bestaetigt_am is not None})
    min_we = werte["we_regel"]["min_pro_trupp_tag"]
    out = []
    for t in ts:
        tage = []
        d = von
        while d <= bis:
            x = je.get((t.id, d), [])
            grund = ("wochenende" if d.isoweekday() not in t.arbeitstage else "feiertag" if d in ft
                     else "abwesend" if any(a <= d <= z for a, z in t.abwesend) else None)
            we = sum(y["we"] for y in x if y["tage"] == 1)
            ganz = any(y["halb"] is None for y in x)
            voll = ganz or len(x) >= r.max_objekte_je_tag or we >= r.max_we_je_tag
            tage.append({"tag": d, "frei_grund": grund, "objekte": sorted(x, key=lambda y: (y["halb"] if y["halb"] is not None else -1)),
                         "we": we, "personenstunden": round(sum((y["personenstunden"] or 0) / y["tage"] for y in x), 1),
                         "auslastung": "voll" if voll else "teil" if x else "frei",
                         "unter_min": bool(x) and not ganz and we < min_we and len(x) >= r.max_objekte_je_tag})
            d += timedelta(days=1)
        out.append({"id": t.id, "name": t.name, "tage": tage})
    return {"von": von, "bis": bis, "trupps": out, "regeln": {
        "halbtage": [f"{a // 60:02d}:{a % 60:02d}–{e // 60:02d}:{e % 60:02d}" for a, e in r.halbtage],
        "max_we": r.max_we_je_tag, "min_we": min_we, "max_objekte": r.max_objekte_je_tag, "alleine_ab_we": r.alleine_ab_we,
        "tag_personenstunden": r.tag_ph}}
