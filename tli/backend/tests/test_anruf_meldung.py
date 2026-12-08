"""Audit 06 #20: new cases on the call list go to the chosen accounts by mail, collected — at most every 30 minutes,
Mon–Fri 7–18. Only what came onto the list after switching on is reported, and nothing twice."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.db.models import Benutzer, Postausgang
from app.vorgang import aktionen, anruf_meldung
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, TZ, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def _meldungen(s):
    return list((await s.execute(select(Postausgang).where(Postausgang.art == "anruf_meldung").order_by(Postausgang.erstellt_am))).scalars())


async def test_neue_anrufe_gesammelt_per_mail(s, welt):
    w = welt["werte"]
    b = Benutzer(id=uuid.uuid4(), email="buero@example.invalid", name="Büro Eins", rolle="buero", aktiv=True, angelegt_am=MONTAG,
                 angelegt_von="test", version=1)
    s.add(b)
    await s.flush()
    vorher = await objekt(s, welt, "Altweg 1")
    await aktionen.klaerfall(s, vorher.id, "kein_mailkontakt", "alt", MONTAG - timedelta(hours=1))
    v = await anruf_meldung.lesen(s)
    with pytest.raises(Abgelehnt):
        await anruf_meldung.setzen(s, [uuid.uuid4()], v["version"], MONTAG, "test")  # not an active account
    await anruf_meldung.setzen(s, [b.id], v["version"], MONTAG, "test")
    with pytest.raises(Abgelehnt):
        await anruf_meldung.setzen(s, [b.id], v["version"], MONTAG, "test")  # stale version

    neu = await objekt(s, welt, "Neuweg 1")
    await aktionen.klaerfall(s, neu.id, "kein_mailkontakt", "neu", MONTAG + timedelta(minutes=5))
    w = {**w, "anruf_meldung": (await anruf_meldung.lesen(s))["werte"]}
    assert await anruf_meldung.tick(s, w, MONTAG + timedelta(minutes=10)) == 1
    [m] = await _meldungen(s)
    assert m.empfaenger == "buero@example.invalid" and "Neuweg 1" in m.text and "Altweg 1" not in m.text
    assert await anruf_meldung.tick(s, w, MONTAG + timedelta(minutes=20)) == 0  # nothing new, and too soon anyway
    weiter = await objekt(s, welt, "Weiterweg 1")
    await aktionen.klaerfall(s, weiter.id, "kein_mailkontakt", "neu", MONTAG + timedelta(minutes=25))
    assert await anruf_meldung.tick(s, w, MONTAG + timedelta(minutes=30)) == 0  # only 20 minutes since the last
    assert await anruf_meldung.tick(s, w, MONTAG + timedelta(minutes=41)) == 1
    assert "Weiterweg 1" in (await _meldungen(s))[-1].text and "Neuweg 1" not in (await _meldungen(s))[-1].text
    abends = datetime(2027, 3, 1, 19, 0, tzinfo=TZ)
    spaet = await objekt(s, welt, "Spätweg 1")
    await aktionen.klaerfall(s, spaet.id, "kein_mailkontakt", "neu", abends - timedelta(minutes=5))
    assert await anruf_meldung.tick(s, w, abends) == 0  # after 18:00: waits for the morning
    assert await anruf_meldung.tick(s, w, datetime(2027, 3, 2, 7, 1, tzinfo=TZ)) == 1
