"""Audit 06 #7: logos uploaded in the settings (PNG/SVG ≤ 500 kB; admins), served back, shown in the HTML
preview of a queued mail."""

from __future__ import annotations

import base64

import pytest
from sqlalchemy import select

from app.db.models import Postausgang
from app.vorgang import aktionen
from tests.test_api_vorgang import client  # noqa: F401 - fixture
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200


async def test_hochladen_zeigen_entfernen(client, s, welt):
    h = {"X-TLI": "1"}
    r = await client.put("/api/v1/einstellungen/logos/rechts", json={"content_type": "image/png", "inhalt_b64": base64.b64encode(PNG).decode()}, headers=h)
    assert r.status_code == 200 and r.json()["rechts"]["im_mailkopf"] is True
    assert (await client.get("/api/v1/einstellungen/logos/rechts/bild")).content == PNG
    falsch = await client.put("/api/v1/einstellungen/logos/links", json={"content_type": "image/gif", "inhalt_b64": "R0lG"}, headers=h)
    assert falsch.status_code == 422
    gross = await client.put("/api/v1/einstellungen/logos/links", json={"content_type": "image/png",
                             "inhalt_b64": base64.b64encode(PNG + b"0" * 600_000).decode()}, headers=h)
    assert gross.status_code == 422

    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    m = (await s.execute(select(Postausgang).where(Postausgang.objekt_id == o.id))).scalar_one()
    v = (await client.get(f"/api/v1/postausgang/{m.id}/html")).text
    assert 'src="/api/v1/einstellungen/logos/rechts/bild"' in v and "cid:" not in v

    assert (await client.delete("/api/v1/einstellungen/logos/rechts", headers=h)).json()["rechts"] is None
    assert (await client.get("/api/v1/einstellungen/logos/rechts/bild")).status_code == 404
