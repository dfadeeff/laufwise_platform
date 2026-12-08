"""Stage 4e (ADR-0003): sign-in with Entra ID, roles, four eyes. Microsoft's token endpoint is replaced by a
fake identity; everything after it — invitation, MFA, session cookie, CSRF, admin routes, the actor in the record
— runs for real inside the rolled-back test transaction."""

from __future__ import annotations

import time
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.api import auth as auth_api
from app.auth import entra, zugang
from app.config import settings
from app.db.models import Protokoll, Vorlage
from app.db.session import get_session
from tests.test_vorgang import anyio_backend, s  # noqa: F401

pytestmark = pytest.mark.anyio
T, C = "tenant-tli", "client-app"


def claims(**x):
    c = {"tid": T, "iss": f"https://login.microsoftonline.com/{T}/v2.0", "aud": C, "nonce": "n", "exp": time.time() + 600,
         "oid": "o1", "email": "Chef@TLI.example", "name": "Chef", "amr": ["pwd", "mfa"]}
    return {**c, **x}


def test_id_token_wird_geprueft():
    i = entra.pruefe(claims(), T, C, "n")
    assert (i.email, i.mfa) == ("chef@tli.example", True)
    for falsch in (claims(tid="fremd"), claims(aud="andere-app"), claims(nonce="x"), claims(exp=time.time() - 3600), claims(email=None, preferred_username=None)):
        with pytest.raises(entra.AnmeldungFehler):
            entra.pruefe(falsch, T, C, "n")
    assert entra.pruefe(claims(amr=["pwd"]), T, C, "n").mfa is False


@pytest.fixture
async def app(s, monkeypatch):
    from app.main import app as a
    for k, v in {"entra_tenant_id": T, "entra_client_id": C, "entra_client_secret": "geheim", "admin_emails": "chef@tli.example",
                 "mfa_pflicht": True, "basis_url": "http://t"}.items():
        monkeypatch.setattr(settings, k, v)
    sm = async_sessionmaker(bind=s.bind, expire_on_commit=False, join_transaction_mode="create_savepoint")
    monkeypatch.setattr(zugang, "get_sessionmaker", lambda: sm)
    monkeypatch.setattr(auth_api, "get_sessionmaker", lambda: sm)

    async def sitzung():
        yield s
    a.dependency_overrides[get_session] = sitzung
    yield a
    a.dependency_overrides.clear()


async def anmelden(c: AsyncClient, monkeypatch, **ident) -> str:
    r = await c.get("/auth/login", params={"ziel": "/klaerfaelle"})
    assert r.status_code == 303 and r.headers["location"].startswith(f"https://login.microsoftonline.com/{T}/oauth2/v2.0/authorize")
    q = parse_qs(urlparse(r.headers["location"]).query)
    assert q["code_challenge_method"] == ["S256"] and q["client_id"] == [C]
    i = entra.Identitaet(**{"oid": "o1", "email": "chef@tli.example", "name": "Chef", "mfa": True, **ident})
    monkeypatch.setattr(entra, "code_einloesen", lambda *a, **k: i)
    r = await c.get("/auth/callback", params={"state": q["state"][0], "code": "abc"})
    if r.status_code == 303:
        assert r.headers["location"] == "/klaerfaelle"
        return r.cookies[zugang.COOKIE]
    return r.text


async def test_ohne_sitzung_nichts_mit_sitzung_alles_und_csrf(app, monkeypatch):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        assert (await c.get("/api/v1/objekte")).status_code == 401
        assert (await c.get("/api/public/buchung/gibtesnicht")).status_code == 404  # owners' page needs no sign-in
        await anmelden(c, monkeypatch)
        me = (await c.get("/api/v1/me")).json()
        assert (me["name"], me["rolle"]) == ("Chef", "admin")  # first admin from ADMIN_EMAILS
        assert (await c.post("/api/v1/benutzer", json={"email": "b@tli.example", "name": "Büro Eins", "rolle": "buero"})).status_code == 403
        r = await c.post("/api/v1/benutzer", json={"email": "b@tli.example", "name": "Büro Eins", "rolle": "buero"}, headers={"X-TLI": "1"})
        assert r.status_code == 201
        await c.post("/api/v1/abmelden", json={}, headers={"X-TLI": "1"})
        assert (await c.get("/api/v1/me")).status_code == 401


