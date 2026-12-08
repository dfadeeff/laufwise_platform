"""The HTTP layer of block A, end to end through the app, inside the rolled-back test transaction."""

from __future__ import annotations

import re
from datetime import datetime, timedelta

import httpx
import pytest

from app.db.session import get_session
from app.main import app
from app.api.v1 import vorgang as vorgang_api
from tests.test_vorgang import MONTAG, TZ, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


@pytest.fixture
async def client(s, monkeypatch):
    async def sitzung():
        yield s
    app.dependency_overrides[get_session] = sitzung
    monkeypatch.setattr(vorgang_api, "jetzt", lambda werte: _Uhr.jetzt)
    # route handlers commit with `async with s.begin()`; inside the test transaction that is a savepoint
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        yield c
    app.dependency_overrides.clear()


class _Uhr:
    jetzt = MONTAG


async def test_buero_schlaegt_vor_eigentuemer_bucht_um_erkunder_erfasst(client, s, welt):
    o = await objekt(s, welt, we=3)
    v = (await client.get(f"/api/v1/objekte/{o.id}/vorschlag")).json()
    assert v["moeglich"] and v["vorschlag"]["ressource"] == "Test Erkunder"
    r = await client.post(f"/api/v1/objekte/{o.id}/vorschlag", json={"version": v["version"]})
    assert r.status_code == 200, r.text
    # stale version is refused, nothing written
    r2 = await client.post(f"/api/v1/objekte/{o.id}/vorschlag", json={"version": v["version"]})
    assert r2.status_code == 409 and r2.json()["error"]["code"] == "veraltet"

    detail = (await client.get(f"/api/v1/objekte/{o.id}")).json()
    assert detail["lage"] == "erkundung_wartet" and detail["mails"][0]["art"] == "erkundung_anfrage"
    token = re.search(r"/b/([A-Za-z0-9_-]{40,})", detail["mails"][0]["text"]).group(1)

    seite = (await client.get(f"/api/public/buchung/{token}")).json()
    assert seite["zustand"] == "vorgeschlagen" and seite["tage"] and "Frau Test" not in str(seite)
    assert {"impressum_url", "datenschutz_url", "anschrift"} <= set(seite)  # audit 06 wave 4: legal footer
    ziel = seite["tage"][1]["slots"][2]
    gebucht = (await client.post(f"/api/public/buchung/{token}/waehlen",
                                 json={"beginnt": ziel["beginnt"], "ressource_id": ziel["ressource_id"]})).json()
    assert gebucht["zustand"] == "bestaetigt"
    assert datetime.fromisoformat(gebucht["termin"]["beginnt"]) == datetime.fromisoformat(ziel["beginnt"])

    tag = datetime.fromisoformat(ziel["beginnt"]).astimezone(TZ).date()
    tl = (await client.post(f"/api/v1/erkunder/{welt['erkunder'].id}/tageslinks", json={"tag": tag.isoformat()})).json()
    ttoken = tl["link"].rsplit("/", 1)[1]
    _Uhr.jetzt = datetime.combine(tag, datetime.min.time(), TZ) + timedelta(hours=8)
    plan = (await client.get(f"/api/public/tag/{ttoken}")).json()
    assert [t["objekt_id"] for t in plan["termine"]] == [str(o.id)] and plan["termine"][0]["kontakt"] == "Frau Test"
    _Uhr.jetzt = datetime.fromisoformat(ziel["beginnt"]) + timedelta(minutes=45)
    fehl = await client.post(f"/api/public/tag/{ttoken}/erkundung/{o.id}", json={
        "version": 0, "leitungsweg": "?", "geschosse": 3, "we_bestaetigt": 3, "aufwand_stunden": 0})
    assert fehl.status_code == 422 and set(fehl.json()["error"]["felder"]) == {"leitungsweg", "aufwand_stunden"}
    ok = await client.post(f"/api/public/tag/{ttoken}/erkundung/{o.id}", json={
        "version": 0, "leitungsweg": "schacht", "geschosse": 3, "we_bestaetigt": 3, "aufwand_stunden": 5})
    assert ok.status_code == 200, ok.text
    assert ok.json()["termine"][0]["ergebnis"] == "erfasst"
    fremd = await client.post(f"/api/public/tag/{ttoken}/kein-zugang/{welt['projekt'].id}", json={})
    assert fremd.status_code == 403
    _Uhr.jetzt = MONTAG
