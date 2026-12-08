"""Where an object stands, derived — never stored as truth.

The object's truth is four dimensions (Erkundung, Vorgang, Kontaktsperre, Klärfall) plus its bookings
and mails. `leite_ab` turns them into one `lage` code with a German sentence, in a fixed priority order
(docs/paritaet/02 §2b). It is a pure function, so it is tested against all 9 157 archived objects.

Fixes against Cockpit: every code has its own text (Cockpit showed "Noch nicht angeschrieben" for two
different states), and there is no code the UI does not know.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.status import Status

LAGE_TEXT: dict[str, str] = {
    "abgelehnt": "Abgelehnt",
    "kontakt_ungueltig": "Kontakt ungültig",
    "wartet_auf_klaerung": "Wartet auf Klärung",
    "von_hand_gestoppt": "Keine Mails: von Hand gestoppt",
    "kontakt_auf_sperrliste": "Keine Mails: Kontakt auf der Sperrliste",
    "vom_system_pausiert": "Pausiert laut Liste",
    "gesperrt_laut_liste": "Gesperrt laut Liste",
    "installiert": "Installiert",
    "installation_kein_zugang": "Kein Zugang bei der Installation – neuer Termin nötig",
    "installation_termin": "Installationstermin bestätigt",
    "installation_angefragt": "Installationstermin angefragt",
    "installation_frei": "Für die Installation freigegeben – noch kein Termin",
    "wartet_auf_installation": "Erkundet – wartet auf die Installation",
    "erkundung_kein_zugang": "Kein Zugang bei der Erkundung",
    "erkundung_termin": "Erkundungstermin bestätigt",
    "erkundung_mail_zurueck": "Erkundungsmail kam nicht an",
    "erkundung_antwort": "Antwort zur Erkundung – bitte lesen",
    "erkundung_wartet": "Anfrage wartet auf den Versand",
    "erkundung_angefragt": "Erkundung angefragt, Antwort offen",
    "erkundung_ohne_vorschlag": "Angefragt, kein offener Vorschlag",
    "erkundung_ohne_termin": "Angeschrieben – noch kein Termin",
    "ohne_mailkontakt": "Keine Mail-Adresse – bitte anrufen",
    "unter_erstkontakt": "Unter der Schwelle – wird nicht angeschrieben",
    "noch_nicht_angeschrieben": "Noch nicht angeschrieben",
}

LAGE_STATUS: dict[str, Status] = {
    "noch_nicht_angeschrieben": Status.OFFEN,
    "erkundung_wartet": Status.ANGEFRAGT,
    "unter_erstkontakt": Status.AUSGESCHLOSSEN,
    "erkundung_angefragt": Status.ANGEFRAGT,
    "erkundung_ohne_vorschlag": Status.ANGEFRAGT,
    "erkundung_ohne_termin": Status.ANGEFRAGT,
    "ohne_mailkontakt": Status.KLAERUNG,
    "erkundung_antwort": Status.KLAERUNG,
    "wartet_auf_klaerung": Status.KLAERUNG,
    "erkundung_kein_zugang": Status.KLAERUNG,
    "erkundung_termin": Status.ERKUNDUNG_BESTAETIGT,
    "wartet_auf_installation": Status.ERKUNDET,
    "installation_frei": Status.ERKUNDET,
    "installation_angefragt": Status.ERKUNDET,
    "installation_termin": Status.INSTALLATION_BESTAETIGT,
    "installation_kein_zugang": Status.KLAERUNG,
    "installiert": Status.ABGESCHLOSSEN,
    "gesperrt_laut_liste": Status.GESPERRT,
    "vom_system_pausiert": Status.GESPERRT,
    "von_hand_gestoppt": Status.GESPERRT,
    "kontakt_auf_sperrliste": Status.GESPERRT,
    "kontakt_ungueltig": Status.KONTAKT_UNGUELTIG,
    "erkundung_mail_zurueck": Status.KONTAKT_UNGUELTIG,
    "abgelehnt": Status.ABGELEHNT,
}
assert set(LAGE_STATUS) == set(LAGE_TEXT)


@dataclass(frozen=True)
class Fakten:
    """Everything `leite_ab` may look at. Built by the repo from rows; built by hand in tests."""

    we: int
    erstkontakt_ab_we: int
    vorgang_status: str = "neu"
    sperre: str | None = None
    sperre_quelle: str | None = None  # hand | liste (kam mit dem Import) | abgleich (später gesetzt)
    hatte_vorgang: bool = False  # je eine Mail oder ein Vorschlag
    erkundung_status: str = "offen"
    erkundung_ergebnis: str = "offen"
    bestaetigte_erkundung: bool = False
    mail_unzustellbar: bool = False
    offene_antwort: bool = False
    mail_wartet: bool = False
    offener_vorschlag: bool = False
    angeschrieben: bool = False  # a mail really went out (sent, or simulated until M365)
    offener_klaerfall: bool = False  # any open Klärfall (Anrufliste, Absage, kein Zugang, …)
    ohne_mailkontakt: bool = False  # open Klärfall "keine Mail-Adresse": only the phone is left
    installation_status: str = "gesperrt"  # stage 2: gesperrt | offen | in_terminierung | terminiert | erledigt | zugang_gescheitert


def leite_ab(f: Fakten) -> str:
    if f.vorgang_status == "abgelehnt":
        return "abgelehnt"
    if f.vorgang_status == "kontakt_ungueltig":
        return "kontakt_ungueltig"
    if f.vorgang_status == "eskaliert":
        return "wartet_auf_klaerung"
    if f.sperre:
        if f.sperre_quelle == "hand":
            return "von_hand_gestoppt"
        if f.sperre_quelle == "sperrliste":
            return "kontakt_auf_sperrliste"
        # A lock that arrived with the list is a standing exclusion; one set later (list sync, colour,
        # system) paused work that was under way. Archive: 145/146 vs 0/1249 logged lock events.
        return "vom_system_pausiert" if f.sperre_quelle == "abgleich" else "gesperrt_laut_liste"
    # Once released, the installation says where the object stands (it may have been released without a survey).
    if f.installation_status != "gesperrt":
        return {"erledigt": "installiert", "terminiert": "installation_termin", "zugang_gescheitert": "installation_kein_zugang",
                "in_terminierung": "installation_angefragt"}.get(f.installation_status, "installation_frei")
    if f.erkundung_status in ("erkundet", "nicht_noetig"):
        return "wartet_auf_installation"
    if f.erkundung_ergebnis == "kein_zugang":
        return "erkundung_kein_zugang"
    if f.erkundung_status == "terminiert" or f.bestaetigte_erkundung:
        return "erkundung_termin"
    if f.erkundung_status == "in_terminierung":
        if f.mail_unzustellbar:
            return "erkundung_mail_zurueck"
        if f.offene_antwort:
            return "erkundung_antwort"
        if f.mail_wartet:
            return "erkundung_wartet"
        return "erkundung_angefragt" if f.offener_vorschlag else "erkundung_ohne_vorschlag"
    # Survey open again (cancelled, ladder ended). Cockpit said "noch nicht angeschrieben" here even
    # after three mails; the lage says what really happened.
    if f.ohne_mailkontakt:
        return "ohne_mailkontakt"
    if f.offener_klaerfall:
        return "wartet_auf_klaerung"
    if f.angeschrieben:
        return "erkundung_ohne_termin"
    if f.we < f.erstkontakt_ab_we:
        return "unter_erstkontakt"
    return "noch_nicht_angeschrieben"