async def test_nur_eingeladene_nur_mit_zweitem_faktor(app, monkeypatch, s):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        assert "nicht freigeschaltet" in await anmelden(c, monkeypatch, oid="o9", email="fremd@tli.example", name="Fremd")
        assert "Zweiter Faktor" in await anmelden(c, monkeypatch, mfa=False)
        assert (await c.get("/api/v1/me")).status_code == 401
    assert (await s.execute(select(Protokoll).where(Protokoll.art == "anmeldung_abgelehnt", Protokoll.nachher == "fremd@tli.example"))).first()


async def test_rollen_und_vier_augen(app, monkeypatch, s):
    h = {"X-TLI": "1"}
    art = "erkundung_bestaetigung"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as chef, \
            AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as buero:
        await anmelden(chef, monkeypatch)
        await chef.post("/api/v1/benutzer", json={"email": "b@tli.example", "name": "Büro Eins", "rolle": "buero"}, headers=h)
        await anmelden(buero, monkeypatch, oid="o2", email="b@tli.example", name="Büro Eins")
        assert (await buero.get("/api/v1/me")).json()["rolle"] == "buero"
        assert (await buero.put("/api/v1/einstellungen", json={"werte": {}}, headers=h)).json()["error"]["code"] == "nur_admin"
        assert (await buero.get("/api/v1/benutzer")).status_code == 403

        v = (await s.execute(select(Vorlage).where(Vorlage.art == art))).scalar_one()
        body = {"betreff": v.betreff + " ", "text": v.text + "\n\nNeu.", "erwartet_version": v.version}
        assert (await buero.put(f"/api/v1/vorlagen/{art}", json=body, headers=h)).status_code == 403  # templates: admins only
        await chef.post("/api/v1/benutzer", json={"email": "z@tli.example", "name": "Zweite Admin", "rolle": "admin"}, headers=h)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as zweit:
            await anmelden(zweit, monkeypatch, oid="o3", email="z@tli.example", name="Zweite Admin")
            r = await zweit.put(f"/api/v1/vorlagen/{art}", json=body, headers=h)
            assert r.status_code == 200, r.text
        neu = r.json()["version"]
        assert (await buero.post(f"/api/v1/vorlagen/{art}/freigeben", json={"erwartet_version": neu}, headers=h)).status_code == 403
        r = await chef.post(f"/api/v1/vorlagen/{art}/freigeben", json={"erwartet_version": neu}, headers=h)
        assert r.status_code == 200, r.text  # someone else wrote it: four eyes

        r = await chef.put(f"/api/v1/vorlagen/{art}", json={"betreff": v.betreff, "text": v.text + "\n\nNoch neuer.", "erwartet_version": neu}, headers=h)
        r = await chef.post(f"/api/v1/vorlagen/{art}/freigeben", json={"erwartet_version": r.json()["version"]}, headers=h)
        assert r.json()["error"]["code"] == "vier_augen"
        assert (await buero.post("/api/v1/terminplan/freigeben", json={}, headers=h)).status_code in (403, 422)
    # the record names people, not „Büro“
    akteure = set((await s.execute(select(Protokoll.akteur).where(Protokoll.art.in_(("vorlage_gespeichert", "vorlage_freigegeben"))))).scalars())
    assert {"Zweite Admin", "Chef"} <= akteure


async def test_letzter_admin_bleibt(app, monkeypatch):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        await anmelden(c, monkeypatch)
        [ich] = [b for b in (await c.get("/api/v1/benutzer")).json() if b["email"] == "chef@tli.example"]
        r = await c.put(f"/api/v1/benutzer/{ich['id']}", json={"version": ich["version"], "rolle": "buero", "aktiv": True}, headers={"X-TLI": "1"})
        assert r.json()["error"]["code"] == "letzter_admin"


async def test_sitzungsablauf_und_sitzungsliste(app, monkeypatch):
    """Audit 06 wave 4: every answer says when the session ends; the person sees their sessions."""
    from datetime import datetime
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t", headers={"User-Agent": "Testgeraet"}) as c:
        await anmelden(c, monkeypatch)
        r = await c.get("/api/v1/me")
        ablauf = datetime.fromisoformat(r.headers["X-Sitzung-Ablauf"])
        assert r.headers["X-Sitzung-Grenze"] in ("leerlauf", "hoechstens") and ablauf.tzinfo is not None
        liste = (await c.get("/api/v1/me/sitzungen")).json()
        assert len(liste) == 1 and liste[0]["aktuelle"] and "token_hash" not in liste[0]
