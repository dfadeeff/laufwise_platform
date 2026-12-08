"""Block A, rest: Terminplan with Sammelmail, bundled reminders, inherited double bookings, absences,
the Erkunder's evening mail, nearby days and the project deadline on the booking page."""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import public
from app.api.v1 import vorgang as vorgang_api
from app.db.models import Buchung, Klaerfall, Leiter, Postausgang, PostausgangObjekt, Projekt, Vorlage
from app.planung.slots import Slot
from app.vorgang import aktionen, leiter, terminplan
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, TZ, anyio_backend, mails, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def offene_faelle(s, oid) -> list[str]:
    return list((await s.execute(select(Klaerfall.grund).where(Klaerfall.objekt_id == oid, Klaerfall.offen.is_(True)))).scalars())


async def test_terminplan_entwurf_buendelt_und_erklaert_jedes_uebersprungene_objekt(s, welt):
    verwaltung = "hv@example.invalid"
    a = await objekt(s, welt, "Lindenweg 1", email=verwaltung)
    b = await objekt(s, welt, "Lindenweg 3", email=verwaltung)
    c = await objekt(s, welt, "Ahornweg 2", email="privat@example.invalid")
    ohne = await objekt(s, welt, "Birkenweg 5", email=None)
    klein = await objekt(s, welt, "Eschenweg 1", we=1)
    gesperrt = await objekt(s, welt, "Eichenweg 9")
    gesperrt.sperre, gesperrt.sperre_quelle = "von_hand", "hand"
    await s.flush()

    e = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG)
    assert {z.objekt_id for z in e.plan} == {a.id, b.id, c.id}
    assert len({(z.slot.ressource_id, z.slot.beginnt) for z in e.plan}) == 3  # never the same slot twice
    lindenweg = [z.slot.beginnt.astimezone(TZ).date() for z in e.plan if "Lindenweg" in z.adresse]
    assert lindenweg[0] == lindenweg[1]  # same street, same day
    assert e.anrufliste == [ohne.id] and e.mails == 2 and e.gebuendelt
    assert e.uebersprungen == {"kontakt_ist_keine_mailadresse": 1, "weniger_we_als_erstkontakt_ab_we": 1, "kontakt_gesperrt": 1}
    assert e.empfaenger_spitze == [(verwaltung, 2)]
    assert await mails(s, a.id) == [] and await mails(s, klein.id) == []  # a draft writes nothing


async def test_terminplan_freigabe_nur_mit_dem_gesehenen_plan(s, welt):
    a = await objekt(s, welt, "Lindenweg 1", email="hv@example.invalid")
    b = await objekt(s, welt, "Lindenweg 3", email="hv@example.invalid")
    ohne = await objekt(s, welt, "Birkenweg 5", email=None)
    e = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG)
    await objekt(s, welt, "Neu 1")  # something changed since the draft
    with pytest.raises(Abgelehnt) as x:
        await terminplan.freigeben(s, welt["projekt"].id, welt["werte"], MONTAG, "test", plan_hash=e.plan_hash)
    assert x.value.code == "veraltet"

    e = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG)
    r = await terminplan.freigeben(s, welt["projekt"].id, welt["werte"], MONTAG, "test", plan_hash=e.plan_hash)
    assert r.angelegt == 3 and r.anrufliste == 1 and r.mails == 2
    sammel = (await s.execute(select(Postausgang).join(PostausgangObjekt).where(PostausgangObjekt.objekt_id == b.id))).scalar_one()
    teil = set((await s.execute(select(PostausgangObjekt.objekt_id).where(PostausgangObjekt.postausgang_id == sammel.id))).scalars())
    assert teil == {a.id, b.id}
    assert "Lindenweg 1" in sammel.text and "Lindenweg 3" in sammel.text
    assert len(set(re.findall(r"/b/([A-Za-z0-9_-]{40,})\?", sammel.text))) == 2  # each object its own link (R53)
    assert await offene_faelle(s, ohne.id) == ["kein_mailkontakt"]
    assert (await s.get(Leiter, (a.id, "erkundung"))).lauf == r.lauf
    # a second plan leaves them alone
    e2 = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG)
    assert e2.uebersprungen["vorgang_laeuft_bereits"] == 3 and e2.uebersprungen["klaerfall_offen"] == 1

    # stop: no more reminders for the run, waiting mails held
    stopp = await terminplan.stoppen(s, r.lauf, welt["werte"], MONTAG, "test")
    assert stopp["gestoppt"] == 3 and stopp["mails_angehalten"] == 2
    assert (await s.get(Leiter, (a.id, "erkundung"))).beendet == "gestoppt"


