"""Audit 06 #14/#15: the calendar — any range up to 6 weeks, one person or all, filters, multi-day chains,
installation capacity per day, people who left but still have appointments, and CSV/ICS of the same view."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import update

from app.db.models import Buchung, Ressource
from app.vorgang import kalender
from tests.test_installation import trupp  # noqa: F401
from tests.test_vorgang import MONTAG, TZ, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio
TAG = MONTAG.date()


def _b(o, r, art, beginnt, stunden=0.5, status="bestaetigt", tage=None):
    return Buchung(id=uuid.uuid4(), objekt_id=o.id, ressource_id=r.id, art=art, beginnt=beginnt,
                   endet=beginnt + timedelta(hours=stunden), status=status, version=1, tage=tage)


async def test_filter_personen_und_export(s, welt):
    e = welt["erkunder"]
    weg = Ressource(id=uuid.uuid4(), art="erkunder", name="Ausgeschieden", arbeitstage=[1, 2, 3, 4, 5], beginn_minute=480,
                    stunden_je_tag=8, aktiv=False)
    s.add(weg)
    a = await objekt(s, welt, "Ahornweg 1")
    b = await objekt(s, welt, "Buchenweg 2")
    b.plz = "47999"
    await s.flush()
    s.add_all([_b(a, e, "erkundung", MONTAG.replace(hour=9)), _b(b, weg, "erkundung", MONTAG.replace(hour=17, minute=30)),
               _b(b, e, "erkundung", MONTAG.replace(hour=11), status="abgesagt"),
               _b(a, e, "erkundung", MONTAG.replace(hour=10) + timedelta(days=5))])  # Saturday
    await s.flush()
    k = await kalender.ansicht(s, welt["werte"], TAG, TAG + timedelta(days=6), "erkundung")
    namen = {p["name"]: p["aktiv"] for p in k["personen"]}
    assert namen["Ausgeschieden"] is False and namen["Test Erkunder"] is True  # gone, but their appointment shows
    # cancelled ones are counted for the filter but drawn only when asked for (audit 2026-12-08 (2))
    assert len(k["eintraege"]) == 3 and {x["status"] for x in k["eintraege"]} == {"bestaetigt"}
    assert k["zaehler"]["abgesagt"] == 1
    assert any(x["beginnt"].astimezone(TZ).weekday() == 5 for x in k["eintraege"])  # weekends are not dropped
    assert k["zaehler"]["bestaetigt"] == 3

    nur = await kalender.ansicht(s, welt["werte"], TAG, TAG + timedelta(days=6), "erkundung", ressource_id=weg.id)
    assert [x["adresse"] for x in nur["eintraege"]] == ["Buchenweg 2"]
    assert len((await kalender.ansicht(s, welt["werte"], TAG, TAG, "erkundung", plz=["47999"]))["eintraege"]) == 1  # the other is cancelled
    assert len((await kalender.ansicht(s, welt["werte"], TAG, TAG, "erkundung", q="ahorn"))["eintraege"]) == 1
    assert len((await kalender.ansicht(s, welt["werte"], TAG, TAG, "erkundung", status=["abgesagt"]))["eintraege"]) == 1

    csv = kalender.als_csv(k).decode("utf-8-sig")
    assert csv.splitlines()[0].startswith("Datum;Von;Bis;") and csv.count("\n") == 4 and "Ahornweg 1" in csv
    ics = kalender.als_ics(k)
    assert ics.count("BEGIN:VEVENT") == 3  # only confirmed ones go to other calendars
    assert "METHOD:PUBLISH" in ics and "Buchenweg 2" in ics


async def test_mehrtagig_und_trupp_kapazitaet(s, welt, trupp):
    o = await objekt(s, welt, "Lindenweg 4", we=8)
    tage = [TAG, TAG + timedelta(days=1)]
    s.add(_b(o, trupp, "installation", MONTAG.replace(hour=9), stunden=34, tage=[t.isoformat() for t in tage]))
    await s.flush()
    k = await kalender.ansicht(s, welt["werte"], TAG - timedelta(days=1), TAG + timedelta(days=2), "installation")
    [x] = k["eintraege"]
    assert x["tage"] == tage
    kap = {t["datum"]: t for t in k["tage"]}
    assert (kap[TAG]["kapazitaet_we"], kap[TAG]["belegt_we"]) == (12, 8)
    assert kap[TAG + timedelta(days=1)]["belegt_we"] == 8 and kap[TAG + timedelta(days=2)]["belegt_we"] == 0
    assert kap[TAG - timedelta(days=1)]["kapazitaet_we"] == 0  # Sunday: no Trupp day
    # starts before the range, still shown on its second day
    assert len((await kalender.ansicht(s, welt["werte"], TAG + timedelta(days=1), TAG + timedelta(days=1), "installation"))["eintraege"]) == 1
    await s.execute(update(Ressource).where(Ressource.id == trupp.id).values(aktiv=False))
    assert [p["name"] for p in (await kalender.ansicht(s, welt["werte"], TAG, TAG, "installation"))["personen"]] == ["Test Trupp"]


async def test_api_und_downloads(s, welt):
    from httpx import ASGITransport, AsyncClient

    from app.db.session import get_session
    from app.main import app

    async def sitzung():
        yield s
    app.dependency_overrides[get_session] = sitzung
    try:
        o = await objekt(s, welt, "Ahornweg 7")
        s.add(_b(o, welt["erkunder"], "erkundung", MONTAG.replace(hour=9)))
        await s.flush()
        q = f"von={TAG}&bis={TAG}&ressource_id={welt['erkunder'].id}"
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            k = (await c.get(f"/api/v1/kalender?{q}&art=erkundung")).json()
            assert [x["adresse"] for x in k["eintraege"]] == ["Ahornweg 7"] and k["eintraege"][0]["projekt"]
            alle = (await c.get(f"/api/v1/kalender?{q}")).json()  # both kinds, as the overview asks
            assert len(alle["eintraege"]) == 1
            r = await c.get(f"/api/v1/kalender.csv?{q}&art=erkundung")
            assert r.headers["content-disposition"].endswith(f'kalender-{TAG}-bis-{TAG}.csv"') and "Ahornweg 7" in r.content.decode("utf-8-sig")
            assert "BEGIN:VEVENT" in (await c.get(f"/api/v1/kalender.ics?{q}&art=erkundung")).text
            assert (await c.get(f"/api/v1/kalender?von={TAG}&bis={TAG + timedelta(days=90)}")).status_code == 422
    finally:
        app.dependency_overrides.clear()


async def test_ics_und_info_blatt_je_buchung(s, welt):
    from httpx import ASGITransport, AsyncClient

    from app.db.session import get_session
    from app.main import app

    async def sitzung():
        yield s
    app.dependency_overrides[get_session] = sitzung
    try:
        o = await objekt(s, welt, "Ahornweg 9")
        fest = _b(o, welt["erkunder"], "erkundung", MONTAG.replace(hour=9))
        offen = _b(o, welt["erkunder"], "erkundung", MONTAG.replace(hour=11), status="vorgeschlagen")
        s.add_all([fest, offen])
        await s.flush()
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            r = await c.get(f"/api/v1/buchungen/{fest.id}/termin.ics")
            assert r.status_code == 200 and f"UID:{fest.id}@tli-terminierung" in r.text and r.headers["content-type"].startswith("text/calendar")
            p = await c.get(f"/api/v1/buchungen/{fest.id}/info-blatt")
            assert p.status_code == 200 and p.content.startswith(b"%PDF") and p.headers["content-type"] == "application/pdf"
            for pfad in (f"/api/v1/buchungen/{offen.id}/termin.ics", f"/api/v1/buchungen/{offen.id}/info-blatt"):
                assert (await c.get(pfad)).status_code == 404  # only a confirmed appointment has documents
    finally:
        app.dependency_overrides.clear()
