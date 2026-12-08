"""Fill an EMPTY database with invented data for the client preview (umgebung=vorschau).

Nothing here comes from the Cockpit archive: names, addresses, mail addresses and phone numbers are made up
(addresses on example.invalid, phone numbers from a fixed fake range). The script then plays three weeks of
work through the real actions — proposals, reminders, replies, bookings, surveys, installations — so every
screen shows what it would show in use, with the same rules applied.

Refuses to run unless the database is empty and its name contains "vorschau", so it can never touch the
real or the demo data. Usage:

    DATABASE_URL=postgresql+asyncpg://…/tli_vorschau alembic upgrade head
    DATABASE_URL=postgresql+asyncpg://…/tli_vorschau python -m scripts.vorschau_daten
"""

from __future__ import annotations

import asyncio
import os
import random
import uuid
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.config import settings
from app.db.models import Buchung, Einsatzfenster, Einstellungen, Feiertag, Kontakt, Objekt, Postausgang, Projekt, Ressource, Vorlage, VorlageVersion
from app.db.session import get_sessionmaker
from app.domain.vorlagen_standard import STANDARD
from app.vorgang import aktionen, installation, klaerung, leiter, posteingang_m365, tagesreport, team
from app.vorgang.basis import Abgelehnt, einstellungen, referenz

TZ = ZoneInfo("Europe/Berlin")
R = random.Random(20261208)
TAGE = 21
BUERO = "Büro (Vorschau)"
ABGELEHNT: dict[str, int] = {}

VORNAMEN = ["Anna", "Ben", "Clara", "David", "Elif", "Felix", "Greta", "Hakan", "Ida", "Jan", "Katrin", "Luca", "Marta", "Nils",
            "Olga", "Paul", "Rosa", "Sven", "Tara", "Uwe", "Vera", "Wim", "Yara", "Zoe"]
NACHNAMEN = ["Albers", "Brück", "Conrads", "Dahlmann", "Eickhoff", "Fischbach", "Gerlach", "Hölscher", "Imhoff", "Janssen",
             "Kampmann", "Lindner", "Möllers", "Nowak", "Overbeck", "Peters", "Quandt", "Rademacher", "Sander", "Terhorst",
             "Uhlig", "Vogt", "Wessel", "Zander"]
STRASSEN = ["Ahornweg", "Birkenstraße", "Kastanienallee", "Lindenstraße", "Ulmenweg", "Eschenring", "Akazienweg", "Erlenstraße",
            "Buchenweg", "Weidenstraße", "Pappelallee", "Holunderweg", "Rosenstraße", "Tulpenweg", "Nelkenstraße", "Fliederweg",
            "Am Mühlenbach", "An der Feldmark", "Gartenstraße", "Schulstraße"]
VERWALTUNGEN = ["Rheinblick Hausverwaltung GmbH", "Niederrhein Immobilien Service", "Wohnwert Verwaltung KG",
                "Stadtgrün Wohnungs AG", "Ruhrtal Hausverwaltung"]
GEBIETE = {  # city → (postcode stem, districts); districts are invented
    "Duisburg": ("471", ["Duisburg Nord", "Duisburg Mitte", "Duisburg Süd"]),
    "Krefeld": ("478", ["Krefeld Ost", "Krefeld West"]),
    "Oberhausen": ("460", ["Oberhausen Süd"]),
}
ANTWORTEN = [
    ("Der Termin passt mir leider nicht, ich bin da beruflich unterwegs. Geht es auch an einem Nachmittag in der Woche danach?", "termin"),
    ("Bitte rufen Sie mich an, ich habe noch Fragen zum Ablauf im Keller.", "anruf"),
    ("Wir sind in der Zeit im Urlaub. Ab dem 5. des nächsten Monats sind wir wieder erreichbar.", "termin"),
    ("Ist das mit Kosten für uns verbunden? Wir haben keinen neuen Vertrag abgeschlossen.", "frage"),
]


def name() -> str:
    return f"{R.choice(VORNAMEN)} {R.choice(NACHNAMEN)}"


def telefon() -> str:
    return f"0151 555 {R.randint(10000, 99999)}"


def um(tag: date, stunde: int, minute: int = 0) -> datetime:
    return datetime.combine(tag, time(stunde, minute), TZ)


def werktage(von: date, bis: date):
    d = von
    while d <= bis:
        if d.isoweekday() <= 5:
            yield d
        d += timedelta(days=1)


