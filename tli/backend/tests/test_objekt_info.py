"""Audit 06 #30: the object panel says why nothing happens to an object, and which other objects share its contact
(one Sammelmail goes to all of them)."""

from __future__ import annotations

import pytest

from app.vorgang import aktionen, objekt_info
from app.vorgang.basis import einstellungen
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


async def test_warum_nennt_den_grund(s, welt):
    w = await einstellungen(s)
    o = await objekt(s, welt, email=None)
    assert "keine Mail-Adresse" in await objekt_info.warum(s, o, w)
    o2 = await objekt(s, welt, strasse="Teststraße 2")
    await aktionen.sperren(s, o2.id, "Hausverwaltung bittet um Pause", w, MONTAG, "test")
    assert "gesperrt" in await objekt_info.warum(s, o2, w)
    o3 = await objekt(s, welt, strasse="Teststraße 3")
    assert await objekt_info.warum(s, o3, w) is None


async def test_gleicher_kontakt(s, welt):
    a = await objekt(s, welt, strasse="A 1", email="hv@example.invalid")
    b = await objekt(s, welt, strasse="A 2", email="HV@example.invalid")
    await objekt(s, welt, strasse="A 3", email="andere@example.invalid")
    g = await objekt_info.gleicher_kontakt(s, a)
    assert g["gesamt"] == 1 and [x["id"] for x in g["objekte"]] == [b.id]