async def test_frist_des_gebiets_begrenzt_plan_und_buchungsseite(s, welt):
    welt["projekt"].frist = date(2027, 3, 3)
    o = await objekt(s, welt)
    slots = await aktionen.slots_fuer(s, o, welt["werte"], MONTAG)
    assert slots and max(x.beginnt.astimezone(TZ).date() for x in slots) == date(2027, 3, 3)
    welt["projekt"].frist = date(2027, 3, 1)
    e = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG)
    assert e.plan == [] and e.uebersprungen["terminfenster_vergangen"] == 1


async def test_erinnerungen_an_denselben_kontakt_kommen_in_einer_mail(s, welt):
    a = await objekt(s, welt, "Lindenweg 1", email="hv@example.invalid")
    b = await objekt(s, welt, "Lindenweg 3", email="hv@example.invalid")
    e = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG)
    await terminplan.freigeben(s, welt["projekt"].id, welt["werte"], MONTAG, "test", plan_hash=e.plan_hash)
    await s.execute(update(Postausgang).values(status="simuliert", gesendet_am=MONTAG))
    # the first proposals have passed by then, so the reminder is an "Ersatz"; it bundles only with {{objektliste}}
    await s.execute(update(Vorlage).where(Vorlage.art == "erkundung_ersatz").values(
        freigegeben=True, text="{{anrede}},\n\nneue Vorschläge:\n\n{{objektliste}}\n\nGrüße"))
    sm = lambda: AsyncSession(bind=s.bind, expire_on_commit=False, join_transaction_mode="create_savepoint")  # noqa: E731
    await leiter.leiter_tick(sm, welt["werte"], MONTAG + timedelta(days=2, minutes=1))  # also runs archive ladders; rolled back
    neu = (await s.execute(select(Postausgang).where(Postausgang.status == "wartet", Postausgang.art.like("erkundung_%"))
                           .join(PostausgangObjekt).where(PostausgangObjekt.objekt_id == a.id))).scalar_one()
    teil = set((await s.execute(select(PostausgangObjekt.objekt_id).where(PostausgangObjekt.postausgang_id == neu.id))).scalars())
    assert teil == {a.id, b.id}


async def test_geerbte_doppelbuchung_behalten_geht_erst_wenn_der_slot_frei_ist(s, welt):
    a, b = await objekt(s, welt, "A-Weg 1"), await objekt(s, welt, "B-Weg 1")
    zeit = datetime(2027, 3, 3, 10, 0, tzinfo=TZ)
    slot = Slot(welt["erkunder"].id, "Test Erkunder", zeit, zeit + timedelta(minutes=30))
    ba = await aktionen._buchung_anlegen(s, a.id, slot, "bestaetigt", None)
    bb = Buchung(id=uuid.uuid4(), objekt_id=b.id, ressource_id=welt["erkunder"].id, art="erkundung", beginnt=zeit,
                 endet=zeit + timedelta(minutes=30), status="konflikt", status_vor_konflikt="bestaetigt", version=1)
    s.add(bb)
    b.erkundung_status = "terminiert"
    await s.flush()
    await aktionen.klaerfall(s, b.id, "doppelbuchung", "Doppelt belegt", MONTAG)
    b_id, bb_id = b.id, bb.id  # a refused savepoint expires the rows it touched
    await s.refresh(b)
    with pytest.raises(Abgelehnt) as x:
        await aktionen.konflikt_loesen(s, b_id, bb_id, "behalten", welt["werte"], MONTAG, "test", b.version)
    assert x.value.code == "slot_vergeben"
    # the other one goes → this one can stay, and the Klärfall closes
    await s.refresh(ba)
    ba.status = "abgesagt"
    await s.flush()
    await s.refresh(b)
    await aktionen.konflikt_loesen(s, b_id, bb_id, "behalten", welt["werte"], MONTAG, "test", b.version)
    await s.refresh(bb)
    assert bb.status == "bestaetigt" and await offene_faelle(s, b_id) == []


