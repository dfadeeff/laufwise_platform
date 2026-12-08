"""Stage 4a: mail through termin@ as a laufwise runbook. A fake Microsoft Graph (httpx MockTransport) stands in.

What is tested is the promise: a mail counts as sent only when it is in Sent Items, and no failure — lost
answer, crash, slow mailbox, outage — can make it go out twice.
"""

from __future__ import annotations

import json
import uuid
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

import laufwise.engine.local
from app.db.models import Postausgang, Protokoll
from app.m365.graph import Graph
from app.vorgang import aktionen, leiter, versand_m365
from tests.test_vorgang import MONTAG, anyio_backend, mails, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio
POSTFACH = "termin@example.invalid"


class FakeGraph:
    """Drafts and Sent Items of one mailbox. Knobs reproduce what goes wrong in real life."""

    def __init__(self):
        self.entwuerfe: dict[str, dict] = {}
        self.gesendet: list[dict] = []
        self.token_kaputt = False
        self.senden = "ok"          # ok | antwort_verloren (sent, then 504) | fehler (500, nothing sent)
        self.sichtbar_nach = 0      # Sent Items reads that still miss a fresh mail (eventual consistency)
        self.sendeaufrufe = 0

    def __call__(self, r: httpx.Request) -> httpx.Response:
        if r.url.host == "login.microsoftonline.com":
            if self.token_kaputt:
                return httpx.Response(401, json={"error": "invalid_client"})
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        assert r.headers["Authorization"] == "Bearer t"
        pfad = r.url.path.removeprefix("/v1.0")
        basis = f"/users/{POSTFACH}"
        if r.method == "POST" and pfad == f"{basis}/messages":
            d = json.loads(r.content)
            mid = f"AAMk{uuid.uuid4().hex[:10]}"
            self.entwuerfe[mid] = {"id": mid, "isDraft": True, "internetMessageId": f"<{uuid.uuid4().hex}@example.invalid>", "nachricht": d}
            return httpx.Response(201, json=self.entwuerfe[mid])
        if r.method == "POST" and pfad.endswith("/send"):
            mid = pfad.split("/")[-2]
            self.sendeaufrufe += 1
            if self.senden == "fehler":
                return httpx.Response(500, json={"error": {"code": "ErrorInternalServerError", "message": "boom"}})
            e = self.entwuerfe.pop(mid, None)
            if e is None:
                return httpx.Response(404, json={"error": {"code": "ErrorItemNotFound", "message": "weg"}})
            self.gesendet.append({**e, "id": f"SENT{uuid.uuid4().hex[:8]}", "isDraft": False, "sentDateTime": "2027-03-01T09:00:00Z"})
            return httpx.Response(504) if self.senden == "antwort_verloren" else httpx.Response(202)
        if r.method == "GET" and pfad.startswith(f"{basis}/messages/"):
            e = self.entwuerfe.get(pfad.split("/")[-1])
            return httpx.Response(200, json={"id": e["id"], "isDraft": True}) if e else \
                httpx.Response(404, json={"error": {"code": "ErrorItemNotFound", "message": "weg"}})
        if r.method == "GET" and pfad == f"{basis}/mailFolders/sentitems/messages":
            f = parse_qs(urlparse(str(r.url)).query)["$filter"][0]
            imid = f.split("'", 1)[1].rsplit("'", 1)[0].replace("''", "'")
            if self.sichtbar_nach > 0:
                self.sichtbar_nach -= 1
                return httpx.Response(200, json={"value": []})
            return httpx.Response(200, json={"value": [{"id": m["id"], "internetMessageId": m["internetMessageId"]}
                                                       for m in self.gesendet if m["internetMessageId"] == imid]})
        return httpx.Response(400, json={"error": {"code": "unerwartet", "message": f"{r.method} {pfad}"}})


@pytest.fixture(autouse=True)
def ohne_warten(monkeypatch):
    monkeypatch.setattr(laufwise.engine.local.time, "sleep", lambda _s: None)


@pytest.fixture
def fake():
    return FakeGraph()


@pytest.fixture
def g(fake):
    return Graph("tenant", "client", "geheim", transport=httpx.MockTransport(fake), schlafen=lambda _s: None)


@pytest.fixture
def sm(s):
    return async_sessionmaker(bind=s.bind, expire_on_commit=False, join_transaction_mode="create_savepoint")


async def angefragt(s, welt, ics: bool = False) -> Postausgang:
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    [m] = await mails(s, o.id)
    m.status, m.gesendet_am = "sendet", MONTAG  # claimed, as versand_tick does with M365 on
    if ics:
        m.anhang_ics = "BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n"
    await s.flush()
    return m