async def pruefen(sm) -> None:
    db = make_url(settings.database_url).database or ""
    if "vorschau" not in db:
        raise SystemExit(f"Abbruch: die Datenbank heißt „{db}“. Erlaubt sind nur Datenbanken mit „vorschau“ im Namen.")
    async with sm() as s:
        if (await s.execute(select(func.count()).select_from(Objekt))).scalar_one():
            raise SystemExit("Abbruch: die Datenbank ist nicht leer.")


async def grundlage(sm, start: date) -> dict:
    async with sm() as s, s.begin():
        # links in the preview's mails must open the preview itself, not a developer's localhost
        url = os.environ.get("VORSCHAU_URL", "http://localhost:8079").rstrip("/")
        await s.merge(Einstellungen(id=1, werte={"oeffentliche_url": url}, version=1))
        for art, (betreff, text) in STANDARD.items():
            await s.merge(Vorlage(art=art, betreff=betreff, text=text, version=1, freigegeben=True, freigegeben_von="Vorschau"))
            await s.merge(VorlageVersion(art=art, version=1, betreff=betreff, text=text, gespeichert_am=datetime.now(TZ),
                                         gespeichert_von="Vorschau", freigegeben_am=datetime.now(TZ), freigegeben_von="Vorschau"))
        for jahr in (start.year, start.year + 1):
            for d, bez in team.nrw(jahr, True).items():
                s.add(Feiertag(datum=d, bezeichnung=bez))
        projekte: dict[str, list[Projekt]] = {}
        for stadt, (_, bezirke) in GEBIETE.items():
            haupt = Projekt(id=uuid.uuid4(), name=stadt, gebiet=stadt, frist=start + timedelta(days=120))
            s.add(haupt)
            await s.flush()
            projekte[stadt] = []
            for b in bezirke:
                p = Projekt(id=uuid.uuid4(), name=b, gebiet=stadt, haupt_id=haupt.id)
                s.add(p)
                projekte[stadt].append(p)
        await s.flush()
        erkunder = []
        for n, staedte in (("Lena Brandt", ["Duisburg"]), ("Jonas Keller", ["Duisburg", "Oberhausen"]), ("Mira Hoffmann", ["Krefeld"])):
            r = Ressource(id=uuid.uuid4(), art="erkunder", name=n, email=f"{n.split()[0].lower()}@example.invalid", mobil=telefon(),
                          arbeitstage=[1, 2, 3, 4, 5], beginn_minute=480, stunden_je_tag=8, aktiv=True)
            s.add(r)
            await s.flush()
            s.add(Einsatzfenster(id=uuid.uuid4(), ressource_id=r.id, gueltig_von=start - timedelta(days=7), gueltig_bis=None,
                                 wochentage=[1, 2, 3, 4, 5], beginn_minute=480, ende_minute=960, aktiv=True,
                                 projekt_ids=[str(p.id) for st in staedte for p in projekte[st]]))
            erkunder.append(r)
        for n in ("Trupp Nord", "Trupp Süd"):
            s.add(Ressource(id=uuid.uuid4(), art="trupp", name=n, arbeitstage=[1, 2, 3, 4, 5], beginn_minute=420, stunden_je_tag=8,
                            aktiv=True))
        objekte = []
        for stadt, (plz, _) in GEBIETE.items():
            for p in projekte[stadt]:
                for i in range(R.randint(34, 46)):
                    o = Objekt(id=uuid.uuid4(), projekt_id=p.id, strasse=f"{R.choice(STRASSEN)} {R.randint(1, 120)}",
                               plz=f"{plz}{R.randint(10, 99)}", ort=stadt, we=R.choice([1, 2, 3, 4, 6, 8, 10, 12, 16, 24]),
                               status="offen", lage="noch_nicht_angeschrieben", extern_id=f"OXG-{R.randint(100000, 999999)}",
                               extern_felder={"Hinweis": "Beispieldaten"})
                    s.add(o)
                    await s.flush()
                    if o.we >= 8 and R.random() < 0.5:
                        firma = R.choice(VERWALTUNGEN)
                        mail = f"info@{firma.split()[0].lower()}.example.invalid"
                        s.add(Kontakt(id=uuid.uuid4(), objekt_id=o.id, rolle="haupt", name=name(), firma=firma, email=mail, telefon=telefon()))
                        o.eigentuemer_art = "hausverwaltung"
                    else:
                        n = name()
                        mail = f"{n.lower().replace(' ', '.').replace('ü', 'ue').replace('ö', 'oe')}@example.invalid" if R.random() < 0.8 else None
                        s.add(Kontakt(id=uuid.uuid4(), objekt_id=o.id, rolle="haupt", name=n, email=mail,
                                      telefon=telefon() if R.random() < 0.85 else None))
                        o.eigentuemer_art = "privat"
                    objekte.append(o.id)
    return {"erkunder": erkunder, "objekte": objekte, "projekte": projekte}


