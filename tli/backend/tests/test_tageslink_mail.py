"""The evening day-link mail is its own switch (audit 06 #9): turning off the reminder about missing results
must not stop the Erkunder's link for tomorrow — in Cockpit the two were independent."""

from __future__ import annotations

import copy

import pytest

from app.vorgang import aktionen, leiter
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


async def _morgen_ein_termin(s, welt):
    o = await objekt(s, welt)
    await aktionen.vorschlag_senden(s, o.id, welt["werte"], MONTAG, "test", erwartet=o.version)
    await aktionen.buchen(s, o.id, welt["werte"], MONTAG, "kunde", beginnt=MONTAG.replace(day=2, hour=9, minute=0))  # Tuesday
    return copy.deepcopy(welt["werte"]), MONTAG.replace(hour=18, minute=30)


async def test_tageslink_kommt_auch_ohne_abendmail(s, welt):
    w, abend = await _morgen_ein_termin(s, welt)
    w["automatik"]["erkunder_abendmail"] = False
    assert await leiter.vorabend_tick(s, w, abend) == 1


async def test_tageslink_mail_hat_eigenen_schalter(s, welt):
    w, abend = await _morgen_ein_termin(s, welt)
    w["automatik"]["tageslink_mail"] = False
    assert await leiter.vorabend_tick(s, w, abend) == 0


async def test_aenderung_nach_dem_versand_wird_gemeldet(s, welt):
    """Audit 06 #21: after the evening mail, a change to that day's appointments reaches the Erkunder once, with
    what is new and what is gone; the link counts the changes."""
    from datetime import timedelta

    from sqlalchemy import select

    from app.db.models import Postausgang, Tageslink

    w, abend = await _morgen_ein_termin(s, welt)
    assert await leiter.vorabend_tick(s, w, abend) == 1
    assert await leiter.aenderung_tick(s, w, abend + timedelta(minutes=1)) == 0  # nothing changed
    neu = await objekt(s, welt, "Spätweg 2")
    await aktionen.vorschlag_senden(s, neu.id, w, MONTAG, "test", erwartet=neu.version)
    b = await aktionen.buchen(s, neu.id, w, MONTAG, "kunde", beginnt=MONTAG.replace(day=2, hour=9, minute=30))
    t = (await s.execute(select(Tageslink))).scalars().all()
    [link] = [x for x in t if x.tag == b.beginnt.astimezone(abend.tzinfo).date()] or [None]
    assert link is not None  # both visits land on the same day (Tuesday)
    assert await leiter.aenderung_tick(s, w, abend + timedelta(minutes=2)) == 1
    [m] = (await s.execute(select(Postausgang).where(Postausgang.art == "tageslink_aenderung"))).scalars().all()
    assert "Neu" in m.text and "Spätweg 2" in m.text
    assert link.aenderungen == 1
    assert await leiter.aenderung_tick(s, w, abend + timedelta(minutes=3)) == 0  # reported once


async def test_alte_links_ohne_stand_melden_nichts(s, welt):
    from datetime import timedelta

    from sqlalchemy import select

    from app.db.models import Tageslink

    w, abend = await _morgen_ein_termin(s, welt)
    await leiter.vorabend_tick(s, w, abend)
    for t in (await s.execute(select(Tageslink))).scalars():
        t.gesendeter_stand = None  # as imported from Cockpit
    assert await leiter.aenderung_tick(s, w, abend + timedelta(minutes=1)) == 0
