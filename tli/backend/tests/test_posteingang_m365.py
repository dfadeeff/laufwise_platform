"""Stage 4b: reading termin@. Classification is pure; assignment and effects run against the test database;
the inbox is a fake Graph."""

from __future__ import annotations

import uuid
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.models import Eingang, Klaerfall, Objekt, PostausgangObjekt, Postausgang
from app.domain import eingang as dom
from app.m365.graph import Graph
from app.vorgang import aktionen, posteingang_m365
from app.vorgang.basis import referenz
from tests.test_vorgang import MONTAG, anyio_backend, mails, objekt, s, token_aus, welt  # noqa: F401

pytestmark = pytest.mark.anyio
POSTFACH = "termin@tli.example"


def n(betreff="AW: Termin", absender="eigentuemer@example.invalid", text="Passt.", **kopf) -> dom.Nachricht:
    return dom.Nachricht(absender=absender, betreff=betreff, text=text, kopf={k.replace("_", "-"): v for k, v in kopf.items()})


@pytest.mark.parametrize("nachricht, erwartet", [
    (n(), "reply"),
    (n(betreff="Unzustellbar: Glasfaser"), "bounce"),
    (n(absender="MAILER-DAEMON@mx.example"), "bounce"),
    (n(betreff="Automatische Antwort: Termin", auto_submitted="auto-replied"), "auto_reply"),
    (n(betreff="Re: Termin", auto_submitted="auto-replied"), "auto_reply"),
    (n(betreff="Angenommen: Glasfaser Erkundung"), "calendar_reply"),
    (n(absender="kollege@tli.example"), "intern"),
])
def test_klassifikation(nachricht, erwartet):
    assert dom.klassifizieren(nachricht, "tli.example") == erwartet


def test_zitat_wird_abgetrennt():
    neu, zitat = dom.ohne_zitat("Ja, Dienstag passt.\n\nVon: TLI Termin <termin@tli.example>\nGesendet: Montag\n> alt")
    assert neu == "Ja, Dienstag passt." and zitat.startswith("Von: TLI Termin")


def graph_nachricht(betreff="AW: Glasfaser", absender="eigentuemer@example.invalid", text="Der Termin passt uns.",
                    kopf: dict | None = None, empfangen=MONTAG + timedelta(hours=2)) -> dict:
    return {"id": f"AAMk{uuid.uuid4().hex[:10]}", "receivedDateTime": empfangen.isoformat(), "subject": betreff,
            "from": {"emailAddress": {"address": absender}}, "body": {"contentType": "text", "content": text},
            "internetMessageId": f"<{uuid.uuid4().hex}@mx.example>",
            "internetMessageHeaders": [{"name": k, "value": v} for k, v in (kopf or {}).items()]}


async def gesendet(s, welt, strasse="Antwortweg 1"):
    o = await objekt(s, welt, strasse=strasse)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    [m] = await mails(s, o.id)
    m.status, m.internet_message_id = "gesendet", f"<{uuid.uuid4().hex}@tli.example>"
    await s.flush()
    return o, m


async def faelle(s, oid, grund):
    return (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == oid, Klaerfall.grund == grund, Klaerfall.offen.is_(True)))).scalars().all()


async def test_antwort_per_in_reply_to_oeffnet_klaerfall_und_stoppt_die_leiter(s, welt):
    o, m = await gesendet(s, welt)
    e = await posteingang_m365.verarbeiten(s, graph_nachricht(kopf={"In-Reply-To": m.internet_message_id},
                                                               text="Der Termin passt uns.\n\nVon: TLI\n> Vorschlag"), welt["werte"], MONTAG, "tli.example")
    assert (e.klassifikation, e.zuordnung, e.objekt_id) == ("reply", "in_reply_to", o.id)
    assert e.text == "Der Termin passt uns." and e.zitat.startswith("Von: TLI")
    [k] = await faelle(s, o.id, "antwort_lesen")
    assert k.nachricht_id == e.id


async def test_zweimal_gelesen_ist_einmal_verarbeitet(s, welt):
    o, m = await gesendet(s, welt)
    msg = graph_nachricht(kopf={"References": f"<x@y> {m.internet_message_id}"})
    assert await posteingang_m365.verarbeiten(s, msg, welt["werte"], MONTAG, "tli.example") is not None
    assert await posteingang_m365.verarbeiten(s, msg, welt["werte"], MONTAG, "tli.example") is None
    assert len(await faelle(s, o.id, "antwort_lesen")) == 1


async def test_bounce_findet_das_original_im_text_und_setzt_unzustellbar(s, welt):
    o, m = await gesendet(s, welt)
    text = f"Die Nachricht konnte nicht zugestellt werden.\n\nX-TLI-Mail: {m.id}\nMessage-ID: {m.internet_message_id}"
    e = await posteingang_m365.verarbeiten(s, graph_nachricht(betreff="Unzustellbar: Glasfaser", absender="postmaster@mx.example", text=text),
                                           welt["werte"], MONTAG, "tli.example")
    await s.refresh(o)
    assert (e.klassifikation, e.zuordnung) == ("bounce", "dsn") and o.mail_unzustellbar
    assert await faelle(s, o.id, "zustellung_fehlgeschlagen")