async def schritt(sm, f, *a, **k):
    """One governed action in its own transaction; a refusal is part of normal life and is skipped."""
    async with sm() as s, s.begin():
        werte = await einstellungen(s)
        try:
            return await f(s, *a, werte=werte, **k) if "werte" in f.__code__.co_varnames else await f(s, *a, **k)
        except (Abgelehnt, aktionen.Feldfehler) as x:
            x.code = getattr(x, "code", "feldfehler")
            ABGELEHNT[f"{f.__module__.split('.')[-1]}.{f.__name__}: {x.code}"] = ABGELEHNT.get(f"{f.__module__.split('.')[-1]}.{f.__name__}: {x.code}", 0) + 1
            return None


async def version(sm, oid) -> int:
    async with sm() as s:
        return (await s.execute(select(Objekt.version).where(Objekt.id == oid))).scalar_one()


async def uhr(sm, t: datetime) -> None:
    """The worker's clock for one moment, without anything that would leave the system."""
    async with sm() as s:
        werte = await einstellungen(s)
    await leiter.leiter_tick(sm, werte, t)
    for f in (leiter.vorabend_tick, leiter.aenderung_tick, leiter.abendmail_tick, tagesreport.tagesreport_tick):
        async with sm() as s, s.begin():
            await f(s, werte, t)
    async with sm() as s, s.begin():
        await leiter.versand_tick(s, werte, t, False)


async def antwort(sm, oid, text: str, t: datetime) -> None:
    async with sm() as s, s.begin():
        werte = await einstellungen(s)
        mail = (await s.execute(select(Kontakt.email).where(Kontakt.objekt_id == oid, Kontakt.rolle == "haupt"))).scalar_one()
        msg = {"id": uuid.uuid4().hex, "receivedDateTime": t.astimezone(ZoneInfo("UTC")).isoformat().replace("+00:00", "Z"),
               "from": {"emailAddress": {"address": mail}}, "subject": f"AW: Glasfaser-Erkundung – {referenz(oid)}",
               "body": {"content": f"{text}\n\nMit freundlichen Grüßen"}, "internetMessageId": f"<vorschau-{uuid.uuid4().hex}@example.invalid>"}
        await posteingang_m365.verarbeiten(s, msg, werte, t, "tli-vorschau.example")


async def spielen(sm, g: dict, start: date, heute: date) -> None:
    offen = [o for o in g["objekte"]]
    R.shuffle(offen)
    plan: dict[uuid.UUID, tuple[str, int]] = {}  # object → (what the owner does, after how many days)
    for tag in werktage(start, heute):
        await uhr(sm, um(tag, 5, 30))
        # the office sends the next proposals
        for _ in range(R.randint(10, 14)):
            if not offen:
                break
            oid = offen.pop()
            b = await schritt(sm, aktionen.vorschlag_senden, oid, jetzt=um(tag, 8, 15), akteur=BUERO, erwartet=await version(sm, oid),
                              bestaetigt=True)
            if b:
                x = R.random()
                plan[oid] = ("buchen" if x < 0.55 else "antwort" if x < 0.68 else "still", R.randint(0, 4))
        await uhr(sm, um(tag, 9, 0))
        # owners react
        for oid, (was, nach) in list(plan.items()):
            if nach > 0:
                plan[oid] = (was, nach - 1)
                continue
            del plan[oid]
            t = um(tag, R.randint(10, 19), R.choice([5, 20, 35, 50]))
            if was == "buchen":
                await schritt(sm, aktionen.buchen, oid, jetzt=t, akteur="Eigentümer", quelle="link")
            elif was == "antwort":
                await antwort(sm, oid, R.choice(ANTWORTEN)[0], t)
        # Erkunder report what they saw
        async with sm() as s:
            faellig = (await s.execute(select(Buchung.objekt_id).where(
                Buchung.art == "erkundung", Buchung.status == "bestaetigt", Buchung.endet <= um(tag, 17, 0)))).scalars().all()
        for oid in faellig:
            t = um(tag, 17, R.randint(5, 55))
            if R.random() < 0.08:
                await schritt(sm, aktionen.kein_zugang, oid, jetzt=t, akteur="Erkunder", ueber="tageslink",
                              grund="Niemand angetroffen, Keller verschlossen.")
                continue
            async with sm() as s:
                we = (await s.execute(select(Objekt.we).where(Objekt.id == oid))).scalar_one()
            weg = R.choice(["schacht", "leerrohr", "treppenhaus", "treppenhaus", "wohnungssteiger"])
            befund = aktionen.Befund(leitungsweg=weg, geschosse=R.randint(2, 6), we_bestaetigt=we,
                                     aufwand_stunden=round(2 + we * R.uniform(0.4, 0.8), 1), zugang_keller=True, zugang_treppenhaus=True,
                                     zugang_wohnung=weg == "wohnungssteiger", eigentuemer_art="unbekannt")
            await schritt(sm, aktionen.erkundung_erfassen, oid, befund, jetzt=t, akteur="Erkunder", ueber="tageslink")
        await uhr(sm, um(tag, 18, 30))