async def test_geerbte_doppelbuchung_absagen_schreibt_dem_eigentuemer(s, welt):
    b = await objekt(s, welt, "B-Weg 1")
    zeit = datetime(2027, 3, 3, 10, 0, tzinfo=TZ)
    bb = Buchung(id=uuid.uuid4(), objekt_id=b.id, ressource_id=welt["erkunder"].id, art="erkundung", beginnt=zeit,
                 endet=zeit + timedelta(minutes=30), status="konflikt", status_vor_konflikt="bestaetigt", version=1)
    s.add(bb)
    b.erkundung_status = "terminiert"
    await s.flush()
    await aktionen.konflikt_loesen(s, b.id, bb.id, "absagen", welt["werte"], MONTAG, "test")
    [storno] = await mails(s, b.id, "erkundung_storno")
    assert "METHOD:CANCEL" in storno.anhang_ics
    await s.refresh(b)
    assert b.erkundung_status == "offen" and await offene_faelle(s, b.id) == ["absage_nachfass"]


async def test_abwesenheit_ersetzt_vorschlaege_und_meldet_bestaetigte_termine(s, welt):
    v = await objekt(s, welt, "Vorschlagweg 1")
    t = await objekt(s, welt, "Terminweg 1")
    bv = await aktionen.vorschlag_senden(s, v.id, welt["werte"], MONTAG, "test", erwartet=v.version)
    await s.refresh(t)
    await aktionen.vorschlag_senden(s, t.id, welt["werte"], MONTAG, "test", erwartet=t.version)
    bt = await aktionen.buchen(s, t.id, welt["werte"], MONTAG, "kunde")
    tag = bv.beginnt.astimezone(TZ).date()
    assert bt.beginnt.astimezone(TZ).date() == tag
    f = await aktionen.abwesenheit_anlegen(s, welt["erkunder"].id, tag, tag, "krank", welt["werte"], MONTAG, "test")
    assert len(f.vorschlaege) == 1 and len(f.bestaetigte) == 1
    await s.refresh(bv)
    assert bv.status == "abgesagt"
    neu = (await s.execute(select(Buchung).where(Buchung.objekt_id == v.id, Buchung.status == "vorgeschlagen"))).scalar_one()
    assert neu.beginnt.astimezone(TZ).date() != tag
    assert await offene_faelle(s, t.id) == ["erkunder_abwesend"]


