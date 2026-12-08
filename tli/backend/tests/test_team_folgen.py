"""Audit 06 #17: editing an Einsatzfenster, an absence or a working time shows first which appointments lose their
footing, then moves them the same way as a removal (open proposals get a new one, confirmed ones become a Klärfall).
Bookings that already lost their footing earlier are not counted twice."""

from __future__ import annotations

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.db.models import Abwesenheit, Buchung, Klaerfall, Protokoll
from app.vorgang import aktionen, team
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, TZ, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def _zwei(s, welt):
    """Two bookings on the same day: one open proposal, one confirmed."""
    w = welt["werte"]
    a, b = await objekt(s, welt, "Folgenweg 1"), await objekt(s, welt, "Folgenweg 2")
    va = await aktionen.vorschlag_senden(s, a.id, w, MONTAG, "test", erwartet=a.version)
    vb = await aktionen.vorschlag_senden(s, b.id, w, MONTAG, "test", erwartet=b.version)
    vb.status = "bestaetigt"
    await s.flush()
    return a, b, va, vb


async def _klaer(s, oid):
    return (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == oid))).scalars().all()


async def test_fenster_aendern(s, welt):
    w, r, p = welt["werte"], welt["erkunder"], welt["projekt"]
    a, b, va, vb = await _zwei(s, welt)
    tag = va.beginnt.astimezone(TZ).isoweekday()
    [f] = await team.fenster_liste(s, r.id, MONTAG.date())
    breiter = team.FensterDaten(date(2027, 1, 1), None, [1, 2, 3, 4, 5], 480, 1080, [p.id])
    assert (await team.fenster_aendern_folgen(s, f["id"], breiter, w, MONTAG))["vorschlaege"] == 0  # more time takes nothing
    andere = [t for t in (1, 2, 3, 4, 5) if t != tag]
    enger = team.FensterDaten(date(2027, 1, 1), None, andere, 540, 1020, [p.id])
    x = await team.fenster_aendern_folgen(s, f["id"], enger, w, MONTAG)
    assert (x["vorschlaege"], x["bestaetigte"]) == (1, 1)
    with pytest.raises(Abgelehnt):
        await team.fenster_aendern(s, f["id"], enger, "falsch", w, MONTAG, "test")
    await team.fenster_aendern(s, f["id"], enger, x["stand"], w, MONTAG, "test")
    neu = (await s.execute(select(Buchung).where(Buchung.objekt_id == a.id, Buchung.status == "vorgeschlagen"))).scalar_one()
    assert neu.id != va.id and neu.beginnt.astimezone(TZ).isoweekday() in andere
    assert [k.grund for k in await _klaer(s, b.id)] == ["einsatz_geaendert"]
    [f2] = await team.fenster_liste(s, r.id, MONTAG.date())
    assert f2["wochentage"] == andere
    assert (await s.execute(select(Protokoll).where(Protokoll.art == "einsatzfenster_geaendert"))).first()


async def test_abwesenheit_aendern_zaehlt_nichts_doppelt(s, welt):
    w, r = welt["werte"], welt["erkunder"]
    a, b, va, vb = await _zwei(s, welt)
    d = va.beginnt.astimezone(TZ).date()
    await aktionen.abwesenheit_anlegen(s, r.id, date(2027, 6, 1), date(2027, 6, 1), "Urlaub", w, MONTAG, "test")
    aid = (await s.execute(select(Abwesenheit.id).where(Abwesenheit.ressource_id == r.id))).scalar_one()
    x = await team.abwesenheit_aendern_folgen(s, aid, d, d, w)
    assert (x["vorschlaege"], x["bestaetigte"]) == (1, 1)
    await team.abwesenheit_aendern(s, aid, d, d, "krank", x["stand"], w, MONTAG, "test")
    assert len(await _klaer(s, b.id)) == 1
    # the confirmed one still stands on that day; widening the absence must not raise a second Klärfall for it
    y = await team.abwesenheit_aendern_folgen(s, aid, d, d + timedelta(days=1), w)
    nach = [bb for bb in (await s.execute(select(Buchung).where(Buchung.ressource_id == r.id, Buchung.status == "vorgeschlagen"))).scalars()
            if bb.beginnt.astimezone(TZ).date() == d + timedelta(days=1)]
    assert (y["vorschlaege"], y["bestaetigte"]) == (len(nach), 0)
    await team.abwesenheit_aendern(s, aid, d, d + timedelta(days=1), "krank", y["stand"], w, MONTAG, "test")
    assert len(await _klaer(s, b.id)) == 1
    a2 = await s.get(Abwesenheit, aid)
    assert (a2.von, a2.bis, a2.grund) == (d, d + timedelta(days=1), "krank")


async def test_arbeitszeit_aendern_mit_folgen(s, welt):
    w, r = welt["werte"], welt["erkunder"]
    a, b, va, vb = await _zwei(s, welt)
    tag = va.beginnt.astimezone(TZ).isoweekday()
    andere = [t for t in (1, 2, 3, 4, 5) if t != tag]
    d = team.RessourceDaten(r.name, r.email, andere, 540, 8,
                            zeitplan=[{"tag": t, "von": 540, "bis": 1020, "pausen": []} for t in andere])
    x = await team.ressource_folgen(s, r.id, d, w, MONTAG)
    assert (x["vorschlaege"], x["bestaetigte"]) == (1, 1)
    with pytest.raises(Abgelehnt):
        await team.ressource_aendern(s, r.id, d, MONTAG, "test", werte=w)  # consequences not looked at
    await team.ressource_aendern(s, r.id, d, MONTAG, "test", werte=w, stand=x["stand"])
    neu = (await s.execute(select(Buchung).where(Buchung.objekt_id == a.id, Buchung.status == "vorgeschlagen"))).scalar_one()
    assert neu.beginnt.astimezone(TZ).isoweekday() in andere
    assert [k.grund for k in await _klaer(s, b.id)] == ["arbeitszeit_geaendert"]
    # a name change alone takes no time away and needs no second step
    await team.ressource_aendern(s, r.id, team.RessourceDaten("Neuer Name", r.email, andere, 540, 8, zeitplan=d.zeitplan), MONTAG, "test", werte=w)


async def test_mobilnummer_des_erkunders(s, welt):
    """Audit 06 wave 4: an Erkunder can have a mobile number (optional), checked loosely and stored."""
    r, w = welt["erkunder"], welt["werte"]
    d = team.RessourceDaten(r.name, r.email, [1, 2, 3, 4, 5], 540, 8, mobil="0151 2345 678")
    await team.ressource_aendern(s, r.id, d, MONTAG, "test", werte=w)
    assert (await s.get(type(r), r.id)).mobil == "0151 2345 678"
    assert "mobil" in team.RessourceDaten(r.name, None, [1], 540, 8, mobil="abc").pruefe()


def test_sperrzeit_als_zeitraum():
    """Audit 06 wave 4: a company-wide closure from–to becomes free days, Saturday and Sunday included."""
    from app.vorgang.aktionen import Feldfehler
    tage = team.sperrzeit(date(2027, 7, 26), date(2027, 8, 6), "Betriebsurlaub")
    assert len(tage) == 12 and set(tage.values()) == {"Betriebsurlaub"}
    with pytest.raises(Feldfehler):
        team.sperrzeit(date(2027, 8, 6), date(2027, 7, 26), "x")
    with pytest.raises(Feldfehler):
        team.sperrzeit(date(2027, 1, 1), date(2027, 6, 1), "zu lang")
