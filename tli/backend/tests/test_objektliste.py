"""Audit 06 #12: the object list says where each object stands (Lage), its next appointment with kind, date and
person, the survey state and effort; the status chips carry counts; paging goes past Cockpit's 200."""

from __future__ import annotations

import pytest

from app.vorgang import aktionen
from tests.test_api_vorgang import client  # noqa: F401 - fixture
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


async def test_zeilen_zaehler_und_blaettern(client, s, welt):
    pid = str(welt["projekt"].id)
    a = await objekt(s, welt, "Zqx-Listenstraße 1")
    b = await objekt(s, welt, "Zqx-Listenstraße 2")
    await aktionen.vorschlag_senden(s, a.id, welt["werte"], MONTAG, "test", erwartet=None)
    r = (await client.get("/api/v1/objekte", params={"q": "Zqx-Listenstraße", "projekt_id": pid})).json()
    assert r["gesamt"] == 2 and sum(r["zaehler"].values()) == 2
    zeile = {x["strasse"]: x for x in r["items"]}
    t = zeile["Zqx-Listenstraße 1"]["termin"]
    assert t["art"] == "erkundung" and t["status"] == "vorgeschlagen" and t["ressource"] and t["beginnt"]
    assert zeile["Zqx-Listenstraße 1"]["lage_text"] and zeile["Zqx-Listenstraße 2"]["termin"] is None
    assert zeile["Zqx-Listenstraße 2"]["erkundung_status"] == "offen"
    # counts ignore the status filter, so every chip shows its number while one is chosen
    st = zeile["Zqx-Listenstraße 1"]["status"]
    r2 = (await client.get("/api/v1/objekte", params=[("q", "Zqx-Listenstraße"), ("status", st)])).json()
    assert r2["gesamt"] == 1 and r2["zaehler"] == r["zaehler"]
    # paging: the second page holds the rest, no 200 ceiling on offset
    p1 = (await client.get("/api/v1/objekte", params={"q": "Zqx-Listenstraße", "limit": 1, "offset": 0})).json()
    p2 = (await client.get("/api/v1/objekte", params={"q": "Zqx-Listenstraße", "limit": 1, "offset": 1})).json()
    assert {p1["items"][0]["id"], p2["items"][0]["id"]} == {str(a.id), str(b.id)}