async def test_gilt_erst_als_gesendet_wenn_es_in_gesendete_elemente_steht(s, welt, sm, g, fake):
    m = await angefragt(s, welt, ics=True)
    assert await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG) == "gesendet"
    await s.refresh(m)
    [raus] = fake.gesendet
    assert m.status == "gesendet" and m.internet_message_id == raus["internetMessageId"]
    n = raus["nachricht"]
    assert n["toRecipients"] == [{"emailAddress": {"address": "eigentuemer@example.invalid"}}]
    assert {"name": "X-TLI-Mail", "value": str(m.id)} in n["internetMessageHeaders"]
    assert n["attachments"][0]["contentType"] == "text/calendar"
    [p] = (await s.execute(select(Protokoll).where(Protokoll.art == "mail_gesendet", Protokoll.objekt_id == m.objekt_id))).scalars().all()
    [beleg] = p.details["beleg"]
    assert beleg["status"] == "ok" and beleg["vorher"] != beleg["nachher"] and beleg["werkzeuge"][0]["tool"] == "graph.mail_senden"


async def test_verlorene_antwort_wird_durch_nachsehen_entschieden(s, welt, sm, g, fake):
    fake.senden = "antwort_verloren"
    fake.sichtbar_nach = 2  # and the mailbox shows it only on the third look
    m = await angefragt(s, welt)
    assert await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG) == "gesendet"
    assert len(fake.gesendet) == 1 and fake.sendeaufrufe == 1


async def test_fehlgeschlagen_heisst_unbestaetigt_und_der_naechste_lauf_sendet_genau_einmal(s, welt, sm, g, fake):
    fake.senden = "fehler"
    m = await angefragt(s, welt)
    assert await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG) == "unbestaetigt"
    await s.refresh(m)
    assert m.status == "unbestaetigt" and m.sendeversuche == 1 and not fake.gesendet
    fake.senden = "ok"
    assert await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG) == "gesendet"
    await s.refresh(m)
    assert m.status == "gesendet" and len(fake.gesendet) == 1


async def test_absturz_nach_dem_senden_fuehrt_nie_zu_einer_zweiten_mail(s, welt, sm, g, fake):
    m = await angefragt(s, welt)
    await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG)
    await s.refresh(m)
    m.status = "sendet"  # as if the process died before writing "gesendet"
    await s.flush()
    assert await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG) == "schon_gesendet"
    await s.refresh(m)
    assert m.status == "gesendet" and len(fake.gesendet) == 1 and fake.sendeaufrufe == 1


async def test_postfach_nicht_erreichbar_aendert_nichts(s, welt, sm, g, fake):
    fake.token_kaputt = True
    m = await angefragt(s, welt)
    assert await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG) == "kein_entwurf"
    await s.refresh(m)
    assert m.status == "sendet" and "nicht angelegt" in m.grund and not fake.entwuerfe and not fake.gesendet


async def test_geloeschter_entwurf_wird_nach_sechs_laeufen_blockiert(s, welt, sm, g, fake):
    m = await angefragt(s, welt)
    fake.senden = "fehler"
    await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG)
    fake.entwuerfe.clear()  # someone deleted the draft in Outlook; it was never sent
    for _ in range(versand_m365.MAX_VERSUCHE - 1):
        await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG)
    await s.refresh(m)
    assert m.status == "blockiert" and "Postfach termin@" in m.grund and not fake.gesendet
    assert (await s.execute(select(Protokoll).where(Protokoll.art == "mail_versand_unklar", Protokoll.objekt_id == m.objekt_id))).first()


async def test_gestoppte_mail_wird_nicht_gesendet(s, welt, sm, g, fake):
    m = await angefragt(s, welt)
    m.status = "ueberholt"
    await s.flush()
    assert await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG) == "uebersprungen"
    assert not fake.entwuerfe and not fake.gesendet


async def test_versand_tick_beansprucht_nur_wenn_echt(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await leiter.versand_tick(s, welt["werte"], MONTAG + timedelta(hours=1))
    [m] = await mails(s, o.id)
    assert m.status == "simuliert"
    o2 = await objekt(s, welt, strasse="Echtweg 2")
    await aktionen.vorschlag_senden(s, o2.id, welt["werte"], MONTAG, "test", erwartet=o2.version)
    await leiter.versand_tick(s, welt["werte"], MONTAG + timedelta(hours=1), echt=True)
    [m2] = await mails(s, o2.id)
    assert m2.status == "sendet" and m2.gesendet_am == MONTAG + timedelta(hours=1)


async def test_html_mit_logo_inline(s, welt, sm, g, fake):
    """Audit 06 #7: the mail leaves as HTML (text kept in the Postausgang), the PNG logo travels inline."""
    from app.db.models import Logo
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
    s.add(Logo(pos="rechts", content_type="image/png", daten=png, sha256="x", geaendert_am=MONTAG, geaendert_von="test"))
    await s.flush()
    m = await angefragt(s, welt)
    assert m.html and 'cid:logo_rechts' in m.html and "cid:logo_links" not in m.html
    assert await versand_m365._eine(sm, g, POSTFACH, m.id, MONTAG) == "gesendet"
    n = fake.gesendet[-1]["nachricht"]
    assert n["body"]["contentType"] == "HTML" and "cid:logo_rechts" in n["body"]["content"]
    [a] = [x for x in n["attachments"] if x.get("isInline")]
    assert a["contentId"] == "logo_rechts" and a["contentType"] == "image/png"