async def installation_spielen(sm, g: dict, heute: date) -> None:
    t = um(heute, 10, 0)
    for stadt in ("Duisburg", "Krefeld"):
        p = g["projekte"][stadt][0]
        async with sm() as s:
            f = await installation.freigabe_folgen(s, p.id, None, False)
        await schritt(sm, installation.freigeben, p.id, None, False, f.stand, jetzt=t, akteur=BUERO)
    async with sm() as s:
        frei = (await s.execute(select(Objekt.id).where(Objekt.installation_status == "offen").limit(16))).scalars().all()
    for i, oid in enumerate(frei):
        b = await schritt(sm, installation.vorschlag_senden, oid, jetzt=t + timedelta(minutes=i), akteur=BUERO,
                          erwartet=await version(sm, oid))
        if b and i % 2 == 0:
            await schritt(sm, installation.buchen, oid, jetzt=t + timedelta(hours=3, minutes=i), akteur="Eigentümer", zugang=True)


async def rest(sm, g: dict, heute: date) -> None:
    t = um(heute, 11, 0)
    # owners who confirm this morning: the calendar shows the coming weeks
    async with sm() as s:
        offen = (await s.execute(select(Buchung.objekt_id).where(Buchung.art == "erkundung", Buchung.status == "vorgeschlagen",
                                                                 Buchung.beginnt > datetime.now(TZ))
                                 .order_by(Buchung.beginnt).limit(18))).scalars().all()
    for oid in offen:
        await schritt(sm, aktionen.buchen, oid, jetzt=datetime.now(TZ), akteur="Eigentümer", quelle="link")
    async with sm() as s:
        ohne_mail = (await s.execute(select(Objekt.id).join(Kontakt, Kontakt.objekt_id == Objekt.id)
                                     .where(Kontakt.email.is_(None), Kontakt.telefon.is_not(None)).limit(6))).scalars().all()
    for i, oid in enumerate(ohne_mail[:3]):
        await schritt(sm, klaerung.anruf_erfassen, [oid], ["erreicht", "mailbox", "nicht_erreicht"][i],
                      ["Termin per Mail an die Tochter, Adresse folgt.", "", "Abends noch einmal versuchen."][i], jetzt=t, akteur=BUERO)
    async with sm() as s:
        neu = (await s.execute(select(Objekt.id).where(Objekt.status == "offen").limit(5))).scalars().all()
    for oid, grund in zip(neu, ("Eigentümer wünscht keinen Kontakt per Mail", "Gebäude wird abgerissen")):
        await schritt(sm, aktionen.sperren, oid, grund, jetzt=t, akteur=BUERO)
    e = g["erkunder"][0]
    urlaub = heute + timedelta(days=(7 - heute.weekday()) % 7 + 7)
    await schritt(sm, aktionen.abwesenheit_anlegen, e.id, urlaub, urlaub + timedelta(days=4), "Urlaub", jetzt=t, akteur=BUERO)
    from app.vorgang import support
    await schritt(sm, support.melden, "frage", "oberflaeche", "Kann man im Kalender nur einen Trupp anzeigen?", None, "/kalender",
                  uuid.uuid4().hex, jetzt=t, akteur=BUERO)


async def main() -> None:
    sm = get_sessionmaker()
    await pruefen(sm)
    heute = datetime.now(TZ).date()
    start = heute - timedelta(days=TAGE)
    g = await grundlage(sm, start)
    await spielen(sm, g, start, heute)
    await installation_spielen(sm, g, heute)
    await rest(sm, g, heute)
    async with sm() as s:
        n = {k: (await s.execute(select(func.count()).select_from(m))).scalar_one()
             for k, m in (("objekte", Objekt), ("buchungen", Buchung), ("mails", Postausgang))}
    print("Vorschau-Daten angelegt:", n)
    print("abgelehnte Schritte (normal, solange es wenige sind):", ABGELEHNT)


if __name__ == "__main__":
    asyncio.run(main())
