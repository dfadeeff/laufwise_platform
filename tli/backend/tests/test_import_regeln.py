"""The import must never invent a state: every Cockpit code maps, unknown codes fail loudly."""
import pytest

from app.archiv.cockpit import bereinige_name, bereinige_telefon
from app.domain.status import AUS_COCKPIT, PHASE, Status, aus_cockpit


def test_every_cockpit_code_maps_to_a_status_with_a_phase():
    for code in AUS_COCKPIT:
        assert aus_cockpit(code) in PHASE


def test_unknown_cockpit_code_is_refused_not_guessed():
    with pytest.raises(ValueError):
        aus_cockpit("gibt_es_nicht")


def test_every_status_has_a_phase():
    assert set(PHASE) == set(Status)


@pytest.mark.parametrize("roh, erwartet", [
    ("null Heike Meinadi", "Heike Meinadi"), ("  WEG  ", "WEG"), ("null", None), ("", None), (None, None),
])
def test_bereinige_name(roh, erwartet):
    assert bereinige_name(roh) == erwartet


@pytest.mark.parametrize("roh, erwartet", [("null", None), (" 0203 123 ", "0203 123"), (None, None)])
def test_bereinige_telefon(roh, erwartet):
    assert bereinige_telefon(roh) == erwartet
