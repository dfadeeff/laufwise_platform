"""Audit 06 #18: experience tables — median person-hours per Leitungsweg × WE class × storey class. A cell counts from
`mindest_vergleichsobjekte` comparable objects; a proposal counts only once released. Cockpit had the screen but never
a table (`items: []`)."""

from __future__ import annotations

from app.domain import erfahrung
from app.domain.aufwand import STANDARD


def test_klassen_und_median():
    assert [erfahrung.we_klasse(n) for n in (1, 6, 7, 12, 13)] == ["1-6", "1-6", "7-12", "7-12", "13+"]
    assert [erfahrung.geschoss_klasse(n) for n in (1, 2, 3, 4, 5, 9)] == ["1-2", "1-2", "3-4", "3-4", "5+", "5+"]
    zeilen = [erfahrung.Zeile("schacht", 8, 3, h) for h in (4, 5, 6, 7, 20)] + [erfahrung.Zeile("fassade", 8, 3, 9)]
    zellen = erfahrung.zellen(zeilen)
    [s] = [z for z in zellen if z["leitungsweg"] == "schacht"]
    assert (s["we_klasse"], s["geschoss_klasse"], s["median"], s["p25"], s["p75"], s["anzahl"]) == ("7-12", "3-4", 6.0, 5.0, 7.0, 5)


def test_nachschlagen_ab_mindestanzahl():
    zellen = erfahrung.zellen([erfahrung.Zeile("schacht", 8, 3, h) for h in (4, 5, 6, 7)])
    assert erfahrung.nachschlagen(zellen, "schacht", 9, 4, mindest=5) is None  # four are not enough
    zellen = erfahrung.zellen([erfahrung.Zeile("schacht", 8, 3, h) for h in (4, 5, 6, 7, 8)])
    x = erfahrung.nachschlagen(zellen, "schacht", 9, 4, mindest=5)
    assert (x.stunden, x.quelle, x.vergleichsobjekte) == (6.0, "erfahrung", 5)
    assert erfahrung.nachschlagen(zellen, "schacht", 9, 5, mindest=5) is None  # other storey class
    assert STANDARD["mindest_vergleichsobjekte"] == 5


import pytest  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.db.models import AufwandTabelle, Erkundung  # noqa: E402
from app.vorgang import aktionen, erfahrung as erf  # noqa: E402
from app.vorgang.basis import Abgelehnt  # noqa: E402
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: E402,F401


@pytest.mark.anyio
async def test_vorschlag_wirkt_erst_nach_freigabe(s, welt):
    w = welt["werte"]
    await s.execute(Erkundung.__table__.delete())  # this test reads all surveys; start from none (rolled back)
    with pytest.raises(Abgelehnt):
        await erf.vorschlagen(s, MONTAG, "test")
    for i, h in enumerate((4, 5, 6, 7, 8)):
        o = await objekt(s, welt, f"Erfahrungsweg {i}", we=8)
        await aktionen.erkundung_erfassen(s, o.id, aktionen.Befund("schacht", 3, 8, h, True, True, True),
                                          w, MONTAG, "test", "buero")
    befund = ("schacht", 3, 9)
    assert (await erf.systemwert(s, 9, "schacht", 3, w)).quelle == "faustformel"
    t = await erf.vorschlagen(s, MONTAG, "test")
    assert (await erf.systemwert(s, 9, "schacht", 3, w)).quelle == "faustformel"  # a proposal changes nothing
    await erf.freigeben(s, t.id, MONTAG, "test")
    x = await erf.systemwert(s, befund[2], befund[0], befund[1], w)
    assert (x.stunden, x.quelle, x.vergleichsobjekte) == (6.0, "erfahrung", 5)
    t2 = await erf.vorschlagen(s, MONTAG, "test")
    await erf.freigeben(s, t2.id, MONTAG, "test")
    assert [x.status for x in (await s.execute(select(AufwandTabelle).order_by(AufwandTabelle.nummer))).scalars()] == ["abgeloest", "freigegeben"]
    liste = await erf.liste(s, w)
    assert liste["mindest"] == 5 and liste["tabellen"][0]["zellen"][0]["median"] == 6.0
    with pytest.raises(Abgelehnt):
        await erf.verwerfen(s, t2.id, MONTAG, "test")  # already decided
