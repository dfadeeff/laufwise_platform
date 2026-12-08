"""Where an object stands. One vocabulary for the UI, the Excel colours and the import.

The status is about the *object* (ARCHITECTURE.md §6: an object is one task, not a set of flats).
Each status belongs to a phase, and each carries the Excel row colour from the client's legend.
"""

from __future__ import annotations

from enum import StrEnum


class Phase(StrEnum):
    ERKUNDUNG = "erkundung"
    INSTALLATION = "installation"
    ABGESCHLOSSEN = "abgeschlossen"
    RUHT = "ruht"  # not worked on: excluded, blocked, refused, unreachable


class Status(StrEnum):
    OFFEN = "offen"                          # noch nicht angeschrieben
    ANGEFRAGT = "angefragt"                  # Anfrage raus, Terminvorschlag offen
    KLAERUNG = "klaerung"                    # Antwort oder Problem, ein Mensch entscheidet
    ERKUNDUNG_BESTAETIGT = "erkundung_bestaetigt"
    ERKUNDET = "erkundet"                    # wartet auf Installation
    INSTALLATION_BESTAETIGT = "installation_bestaetigt"
    ABGESCHLOSSEN = "abgeschlossen"
    AUSGESCHLOSSEN = "ausgeschlossen"        # z. B. 1 WE — nicht im Auftrag
    GESPERRT = "gesperrt"                    # laut Liste oder von Hand gestoppt
    KONTAKT_UNGUELTIG = "kontakt_ungueltig"
    ABGELEHNT = "abgelehnt"


PHASE: dict[Status, Phase] = {
    Status.OFFEN: Phase.ERKUNDUNG,
    Status.ANGEFRAGT: Phase.ERKUNDUNG,
    Status.KLAERUNG: Phase.ERKUNDUNG,
    Status.ERKUNDUNG_BESTAETIGT: Phase.ERKUNDUNG,
    Status.ERKUNDET: Phase.INSTALLATION,
    Status.INSTALLATION_BESTAETIGT: Phase.INSTALLATION,
    Status.ABGESCHLOSSEN: Phase.ABGESCHLOSSEN,
    Status.AUSGESCHLOSSEN: Phase.RUHT,
    Status.GESPERRT: Phase.RUHT,
    Status.KONTAKT_UNGUELTIG: Phase.RUHT,
    Status.ABGELEHNT: Phase.RUHT,
}

LABEL: dict[Status, str] = {
    Status.OFFEN: "Offen",
    Status.ANGEFRAGT: "Angefragt",
    Status.KLAERUNG: "Klärung",
    Status.ERKUNDUNG_BESTAETIGT: "Erkundung bestätigt",
    Status.ERKUNDET: "Erkundet",
    Status.INSTALLATION_BESTAETIGT: "Installation bestätigt",
    Status.ABGESCHLOSSEN: "Abgeschlossen",
    Status.AUSGESCHLOSSEN: "Ausgeschlossen",
    Status.GESPERRT: "Gesperrt",
    Status.KONTAKT_UNGUELTIG: "Kontakt ungültig",
    Status.ABGELEHNT: "Abgelehnt",
}

# Cockpit's `lage.code` → our status. Every code seen in the archive is listed; an unknown code is
# an import error, never a silent default (CLAUDE.md fail-closed).
AUS_COCKPIT: dict[str, Status] = {
    "noch_nicht_angeschrieben": Status.OFFEN,
    "erkundung_wartet": Status.OFFEN,
    "unter_erstkontakt": Status.AUSGESCHLOSSEN,
    "erkundung_angefragt": Status.ANGEFRAGT,
    "erkundung_ohne_vorschlag": Status.ANGEFRAGT,
    "erkundung_antwort": Status.KLAERUNG,
    "wartet_auf_klaerung": Status.KLAERUNG,
    "erkundung_kein_zugang": Status.KLAERUNG,
    "erkundung_termin": Status.ERKUNDUNG_BESTAETIGT,
    "wartet_auf_installation": Status.ERKUNDET,
    "gesperrt_laut_liste": Status.GESPERRT,
    "vom_system_pausiert": Status.GESPERRT,
    "von_hand_gestoppt": Status.GESPERRT,
    "kontakt_auf_sperrliste": Status.GESPERRT,
    "kontakt_ungueltig": Status.KONTAKT_UNGUELTIG,
    "erkundung_mail_zurueck": Status.KONTAKT_UNGUELTIG,
    "abgelehnt": Status.ABGELEHNT,
}


def aus_cockpit(lage_code: str) -> Status:
    try:
        return AUS_COCKPIT[lage_code]
    except KeyError:
        raise ValueError(f"unbekannter Cockpit-Status: {lage_code!r}") from None
