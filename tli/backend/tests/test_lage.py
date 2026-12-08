"""leite_ab: the priority order (docs/paritaet/02 §2b) and the cases where it says more than Cockpit did."""

import pytest

from app.domain.lage import LAGE_STATUS, LAGE_TEXT, Fakten, leite_ab


def f(**k) -> Fakten:
    return Fakten(we=k.pop("we", 4), erstkontakt_ab_we=2, **k)


@pytest.mark.parametrize("fakten,lage", [
    (f(), "noch_nicht_angeschrieben"),
    (f(we=1), "unter_erstkontakt"),
    (f(vorgang_status="abgelehnt", sperre="x", sperre_quelle="hand"), "abgelehnt"),
    (f(sperre="x", sperre_quelle="hand", erkundung_status="erkundet"), "von_hand_gestoppt"),
    (f(sperre="x", sperre_quelle="abgleich"), "vom_system_pausiert"),
    (f(sperre="x", sperre_quelle="liste"), "gesperrt_laut_liste"),
    (f(erkundung_status="erkundet"), "wartet_auf_installation"),
    (f(erkundung_ergebnis="kein_zugang", offener_klaerfall=True), "erkundung_kein_zugang"),
    (f(erkundung_status="terminiert"), "erkundung_termin"),
    (f(erkundung_status="in_terminierung", mail_unzustellbar=True, offene_antwort=True), "erkundung_mail_zurueck"),
    (f(erkundung_status="in_terminierung", offene_antwort=True, mail_wartet=True), "erkundung_antwort"),
    (f(erkundung_status="in_terminierung", mail_wartet=True), "erkundung_wartet"),
    (f(erkundung_status="in_terminierung", offener_vorschlag=True), "erkundung_angefragt"),
    (f(erkundung_status="in_terminierung"), "erkundung_ohne_vorschlag"),
    # NEU: after mails or a cancellation the object is never "noch nicht angeschrieben" again
    (f(angeschrieben=True), "erkundung_ohne_termin"),
    (f(angeschrieben=True, offener_klaerfall=True), "wartet_auf_klaerung"),
    (f(we=1, offener_klaerfall=True, ohne_mailkontakt=True), "ohne_mailkontakt"),
])
def test_reihenfolge(fakten, lage):
    assert leite_ab(fakten) == lage


def test_jede_lage_hat_text_und_status():
    assert set(LAGE_TEXT) == set(LAGE_STATUS)
    assert len(set(LAGE_TEXT.values())) == len(LAGE_TEXT)  # one sentence per code, no two alike
