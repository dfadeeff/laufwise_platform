"""Stage 4c: the Outlook calendar of each Erkunder/Trupp mirrors their confirmed bookings (ADR-0002).
A fake Graph calendar stands in. What is tested: our database stays the truth, a hand-made change in Outlook
is a Klärfall and never overwritten, nothing is entered twice, and busy time in Outlook is not offered."""

from __future__ import annotations

import copy
import json
import uuid
from datetime import timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

import laufwise.engine.local
from app.db.models import Buchung, KalenderBelegt, Klaerfall, Protokoll, SyncStand
from app.m365 import kalender as k365
from app.m365.graph import Graph
from app.vorgang import aktionen, kalender_m365, planung
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio
KAL = "erkunder@tli.example"


def _gz(t):
    return {"dateTime": t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.0000000"), "timeZone": "UTC"}


class FakeKalender:
    def __init__(self):
        self.e: dict[str, dict] = {}
        self.kaputt = False
        self.antwort_verloren = False
        self.schreibaufrufe = 0

    def fremd(self, beginnt, endet, show="busy"):
        i = f"F{uuid.uuid4().hex[:8]}"
        self.e[i] = {"id": i, "start": _gz(beginnt), "end": _gz(endet), "showAs": show}

    def unsere(self) -> list[dict]:
        return [e for e in self.e.values() if e.get("singleValueExtendedProperties")]

    def __call__(self, r: httpx.Request) -> httpx.Response:
        if r.url.host == "login.microsoftonline.com":
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        if self.kaputt:
            return httpx.Response(503)
        pfad = r.url.path.removeprefix("/v1.0").removeprefix(f"/users/{KAL}")
        q = parse_qs(urlparse(str(r.url)).query)
        if r.method == "GET" and pfad == "/calendarView":
            assert r.headers["Prefer"] == 'outlook.timezone="UTC"'
            return httpx.Response(200, json={"value": list(self.e.values())})
        if r.method == "GET" and pfad == "/events":
            wert = q["$filter"][0].split("ep/value eq '")[1].split("'")[0]
            return httpx.Response(200, json={"value": [e for e in self.e.values() if any(
                p["id"] == k365.P_BUCHUNG and p["value"] == wert for p in e.get("singleValueExtendedProperties") or [])]})
        if r.method == "POST" and pfad == "/events":
            self.schreibaufrufe += 1
            d = json.loads(r.content)
            i = f"E{uuid.uuid4().hex[:8]}"
            self.e[i] = {"id": i, "start": {**d["start"], "dateTime": d["start"]["dateTime"] + ".0000000"},
                         "end": {**d["end"], "dateTime": d["end"]["dateTime"] + ".0000000"}, "showAs": "busy",
                         "subject": d["subject"], "body": d["body"], "singleValueExtendedProperties": d["singleValueExtendedProperties"]}
            return httpx.Response(504) if self.antwort_verloren else httpx.Response(201, json=self.e[i])
        i = pfad.removeprefix("/events/")
        if i not in self.e:
            return httpx.Response(404, json={"error": {"code": "ErrorItemNotFound", "message": ""}})
        self.schreibaufrufe += 1
        if r.method == "PATCH":
            d = json.loads(r.content)
            self.e[i].update({"start": {**d["start"], "dateTime": d["start"]["dateTime"] + ".0000000"},
                              "end": {**d["end"], "dateTime": d["end"]["dateTime"] + ".0000000"},
                              "singleValueExtendedProperties": d["singleValueExtendedProperties"]})
            return httpx.Response(200, json=self.e[i])
        if r.method == "DELETE":
            del self.e[i]
            return httpx.Response(204)
        return httpx.Response(400)


@pytest.fixture(autouse=True)
def ohne_warten(monkeypatch):
    monkeypatch.setattr(laufwise.engine.local.time, "sleep", lambda _s: None)


@pytest.fixture
def fake():
    return FakeKalender()


@pytest.fixture
def g(fake):
    return Graph("t", "c", "x", transport=httpx.MockTransport(fake), schlafen=lambda _s: None)


@pytest.fixture
def sm(s):
    return async_sessionmaker(bind=s.bind, expire_on_commit=False, join_transaction_mode="create_savepoint")


@pytest.fixture
def werte(welt):
    w = copy.deepcopy(welt["werte"])
    w["m365"]["kalender"] = True
    return w


async def gebucht(s, welt, werte, sm, g, strasse="Kalenderweg 1") -> Buchung:
    welt["erkunder"].m365_kalender = KAL
    await s.flush()
    await abgleich(s, sm, g, welt, werte)  # without a fresh read the Erkunder is not offered at all (fail-closed)
    o = await objekt(s, welt, strasse=strasse)
    await aktionen.vorschlag_senden(s, o.id, werte, MONTAG, "test", erwartet=o.version)
    return await aktionen.buchen(s, o.id, werte, MONTAG, "kunde")


async def abgleich(s, sm, g, welt, werte, jetzt=MONTAG):
    return await kalender_m365.ressource_abgleichen(sm, g, welt["erkunder"].id, werte, jetzt)


async def neu(s, cls, key):
    x = await s.get(cls, key)
    await s.refresh(x)
    return x


async def test_bestaetigter_termin_steht_einmal_im_kalender_fremdes_ist_belegt(s, welt, werte, sm, g, fake):
    b = await gebucht(s, welt, werte, sm, g)
    fake.fremd(MONTAG + timedelta(days=7), MONTAG + timedelta(days=7, hours=2))
    fake.fremd(MONTAG + timedelta(days=8), MONTAG + timedelta(days=8, hours=2), show="free")
    assert await abgleich(s, sm, g, welt, werte) == {"eintragen_ok": 1}
    [e] = fake.unsere()
    b = await neu(s, Buchung, b.id)
    assert b.outlook_event_id == e["id"] and "Kalenderweg 1" in e["subject"]
    assert {p["value"] for p in e["singleValueExtendedProperties"]} == {str(b.id), str(b.version)}
    [x] = (await s.execute(select(KalenderBelegt).where(KalenderBelegt.ressource_id == welt["erkunder"].id))).scalars().all()
    assert x.beginnt == MONTAG + timedelta(days=7)
    assert (await s.execute(select(Protokoll).where(Protokoll.art == "kalender_eingetragen", Protokoll.objekt_id == b.objekt_id))).first()
    assert await abgleich(s, sm, g, welt, werte) == {} and len(fake.unsere()) == 1 and fake.schreibaufrufe == 1


async def test_von_hand_verschoben_wird_klaerfall_und_erst_zuruecksetzen_schreibt(s, welt, werte, sm, g, fake):
    b = await gebucht(s, welt, werte, sm, g)
    await abgleich(s, sm, g, welt, werte)
    [e] = fake.unsere()
    e["start"], e["end"] = _gz(b.beginnt + timedelta(hours=3)), _gz(b.endet + timedelta(hours=3))  # Erkunder moved it in Outlook
    assert await abgleich(s, sm, g, welt, werte) == {"abweichung": 1}
    assert await abgleich(s, sm, g, welt, werte) == {}  # one case, not one per pass
    [k] = (await s.execute(select(Klaerfall).where(Klaerfall.grund == "kalender_abweichung", Klaerfall.objekt_id == b.objekt_id))).scalars().all()
    assert k.details["art"] == "verschoben" and fake.schreibaufrufe == 1  # nothing overwritten
    await kalender_m365.zuruecksetzen(s, k.id, k.version, MONTAG, "büro")
    await s.flush()
    assert await abgleich(s, sm, g, welt, werte) == {"verschieben_ok": 1}
    [e] = fake.unsere()
    assert k365._zeit(e["start"]) == (await neu(s, Buchung, b.id)).beginnt


async def test_von_hand_geloescht_wird_klaerfall_zuruecksetzen_traegt_neu_ein(s, welt, werte, sm, g, fake):
    b = await gebucht(s, welt, werte, sm, g)
    await abgleich(s, sm, g, welt, werte)
    fake.e.clear()
    assert await abgleich(s, sm, g, welt, werte) == {"abweichung": 1} and not fake.unsere()
    [k] = (await s.execute(select(Klaerfall).where(Klaerfall.grund == "kalender_abweichung", Klaerfall.objekt_id == b.objekt_id))).scalars().all()
    await kalender_m365.zuruecksetzen(s, k.id, k.version, MONTAG, "büro")
    await s.flush()
    assert await abgleich(s, sm, g, welt, werte) == {"eintragen_ok": 1} and len(fake.unsere()) == 1


async def test_abgesagt_wird_ausgetragen(s, welt, werte, sm, g, fake):
    b = await gebucht(s, welt, werte, sm, g)
    await abgleich(s, sm, g, welt, werte)
    await aktionen.absagen(s, b.objekt_id, werte, MONTAG, "büro", grund="test", mail=False)
    assert await abgleich(s, sm, g, welt, werte) == {"austragen_ok": 1}
    assert not fake.unsere() and (await neu(s, Buchung, b.id)).outlook_event_id is None


async def test_verlorene_antwort_beim_eintragen_fuehrt_nicht_zu_zwei_terminen(s, welt, werte, sm, g, fake):
    b = await gebucht(s, welt, werte, sm, g)
    fake.antwort_verloren = True
    assert await abgleich(s, sm, g, welt, werte) == {"eintragen_ok": 1}  # the calendar shows it: accepted
    fake.antwort_verloren = False
    await abgleich(s, sm, g, welt, werte)
    [e] = fake.unsere()
    assert (await neu(s, Buchung, b.id)).outlook_event_id == e["id"] and fake.schreibaufrufe == 1


async def test_belegtes_aus_outlook_und_veralteter_kalender_werden_nicht_angeboten(s, welt, werte, sm, g, fake):
    welt["erkunder"].m365_kalender = KAL
    await s.flush()
    o = await objekt(s, welt, strasse="Freiweg 5")
    assert not await planung.slots_fuer(s, o, werte, MONTAG)  # never read: fail-closed
    await abgleich(s, sm, g, welt, werte)
    alle = await planung.slots_fuer(s, o, werte, MONTAG)
    assert alle
    tag = alle[0].beginnt.astimezone(timezone.utc)
    fake.fremd(tag.replace(hour=0, minute=0), tag.replace(hour=23, minute=59))  # the whole first offered day is busy
    await abgleich(s, sm, g, welt, werte)
    danach = await planung.slots_fuer(s, o, werte, MONTAG)
    assert danach and all(x.beginnt.astimezone(timezone.utc).date() != tag.date() for x in danach if x.ressource_id == welt["erkunder"].id)
    # an hour later without a fresh read: nothing is offered for this Erkunder
    assert not [x for x in await planung.slots_fuer(s, o, werte, MONTAG + timedelta(hours=1)) if x.ressource_id == welt["erkunder"].id]
    fake.kaputt = True
    assert "nicht_lesbar" in await abgleich(s, sm, g, welt, werte, MONTAG + timedelta(hours=1))
    assert (await neu(s, SyncStand, f"kalender:{welt['erkunder'].id}")).wert == MONTAG.isoformat()
