"""Block A against the real Postgres, inside one transaction that is rolled back.

Each test builds its own project, Erkunder and objects (synthetic, no personal data) in March 2027, so the
imported archive never interferes. Needs the local database (README); skipped if it is not reachable.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import settings
from app.db.models import (
    Abwesenheit, Buchung, Einsatzfenster, Erkundung, Klaerfall, Kontakt, Leiter, Objekt, Postausgang, Projekt, Ressource,
    Vorlage,
)
from app.vorgang import aktionen, leiter
from app.vorgang.basis import Abgelehnt, einstellungen

TZ = ZoneInfo("Europe/Berlin")
MONTAG = datetime(2027, 3, 1, 10, 0, tzinfo=TZ)  # a Monday, no holiday in that week

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def s():
    engine = create_async_engine(settings.database_url)
    try:
        conn = await engine.connect()
    except Exception:  # noqa: BLE001
        pytest.skip("Lokale Datenbank nicht erreichbar")
    trans = await conn.begin()
    session = AsyncSession(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        await session.close()
        await trans.rollback()
        await conn.close()
        await engine.dispose()


@pytest.fixture
async def welt(s):
    """One project, one Erkunder Mo–Fr 09:00–17:00 for it, approved templates, a quiet setting."""
    p = Projekt(id=uuid.uuid4(), name=f"Test {uuid.uuid4().hex[:6]}", gebiet="Teststadt")
    r = Ressource(id=uuid.uuid4(), art="erkunder", name="Test Erkunder", email="erkunder@example.invalid",
                  arbeitstage=[1, 2, 3, 4, 5], beginn_minute=540, stunden_je_tag=8, aktiv=True)
    s.add_all([p, r])
    await s.flush()
    s.add(Einsatzfenster(id=uuid.uuid4(), ressource_id=r.id, gueltig_von=date(2027, 1, 1), gueltig_bis=None,
                         wochentage=[1, 2, 3, 4, 5], beginn_minute=540, ende_minute=1020, projekt_ids=[str(p.id)], aktiv=True))
    # The imported Anfrage template fails its check (Cockpit's {{objektliste}} mid-sentence); use a clean one.
    await s.execute(update(Vorlage).where(Vorlage.art.in_(("erkundung_anfrage", "erkundung_zweite_runde"))).values(
        freigegeben=True, betreff="Glasfaser: Termin für {{adresse}}",
        text="{{anrede}},\n\nfür die technische Auskundung schlagen wir vor:\n\n{{objektliste}}\n\nMit freundlichen Grüßen"))
    werte = await einstellungen(s)
    return {"projekt": p, "erkunder": r, "werte": werte}


async def objekt(s, welt, strasse="Teststraße 1", we=4, email="eigentuemer@example.invalid") -> Objekt:
    o = Objekt(id=uuid.uuid4(), projekt_id=welt["projekt"].id, strasse=strasse, plz="47000", ort="Teststadt", we=we,
               status="neu", lage="noch_nicht_angeschrieben")
    s.add(o)
    await s.flush()
    s.add(Kontakt(id=uuid.uuid4(), objekt_id=o.id, rolle="haupt", name="Frau Test", email=email))
    await s.flush()
    return o


def token_aus(mail: Postausgang) -> str:
    return re.search(r"/b/([A-Za-z0-9_-]{40,})", mail.text).group(1)


async def mails(s, objekt_id, art=None) -> list[Postausgang]:
    q = select(Postausgang).where(Postausgang.objekt_id == objekt_id).order_by(Postausgang.erstellt_am)
    if art:
        q = q.where(Postausgang.art == art)
    return list((await s.execute(q)).scalars())


async def test_vorschlag_bucht_den_ersten_freien_slot_und_reiht_genau_eine_mail_ein(s, welt):
    o = await objekt(s, welt)
    b = await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    assert b.status == "vorgeschlagen" and b.ressource_id == welt["erkunder"].id
    # R32: 4 days reply period (to Fri 05.03.), then +1 Werktag, start of the window
    assert b.beginnt.astimezone(TZ) == datetime(2027, 3, 8, 9, 0, tzinfo=TZ)
    [m] = await mails(s, o.id)
    assert m.art == "erkundung_anfrage" and m.status == "wartet"
    assert "Montag, 8. März 2027, 09:00–09:30 Uhr" in m.text and "{{" not in m.text
    await s.refresh(o)
    assert o.erkundung_status == "in_terminierung" and o.lage == "erkundung_wartet"
    assert (await s.get(Leiter, (o.id, "erkundung"))).stufe == 0


async def test_nicht_freigegebene_vorlage_blockiert_die_mail_mit_grund(s, welt):
    await s.execute(update(Vorlage).where(Vorlage.art == "erkundung_anfrage").values(freigegeben=False))
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    [m] = await mails(s, o.id)
    assert m.status == "blockiert" and "nicht freigegeben" in m.grund


async def test_eigentuemer_bestaetigt_ueber_den_link(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    token = token_aus((await mails(s, o.id))[0])
    link = await aktionen.link_aufloesen(s, token, MONTAG + timedelta(hours=1))
    b = await aktionen.buchen(s, link.objekt_id, welt["werte"], MONTAG + timedelta(hours=1), "kunde")
    assert b.status == "bestaetigt"
    [best] = await mails(s, o.id, "erkundung_bestaetigung")
    assert "BEGIN:VCALENDAR" in best.anhang_ics and "METHOD:REQUEST" in best.anhang_ics
    await s.refresh(o)
    assert o.erkundung_status == "terminiert" and o.lage == "erkundung_termin"
    assert (await s.get(Leiter, (o.id, "erkundung"))).beendet == "gebucht"
    # the owner's link keeps working after booking; a new proposal from the office retires it
    assert await aktionen.link_aufloesen(s, token, MONTAG + timedelta(hours=2))
    await aktionen.absagen(s, o.id, welt["werte"], MONTAG + timedelta(hours=2), "kunde", grund="kunde")
    assert await aktionen.link_aufloesen(s, token, MONTAG + timedelta(hours=3))
    await s.refresh(o)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG + timedelta(hours=3), "test", erwartet=o.version, bestaetigt=True)
    with pytest.raises(Abgelehnt) as e:
        await aktionen.link_aufloesen(s, token, MONTAG + timedelta(hours=4))
    assert e.value.code == "link_ungueltig"


async def test_derselbe_slot_kann_nicht_zweimal_gebucht_werden(s, welt):
    a, b = await objekt(s, welt, "A-Weg 1"), await objekt(s, welt, "B-Weg 1")
    ba = await aktionen.vorschlag_senden(s, a.id, welt["werte"], MONTAG, "test", erwartet=a.version)
    bb = await aktionen.vorschlag_senden(s, b.id, welt["werte"], MONTAG, "test", erwartet=b.version)
    assert ba.beginnt != bb.beginnt  # the engine skips a taken slot
    with pytest.raises(Abgelehnt) as e:  # and the database refuses one forced onto it
        await aktionen.buchen(s, b.id, welt["werte"], MONTAG, "test", beginnt=ba.beginnt)
    assert e.value.code == "slot_vergeben"


async def test_umbuchen_absagen_und_nachfassen(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    erst = await aktionen.buchen(s, o.id, welt["werte"], MONTAG, "kunde")
    ziel = datetime(2027, 3, 4, 14, 0, tzinfo=TZ)
    neu = await aktionen.buchen(s, o.id, welt["werte"], MONTAG, "kunde", beginnt=ziel)
    await s.refresh(erst)
    assert erst.status == "abgesagt" and erst.abgesagt_grund == "umgebucht" and neu.beginnt == ziel
    assert len(await mails(s, o.id, "erkundung_bestaetigung")) == 2
    await aktionen.absagen(s, o.id, welt["werte"], MONTAG, "kunde", grund="kunde")
    [storno] = await mails(s, o.id, "erkundung_storno")
    assert "METHOD:CANCEL" in storno.anhang_ics
    kf = (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == o.id, Klaerfall.offen.is_(True)))).scalars().all()
    assert [k.grund for k in kf] == ["absage_nachfass"]


async def test_kein_termin_am_feiertag_und_bei_abwesenheit(s, welt):
    s.add(Abwesenheit(id=uuid.uuid4(), ressource_id=welt["erkunder"].id, von=date(2027, 3, 8), bis=date(2027, 3, 9), grund="krank"))
    await s.flush()
    o = await objekt(s, welt)
    b = await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    assert b.beginnt.astimezone(TZ).date() == date(2027, 3, 10)
    # Karfreitag (26.03.) and Ostermontag (29.03.) 2027 are NRW holidays in the imported calendar
    o2 = await objekt(s, welt, "Feiertagsweg 1")
    b2 = await aktionen.vorschlag_senden(s, o2.id, welt["werte"], datetime(2027, 3, 25, 18, 0, tzinfo=TZ), "test", erwartet=o2.version)
    assert b2.beginnt.astimezone(TZ).date() == date(2027, 3, 30)


async def test_erkundung_erfassen_mit_aufwandsvorschlag(s, welt):
    o = await objekt(s, welt, we=6)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    b = await aktionen.buchen(s, o.id, welt["werte"], MONTAG, "kunde")
    befund = aktionen.Befund(leitungsweg="treppenhaus", geschosse=4, we_bestaetigt=6, aufwand_stunden=17.0, zugang_keller=True)
    e = await aktionen.erkundung_erfassen(s, o.id, befund, welt["werte"], b.beginnt + timedelta(minutes=40), "Test Erkunder", "tageslink")
    assert e.aufwand_vorschlag == 17.0 and e.aufwand_vorschlag_quelle == "faustformel"  # 2 + 6 × 2,5
    await s.refresh(o)
    await s.refresh(b)
    assert o.erkundung_status == "erkundet" and b.status == "erledigt" and o.lage == "wartet_auf_installation"
    with pytest.raises(aktionen.Feldfehler) as f:
        await aktionen.erkundung_erfassen(s, o.id, aktionen.Befund("zauberei", 0, 6, 0), welt["werte"], MONTAG, "x", "buero")
    assert set(f.value.felder) == {"leitungsweg", "geschosse", "aufwand_stunden"}


async def test_kein_zugang_sagt_ab_und_oeffnet_klaerfall(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    b = await aktionen.buchen(s, o.id, welt["werte"], MONTAG, "kunde")
    await aktionen.kein_zugang(s, o.id, welt["werte"], b.beginnt + timedelta(minutes=10), "Test Erkunder", "tageslink", "Tür zu")
    await s.refresh(b)
    await s.refresh(o)
    assert b.status == "abgesagt" and o.lage == "erkundung_kein_zugang"


async def test_sperre_haelt_wartende_mails_wirklich_auf(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await s.refresh(o)
    await aktionen.sperren(s, o.id, "Hausverwaltung bittet um Pause", welt["werte"], MONTAG, "test", erwartet=o.version)
    [m] = await mails(s, o.id)
    assert m.status == "ueberholt"
    with pytest.raises(Abgelehnt):
        await aktionen.buchen(s, o.id, welt["werte"], MONTAG, "kunde")


async def test_sendefenster_und_sofortmails(s, welt):
    o = await objekt(s, welt)
    samstag = datetime(2027, 3, 6, 11, 0, tzinfo=TZ)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], samstag, "test", erwartet=o.version)
    z = await leiter.versand_tick(s, welt["werte"], samstag + timedelta(hours=1))
    [m] = await mails(s, o.id)
    assert m.status == "zurueckgestellt" and z["zurueckgestellt"] >= 1
    await aktionen.buchen(s, o.id, welt["werte"], samstag + timedelta(hours=2), "kunde")
    await leiter.versand_tick(s, welt["werte"], samstag + timedelta(hours=2))
    [best] = await mails(s, o.id, "erkundung_bestaetigung")
    assert best.status == "simuliert"  # the owner acted: confirmation goes at once, even on Saturday
    await s.refresh(m)
    assert m.status == "ueberholt"  # the request still waiting is pointless now


async def test_leiter_hoechstens_drei_mails_je_runde_dann_neue_runde_dann_anrufliste(s, welt):
    o = await objekt(s, welt)
    t = MONTAG
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], t, "test", erwartet=o.version)
    schritte = []
    for _ in range(8):
        l = await s.get(Leiter, (o.id, "erkundung"))
        await s.refresh(l)
        if l.beendet:
            break
        t = l.naechste_faellig + timedelta(minutes=1)
        schritte.append(await leiter.leiter_schritt(s, o.id, welt["werte"], t))
    # A passed proposal is replaced inside the reminder ("Ersatz"); the step count stays the same.
    erinnerung = {"erkundung_erinnerung_1", "erkundung_erinnerung_2", "erkundung_ersatz"}
    assert [x in erinnerung for x in schritte] == [True, True, False, True, True, False]
    assert schritte[2] == "neue_runde" and schritte[5] == "am_limit"
    arten = [m.art for m in await mails(s, o.id)]
    assert arten.count("erkundung_anfrage") + arten.count("erkundung_zweite_runde") == 2 and len(arten) == 6
    kf = (await s.execute(select(Klaerfall.grund).where(Klaerfall.objekt_id == o.id, Klaerfall.offen.is_(True)))).scalars().all()
    assert kf == ["anrufen"]


async def test_tageslink_gilt_nur_im_fenster_und_ist_sperrbar(s, welt):
    tag = date(2027, 3, 2)
    t, token = await leiter.tageslink_ausstellen(s, welt["erkunder"].id, tag, welt["werte"], MONTAG, "test")
    with pytest.raises(Abgelehnt):
        await leiter.tageslink_aufloesen(s, token, MONTAG)  # before 18:00 the evening before
    assert (await leiter.tageslink_aufloesen(s, token, datetime(2027, 3, 1, 18, 30, tzinfo=TZ))).id == t.id
    with pytest.raises(Abgelehnt) as e:
        await leiter.tageslink_ausstellen(s, welt["erkunder"].id, tag, welt["werte"], MONTAG, "test")
    assert e.value.code == "tageslink_vorhanden"
    _, neu = await leiter.tageslink_ausstellen(s, welt["erkunder"].id, tag, welt["werte"], MONTAG, "test", ersetzen=True)
    with pytest.raises(Abgelehnt) as e:
        await leiter.tageslink_aufloesen(s, token, datetime(2027, 3, 1, 19, 0, tzinfo=TZ))
    assert e.value.code == "gesperrt"
    assert await leiter.tageslink_aufloesen(s, neu, datetime(2027, 3, 1, 19, 0, tzinfo=TZ))


async def test_neuer_vorschlag_ersetzt_alte_mails_und_adresse_loest_blockade(s, welt):
    o = await objekt(s, welt, email=None)
    # without an address the preview refuses; with a template-blocked mail a new proposal replaces it
    v = await aktionen.vorschau(s, o.id, welt["werte"], MONTAG)
    assert not v.moeglich and "Mail-Adresse" in v.satz
    await s.refresh(o)
    await aktionen.mail_adresse_aendern(s, o.id, "neu@example.invalid", welt["werte"], MONTAG, "test", erwartet=o.version)
    await s.execute(update(Vorlage).where(Vorlage.art == "erkundung_anfrage").values(freigegeben=False))
    await s.refresh(o)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await s.execute(update(Vorlage).where(Vorlage.art == "erkundung_anfrage").values(freigegeben=True))
    await s.refresh(o)
    # a minute later: two mails with the same timestamp have no order, and this test flaked on it
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG + timedelta(minutes=1), "test", erwartet=o.version)
    alt, neu = await mails(s, o.id)
    assert (alt.status, neu.status) == ("ueberholt", "wartet") and neu.empfaenger == "neu@example.invalid"


async def test_mehr_als_drei_mails_je_runde_bricht_die_leiter_nicht(s, welt):
    """Audit 2026-12-08 (2): the setting allowed up to 10, but there are only two reminder texts — step 3 crashed."""
    from app.domain.einstellungen import FELDER, wert_pruefen
    f = next(x for x in FELDER if x.pfad == "versand.max_leitermails_je_runde")
    assert wert_pruefen(f, 4)[1] is not None and wert_pruefen(f, 3)[1] is None
    werte = {**welt["werte"], "versand": {**welt["werte"]["versand"], "max_leitermails_je_runde": 6}}  # an old stored value
    o = await objekt(s, welt)
    t = MONTAG
    await aktionen.vorschlag_senden(s, o.id, werte, t, "test", erwartet=o.version)
    for _ in range(4):
        l = await s.get(Leiter, (o.id, "erkundung"))
        await s.refresh(l)
        if l.beendet:
            break
        t = l.naechste_faellig + timedelta(minutes=1)
        await leiter.leiter_schritt(s, o.id, werte, t)


async def test_rueckruf_verschluckt_die_absage_nicht(s, welt):
    """Audit 2026-12-08 (2): book, cancel, then ask for a call — the cancellation mail must still go out."""
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await aktionen.buchen(s, o.id, welt["werte"], MONTAG + timedelta(minutes=5), "kunde")
    await aktionen.absagen(s, o.id, welt["werte"], MONTAG + timedelta(minutes=10), "kunde", grund="passt nicht")
    await aktionen.rueckruf(s, o.id, welt["werte"], MONTAG + timedelta(minutes=15), "bitte nachmittags")
    storno = [m for m in await mails(s, o.id) if m.art == "erkundung_storno"]
    assert storno and all(m.status != "ueberholt" for m in storno)


def test_aenderung_des_tages_geht_sofort():
    from app.vorgang.mails import SOFORT
    assert "tageslink_aenderung" in SOFORT


async def test_frist_in_der_mail_ist_das_ende_der_reservierung(s, welt):
    """Cockpit F27, audit 2026-12-08 (2): the mail said „antworten bis <link expiry>“ although the slot is held
    for a few days only; the booking page then said something else."""
    await s.execute(update(Vorlage).where(Vorlage.art == "erkundung_anfrage").values(
        text="{{anrede}},\n\n{{objektliste}}\n\nBitte antworten Sie bis {{frist}}."))
    o = await objekt(s, welt)
    b = await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    assert b.reserviert_bis is not None
    [m] = await mails(s, o.id)
    assert b.reserviert_bis.astimezone(TZ).strftime("%d.%m.%Y") in m.text


def _befund():
    return aktionen.Befund(leitungsweg="treppenhaus", geschosse=4, we_bestaetigt=6, aufwand_stunden=10.0)


async def _gebucht(s, welt):
    o = await objekt(s, welt)
    b = await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await aktionen.buchen(s, o.id, welt["werte"], MONTAG + timedelta(minutes=5), "kunde")
    await s.refresh(b)
    return o, b


async def test_befund_vor_dem_termin_sagt_den_kuenftigen_termin_ab(s, welt):
    """Audit 2026-12-08 (2): recorded in the office before the appointment — it stayed live and the slot stayed blocked."""
    o, b = await _gebucht(s, welt)
    assert b.status == "bestaetigt" and b.beginnt.astimezone(TZ).date() > MONTAG.date()
    await aktionen.erkundung_erfassen(s, o.id, _befund(), welt["werte"], MONTAG + timedelta(minutes=10), "test", "buero")
    await s.refresh(b)
    assert b.status == "abgesagt"
    assert any(m.art == "erkundung_storno" for m in await mails(s, o.id))


async def test_nach_der_erkundung_kann_der_eigentuemer_nicht_mehr_absagen(s, welt):
    o, b = await _gebucht(s, welt)
    await aktionen.erkundung_erfassen(s, o.id, _befund(), welt["werte"], b.endet + timedelta(minutes=5), "test", "buero")
    with pytest.raises(Abgelehnt):
        await aktionen.absagen(s, o.id, welt["werte"], b.endet + timedelta(minutes=10), "kunde", grund="kunde")
    with pytest.raises(Abgelehnt):
        await aktionen.rueckruf(s, o.id, welt["werte"], b.endet + timedelta(minutes=10), None)
    await s.refresh(o)
    assert o.erkundung_status == "erkundet"


async def test_ohne_erkundung_sagt_dem_eigentuemer_den_termin_ab(s, welt):
    o, b = await _gebucht(s, welt)
    await aktionen.ohne_erkundung(s, o.id, 8.0, welt["werte"], MONTAG + timedelta(minutes=10), "test")
    arten = {m.art: m.status for m in await mails(s, o.id)}
    assert "erkundung_storno" in arten and arten["erkundung_storno"] != "ueberholt"


async def test_sperre_laesst_die_bestaetigung_eines_bleibenden_termins_hinaus(s, welt):
    o, b = await _gebucht(s, welt)
    await aktionen.sperren(s, o.id, "Eigentümer bittet um Ruhe", welt["werte"], MONTAG + timedelta(minutes=6), "test")
    best = [m for m in await mails(s, o.id) if m.art == "erkundung_bestaetigung"]
    assert best and all(m.status != "ueberholt" for m in best)


async def test_ablehnen_beachtet_auch_installationstermine(s, welt):
    """Audit 2026-12-08 (2): rejecting left a confirmed installation standing and a proposal reserved."""
    from app.vorgang import klaerung
    o = await objekt(s, welt)
    r = (await s.execute(select(Ressource).where(Ressource.art == "trupp").limit(1))).scalar_one_or_none() or welt["erkunder"]
    b = Buchung(id=uuid.uuid4(), objekt_id=o.id, ressource_id=r.id, art="installation", beginnt=MONTAG + timedelta(days=7),
                endet=MONTAG + timedelta(days=7, hours=4), status="vorgeschlagen", version=1, tage=[], personenstunden=8)
    s.add(b)
    await s.flush()
    await klaerung.vorgang_ablehnen(s, o.id, "will nicht", welt["werte"], MONTAG, "test", None)
    await s.refresh(b)
    assert b.status == "abgesagt"
    b.status = "bestaetigt"
    o2 = await objekt(s, welt, strasse="Teststraße 2")
    b.objekt_id = o2.id
    await s.flush()
    with pytest.raises(Abgelehnt):
        await klaerung.vorgang_ablehnen(s, o2.id, "will nicht", welt["werte"], MONTAG, "test", None)


async def test_vorschlag_erst_nach_der_antwortfrist(s, welt):
    """R32, audit 2026-12-08 (2): with a reply period the earliest working days count from its end,
    so the reminder never comes after the appointment."""
    from app.vorgang.planung import werktage_spaeter
    o = await objekt(s, welt)
    ta = welt["werte"]["terminart"]["erkundung"]
    assert ta["antwortfrist_tage"] > 0
    b = await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    frist_ende = (MONTAG + timedelta(days=ta["antwortfrist_tage"])).date()
    assert b.beginnt.astimezone(TZ).date() >= werktage_spaeter(frist_ende, welt["werte"]["fruehester_termin_werktage"], set())
    assert b.reserviert_bis < b.beginnt


def test_anfrage_ohne_freien_termin_redet_nicht_von_einem_vorschlag():
    """Audit 2026-12-08 (2): with no free slot the default request still said „schlagen wir diesen Termin vor“."""
    from app.domain import vorlagen
    from app.domain.vorlagen_standard import STANDARD
    betreff, text = STANDARD["erkundung_anfrage"]
    o = vorlagen.ObjektKontext(strasse="Ahornweg 1", plz_ort="47051 Duisburg", adresse="Ahornweg 1, 47051 Duisburg", we=1,
                               referenz="TLI-1", buchungslink="https://x/b/1", vorschlag_text=None, bestaetigungslink=None)
    k = vorlagen.MailKontext(objekte=[o], kontaktname="", anrede="Guten Tag", frist=datetime(2027, 3, 5, tzinfo=TZ), dauer_text="30 Minuten")
    _, body = vorlagen.render(betreff, text, k)
    assert "schlagen wir" not in body and "Termin bestätigen" not in body and "bestätigen Sie" not in body
    assert "05.03.2027" in body and "1 Wohneinheit " in body + " "
    mit = vorlagen.ObjektKontext(**{**o.__dict__, "vorschlag_text": "Montag, 8. März", "bestaetigungslink": "https://x/b/1/ja"})
    _, body2 = vorlagen.render(betreff, text, vorlagen.MailKontext(**{**k.__dict__, "objekte": [mit]}))
    assert "bestätigen" in body2 and "05.03.2027" in body2


async def test_unbestaetigter_vorschlag_kommt_vor_dem_termin_auf_die_anrufliste(s, welt):
    """Audit 2026-12-08 (2): „Anruf vor dem Termin“ was saved but did nothing (Cockpit: anruf_nachfass)."""
    o = await objekt(s, welt)
    b = await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    n = welt["werte"]["anruf_vorlauf_tage"]
    frueh = b.beginnt - timedelta(days=n + 1)
    assert await leiter.nachfass_tick(s, welt["werte"], frueh) == 0
    knapp = b.beginnt - timedelta(days=n) + timedelta(hours=1)
    assert await leiter.nachfass_tick(s, welt["werte"], knapp) == 1
    assert await leiter.nachfass_tick(s, welt["werte"], knapp + timedelta(hours=1)) == 0  # once per proposal
    kf = (await s.execute(select(Klaerfall.grund).where(Klaerfall.objekt_id == o.id, Klaerfall.offen.is_(True)))).scalars().all()
    assert "anruf_nachfass" in kf
    aus = {**welt["werte"], "anruf_vorlauf_tage": 0}
    o2 = await objekt(s, welt, strasse="Teststraße 9")
    b2 = await aktionen.vorschlag_senden(s, o2.id, aus, MONTAG, "test", erwartet=o2.version)
    assert await leiter.nachfass_tick(s, aus, b2.beginnt - timedelta(hours=2)) == 0


async def test_ohne_stunden_nimmt_der_server_seinen_vorschlag(s, welt):
    """Audit 2026-12-08 (2): an empty effort field sent the browser's hard-coded rule of thumb; now the server's
    suggestion (experience table or rule of thumb from the settings) is used."""
    o = await objekt(s, welt, we=6)
    befund = aktionen.Befund(leitungsweg="treppenhaus", geschosse=4, we_bestaetigt=6, aufwand_stunden=None)
    e = await aktionen.erkundung_erfassen(s, o.id, befund, welt["werte"], MONTAG, "test", "buero")
    assert e.aufwand_stunden == e.aufwand_vorschlag and e.aufwand_stunden > 0


async def test_lage_folgt_einem_verstrichenen_vorschlag(s, welt):
    """Audit 2026-12-08 (2): when a proposal's time passed nothing rewrote the object, so its Lage stayed
    „Antwort offen“; the clock now recomputes those objects."""
    o = await objekt(s, welt)
    b = await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await s.execute(update(Objekt).where(Objekt.id == o.id).values(lage="veraltet"))
    assert await leiter.lage_tick(s, welt["werte"], b.beginnt + timedelta(hours=1)) == 1
    await s.refresh(o)
    assert o.lage != "veraltet"
    assert await leiter.lage_tick(s, welt["werte"], b.beginnt + timedelta(hours=2)) == 0  # once per passed proposal


async def test_umbuchen_aendert_den_kalendereintrag_statt_einen_zweiten_anzulegen(s, welt):
    """Audit 2026-12-08 (2): each booking had its own calendar UID, so a move left the old event in the
    owner's calendar. The moved appointment keeps the first UID with a higher SEQUENCE."""
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    erst = await aktionen.buchen(s, o.id, welt["werte"], MONTAG + timedelta(minutes=5), "kunde")
    neu_beginn = erst.beginnt + timedelta(days=1)
    zweit = await aktionen.buchen(s, o.id, welt["werte"], MONTAG + timedelta(minutes=10), "kunde", beginnt=neu_beginn)
    dritt = await aktionen.buchen(s, o.id, welt["werte"], MONTAG + timedelta(minutes=20), "kunde", beginnt=neu_beginn + timedelta(hours=1))
    icss = [m.anhang_ics for m in await mails(s, o.id) if m.art == "erkundung_bestaetigung"]
    uids = {re.search(r"UID:(\S+)", x).group(1) for x in icss}
    assert len(icss) == 3 and uids == {f"{erst.id}@tli-terminierung"}
    seqs = [int(re.search(r"SEQUENCE:(\d+)", x).group(1)) for x in icss]
    assert seqs == sorted(seqs) and seqs[0] > 1  # grows over time, across the moved bookings
    assert zweit.id != dritt.id