async def test_buchungslink_und_referenz_als_hinweise(s, welt):
    o, m = await gesendet(s, welt)
    e = await posteingang_m365.verarbeiten(s, graph_nachricht(text=f"Ich habe den Link nicht verstanden: https://t.example/b/{token_aus(m)}"),
                                           welt["werte"], MONTAG, "tli.example")
    assert (e.zuordnung, e.objekt_id) == ("booking_token", o.id)
    o2 = await objekt(s, welt, strasse="Referenzweg 3")
    e2 = await posteingang_m365.verarbeiten(s, graph_nachricht(betreff=f"Frage zu {referenz(o2.id)}"), welt["werte"], MONTAG, "tli.example")
    assert (e2.zuordnung, e2.objekt_id) == ("referenz", o2.id)


async def test_antwort_auf_sammelmail_fragt_nach_dem_objekt(s, welt):
    a, m = await gesendet(s, welt, "Sammelweg 1")
    b = await objekt(s, welt, strasse="Sammelweg 2")
    s.add(PostausgangObjekt(postausgang_id=m.id, objekt_id=b.id))
    await s.flush()
    e = await posteingang_m365.verarbeiten(s, graph_nachricht(kopf={"In-Reply-To": m.internet_message_id}), welt["werte"], MONTAG, "tli.example")
    assert e.objekt_id is None
    [k] = (await s.execute(select(Klaerfall).where(Klaerfall.nachricht_id == e.id))).scalars().all()
    assert k.grund == "sammelantwort_zuordnen" and {x["id"] for x in k.details["sammel_objekte"]} == {str(a.id), str(b.id)}


async def test_ohne_hinweis_bleibt_unzugeordnet_und_abwesenheit_wirkt_nicht(s, welt):
    e = await posteingang_m365.verarbeiten(s, graph_nachricht(text="Wer sind Sie?"), welt["werte"], MONTAG, "tli.example")
    assert (e.zuordnung, e.objekt_id) == ("none", None)
    o, m = await gesendet(s, welt)
    e2 = await posteingang_m365.verarbeiten(s, graph_nachricht(betreff="Automatische Antwort: Glasfaser",
                                                                kopf={"In-Reply-To": m.internet_message_id, "Auto-Submitted": "auto-replied"}),
                                            welt["werte"], MONTAG, "tli.example")
    assert (e2.klassifikation, e2.objekt_id) == ("auto_reply", o.id) and not await faelle(s, o.id, "antwort_lesen")


class FakeEingang:
    def __init__(self, nachrichten: list[dict]):
        self.n = {m["id"]: m for m in nachrichten}
        self.delta_abrufe: list[str] = []

    def __call__(self, r: httpx.Request) -> httpx.Response:
        if r.url.host == "login.microsoftonline.com":
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        pfad = r.url.path.removeprefix("/v1.0")
        if pfad.endswith("/messages/delta"):
            self.delta_abrufe.append(str(r.url))
            ids = list(self.n)
            if "seite=2" in str(r.url):
                return httpx.Response(200, json={"value": [{"id": i} for i in ids[1:]], "@odata.deltaLink": "https://graph.microsoft.com/v1.0/x/messages/delta?stand=1"})
            if "stand=1" in str(r.url):
                return httpx.Response(200, json={"value": [], "@odata.deltaLink": "https://graph.microsoft.com/v1.0/x/messages/delta?stand=1"})
            return httpx.Response(200, json={"value": [{"id": ids[0]}, {"id": "weg", "@removed": {"reason": "deleted"}}],
                                             "@odata.nextLink": "https://graph.microsoft.com/v1.0/x/messages/delta?seite=2"})
        assert r.headers.get("Prefer") == 'outlook.body-content-type="text"'
        m = self.n.get(pfad.rsplit("/", 1)[-1])
        return httpx.Response(200, json=m) if m else httpx.Response(404, json={"error": {"code": "ErrorItemNotFound", "message": ""}})


async def test_tick_liest_seiten_merkt_sich_den_stand_und_laesst_aeltere_mails_aus(s, welt):
    o, m = await gesendet(s, welt)
    neu = graph_nachricht(kopf={"In-Reply-To": m.internet_message_id})
    alt = graph_nachricht(kopf={"In-Reply-To": m.internet_message_id}, empfangen=MONTAG - timedelta(days=3))
    fake = FakeEingang([alt, neu])
    g = Graph("t", "c", "x", transport=httpx.MockTransport(fake), schlafen=lambda _s: None)
    sm = async_sessionmaker(bind=s.bind, expire_on_commit=False, join_transaction_mode="create_savepoint")
    await s.execute(posteingang_m365.SyncStand.__table__.delete().where(posteingang_m365.SyncStand.name.in_(
        [posteingang_m365.DELTA, posteingang_m365.AB])))
    z = await posteingang_m365.posteingang_tick(sm, g, POSTFACH, welt["werte"], MONTAG)
    assert z == {"neu": 1, "schon_da": 0, "aelter": 1}
    assert len(await faelle(s, o.id, "antwort_lesen")) == 1
    z = await posteingang_m365.posteingang_tick(sm, g, POSTFACH, welt["werte"], MONTAG + timedelta(minutes=5))
    assert z == {"neu": 0, "schon_da": 0, "aelter": 0} and "stand=1" in fake.delta_abrufe[-1]
    assert (await s.execute(select(Eingang).where(Eingang.internet_message_id == alt["internetMessageId"]))).first() is None
