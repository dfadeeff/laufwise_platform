"""Block C: locks, paused proposals, the contact block list. Rolled-back transactions."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select

from app.db.models import Buchung, Kontakt, Objekt
from app.vorgang import aktionen, sperren, terminplan
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def _liste_sperren(s, o, grund="bereits_bearbeitet"):
    o.sperre, o.sperre_text, o.sperre_quelle = grund, "NE4 Inspection: 2026-05-06", "liste"
    await s.flush()


async def test_gruppe_aufheben_nur_mit_aktuellem_stand(s, welt):
    a, b = await objekt(s, welt, "Sperrweg 1"), await objekt(s, welt, "Sperrweg 2")
    for o in (a, b):
        await _liste_sperren(s, o)
    pid = welt["projekt"].id
    u = await sperren.uebersicht(s, MONTAG, projekt_ids=[pid])
    assert u["zaehler"] == {"bereits_bearbeitet": 2} and u["objekte_gesamt"] == 2
    assert u["gruppen"][0]["sperre_text"] == "Laut Liste schon bearbeitet"

    f = await sperren.aufheben_folgen(s, MONTAG, projekt_id=pid, sperre="bereits_bearbeitet")
    assert f["objekte"] == 2 and f["aus_liste"] == 2
    c = await objekt(s, welt, "Sperrweg 3")  # the group grows after the question
    await _liste_sperren(s, c)
    with pytest.raises(Abgelehnt) as x:
        await sperren.aufheben(s, welt["werte"], MONTAG, "test", f["stand"], projekt_id=pid, sperre="bereits_bearbeitet")
    assert x.value.code == "folgen_geaendert"

    f = await sperren.aufheben_folgen(s, MONTAG, projekt_id=pid, sperre="bereits_bearbeitet")
    assert await sperren.aufheben(s, welt["werte"], MONTAG, "test", f["stand"], projekt_id=pid, sperre="bereits_bearbeitet") == 3
    assert not (await sperren.uebersicht(s, MONTAG, projekt_ids=[pid]))["gruppen"]
    # free again: the next plan picks them up
    e = await terminplan.entwurf(s, pid, welt["werte"], MONTAG)
    assert e.uebersprungen.get("kontakt_gesperrt", 0) == 0


async def test_suche_und_seiten(s, welt):
    for i in range(5):
        await _liste_sperren(s, await objekt(s, welt, f"Seitenweg {i}"))
    pid = welt["projekt"].id
    seite = await sperren.uebersicht(s, MONTAG, projekt_ids=[pid], offset=2, limit=2)
    assert seite["objekte_gesamt"] == 5 and [o["adresse"][:11] for o in seite["objekte"]] == ["Seitenweg 2", "Seitenweg 3"]
    assert (await sperren.uebersicht(s, MONTAG, projekt_ids=[pid], suche="weg 4"))["objekte_gesamt"] == 1


async def test_pausierter_vorschlag_freigeben(s, welt):
    o = await objekt(s, welt, "Pausenweg 1")
    w = welt["werte"]
    await aktionen.vorschlag_senden(s, o.id, w, MONTAG, "test", erwartet=o.version)
    await aktionen.sperren(s, o.id, "Eigentümer will keine Mails", w, MONTAG, "test")
    p = await sperren.pausiert(s, MONTAG, [welt["projekt"].id])
    assert len(p["vorschlaege"]) == 1 and p["vorschlaege"][0]["sperre_text"] == "Von Hand gestoppt"
    with pytest.raises(Abgelehnt):
        await sperren.freigeben(s, w, MONTAG, "test", alle_stand="alt", projekt_ids=[welt["projekt"].id])
    assert await sperren.freigeben(s, w, MONTAG, "test", alle_stand=p["stand"], projekt_ids=[welt["projekt"].id]) == 1
    b = (await s.execute(select(Buchung).where(Buchung.objekt_id == o.id))).scalar_one()
    assert (b.status, b.abgesagt_grund) == ("abgesagt", "sperre_freigegeben")
    assert not (await sperren.pausiert(s, MONTAG, [welt["projekt"].id]))["vorschlaege"]


async def test_sperrliste_sperrt_wirklich_und_gibt_nur_eigene_frei(s, welt):
    """Cockpit listed a housing company and locked 0 objects. Name, company and domain all match here."""
    w = welt["werte"]
    a = await objekt(s, welt, "Listenweg 1", email="technik@wohnung-test.example")
    b = await objekt(s, welt, "Listenweg 2", email=None)
    (await s.execute(select(Kontakt).where(Kontakt.objekt_id == b.id))).scalar_one().firma = "  Wohnung  Test AG "
    c = await objekt(s, welt, "Listenweg 3", email="x@wohnung-test.example")
    await _liste_sperren(s, c)  # already locked by the list: stays the list's lock
    frei = await objekt(s, welt, "Listenweg 4", email="andere@example.invalid")

    f = await sperren.sperrliste_folgen(s, "@wohnung-test.example", MONTAG)
    assert (f["art"], f["treffer"], f["neu_gesperrt"], f["schon_gesperrt"]) == ("domain", 2, 1, 1)
    await sperren.sperrliste_setzen(s, "@wohnung-test.example", None, f["stand"], w, MONTAG, "test")
    f2 = await sperren.sperrliste_folgen(s, "wohnung test ag", MONTAG)
    assert f2["neu_gesperrt"] == 1  # company, whitespace and case ignored
    await sperren.sperrliste_setzen(s, "wohnung test ag", "Schlüssel bei der Verwaltung", f2["stand"], w, MONTAG, "test")
    with pytest.raises(aktionen.Feldfehler):
        await sperren.sperrliste_folgen(s, "WOHNUNG TEST AG", MONTAG)

    for o in (a, b):
        await s.refresh(o)
        assert o.sperre == "sperrliste" and o.lage == "kontakt_auf_sperrliste"
    await s.refresh(frei)
    assert frei.sperre is None
    with pytest.raises(Abgelehnt) as x:  # a block-list lock is lifted on the list, not one by one
        g = await sperren.aufheben_folgen(s, MONTAG, objekt_id=a.id)
        await sperren.aufheben(s, w, MONTAG, "test", g["stand"], objekt_id=a.id)
    assert x.value.code == "sperrliste"

    eintrag = next(e for e in await sperren.sperrliste(s) if e["eintrag"] == "@wohnung-test.example")
    assert eintrag["durch_liste_gesperrt"] == 1
    r = await sperren.sperrliste_entfernen_folgen(s, eintrag["id"], MONTAG)
    assert await sperren.sperrliste_entfernen(s, eintrag["id"], r["stand"], w, MONTAG, "test") == 1
    for o, erwartet in ((a, None), (b, "sperrliste"), (c, "bereits_bearbeitet")):
        await s.refresh(o)
        assert o.sperre == erwartet


async def test_sperrliste_anwenden_fuer_neue_objekte(s, welt):
    f = await sperren.sperrliste_folgen(s, "neu@example.invalid", MONTAG)
    await sperren.sperrliste_setzen(s, "neu@example.invalid", None, f["stand"], welt["werte"], MONTAG, "test")
    o = await objekt(s, welt, "Importweg 1", email="Neu@Example.invalid")
    assert await sperren.anwenden(s, welt["werte"], MONTAG, "import", nur=[o.id]) == 1
    assert (await s.get(Objekt, o.id)).sperre == "sperrliste"


async def test_aufheben_prueft_pausierte_vorschlaege_neu(s, welt):
    """Audit 06 #24: lifting a lock revives a paused proposal only if it can still stand: a holiday added meanwhile
    cancels it, retires its link and leaves a Klärfall for a person to book."""
    from datetime import date

    from app.db.models import Buchungslink, Feiertag, Klaerfall

    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await aktionen.sperren(s, o.id, "Ruft zurück", welt["werte"], MONTAG, "test")
    [b] = (await s.execute(select(Buchung).where(Buchung.objekt_id == o.id))).scalars().all()
    s.add(Feiertag(datum=b.beginnt.astimezone(MONTAG.tzinfo).date(), bezeichnung="Test-Feiertag"))
    await s.flush()
    f = await sperren.aufheben_folgen(s, MONTAG, objekt_id=o.id)
    assert f["vorschlaege_ungueltig"] == 1
    await sperren.aufheben(s, welt["werte"], MONTAG, "test", f["stand"], objekt_id=o.id)
    await s.refresh(b)
    assert b.status == "abgesagt" and b.abgesagt_grund == "nach_sperre_ungueltig"
    assert not (await s.execute(select(Buchungslink).where(Buchungslink.objekt_id == o.id, Buchungslink.entwertet_am.is_(None)))).first()
    assert (await s.execute(select(Klaerfall.grund).where(Klaerfall.objekt_id == o.id, Klaerfall.offen.is_(True)))).scalars().all() == ["vorschlag_nicht_fortsetzbar"]


async def test_freigegebene_vorschlaege_zurueckholen(s, welt):
    """Audit 06 #24: a proposal whose time was released because of a lock comes back when the lock is gone and the
    time is still free; no mail goes out."""
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await aktionen.sperren(s, o.id, "Ruft zurück", welt["werte"], MONTAG, "test")
    [b] = (await s.execute(select(Buchung).where(Buchung.objekt_id == o.id))).scalars().all()
    await sperren.freigeben(s, welt["werte"], MONTAG, "test", buchung_id=b.id)
    assert (await sperren.zurueckholbar(s, MONTAG))["vorschlaege"] == []  # still locked
    f = await sperren.aufheben_folgen(s, MONTAG, objekt_id=o.id)
    await sperren.aufheben(s, welt["werte"], MONTAG, "test", f["stand"], objekt_id=o.id)
    z = await sperren.zurueckholbar(s, MONTAG)
    assert [x["buchung_id"] for x in z["vorschlaege"]] == [b.id]
    r = await sperren.zurueckholen(s, welt["werte"], MONTAG, "test", z["stand"])
    assert r == {"zurueckgeholt": 1, "bleiben": {}}
    await s.refresh(b)
    assert b.status == "vorgeschlagen"