async def test_abendmail_nur_einmal_und_nur_mit_fehlenden_ergebnissen(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    b = await aktionen.buchen(s, o.id, welt["werte"], MONTAG, "kunde")
    abend = datetime.combine(b.beginnt.astimezone(TZ).date(), datetime.min.time(), TZ) + timedelta(hours=18, minutes=30)
    assert await leiter.abendmail_tick(s, welt["werte"], abend - timedelta(hours=1)) == 0  # before 18:00
    assert await leiter.abendmail_tick(s, welt["werte"], abend) == 1
    assert await leiter.abendmail_tick(s, welt["werte"], abend + timedelta(minutes=5)) == 0
    m = (await s.execute(select(Postausgang).where(Postausgang.art == "erkunder_abendmail"))).scalars().all()
    assert len([x for x in m if x.empfaenger == "erkunder@example.invalid"]) == 1 and "Teststraße 1" in m[-1].text


async def test_buchungsseite_zeigt_tage_in_der_naehe_zuerst(s, welt, monkeypatch):
    monkeypatch.setattr(vorgang_api, "jetzt", lambda werte: MONTAG)
    nachbar = await objekt(s, welt, "Lindenweg 1")
    zeit = datetime(2027, 3, 5, 10, 0, tzinfo=TZ)  # Friday
    await aktionen._buchung_anlegen(s, nachbar.id, Slot(welt["erkunder"].id, "x", zeit, zeit + timedelta(minutes=30)), "bestaetigt", None)
    o = await objekt(s, welt, "Lindenweg 7")
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    token = re.search(r"/b/([A-Za-z0-9_-]{40,})", (await mails(s, o.id))[0].text).group(1)
    seite = await public._seite(s, token)
    assert seite.tage[0].in_der_naehe and seite.tage[0].tag == date(2027, 3, 5)
    rest = [t.tag for t in seite.tage if not t.in_der_naehe]
    assert rest == sorted(rest)

    welt["projekt"].frist = date(2027, 2, 1)
    await s.flush()
    zu = await public._seite(s, token)
    assert zu.tage == [] and zu.zustand == "vorgeschlagen"  # the proposal stays; no other days are offered


async def test_ohne_eingeteilten_erkunder_sagt_der_entwurf_das_und_nicht_kein_slot(s, welt):
    anderes = Projekt(id=uuid.uuid4(), name="Ohne Erkunder", gebiet="Test", haupt_id=welt["projekt"].id)
    s.add(anderes)
    await s.flush()
    o = await objekt(s, welt, "Fremdweg 1")
    o.projekt_id = anderes.id
    await s.flush()
    e = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG)
    assert e.plan == [] and e.uebersprungen == {"kein_erkunder_eingeteilt": 1}


async def test_naechstes_sendefenster_nachts_und_am_wochenende(welt):
    from app.vorgang.leiter import naechstes_sendefenster
    w = welt["werte"]
    assert naechstes_sendefenster(datetime(2027, 3, 2, 0, 23, tzinfo=TZ), w) == datetime(2027, 3, 2, 8, 0, tzinfo=TZ)
    assert naechstes_sendefenster(datetime(2027, 3, 5, 19, 30, tzinfo=TZ), w) == datetime(2027, 3, 8, 8, 0, tzinfo=TZ)
    mittag = datetime(2027, 3, 3, 12, 0, tzinfo=TZ)
    assert naechstes_sendefenster(mittag, w) == mittag


