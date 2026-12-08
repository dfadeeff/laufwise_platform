"""Personenstunden for an installation (docs/paritaet/02 S6).

Cockpit's rule of thumb, reproduced exactly (it matches all 91 archived surveys):
  without a survey:  Sockel + ohne_erkundung_je_we × WE
  after a survey:    Sockel + je_we × WE_bestätigt × Faktor(Leitungsweg)
The value the surveyor enters always wins; the system value is kept next to it for comparison.
"""

from __future__ import annotations

from dataclasses import dataclass

LEITUNGSWEGE = ("schacht", "leerrohr", "treppenhaus", "wohnungssteiger", "fassade", "sonstiges")

STANDARD = {
    "sockel_stunden": 2.0,
    "je_we_stunden": 1.0,
    "ohne_erkundung_je_we_stunden": 2.5,
    "faktoren": {"schacht": 1.0, "leerrohr": 1.0, "treppenhaus": 2.5, "wohnungssteiger": 3.0, "fassade": 3.0, "sonstiges": 2.5},
    "mindest_vergleichsobjekte": 5,  # an experience cell counts from this many objects on (R75)
}


@dataclass(frozen=True)
class Schaetzung:
    stunden: float
    quelle: str  # erkundung | erfahrung | faustformel | vorlaeufig
    vergleichsobjekte: int | None = None  # for „aus N ähnlichen Objekten“


def vorlaeufig(we: int, p: dict = STANDARD) -> Schaetzung:
    return Schaetzung(round(p["sockel_stunden"] + p["ohne_erkundung_je_we_stunden"] * we, 1), "vorlaeufig")


def faustformel(we_bestaetigt: int, leitungsweg: str, p: dict = STANDARD) -> Schaetzung:
    if leitungsweg not in p["faktoren"]:
        raise ValueError(f"unbekannter Leitungsweg: {leitungsweg!r}")
    return Schaetzung(round(p["sockel_stunden"] + p["je_we_stunden"] * we_bestaetigt * p["faktoren"][leitungsweg], 1), "faustformel")
