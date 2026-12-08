"""Cutover (audit 06 #1): every object with a live appointment gets exactly one mail with a working link to our
booking page; nothing goes out without an approved template; the numbers must still hold when sending."""

from __future__ import annotations

import re

import pytest
from sqlalchemy import update

from app.db.models import Vorlage
from app.vorgang import aktionen, umstellung
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, anyio_backend, mails, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


async def test_ein_neuer_link_je_lebendem_termin(s, welt):
    a = await objekt(s, welt, "Altweg 1")
    b = await objekt(s, welt, "Altweg 2")
    await aktionen.vorschlag_senden(s, a.id, welt["werte"], MONTAG, "test", erwartet=a.version)
    await aktionen.buchen(s, a.id, welt["werte"], MONTAG, "kunde")
    await aktionen.vorschlag_senden(s, b.id, welt["werte"], MONTAG, "test", erwartet=b.version)
    await s.execute(update(Vorlage).where(Vorlage.art == "link_umzug").values(freigegeben=True))

    f = await umstellung.folgen(s, MONTAG)
    assert (f["bestaetigt"], f["vorgeschlagen"]) >= (1, 1)
    with pytest.raises(Abgelehnt):
        await umstellung.senden(s, welt["werte"], MONTAG, "admin", "alt")
    r = await umstellung.senden(s, welt["werte"], MONTAG, "admin", f["stand"])
    assert r["objekte"] == f["objekte"]
    [m] = await mails(s, a.id, "link_umzug")
    assert m.status == "wartet" and "{{" not in m.text
    token = re.search(r"/b/([A-Za-z0-9_-]{40,})", m.text).group(1)
    assert (await aktionen.link_aufloesen(s, token, MONTAG)).objekt_id == a.id
    again = await umstellung.senden(s, welt["werte"], MONTAG, "admin", (await umstellung.folgen(s, MONTAG))["stand"])
    assert len(await mails(s, a.id, "link_umzug")) == 1 and again["objekte"] == r["objekte"]  # idempotent


async def test_ohne_freigabe_geht_nichts_raus(s, welt):
    a = await objekt(s, welt, "Altweg 3")
    await aktionen.vorschlag_senden(s, a.id, welt["werte"], MONTAG, "test", erwartet=a.version)
    f = await umstellung.folgen(s, MONTAG)
    await umstellung.senden(s, welt["werte"], MONTAG, "admin", f["stand"])
    [m] = await mails(s, a.id, "link_umzug")
    assert m.status == "blockiert"
