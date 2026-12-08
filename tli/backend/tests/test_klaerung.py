"""Block B: Klärfälle, Anrufliste, Posteingang, Heute. Each test runs in a rolled-back transaction and
filters on its own synthetic project, so the archive data in the database never counts."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.db.models import Anruf, Eingang, Kontakt, Klaerfall, Leiter
from app.vorgang import aktionen, klaerung
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, TZ, anyio_backend, mails, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def fall(s, o, grund, stunden_alt=0, **kw) -> Klaerfall:
    k = Klaerfall(id=uuid.uuid4(), objekt_id=o.id, grund=grund, text=kw.pop("text", None), offen=True,
                  erstellt_am=MONTAG - timedelta(hours=stunden_alt), details=kw.pop("details", {}), quelle="tli", version=1, **kw)
    s.add(k)
    await s.flush()
    return k


async def telefon(s, o, nr):
    k = (await s.execute(select(Kontakt).where(Kontakt.objekt_id == o.id))).scalar_one()
    k.telefon = nr
    await s.flush()


async def test_queue_ueberfaellige_zuerst_und_darin_die_aelteste_zuerst(s, welt):
    a, b, c = await objekt(s, welt, "A 1"), await objekt(s, welt, "B 1"), await objekt(s, welt, "C 1")
    await fall(s, a, "antwort_lesen", 30)
    await fall(s, b, "antwort_lesen", 120)
    await fall(s, c, "antwort_lesen", 2)
    f = await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id)
    assert [x.adresse.split(",")[0] for x in f] == ["B 1", "A 1", "C 1"]  # Cockpit showed 30 h before 120 h
    assert f[0].ueberfaellig and not f[2].ueberfaellig


async def test_unbekannter_grund_zeigt_nie_den_rohen_code():
    assert klaerung.grund_text("liste_termin_pruefen") == "Laut Liste schon erledigt – Termin prüfen"
    assert "_" not in klaerung.grund_text("irgendwas_neues")


async def test_sammel_erledigen_alles_oder_nichts(s, welt):
    a, b = await objekt(s, welt, "A 1"), await objekt(s, welt, "B 1")
    ka, kb = await fall(s, a, "antwort_lesen"), await fall(s, b, "antwort_lesen")
    with pytest.raises(aktionen.Feldfehler):
        await klaerung.erledigen(s, {ka.id: 1, kb.id: 1}, "  ", welt["werte"], MONTAG, "test")
    ka_id, kb_id = ka.id, kb.id
    with pytest.raises(Abgelehnt) as x:
        async with s.begin_nested():  # the API runs each request in one transaction like this
            await klaerung.erledigen(s, {ka_id: 1, kb_id: 7}, "telefonisch geklärt", welt["werte"], MONTAG, "test")
    assert x.value.code == "veraltet"
    offen = (await s.execute(select(Klaerfall.offen).where(Klaerfall.id.in_([ka_id, kb_id])))).scalars().all()
    assert offen == [True, True]
    assert await klaerung.erledigen(s, {ka_id: 1, kb_id: 1}, "telefonisch geklärt", welt["werte"], MONTAG, "test") == 2


async def test_zurueckstellen_nimmt_den_fall_bis_zum_morgen_aus_der_queue(s, welt):
    o = await objekt(s, welt)
    k = await fall(s, o, "antwort_lesen")
    bis = await klaerung.zurueckstellen(s, k.id, 1, 3, MONTAG, "test", TZ)
    assert bis == datetime(2027, 3, 4, 7, 0, tzinfo=TZ)
    assert await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id) == []
    assert len(await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id, ansicht="zurueckgestellt")) == 1
    assert len(await klaerung.faelle(s, bis + timedelta(minutes=1), projekt_id=welt["projekt"].id)) == 1
    with pytest.raises(Abgelehnt):
        await klaerung.zurueckstellen(s, k.id, 1, 3, MONTAG, "test", TZ)  # stale version


async def test_gesperrte_objekte_verstopfen_die_queue_nicht(s, welt):
    o = await objekt(s, welt)
    o.sperre = "bereits_bearbeitet"
    await fall(s, o, "antwort_lesen")
    assert await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id) == []
    assert len(await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id, ansicht="gesperrt")) == 1


async def test_anrufliste_eine_karte_je_nummer_ein_eintrag_je_objekt(s, welt):
    a, b, c = await objekt(s, welt, "A 1"), await objekt(s, welt, "A 3"), await objekt(s, welt, "Z 9")
    await telefon(s, a, "0208 / 87 69 47")
    await telefon(s, b, "020887-6947")
    await fall(s, a, "kein_mailkontakt", 50)
    await fall(s, a, "rueckruf", 5)  # same object, more urgent: one line, the callback wins
    await fall(s, b, "zustellung_fehlgeschlagen", 10)
    await fall(s, c, "kein_mailkontakt", 1)  # no phone
    await fall(s, c, "antwort_lesen", 1)  # not a call
    g = await klaerung.anrufliste(s, MONTAG, welt["projekt"].id)
    assert [x.telefon for x in g] == ["0208876947", None]
    assert [(e.adresse.split(",")[0], e.aufgabe) for e in g[0].eintraege] == [("A 1", "Rückruf erbeten"),
                                                                               ("A 3", "Mail kam zurück – Adresse am Telefon klären")]


async def test_nicht_erreicht_kommt_am_naechsten_werktag_wieder_und_wird_protokolliert(s, welt):
    o = await objekt(s, welt)
    await telefon(s, o, "0201 123456")
    await fall(s, o, "kein_mailkontakt")
    freitag = datetime(2027, 3, 5, 15, 0, tzinfo=TZ)
    r = await klaerung.anruf_erfassen(s, [o.id], "nicht_erreicht", "AB besprochen", welt["werte"], freitag, "test")
    assert r["wieder_am"] == datetime(2027, 3, 8, 7, 0, tzinfo=TZ)  # Monday, not Saturday
    assert await klaerung.anrufliste(s, freitag, welt["projekt"].id) == []
    [g] = await klaerung.anrufliste(s, r["wieder_am"], welt["projekt"].id)
    assert g.eintraege[0].versuche == 1 and g.eintraege[0].letztes_ergebnis == "nicht_erreicht"
    [a] = (await s.execute(select(Anruf).where(Anruf.objekt_id == o.id))).scalars().all()
    assert a.notiz == "AB besprochen" and a.telefon == "0201 123456"


async def test_posteingang_von_hand_zuordnen_stoppt_die_erinnerungen(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    m = Eingang(id=uuid.uuid4(), empfangen_am=MONTAG, absender="x@example.invalid", betreff="Termin", klassifikation="reply",
                zuordnung="none", text="Bitte nächste Woche.", version=1, quelle="tli")
    s.add(m)
    await s.flush()
    await klaerung.eingang_sichten(s, m.id, 1, "zuordnen", o.id, welt["werte"], MONTAG, "test")
    assert (await s.get(Leiter, (o.id, "erkundung"))).beendet == "antwort"
    [k] = await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id)
    assert k.grund == "antwort_lesen" and k.nachricht_id == m.id and k.antwort_auszug == "Bitte nächste Woche."
    with pytest.raises(Abgelehnt) as x:
        await klaerung.eingang_sichten(s, m.id, 1, "kein_objekt", None, welt["werte"], MONTAG, "test")
    assert x.value.code == "veraltet"


async def test_sammelantwort_wird_auf_die_gewaehlten_objekte_verteilt(s, welt):
    a, b, c = await objekt(s, welt, "A 1"), await objekt(s, welt, "A 3"), await objekt(s, welt, "A 5")
    k = await fall(s, a, "sammelantwort_zuordnen", details={"sammel_objekte": [{"id": str(x.id)} for x in (a, b, c)]})
    assert await klaerung.sammelantwort_zuordnen(s, k.id, 1, [a.id, c.id], welt["werte"], MONTAG, "test") == 2
    offen = {(f.objekt_id, f.grund) for f in await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id)}
    assert offen == {(a.id, "antwort_lesen"), (c.id, "antwort_lesen")}


async def test_vorgang_ablehnen_erst_nach_absage_eines_bestaetigten_termins(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await aktionen.buchen(s, o.id, welt["werte"], MONTAG, "kunde")
    await s.refresh(o)
    with pytest.raises(Abgelehnt) as x:
        await klaerung.vorgang_ablehnen(s, o.id, "will nicht", welt["werte"], MONTAG, "test", o.version)
    assert x.value.code == "termin_steht"
    p = await objekt(s, welt, "Ohne Termin 1")
    await aktionen.vorschlag_senden(s, p.id, welt["werte"], MONTAG, "test", erwartet=p.version)
    await fall(s, p, "antwort_lesen")
    await s.refresh(p)
    await klaerung.vorgang_ablehnen(s, p.id, "Eigentümer lehnt ab", welt["werte"], MONTAG, "test", p.version)
    await s.refresh(p)
    assert p.vorgang_status == "abgelehnt" and p.lage == "abgelehnt"
    assert all(m.status in ("ueberholt", "simuliert", "gesendet") for m in await mails(s, p.id))
    assert await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id, objekt_id=p.id) == []


async def test_heute_trennt_antworten_und_anrufe(s, welt):
    a, b = await objekt(s, welt, "A 1"), await objekt(s, welt, "B 1")
    await telefon(s, b, "0201 1")
    await fall(s, a, "antwort_lesen", 30)
    await fall(s, b, "kein_mailkontakt", 3)
    h = await klaerung.heute(s, welt["werte"], MONTAG, welt["projekt"].id, worker_an=False)
    assert [f.grund for f in h["antworten"]] == ["antwort_lesen"] and h["anrufe_gesamt"] == 1
    assert any(x["code"] == "automatik_aus" for x in h["fehlt"])


async def test_ansicht_erkundet_zeigt_faelle_an_schon_erkundeten_objekten(s, welt):
    o, p = await objekt(s, welt, "A 1"), await objekt(s, welt, "B 1")
    o.erkundung_status = "erkundet"
    await fall(s, o, "liste_termin_pruefen")
    await fall(s, p, "antwort_lesen")
    [f] = await klaerung.faelle(s, MONTAG, projekt_id=welt["projekt"].id, ansicht="erkundet")
    assert f.objekt_id == o.id


async def test_heute_zeigt_m365_excel_und_assistent(s, welt):
    """Audit 06 #29: Heute names open Excel questions, open assistant cards, a failed M365 check, and a mailbox
    nobody reads while mails go out."""
    import json
    from app.db.models import AssistentFreigabe, AssistentUnterhaltung, Einstellungen
    from app.vorgang.basis import einstellungen

    row = await s.get(Einstellungen, 1)
    werte = json.loads(json.dumps(row.werte if row else {}))
    werte["m365"] = {**werte.get("m365", {}), "versand": True, "empfang": False}
    werte["m365_pruefung"] = {"am": MONTAG.isoformat(), "grund": "graph_fehler", "meldung": "x", "kalender": [], "postfach": "p"}
    if row is None:
        s.add(Einstellungen(id=1, werte=werte, version=1))
    else:
        row.werte, row.version = werte, row.version + 1
    u = AssistentUnterhaltung(titel="t", erstellt_am=MONTAG, aktualisiert_am=MONTAG, erstellt_von="test")
    s.add(u)
    await s.flush()
    s.add(AssistentFreigabe(unterhaltung_id=u.id, art="sperren", parameter={}, titel="t", zeilen=[], wirkung="w",
                            status="offen", erstellt_am=MONTAG, gilt_bis=MONTAG + timedelta(hours=24)))
    await s.flush()
    h = await klaerung.heute(s, await einstellungen(s), MONTAG, None, worker_an=False)
    assert h["assistent_offen"] == 1
    assert "excel_fragen" in h
    codes = {f["code"] for f in h["fehlt"]}
    assert {"m365_fehler", "posteingang_aus"} <= codes


async def test_gleicher_klaerfall_entsteht_nicht_zweimal(s, welt):
    """Audit 06 wave 4: a second open case with the same object and reason joins the first instead."""
    o = await objekt(s, welt)
    await aktionen.klaerfall(s, o.id, "antwort_lesen", "erste", MONTAG)
    await aktionen.klaerfall(s, o.id, "antwort_lesen", "zweite", MONTAG + timedelta(hours=1))
    [k] = (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == o.id, Klaerfall.offen))).scalars().all()
    assert k.details["wiederholt"] == 1 and "zweite" in k.details["weitere"][0]["text"]


async def test_doppelte_zusammenfuehren(s, welt):
    o = await objekt(s, welt)
    for i in range(3):  # as the Cockpit import left them
        s.add(Klaerfall(id=uuid.uuid4(), objekt_id=o.id, grund="sammelantwort_zuordnen", text=f"t{i}", offen=True,
                        erstellt_am=MONTAG + timedelta(minutes=i), details={}, quelle="cockpit"))
    await s.flush()
    v = await klaerung.doppelte(s)
    assert v["faelle"] >= 2 and v["stand"]
    with pytest.raises(Abgelehnt):
        await klaerung.zusammenfuehren(s, "falsch", MONTAG, "test")
    n = await klaerung.zusammenfuehren(s, v["stand"], MONTAG, "test")
    assert n >= 2
    offen = (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == o.id, Klaerfall.offen))).scalars().all()
    assert len(offen) == 1 and offen[0].text == "t0" and len(offen[0].details["weitere"]) == 2
    assert (await klaerung.doppelte(s))["faelle"] == 0
