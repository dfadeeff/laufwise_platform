"""Audit 06 #5: the office records a result phoned in without any booking, and corrects it later. The newest
record counts for the installation estimate; the first one stays in the history."""

from __future__ import annotations

import pytest

from app.vorgang import aktionen
from app.vorgang import installation as inst
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


async def test_ohne_termin_erfassen_und_korrigieren(s, welt):
    o = await objekt(s, welt)
    await aktionen.erkundung_erfassen(s, o.id, aktionen.Befund("schacht", 3, 4, 6.0), welt["werte"], MONTAG, "Büro", "buero", erwartet=o.version)
    await s.refresh(o)
    assert o.erkundung_status == "erkundet"
    await aktionen.erkundung_erfassen(s, o.id, aktionen.Befund("treppenhaus", 4, 6, 17.0), welt["werte"],
                                      MONTAG.replace(hour=11), "Büro", "buero", erwartet=o.version)
    sch, _ = await inst.schaetzung(s, o, welt["werte"])
    assert sch.stunden == 17.0
