"""Block C: projects. Rolled-back transactions; every test makes its own projects."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db.models import Buchung, Klaerfall, Leiter, Projekt
from app.vorgang import aktionen, klaerung, leiter, projekte, terminplan
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def _karte(s, pid):
    return next(x for x in await projekte.uebersicht(s, MONTAG) if x["id"] == pid)


async def test_zahlen_zerlegen_die_objekte_und_hauptprojekt_summiert(s, welt):
    h = await projekte.anlegen(s, f"Haupt {uuid.uuid4().hex[:6]}", "Teststadt", None, MONTAG, "test")
    p = welt["projekt"]
    p.haupt_id = h.id
    for i in range(3):
        await objekt(s, welt, f"Weg {i}")
    k = await _karte(s, p.id)
    assert k["status"] == "aktiv"
    assert k["objekte"] == 3 == sum(k["status_zahlen"].values()) == sum(k["erkundung"].values())
    hk = await _karte(s, h.id)
    assert hk["objekte"] == 3 and hk["unterprojekte"] == 1  # Cockpit showed 0 for a main project


async def test_name_eindeutig_ohne_gross_klein_und_hoechstens_120(s, welt):
    with pytest.raises(aktionen.Feldfehler) as x:
        await projekte.anlegen(s, welt["projekt"].name.upper(), "", None, MONTAG, "test")
    assert "gibt es schon" in x.value.felder["name"]
    with pytest.raises(aktionen.Feldfehler):
        await projekte.anlegen(s, "x" * 121, "", None, MONTAG, "test")
    with pytest.raises(aktionen.Feldfehler):
        await projekte.umbenennen(s, welt["projekt"].id, 1, "   ", None, MONTAG, "test")


async def test_hauptprojekt_nur_eine_ebene_und_folgen_mit_stand(s, welt):
    p = welt["projekt"]
    h = await projekte.anlegen(s, f"Haupt {uuid.uuid4().hex[:6]}", "", None, MONTAG, "test")
    f = await projekte.haupt_folgen(s, p.id, h.id, MONTAG)
    assert f["erkunder_vorher"] == ["Test Erkunder"] and f["erkunder_nachher"] == ["Test Erkunder"]
    await projekte.haupt_setzen(s, p.id, 1, h.id, f["stand"], MONTAG, "test")
    with pytest.raises(aktionen.Feldfehler):  # h is a main project now; it cannot go under another
        await projekte.haupt_folgen(s, h.id, p.id, MONTAG)
    with pytest.raises(Abgelehnt) as x:  # a stale confirmation is refused
        await projekte.haupt_setzen(s, p.id, 2, None, "falsch", MONTAG, "test")
    assert x.value.code == "folgen_geaendert"


async def test_ruhendes_projekt_plant_nichts_erinnert_nicht_und_ruft_nicht_an(s, welt):
    o = await objekt(s, welt, "Ruheweg 1")
    w = welt["werte"]
    await aktionen.vorschlag_senden(s, o.id, w, MONTAG, "test", erwartet=o.version)
    keine_mail = await objekt(s, welt, "Ruheweg 2", email=None)
    s.add(Klaerfall(id=uuid.uuid4(), objekt_id=keine_mail.id, grund="kein_mailkontakt", offen=True, erstellt_am=MONTAG,
                    details={}, quelle="tli", version=1))
    await s.flush()
    assert any(e.objekt_id == keine_mail.id for g in await klaerung.anrufliste(s, MONTAG + timedelta(hours=1)) for e in g.eintraege)

    f = await projekte.status_folgen(s, welt["projekt"].id, "abgeschlossen", MONTAG + timedelta(hours=1))
    assert f["laufende_erinnerungen"] == 1
    await projekte.status_setzen(s, welt["projekt"].id, 1, "abgeschlossen", f["stand"], MONTAG + timedelta(hours=1), "test")

    later = MONTAG + timedelta(days=10)
    assert await leiter.leiter_schritt(s, o.id, w, later) == "projekt_ruht"
    assert (await s.get(Leiter, (o.id, "erkundung"))).beendet == "projekt_ruht"
    e = await terminplan.entwurf(s, welt["projekt"].id, w, later)
    assert e.plan == [] and e.uebersprungen["projekt_ruht"] == 2
    assert not any(e.objekt_id == keine_mail.id for g in await klaerung.anrufliste(s, later) for e in g.eintraege)
    # the old case stays in the project view, not in the global queue
    assert not [x for x in await klaerung.faelle(s, later) if x.objekt_id == keine_mail.id]
    assert [x for x in await klaerung.faelle(s, later, projekt_id=welt["projekt"].id) if x.objekt_id == keine_mail.id]
    # the proposal stays: appointments are not touched
    assert (await s.execute(select(Buchung.status).where(Buchung.objekt_id == o.id))).scalar_one() == "vorgeschlagen"


async def test_loeschen_nur_leer(s, welt):
    with pytest.raises(Abgelehnt):  # named in an Erkunder window
        await projekte.loeschen(s, welt["projekt"].id, 1, MONTAG, "test")
    leer = await projekte.anlegen(s, f"Leer {uuid.uuid4().hex[:6]}", "", None, MONTAG, "test")
    await projekte.loeschen(s, leer.id, 1, MONTAG, "test")
    assert (await s.execute(select(Projekt).where(Projekt.id == leer.id))).first() is None


async def test_projektkarte_zeigt_sperrgruende(s, welt):
    """Audit 06 wave 4: the card breaks locked objects down by reason, in plain words."""
    a = await objekt(s, welt, strasse="S 1")
    b = await objekt(s, welt, strasse="S 2")
    await aktionen.sperren(s, a.id, "Pause", welt["werte"], MONTAG, "test")
    await aktionen.sperren(s, b.id, "Liste", welt["werte"], MONTAG, "test", sperre="kein_ausbau", quelle="liste")
    k = await _karte(s, welt["projekt"].id)
    assert k["gesperrt"] == {"Von Hand gestoppt": 1, "Kein Ausbau geplant": 1}
