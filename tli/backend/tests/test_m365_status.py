"""Audit 06 #28: the Microsoft 365 status and „Verbindung testen“. The test reads the mailbox and the configured
calendars once, sends and changes nothing, and keeps the result with the time it was checked."""

from __future__ import annotations

import httpx
import pytest

from app.db.models import Ressource
from app.m365.graph import Graph
from app.vorgang import m365_status
from tests.test_vorgang import MONTAG, anyio_backend, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


def _graph(antwort):
    def h(r: httpx.Request) -> httpx.Response:
        if r.url.host == "login.microsoftonline.com":
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        assert r.method == "GET"  # a test only reads
        return antwort(r)
    return Graph("t", "c", "x", transport=httpx.MockTransport(h), schlafen=lambda _s: None)


async def test_verbindung_testen_ok_und_kalender_einzeln(s, welt):
    r = (await s.execute(Ressource.__table__.select().limit(1))).first()
    erk = await s.get(Ressource, r.id)
    erk.m365_kalender = "erkunder@example.invalid"
    await s.flush()

    def antwort(req):
        if "erkunder@example.invalid" in str(req.url):
            return httpx.Response(403, json={"error": {"code": "ErrorAccessDenied", "message": "nope"}})
        return httpx.Response(200, json={"id": "inbox", "totalItemCount": 3})

    e = await m365_status.testen(s, _graph(antwort), "termin@example.invalid", MONTAG, "test")
    assert e["grund"] == "ok" and e["postfach"] == "termin@example.invalid"
    [k] = e["kalender"]
    assert k["postfach"] == "erkunder@example.invalid" and not k["ok"]
    st = await m365_status.lesen(s)
    assert st["letzte_pruefung"]["grund"] == "ok"


async def test_ohne_konfiguration_und_bei_fehler(s, welt):
    e = await m365_status.testen(s, None, None, MONTAG, "test")
    assert e["grund"] == "nicht_konfiguriert"
    e = await m365_status.testen(s, _graph(lambda r: httpx.Response(404, json={"error": {"code": "ErrorInvalidUser", "message": "kein Postfach"}})),
                                 "falsch@example.invalid", MONTAG, "test")
    assert e["grund"] == "graph_fehler" and "kein Postfach" in e["meldung"]
