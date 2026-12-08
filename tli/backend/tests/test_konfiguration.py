"""Block D: settings, templates, team, holidays, support. Rolled-back transactions on the local DB."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.db.models import Buchung, Einstellungen, Feiertag, Klaerfall, Protokoll, Vorlage, VorlageVersion
from app.vorgang import aktionen, konfiguration, support, team, vorlagenpflege
from app.vorgang.aktionen import Feldfehler
from app.vorgang.basis import Abgelehnt, einstellungen
from tests.test_vorgang import MONTAG, TZ, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def _version(s) -> int:
    row = await s.get(Einstellungen, 1)
    return row.version if row else 0


async def test_einstellungen_pruefen_mergen_und_protokollieren(s):
    v = await _version(s)
    with pytest.raises(Feldfehler) as x:
        await konfiguration.aendern(s, {"versand.sendelimit_je_tag": -1, "gibt_es_nicht": 1, "absender.kontakt_email": "kein-mail"}, v, MONTAG, "test")
    assert set(x.value.felder) == {"versand.sendelimit_je_tag", "gibt_es_nicht", "absender.kontakt_email"}
    with pytest.raises(Feldfehler) as x:  # rule across fields
        await konfiguration.aendern(s, {"versand.fenster_von": "18:00", "versand.fenster_bis": "09:00"}, v, MONTAG, "test")
    assert "versand.fenster_bis" in x.value.felder
    vorher = dict((await s.get(Einstellungen, 1)).werte) if v else {}
    r = await konfiguration.aendern(s, {"versand.sendelimit_je_tag": "250", "automatik.erkunder_abendmail": False}, v, MONTAG, "test")
    assert r["version"] == v + 1 and set(r["geaendert"]) == {"versand.sendelimit_je_tag", "automatik.erkunder_abendmail"}
    w = await einstellungen(s)
    assert w["versand"]["sendelimit_je_tag"] == 250 and w["automatik"]["erkunder_abendmail"] is False
    neu = (await s.get(Einstellungen, 1)).werte
    for k in vorher:  # keys the screen does not edit survive a save (Cockpit F19)
        assert k in neu
    eintraege = (await s.execute(select(Protokoll).where(Protokoll.art == "einstellungen_gespeichert", Protokoll.zeit == MONTAG))).scalars().all()
    assert {e.details["feld"] for e in eintraege} == {"versand.sendelimit_je_tag", "automatik.erkunder_abendmail"}
    assert (await konfiguration.aendern(s, {"versand.sendelimit_je_tag": 250}, v + 1, MONTAG, "test"))["geaendert"] == []
    with pytest.raises(Abgelehnt) as x:
        await konfiguration.aendern(s, {"versand.sendelimit_je_tag": 100}, v, MONTAG, "test")
    assert x.value.code == "veraltet"


async def test_aufwand_kommt_aus_den_einstellungen(s, welt):
    v = await _version(s)
    await konfiguration.aendern(s, {"aufwand.sockel_stunden": 4, "aufwand.faktoren.schacht": 2}, v, MONTAG, "test")
    werte = await einstellungen(s)
    o = await objekt(s, welt, "Aufwandweg 1")
    e = await aktionen.erkundung_erfassen(s, o.id, aktionen.Befund(
        leitungsweg="schacht", geschosse=3, we_bestaetigt=5, aufwand_stunden=12.0), werte, MONTAG, "test", "buero")
    assert e.aufwand_vorschlag == 4 + 1 * 5 * 2


async def test_vorlage_speichern_nimmt_freigabe_zurueck_und_haelt_versionen(s, welt):
    v = await s.get(Vorlage, "erkundung_bestaetigung")
    assert v.freigegeben
    n = v.version
    await vorlagenpflege.speichern(s, "erkundung_bestaetigung", v.betreff, v.text + "\n\nNeu.", n, MONTAG, "test")
    v = await s.get(Vorlage, "erkundung_bestaetigung")
    assert v.version == n + 1 and not v.freigegeben
    assert (await s.get(VorlageVersion, ("erkundung_bestaetigung", n + 1))).text.endswith("Neu.")
    with pytest.raises(Abgelehnt) as x:  # someone else's newer text is not overwritten blindly
        await vorlagenpflege.speichern(s, "erkundung_bestaetigung", "x", "y", n, MONTAG, "test")
    assert x.value.code == "veraltet"
    await vorlagenpflege.freigeben(s, "erkundung_bestaetigung", n + 1, welt["werte"], MONTAG, "test")
    assert (await s.get(Vorlage, "erkundung_bestaetigung")).freigegeben


async def test_vorlage_mit_fehler_wird_nicht_freigegeben(s, welt):
    v = await s.get(Vorlage, "erkundung_erinnerung_1")
    await vorlagenpflege.speichern(s, v.art, v.betreff, "Hallo {{termin}}, Link: {{buchungslink}}", v.version, MONTAG, "test")
    with pytest.raises(Abgelehnt) as x:
        await vorlagenpflege.freigeben(s, v.art, v.version, welt["werte"], MONTAG, "test")
    assert x.value.code == "vorlage_fehler" and "termin" in x.value.satz


async def test_vorschau_rendert_ohne_zu_schreiben(s, welt):
    text = "{{anrede}},\n\n{{objektliste}}\n\nGruß"
    a = await vorlagenpflege.vorschau(s, "erkundung_anfrage", "Termin {{adresse}}", text, welt["werte"], MONTAG, None, True, False)
    assert "Musterstraße 12 und 1 weitere" in a["betreff"] and a["text"].count("Diesen Termin bestätigen") == 2 and "{{" not in a["text"]
    b = await vorlagenpflege.vorschau(s, "erkundung_anfrage", "T", "{{anrede}}\n\n{{terminvorschlag}}\n\n{{bestaetigungslink}}\n\nGruß",
                                      welt["werte"], MONTAG, None, False, True)
    assert "Bitte wählen Sie selbst einen Termin aus" in b["text"]


async def test_einsatzfenster_entfernen_plant_vorschlaege_um_und_klaert_zusagen(s, welt):
    w, r = welt["werte"], welt["erkunder"]
    a = await objekt(s, welt, "Fensterweg 1")
    b = await objekt(s, welt, "Fensterweg 2")
    va = await aktionen.vorschlag_senden(s, a.id, w, MONTAG, "test", erwartet=a.version)
    vb = await aktionen.vorschlag_senden(s, b.id, w, MONTAG, "test", erwartet=b.version)
    vb.status = "bestaetigt"
    # a second window for the same project on Tue only keeps Tuesday bookings safe; the first one goes
    await team.fenster_anlegen(s, r.id, team.FensterDaten(date(2027, 1, 1), None, [3], 540, 1020, [welt["projekt"].id]), MONTAG, "test")
    [alt] = [x for x in (await team.fenster_liste(s, r.id, MONTAG.date())) if x["wochentage"] == [1, 2, 3, 4, 5]]
    f = await team.fenster_folgen(s, alt["id"], w, MONTAG)
    assert (f["vorschlaege"], f["bestaetigte"]) == (1, 1)
    with pytest.raises(Abgelehnt):
        await team.fenster_loeschen(s, alt["id"], "falsch", w, MONTAG, "test")
    await team.fenster_loeschen(s, alt["id"], f["stand"], w, MONTAG, "test")
    neu = (await s.execute(select(Buchung).where(Buchung.objekt_id == a.id, Buchung.status == "vorgeschlagen"))).scalar_one()
    assert neu.id != va.id and neu.beginnt.astimezone(TZ).isoweekday() == 3  # Wednesday, the window that is left
    k = (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == b.id))).scalars().all()
    assert [x.grund for x in k] == ["einsatz_entfernt"]


async def test_feiertage_nrw_und_folgen(s, welt):
    t = team.nrw(2027)
    assert t[date(2027, 3, 26)] == "Karfreitag" and t[date(2027, 5, 27)] == "Fronleichnam" and date(2027, 12, 31) in t
    assert date(2027, 12, 31) not in team.nrw(2027, betriebsfrei=False)
    w = welt["werte"]
    o = await objekt(s, welt, "Feiertagweg 1")
    b = await aktionen.vorschlag_senden(s, o.id, w, MONTAG, "test", erwartet=o.version)
    b.status = "bestaetigt"
    tag = b.beginnt.astimezone(TZ).date()
    await s.execute(Feiertag.__table__.delete().where(Feiertag.datum == tag))
    f = await team.feiertage_folgen(s, {tag: "Testfeiertag"}, w, MONTAG)
    assert f["bestaetigte"] == 1
    r = await team.feiertage_eintragen(s, {tag: "Testfeiertag"}, f["stand"], w, MONTAG, "test")
    assert r["eingetragen"] == 1
    assert [x.grund for x in (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == o.id))).scalars()] == ["feiertag"]


async def test_einrichten_meldet_offene_punkte(s, welt):
    punkte = {p["code"]: p for p in await konfiguration.einrichten(s, welt["werte"], MONTAG)}
    assert punkte["m365"]["ok"] is None and set(punkte) >= {"absender", "pflichtangaben", "vorlagen", "einsatz", "feiertage"}


def test_support_frist_ueberspringt_wochenende_und_feiertage():
    fr = datetime(2027, 3, 26, 16, 0, tzinfo=TZ)  # Karfreitag
    do = datetime(2027, 3, 25, 16, 0, tzinfo=TZ)  # Thursday 16:00 → 2 h Thu, Fri + Mon (Ostermontag) off → Tue 14:00
    assert support.frist(do, 8, {date(2027, 3, 26), date(2027, 3, 29)}, TZ) == datetime(2027, 3, 30, 14, 0, tzinfo=TZ)
    assert support.frist(fr.replace(day=27), 8, set(), TZ) == datetime(2027, 3, 29, 16, 0, tzinfo=TZ)  # Sat → Mon 08:00 + 8 h


async def test_support_faden_und_geloest_nur_mit_text(s, welt):
    k = uuid.uuid4().hex
    m = await support.melden(s, "stoerung", "versand", "Es geht keine Mail hinaus.", None, "Postausgang", k, welt["werte"], MONTAG, "test")
    assert m.frist_bis == datetime(2027, 3, 1, 18, 0, tzinfo=TZ) + timedelta(hours=0)  # Mon 10:00 + 8 h
    assert (await support.melden(s, "stoerung", "versand", "Es geht keine Mail hinaus.", None, None, k, welt["werte"], MONTAG, "test")).id == m.id
    with pytest.raises(Feldfehler):
        await support.schreiben(s, m.id, " ", "geloest", 1, MONTAG, "test")
    x = await support.schreiben(s, m.id, "Versand wieder angestoßen.", "geloest", 1, MONTAG, "test")
    assert x["status"] == "geloest" and len(x["nachrichten"]) == 1 and x["frist_bis"] is None
    y = await support.schreiben(s, m.id, "Heute wieder nicht.", "offen", 2, MONTAG, "test")
    assert y["status"] == "offen" and y["geloest_am"] is None and len(y["nachrichten"]) == 2


async def test_vorlagenliste_und_detail(s, welt):
    liste = await vorlagenpflege.liste(s, welt["werte"])
    assert [v["art"] for v in liste][:2] == ["erkundung_anfrage", "erkundung_erinnerung_1"] and all("gesendet" in v for v in liste)
    d = await vorlagenpflege.detail(s, "erkundung_anfrage", welt["werte"])
    assert d["versionen"] and any(p["name"] == "objektliste" for p in d["platzhalter"])


async def test_playbook_zeigt_schritte_und_schreibt_nichts(s, welt):
    from app.db.models import Buchung as B
    from app.vorgang import playbook
    await objekt(s, welt, "Playbookweg 1")
    await objekt(s, welt, "Playbookweg 2", email=None)
    vorher = (await s.execute(select(B.id))).scalars().all()
    r = await playbook.laden(s, welt["projekt"].id, welt["werte"], MONTAG)
    st = {x["code"]: x for x in r["schritte"]}
    assert [x["nr"] for x in r["schritte"]] == [1, 2, 3, 4, 5, 6]
    assert st["objektliste"]["status"] == "fertig" and "2 Objekte" in st["objektliste"]["satz"]
    assert st["kapazitaet"]["status"] == "fertig" and "Test Erkunder" in st["kapazitaet"]["satz"]
    werte = {w["label"]: w["wert"] for w in st["entwurf"]["werte"]}
    assert werte["Per Mail"] == "1" and werte["Ohne Mail-Adresse"] == "1"
    assert (await s.execute(select(B.id))).scalars().all() == vorher  # nothing planned or booked
    assert {x["name"] for x in r["regeln"]} >= {"Antwortfrist", "Wegeplanung", "Sendelimit"}


async def test_standardtext_und_platzhalter_mit_beispiel(s, welt):
    """Audit 06 #27: every template has our default text to fall back to (only offered when it differs), and the
    placeholder catalogue says what each one means with an example."""
    from app.domain.vorlagen import pruefe
    from app.domain.vorlagen_standard import STANDARD

    assert set(STANDARD) == set(vorlagenpflege.ARTEN)
    for art, (betreff, text) in STANDARD.items():
        assert pruefe(art, betreff, text, 30).ok, art  # every default passes the template check
    d = await vorlagenpflege.detail(s, "erkundung_anfrage", welt["werte"])
    assert all(p["beispiel"] for p in d["platzhalter"])
    v = await s.get(Vorlage, "erkundung_anfrage")
    v.text = STANDARD["erkundung_anfrage"][1]
    v.betreff = STANDARD["erkundung_anfrage"][0]
    d = await vorlagenpflege.detail(s, "erkundung_anfrage", welt["werte"])
    assert d["standard"] is None  # same as the default: no button
    v.text = "anders"
    d = await vorlagenpflege.detail(s, "erkundung_anfrage", welt["werte"])
    assert d["standard"] == {"betreff": STANDARD["erkundung_anfrage"][0], "text": STANDARD["erkundung_anfrage"][1]}


def test_dauer_bei_installation():
    from datetime import datetime as dt

    from app.vorgang.installation import dauer_text

    a = dt(2027, 3, 2, 9, tzinfo=TZ)
    assert dauer_text(a, a.replace(hour=14), ["2027-03-02", "2027-03-03"]) == "2 Arbeitstage"
    assert dauer_text(a, a.replace(hour=14), None) == "etwa 5 Stunden"
    assert dauer_text(a, a.replace(hour=19), ["2027-03-02"]) == "1 Arbeitstag"


def test_wertebereiche_welle4():
    """Audit 06 wave 4: 0 switches the WE threshold off, call lead up to 30 days, renewals up to 10,
    crew hours in half-hour steps."""
    from app.domain.einstellungen import FELDER, wert_pruefen
    f = {x.pfad: x for x in FELDER}
    assert wert_pruefen(f["erstkontakt_ab_we"], 0) == (0, None)
    assert wert_pruefen(f["anruf_vorlauf_tage"], 30) == (30, None)
    assert wert_pruefen(f["vorschlag_erneuern_max"], 10) == (10, None)
    assert wert_pruefen(f["kapazitaet.stunden_je_tag"], "8,5") == (8.5, None)
    assert wert_pruefen(f["kapazitaet.stunden_je_tag"], 8.3)[1]


def test_installationsregeln_lassen_kein_objekt_unplanbar():
    """Audit 2026-12-08 (2): max 10 WE per day and own day from 13 left 11–12 WE objects without any slot."""
    from app.domain.einstellungen import FELDER, STANDARD, wert_pruefen
    import copy
    w = copy.deepcopy(STANDARD)
    w["we_regel"]["max_pro_trupp_tag"], w["we_regel"]["exklusiv_ab_we"] = 10, 13
    from app.domain import einstellungen as e
    assert "we_regel.exklusiv_ab_we" in e.gesamt_pruefen(w, set())
    f = next(x for x in FELDER if x.pfad == "kapazitaet.max_objekte_je_einsatztag")
    assert wert_pruefen(f, 3)[1] is not None