async def test_gestoppter_lauf_offene_vorschlaege_stornieren(s, welt):
    """Audit 06 #23: a stopped run is listed with what is left of it; its open proposals can be cancelled — slots free,
    links dead, no mail; objects that never got a mail are „neu“ again. Stopping ends „laufend fortsetzen“ too."""
    from app.db.models import Buchung, Buchungslink, Einstellungen

    a = await objekt(s, welt, "Stornoweg 1")
    b = await objekt(s, welt, "Stornoweg 2", email="andere@example.invalid")
    pid = str(welt["projekt"].id)
    row = await s.get(Einstellungen, 1)
    row.werte = {**row.werte, "terminplan_nachschub": {pid: {"max_je_tag": 5, "horizont_tage": 21, "freigegeben_von": "test",
                                                              "seit": MONTAG.isoformat(), "letzter_lauf": None}}}
    await s.flush()
    e = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG)
    r = await terminplan.freigeben(s, welt["projekt"].id, welt["werte"], MONTAG, "test", plan_hash=e.plan_hash)
    [lauf] = [x for x in await terminplan.laeufe(s) if x["lauf"] == r.lauf]
    assert lauf["terminart"] == "erkundung" and welt["projekt"].name in lauf["titel"] and lauf["gestoppt_am"] is None
    with pytest.raises(Abgelehnt) as x:
        await terminplan.vorschlaege_stornieren(s, r.lauf, 2, welt["werte"], MONTAG, "test")
    assert x.value.code == "lauf_nicht_gestoppt"

    stopp = await terminplan.stoppen(s, r.lauf, welt["werte"], MONTAG, "test")
    assert stopp["dauerlauf_beendet"] == [welt["projekt"].name]
    assert pid not in (await s.get(Einstellungen, 1)).werte.get("terminplan_nachschub", {})
    [lauf] = [x for x in await terminplan.laeufe(s) if x["lauf"] == r.lauf]
    assert lauf["gestoppt_am"] and lauf["offene_vorschlaege"] == 2 and lauf["mails_draussen"] == 0
    with pytest.raises(Abgelehnt) as x:
        await terminplan.vorschlaege_stornieren(s, r.lauf, 1, welt["werte"], MONTAG, "test")
    assert x.value.code == "vorschlaege_geaendert"
    z = await terminplan.vorschlaege_stornieren(s, r.lauf, 2, welt["werte"], MONTAG, "test")
    assert (z["storniert"], z["zurueck_auf_neu"]) == (2, 2)
    assert not (await s.execute(select(Buchung).where(Buchung.objekt_id.in_([a.id, b.id]), Buchung.status == "vorgeschlagen"))).first()
    assert not (await s.execute(select(Buchungslink).where(Buchungslink.objekt_id == a.id, Buchungslink.entwertet_am.is_(None)))).first()
    assert (await s.get(type(a), a.id)).erkundung_status == "offen"
    assert not (await s.execute(select(Postausgang).where(Postausgang.status.in_(("wartet", "gesendet")),
                                                          Postausgang.art == "storno"))).first()  # no mail
    [lauf] = [x for x in await terminplan.laeufe(s) if x["lauf"] == r.lauf]
    assert lauf["offene_vorschlaege"] == 0


async def test_dauerlauf_ohne_gueltige_freigabe_laeuft_nicht(s, welt):
    """Audit 06 #23: „laufend fortsetzen“ rests on an admin's approval. Once that person is no admin any more
    (demoted or locked), the next morning sends nothing and the list says the approval must be renewed."""
    from app.db.models import Benutzer, Einstellungen

    await objekt(s, welt, "Dauerweg 1")
    chef = Benutzer(id=uuid.uuid4(), email="chef@example.invalid", name="Chef", rolle="admin", aktiv=True,
                    angelegt_am=MONTAG, angelegt_von="test")
    s.add(chef)
    pid = str(welt["projekt"].id)
    d = {"max_je_tag": 5, "horizont_tage": 21, "freigegeben_von": "Chef", "freigegeben_email": chef.email,
         "seit": MONTAG.isoformat(), "letzter_lauf": None}
    assert await terminplan.freigabe_gueltig(s, d)
    chef.rolle = "buero"
    await s.flush()
    assert not await terminplan.freigabe_gueltig(s, d)
    assert await terminplan.freigabe_gueltig(s, {**d, "freigegeben_email": None})  # local mode, no login: nothing to check


async def test_plan_nur_aus_einem_importlauf(s, welt):
    """Audit 06 #23: the plan can be limited to the objects one import run brought in."""
    from app.db.models import Objekt

    a = await objekt(s, welt, "Importweg 1")
    await objekt(s, welt, "Importweg 2")
    lauf_id = uuid.uuid4()
    (await s.get(Objekt, a.id)).import_lauf_id = lauf_id
    await s.flush()
    e = await terminplan.entwurf(s, welt["projekt"].id, welt["werte"], MONTAG, import_lauf_id=lauf_id)
    assert e.kandidaten == 1
    r = await terminplan.freigeben(s, welt["projekt"].id, welt["werte"], MONTAG, "test", plan_hash=e.plan_hash, import_lauf_id=lauf_id)
    assert r.angelegt == 1
