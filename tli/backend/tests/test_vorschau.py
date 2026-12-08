"""The preview for the client (umgebung=vorschau): invented data only, one shared password, nothing leaves.
It must refuse to start with real credentials set, and every /api/v1 route stays closed without the password."""

from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.auth import zugang
from app.config import settings
from app.main import create_app

pytestmark = pytest.mark.anyio
PW = "vorschau-passwort-123"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def vorschau(monkeypatch):
    for k, v in {"umgebung": "vorschau", "vorschau_passwort": PW, "basis_url": "https://tli-vorschau.example",
                 "entra_tenant_id": None, "entra_client_id": None, "entra_client_secret": None,
                 "m365_tenant_id": None, "m365_client_id": None, "m365_client_secret": None, "anthropic_api_key": None}.items():
        monkeypatch.setattr(settings, k, v)


def test_startet_nicht_mit_echten_zugangsdaten_oder_kurzem_passwort(vorschau, monkeypatch):
    create_app()
    monkeypatch.setattr(settings, "m365_client_secret", "echt")
    with pytest.raises(RuntimeError):
        create_app()
    monkeypatch.setattr(settings, "m365_client_secret", None)
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-echt")
    with pytest.raises(RuntimeError):
        create_app()
    monkeypatch.setattr(settings, "anthropic_api_key", None)
    monkeypatch.setattr(settings, "vorschau_passwort", "kurz")
    with pytest.raises(RuntimeError):
        create_app()


async def test_nur_mit_passwort(vorschau):
    a = create_app()
    async with AsyncClient(transport=ASGITransport(app=a), base_url="https://tli-vorschau.example") as c:
        assert (await c.get("/auth/modus")).json() == {"modus": "vorschau"}
        assert (await c.get("/api/v1/objekte")).status_code == 401
        assert (await c.post("/auth/vorschau", json={"passwort": "falsch"})).status_code == 401
        r = await c.post("/auth/vorschau", json={"passwort": PW})
        assert r.status_code == 204 and zugang.VORSCHAU_COOKIE in r.cookies
        me = (await c.get("/api/v1/me")).json()
        assert me["vorschau"] is True and me["name"] == "Vorschau"
        assert (await c.post("/api/v1/abmelden", json={})).status_code == 403  # writes still need the app header
