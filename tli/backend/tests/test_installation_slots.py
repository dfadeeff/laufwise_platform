"""Installation capacity (stage 2A): pure rules over plain data, no database.

Customer requirements: Standard V1 §6 (two objects a day in 09–14 and 14–19, 6–12 WE per Trupp-Tag, more than
12 WE alone), Optimierung §3/§7/§18 (plan by working hours, not by WE alone), §8 (large objects over several days),
§19 (bundle by area)."""

from __future__ import annotations

import uuid
from datetime import date
from zoneinfo import ZoneInfo

from app.planung.installation import Bedarf, Belegt, Regeln, Trupp, bester, kandidaten
from app.planung.slots import Fenster

TZ = ZoneInfo("Europe/Berlin")
P = uuid.uuid4()
MO = date(2027, 3, 1)  # Monday
FENSTER = (Fenster(date(2027, 1, 1), None, frozenset({1, 2, 3, 4, 5}), 0, 1440, frozenset({P})),)
T1 = Trupp(uuid.uuid4(), "Trupp 1", frozenset({1, 2, 3, 4, 5}), FENSTER, ())
T2 = Trupp(uuid.uuid4(), "Trupp 2", frozenset({1, 2, 3, 4, 5}), FENSTER, ())
R = Regeln()  # 2 Personen × 9 h = 18 Ph/Tag, 2 Objekte, 12 WE, alleine ab 13 WE, 09–14 / 14–19


def _k(bedarf, belegt=(), trupps=(T1,), feiertage=frozenset(), von=MO, bis=MO.replace(day=14)):
    return kandidaten(list(trupps), bedarf, von, bis, list(belegt), set(feiertage), R, TZ)


def test_kleines_objekt_bekommt_ein_halbtagsfenster():
    [erster, zweiter, *_] = _k(Bedarf(P, 4, 6.0, "47798", "Musterstr."))
    assert (erster.tage, erster.halb, erster.beginnt.hour, erster.endet.hour) == ((MO,), 0, 9, 14)
    assert (zweiter.tage, zweiter.halb, zweiter.beginnt.hour, zweiter.endet.hour) == ((MO,), 1, 14, 19)


def test_zweites_objekt_nimmt_den_nachmittag_ein_drittes_nicht_mehr():
    vormittag = Belegt(T1.id, MO, 0, 4, 6.0, "47798", "Musterstr.")
    nachmittag = Belegt(T1.id, MO, 1, 4, 6.0, "47798", "Musterstr.")
    assert {(k.tage[0], k.halb) for k in _k(Bedarf(P, 4, 6.0, "x", "y"), [vormittag])} >= {(MO, 1)}
    assert MO not in {k.tage[0] for k in _k(Bedarf(P, 2, 2.0, "x", "y"), [vormittag, nachmittag])}


def test_we_regel_hoechstens_zwoelf_je_trupp_tag():
    vormittag = Belegt(T1.id, MO, 0, 8, 6.0, "x", "y")
    assert MO not in {k.tage[0] for k in _k(Bedarf(P, 6, 6.0, "x", "y"), [vormittag])}
    assert MO in {k.tage[0] for k in _k(Bedarf(P, 4, 6.0, "x", "y"), [vormittag])}


def test_stunden_zaehlen_nicht_nur_we():
    """Optimierung §7: 3 WE with a difficult cellar can need more than a half day."""
    [k, *_] = _k(Bedarf(P, 3, 12.0, "x", "y"))
    assert k.halb is None and (k.beginnt.hour, k.endet.hour) == (9, 19)  # whole day
    belegt = [Belegt(T1.id, MO, 0, 3, 4.0, "x", "y")]
    assert MO not in {k.tage[0] for k in _k(Bedarf(P, 3, 12.0, "x", "y"), belegt)}  # the day is no longer empty


def test_ab_dreizehn_we_alleine_am_tag():
    [k, *_] = _k(Bedarf(P, 14, 8.0, "x", "y"), [Belegt(T1.id, MO, 0, 2, 2.0, "x", "y")])
    assert k.tage == (MO.replace(day=2),) and k.halb is None
    voll = Belegt(T1.id, MO, None, 14, 8.0, "x", "y")
    assert MO not in {k.tage[0] for k in _k(Bedarf(P, 2, 2.0, "x", "y"), [voll])}


def test_grosses_objekt_ueber_mehrere_werktage_ohne_wochenende_und_feiertag():
    fr = MO.replace(day=5)
    ks = _k(Bedarf(P, 20, 40.0, "x", "y"), von=MO.replace(day=4), feiertage={MO.replace(day=8)})  # Do + Fr + (Mo frei) + Di
    k = ks[0]
    assert k.tage == (MO.replace(day=4), fr, MO.replace(day=9)) and k.endet.date() == MO.replace(day=9)


def test_feiertag_abwesenheit_und_fremdes_projekt_bieten_nichts():
    assert MO not in {k.tage[0] for k in _k(Bedarf(P, 4, 4.0, "x", "y"), feiertage={MO})}
    weg = Trupp(T1.id, "Trupp 1", T1.arbeitstage, FENSTER, ((MO, MO),))
    assert MO not in {k.tage[0] for k in _k(Bedarf(P, 4, 4.0, "x", "y"), trupps=[weg])}
    assert _k(Bedarf(uuid.uuid4(), 4, 4.0, "x", "y")) == []


def test_zwei_trupps_am_selben_tag():
    belegt = [Belegt(T1.id, MO, 0, 4, 6.0, "x", "y"), Belegt(T1.id, MO, 1, 4, 6.0, "x", "y")]
    ks = _k(Bedarf(P, 4, 6.0, "x", "y"), belegt, trupps=(T1, T2))
    assert (ks[0].ressource_id, ks[0].tage[0], ks[0].halb) == (T2.id, MO, 0)


def test_bester_buendelt_nach_strasse_und_gebiet():
    """Optimierung §19: a Trupp already in the street takes the neighbour, even a few days later."""
    mi = MO.replace(day=3)
    belegt = [Belegt(T1.id, mi, 0, 4, 6.0, "47798", "Musterstr.")]
    ks = _k(Bedarf(P, 4, 6.0, "47798", "Musterstr."), belegt)
    b = bester(ks, belegt, Bedarf(P, 4, 6.0, "47798", "Musterstr."), 7)
    assert (b.tage[0], b.halb) == (mi, 1) and "Straße" in b.grund
    fern = bester(ks, belegt, Bedarf(P, 4, 6.0, "10115", "Anderswo"), 7)
    assert fern.tage[0] == MO and fern.grund == "frühester freier Termin"
