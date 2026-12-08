"""Stage 2 against the real Postgres, rolled back: release, propose, confirm, access check, report back.

The archive's own Trupps are switched off inside the transaction, so only the test Trupp plans."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import select, update

from app.db.models import Buchung, Erkundung, Klaerfall, Leiter, Objekt, Ressource
from app.vorgang import installation as inst
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, anyio_backend, mails, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio
ERSTER = date(2027, 3, 15)  # MONTAG + 10 Werktage Vorlauf


@pytest.fixture
async def trupp(s, welt):
    await s.execute(update(Ressource).where(Ressource.art == "trupp").values(aktiv=False))
    t = Ressource(id=uuid.uuid4(), art="trupp", name="Test Trupp", arbeitstage=[1, 2, 3, 4, 5], beginn_minute=540,
                  stunden_je_tag=9, aktiv=True)
    s.add(t)
    await s.flush()
    return t


async def frei(s, welt, strasse="Teststraße 1", we=4, leitungsweg=None, stunden=None) -> Objekt:
    o = await objekt(s, welt, strasse=strasse, we=we)
    if leitungsweg:
        s.add(Erkundung(id=uuid.uuid4(), objekt_id=o.id, erfasst_am=MONTAG, leitungsweg=leitungsweg, geschosse=3,
                        we_bestaetigt=we, aufwand_stunden=stunden))
        o.erkundung_status = "erkundet"
    o.installation_status = "offen"
    await s.flush()
    return o


async def test_freigabe_nur_erkundete_ausser_ohne_erkundung(s, welt, trupp):
    erk = await objekt(s, welt, "Amselweg 1")
    erk.erkundung_status = "erkundet"
    roh = await objekt(s, welt, "Amselweg 2")
    await s.flush()
    f = await inst.freigabe_folgen(s, welt["projekt"].id, None, ohne_erkundung=False)
    assert (f.frei, f.warten_auf_erkundung) == (1, 1)
    with pytest.raises(Abgelehnt) as e:
        await inst.freigeben(s, welt["projekt"].id, None, True, f.stand, welt["werte"], MONTAG, "Büro")
    assert e.value.code == "folgen_geaendert"  # the preview was for „only surveyed“
    await inst.freigeben(s, welt["projekt"].id, None, False, f.stand, welt["werte"], MONTAG, "Büro")
    await s.refresh(erk)
    await s.refresh(roh)
    assert (erk.installation_status, roh.installation_status) == ("offen", "gesperrt")
    assert erk.lage == "installation_frei"
    f2 = await inst.freigabe_folgen(s, welt["projekt"].id, ["Amselweg"], ohne_erkundung=True)
    assert (f2.frei, f2.davon_ohne_erkundung, f2.schon_frei) == (1, 1, 1)


async def test_nicht_freigegeben_kein_vorschlag(s, welt, trupp):
    o = await objekt(s, welt)
    v = await inst.vorschau(s, o.id, welt["werte"], MONTAG)
    assert not v.moeglich and "freigegeben" in v.satz


async def test_zwei_objekte_je_tag_in_halbtagen_dann_der_naechste_tag(s, welt, trupp):
    w = welt["werte"]
    a, b, c = [await frei(s, welt, f"Lindenweg {i}", we=4, leitungsweg="schacht") for i in (1, 2, 3)]
    ba = await inst.vorschlag_senden(s, a.id, w, MONTAG, "Büro", erwartet=None)
    bb = await inst.vorschlag_senden(s, b.id, w, MONTAG, "Büro", erwartet=None)
    bc = await inst.vorschlag_senden(s, c.id, w, MONTAG, "Büro", erwartet=None)
    assert [(x.beginnt.astimezone(MONTAG.tzinfo).date(), x.beginnt.astimezone(MONTAG.tzinfo).hour) for x in (ba, bb, bc)] == \
        [(ERSTER, 9), (ERSTER, 14), (date(2027, 3, 16), 9)]
    [m] = await mails(s, a.id, "erstanschreiben")
    assert "Montag, 15. März 2027, 09:00–14:00 Uhr" in m.text
    assert (await s.get(Leiter, (a.id, "installation"))).stufe == 0
    assert a.installation_status == "in_terminierung"


async def test_we_regel_haelt_den_tag_unter_zwoelf(s, welt, trupp):
    w = welt["werte"]
    gross = await frei(s, welt, "Ulmenweg 1", we=10, leitungsweg="schacht", stunden=8)
    klein = await frei(s, welt, "Ulmenweg 2", we=4, leitungsweg="schacht", stunden=4)
    await inst.vorschlag_senden(s, gross.id, w, MONTAG, "Büro", erwartet=None)
    b = await inst.vorschlag_senden(s, klein.id, w, MONTAG, "Büro", erwartet=None)
    assert b.beginnt.astimezone(MONTAG.tzinfo).date() != ERSTER  # 10 + 4 > 12 WE


async def test_grosses_objekt_bekommt_mehrere_tage(s, welt, trupp):
    o = await frei(s, welt, "Birkenweg 1", we=20, leitungsweg="wohnungssteiger", stunden=40)
    b = await inst.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "Büro", erwartet=None)
    assert b.tage == ["2027-03-15", "2027-03-16", "2027-03-17"]
    [m] = await mails(s, o.id, "erstanschreiben")
    assert "(3 Arbeitstage)" in m.text


async def test_steiger_braucht_bestaetigten_zugang(s, welt, trupp):
    w = welt["werte"]
    o = await frei(s, welt, "Eschenweg 1", we=6, leitungsweg="wohnungssteiger", stunden=8)
    await inst.vorschlag_senden(s, o.id, w, MONTAG, "Büro", erwartet=None)
    with pytest.raises(Abgelehnt) as e:
        await inst.buchen(s, o.id, w, MONTAG, "kunde")
    assert e.value.code == "zugang_noetig"
    b = await inst.buchen(s, o.id, w, MONTAG, "kunde", zugang=True)
    assert b.status == "bestaetigt" and b.zugang_bestaetigt_am == MONTAG
    assert o.installation_status == "terminiert"
    assert len(await mails(s, o.id, "bestaetigung")) == 1


async def test_umbuchen_auf_den_nachmittag_eines_anderen_tages(s, welt, trupp):
    w = welt["werte"]
    o = await frei(s, welt, "Fichtenweg 1", leitungsweg="schacht")
    alt = await inst.vorschlag_senden(s, o.id, w, MONTAG, "Büro", erwartet=None)
    await inst.buchen(s, o.id, w, MONTAG, "kunde")
    neu = await inst.buchen(s, o.id, w, MONTAG, "Büro", tag=date(2027, 3, 18), halb=1, ressource_id=trupp.id)
    assert (neu.beginnt.astimezone(MONTAG.tzinfo).hour, neu.endet.astimezone(MONTAG.tzinfo).hour) == (14, 19)
    assert (await s.get(Buchung, alt.id)).status == "abgesagt"
    with pytest.raises(Abgelehnt):  # a weekend has no Trupp-Tag
        await inst.buchen(s, o.id, w, MONTAG, "Büro", tag=date(2027, 3, 20), halb=0)


async def test_erledigt_und_kein_zugang(s, welt, trupp):
    w = welt["werte"]
    o = await frei(s, welt, "Kiefernweg 1", leitungsweg="schacht")
    await inst.vorschlag_senden(s, o.id, w, MONTAG, "Büro", erwartet=None)
    await inst.buchen(s, o.id, w, MONTAG, "kunde")
    with pytest.raises(Abgelehnt) as e:
        await inst.erledigt_melden(s, o.id, w, MONTAG, "Trupp", personenstunden=7.5, personen=2, erwartet=None)
    assert e.value.code == "bestaetigung_noetig"
    b = await inst.erledigt_melden(s, o.id, w, MONTAG, "Trupp", personenstunden=7.5, personen=2, erwartet=None, vorzeitig=True)
    assert b.status == "erledigt" and b.rueckmeldung["personenstunden"] == 7.5 and o.installation_status == "erledigt"

    p = await frei(s, welt, "Kiefernweg 2", leitungsweg="schacht")
    await inst.vorschlag_senden(s, p.id, w, MONTAG, "Büro", erwartet=None)
    await inst.buchen(s, p.id, w, MONTAG, "kunde")
    await inst.zugang_gescheitert(s, p.id, w, MONTAG, "Trupp", begruendung="Wohnung 1. OG nicht geöffnet", erwartet=None)
    assert p.installation_status == "zugang_gescheitert"
    kf = (await s.execute(select(Klaerfall.grund).where(Klaerfall.objekt_id == p.id, Klaerfall.offen.is_(True)))).scalars().all()
    assert "zugang_gescheitert" in kf
    assert (await inst.vorschau(s, p.id, w, MONTAG)).moeglich  # a new date can be proposed


async def test_erinnerungen_laufen_auch_fuer_die_installation(s, welt, trupp):
    from datetime import timedelta

    from app.vorgang import leiter
    w = welt["werte"]
    o = await frei(s, welt, "Ahornweg 1", leitungsweg="schacht")
    await inst.vorschlag_senden(s, o.id, w, MONTAG, "Büro", erwartet=None)
    assert await leiter.leiter_schritt(s, o.id, w, MONTAG + timedelta(days=1), art_termin="installation") == "nicht_faellig"
    t1 = MONTAG + timedelta(days=3, minutes=1)
    assert await leiter.leiter_schritt(s, o.id, w, t1, art_termin="installation") == "erinnerung_1"
    [m] = await mails(s, o.id, "erinnerung_1")
    assert "Montag, 15. März 2027, 09:00–14:00 Uhr" in m.text and "{{" not in m.text
    assert await leiter.leiter_schritt(s, o.id, w, t1 + timedelta(days=3), art_termin="installation") == "erinnerung_2"
    # the survey ladder of the same object is untouched
    assert await s.get(Leiter, (o.id, "erkundung")) is None


async def test_trupp_faellt_aus_vorschlag_wandert_bestaetigter_wird_klaerfall(s, welt, trupp):
    from app.vorgang import aktionen
    w = welt["werte"]
    a = await frei(s, welt, "Pappelweg 1", leitungsweg="schacht")
    b = await frei(s, welt, "Pappelweg 2", leitungsweg="schacht")
    va = await inst.vorschlag_senden(s, a.id, w, MONTAG, "Büro", erwartet=None)
    await inst.vorschlag_senden(s, b.id, w, MONTAG, "Büro", erwartet=None)
    await inst.buchen(s, b.id, w, MONTAG, "kunde")
    f = await aktionen.abwesenheit_anlegen(s, trupp.id, ERSTER, ERSTER, "krank", w, MONTAG, "Büro")
    assert (len(f.vorschlaege), len(f.bestaetigte)) == (1, 1)
    assert (await s.get(Buchung, va.id)).status == "abgesagt"
    [neu] = await inst._buchungen(s, a.id, ("vorgeschlagen",))
    assert neu.beginnt.astimezone(MONTAG.tzinfo).date() > ERSTER
    kf = (await s.execute(select(Klaerfall.grund).where(Klaerfall.objekt_id == b.id, Klaerfall.offen.is_(True)))).scalars().all()
    assert kf == ["trupp_abwesend"]


async def test_lage_folgt_der_installation(s, welt, trupp):
    w = welt["werte"]
    o = await frei(s, welt, "Weidenweg 1", leitungsweg="schacht")
    await inst.vorschlag_senden(s, o.id, w, MONTAG, "Büro", erwartet=None)
    assert (o.lage, o.status) == ("installation_angefragt", "erkundet")
    await inst.buchen(s, o.id, w, MONTAG, "kunde")
    await s.refresh(o)
    assert (o.lage, o.status) == ("installation_termin", "installation_bestaetigt")
    await inst.erledigt_melden(s, o.id, w, MONTAG, "Trupp", personenstunden=None, personen=None, erwartet=None, vorzeitig=True)
    await s.refresh(o)
    assert (o.lage, o.status) == ("installiert", "abgeschlossen")


async def test_heute_zeigt_den_einsatz(s, welt, trupp):
    """Audit 06 #13: Heute lists today's installations; done ones stay, ticked."""
    from app.db.models import Buchung
    from app.vorgang import klaerung
    w = welt["werte"]
    o = await frei(s, welt, "Kiefernweg 7", leitungsweg="schacht")
    await inst.vorschlag_senden(s, o.id, w, MONTAG, "Büro", erwartet=None)
    b = await inst.buchen(s, o.id, w, MONTAG, "kunde")
    b = await s.get(Buchung, b.id) if not isinstance(b, Buchung) else b
    tag = b.beginnt
    h = await klaerung.heute(s, w, tag, None, worker_an=False)
    [x] = [x for x in h["installationen_heute"] if x["objekt_id"] == o.id]
    assert (x["we"], x["erledigt"]) == (4, False)
    await inst.erledigt_melden(s, o.id, w, tag, "Trupp", personenstunden=None, personen=None, erwartet=None)
    [x] = [x for x in (await klaerung.heute(s, w, tag, None, worker_an=False))["installationen_heute"] if x["objekt_id"] == o.id]
    assert x["erledigt"]
