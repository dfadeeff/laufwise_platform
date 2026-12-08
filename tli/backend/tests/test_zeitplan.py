"""Audit 06 #16: working time per weekday with up to four breaks, in quarter hours. No slot is offered in a
break, a day off in the plan is a day off, and the legacy „start + hours“ keeps working for everyone else."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.planung.slots import Erkunder, Fenster, freie_slots, tagesfenster
from app.vorgang.team import RessourceDaten

TZ = ZoneInfo("Europe/Berlin")
P = uuid.uuid4()
MO, DI = date(2027, 3, 1), date(2027, 3, 2)
F = (Fenster(date(2027, 1, 1), None, frozenset(range(1, 8)), 0, 1440, frozenset({P})),)


def _e(zeitplan=None):
    return Erkunder(uuid.uuid4(), "E", frozenset({1, 2, 3, 4, 5}), 540, 540 + 9 * 60, F, (), zeitplan)


def test_pause_und_tag_eigene_zeiten():
    e = _e({1: (480, 720 + 150, ((720, 780),)), 2: (600, 690, ())})  # Mo 08:00–14:30, break 12–13; Di 10:00–11:30
    assert tagesfenster(e, MO, P, set()) == (480, 870) and tagesfenster(e, DI, P, set()) == (600, 690)
    assert tagesfenster(e, date(2027, 3, 3), P, set()) is None  # Wednesday not in the plan: off
    mo = [s.beginnt.strftime("%H:%M") for s in freie_slots([e], P, MO, MO, dauer=30, puffer=0, belegt=[], feiertage=set(), tz=TZ,
                                                         nicht_vor=datetime(2027, 1, 1, tzinfo=TZ))]
    assert "11:30" in mo and "12:00" not in mo and "12:30" not in mo and "13:00" in mo and mo[-1] == "14:00"
    di = freie_slots([e], P, DI, DI, dauer=30, puffer=0, belegt=[], feiertage=set(), tz=TZ, nicht_vor=datetime(2027, 1, 1, tzinfo=TZ))
    assert [s.beginnt.strftime("%H:%M") for s in di] == ["10:00", "10:30", "11:00"]


def test_ohne_zeitplan_wie_bisher():
    assert tagesfenster(_e(), MO, P, set()) == (540, 1080)


def test_pruefung():
    def d(zp):
        return RessourceDaten("Anna", None, [1], 480, 8, zeitplan=zp).pruefe()
    gut = [{"tag": 1, "von": 480, "bis": 990, "pausen": [[720, 780]]}]
    assert d(gut) == {}
    assert "zeitplan" in d([{"tag": 1, "von": 600, "bis": 540, "pausen": []}])  # end before start
    assert "zeitplan" in d([{"tag": 1, "von": 480, "bis": 990, "pausen": [[400, 500]]}])  # break outside
    assert "zeitplan" in d([{"tag": 1, "von": 480, "bis": 990, "pausen": [[600, 700], [650, 720]]}])  # overlapping breaks
    assert "zeitplan" in d([{"tag": 1, "von": 480, "bis": 990, "pausen": [[a, a + 10] for a in range(500, 560, 11)]}])  # > 4
    assert "zeitplan" in d([{"tag": 1, "von": 481, "bis": 990, "pausen": []}])  # quarter hours only
    assert "zeitplan" in d([{"tag": 1, "von": 480, "bis": 500, "pausen": []}])  # under half an hour
    assert "zeitplan" in d([{"tag": 1, "von": 0, "bis": 1440, "pausen": []}])  # over 12 h


import pytest  # noqa: E402

from tests.test_vorgang import anyio_backend, s, welt  # noqa: E402,F401


@pytest.mark.anyio
async def test_speichern_und_lesen(s, welt):
    from httpx import ASGITransport, AsyncClient

    from app.db.session import get_session
    from app.main import app

    async def sitzung():
        yield s
    app.dependency_overrides[get_session] = sitzung
    try:
        e = welt["erkunder"]
        plan = [{"tag": t, "von": 540, "bis": 1080, "pausen": [[720, 780]]} for t in (1, 2, 3, 4, 5)]
        body = {"name": e.name, "email": e.email, "arbeitstage": [1], "beginn_minute": 0, "stunden_je_tag": 1, "zeitplan": plan}
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            r = await c.put(f"/api/v1/ressourcen/{e.id}", json=body, headers={"X-TLI": "1"})
            assert r.status_code == 200, r.text
            j = r.json()
            assert (j["arbeitstage"], j["beginn_minute"], j["stunden_je_tag"]) == ([1, 2, 3, 4, 5], 540, 8)  # derived
            assert j["arbeitszeit"] == "Mo–Fr 09:00–18:00 · Pause 12:00–13:00"
            schlecht = {**body, "zeitplan": [{"tag": 1, "von": 540, "bis": 1080, "pausen": [[500, 560]]}]}
            assert (await c.put(f"/api/v1/ressourcen/{e.id}", json=schlecht, headers={"X-TLI": "1"})).json()["error"]["felder"]["zeitplan"]
    finally:
        app.dependency_overrides.clear()
