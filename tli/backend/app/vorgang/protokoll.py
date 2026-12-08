"""The audit journal: one label catalog for every event kind, filters, cursor paging and export.

Cockpit labelled 53 of 105 kinds and showed the raw key for the rest (and could not filter by them); it showed
200 entries and ignored the cursor. Here every kind has a label and a group, an unknown kind still gets a
readable label, and paging goes all the way back. The table stays append-only: this module only reads.
"""
from __future__ import annotations

import base64
import csv
import io
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Objekt, Protokoll, Ressource
from app.vorgang.basis import Abgelehnt

GRUPPEN: dict[str, str] = {
    "termine": "Termine und Erkundung",
    "mails": "Mails und Antworten",
    "klaerung": "Klärfälle und Anrufe",
    "plan": "Terminplan",
    "liste": "Listen, Import und Sperren",
    "excel": "Excel-Rückschreiben",
    "stamm": "Projekte, Team und Einstellungen",
    "assistent": "Assistent",
    "betrieb": "Betrieb und System",
}

# art → (label, gruppe). Covers every kind in the Cockpit archive and every kind this code writes.
ARTEN: dict[str, tuple[str, str]] = {
    # Stage 3: the language model suggests, a person decides
    "ki_ausgewertet": ("Antwort mit KI ausgewertet", "assistent"),
    "ki_uebernommen": ("KI-Vorschlag übernommen", "assistent"),
    "ki_verworfen": ("KI-Vorschlag verworfen", "assistent"),
    "assistent_freigegeben": ("Vorschlag des Assistenten freigegeben", "assistent"),
    "assistent_abgelehnt": ("Vorschlag des Assistenten abgelehnt", "assistent"),
    "assistent_regel_geschaltet": ("Regel des Assistenten an/aus", "assistent"),
    "assistent_regel_geaendert": ("Regel des Assistenten geändert (neue Version)", "assistent"),
    "assistent_bewertet": ("Antwort des Assistenten bewertet", "assistent"),
    "antwort_geschrieben": ("Antwort an den Kunden geschrieben", "mails"),
    # Termine und Erkundung
    "erkundung_angefragt": ("Erkundung angefragt", "termine"),
    "erkundung_terminiert": ("Erkundung terminiert", "termine"),
    "terminiert": ("Termin gebucht", "termine"),
    "buchung_bestaetigt": ("Termin bestätigt", "termine"),
    "buchung_umgebucht": ("Termin umgebucht", "termine"),
    "buchung_storniert": ("Termin storniert", "termine"),
    "erkundung_storniert": ("Erkundung abgesagt", "termine"),
    "erkundung_erfasst": ("Erkundung erfasst", "termine"),
    "erkundung_kein_zugang": ("Kein Zugang bei der Erkundung", "termine"),
    "erkundung_nicht_noetig": ("Ohne Erkundung freigegeben", "termine"),
    "erkundung_wieder_noetig": ("Erkundung wieder nötig", "termine"),
    "erkundung_vorschlag_zurueckgeholt": ("Vorschlag zurückgeholt", "termine"),
    "ersatzvorschlag_nicht_angelegt": ("Ersatzvorschlag nicht angelegt", "termine"),
    "tag_ausfall_vorgemerkt": ("Ausfall eines Tages vorgemerkt", "termine"),
    "tour_rueckruf": ("Rückruf über den Link erbeten", "termine"),
    "doppelbuchung_geloest": ("Doppelbuchung gelöst", "termine"),
    "kapazitaet_erzeugt": ("Termine erzeugt", "termine"),
    "erkunder_termine_neu_gerechnet": ("Erkunder-Termine neu gerechnet", "termine"),
    "installation_freigegeben": ("Installation freigegeben", "termine"),
    "installation_angefragt": ("Installationstermin angefragt", "termine"),
    "installation_bestaetigt": ("Installationstermin bestätigt", "termine"),
    "installation_umgebucht": ("Installationstermin umgebucht", "termine"),
    "installation_storniert": ("Installationstermin abgesagt", "termine"),
    "installation_erledigt": ("Installation erledigt", "termine"),
    "installation_kein_zugang": ("Kein Zugang bei der Installation", "termine"),
    "aushang_abgehakt": ("Aushang abgehakt", "termine"),
    "aushang_haken_entfernt": ("Aushang-Haken entfernt", "termine"),
    "vorschlag_fortgesetzt": ("Vorschlag gilt wieder", "termine"),
    "vorschlag_nicht_fortgesetzt": ("Vorschlag gilt nicht wieder", "termine"),
    "vorschlag_zurueckgeholt": ("Vorschlag zurückgeholt", "termine"),
    "pausierter_vorschlag_freigegeben": ("Pausierter Vorschlag freigegeben", "termine"),
    # Mails und Antworten
    "outbox_dispatch": ("Mail versendet", "mails"),
    "eingang_empfangen": ("Mail in termin@ eingegangen", "mails"),
    "altlinks_ersetzt": ("Neue Links an alle lebenden Termine (Umstellung vom Cockpit)", "mails"),
    "angemeldet": ("Angemeldet", "betrieb"),
    "abgemeldet": ("Abgemeldet", "betrieb"),
    "anmeldung_abgelehnt": ("Anmeldung abgelehnt – nicht eingeladen", "betrieb"),
    "benutzer_eingeladen": ("Person eingeladen", "stamm"),
    "benutzer_geaendert": ("Rolle oder Zugang geändert", "stamm"),
    "excel_geschrieben": ("In die Excel-Liste eingetragen", "excel"),
    "excel_konflikt_entschieden": ("Excel-Konflikt entschieden", "excel"),
    "excel_regeln_geaendert": ("Excel-Zuordnung geändert", "excel"),
    "excel_rueckschreiben_an": ("Zurückschreiben in Excel eingeschaltet", "excel"),
    "excel_rueckschreiben_aus": ("Zurückschreiben in Excel ausgeschaltet", "excel"),
    "excel_spalten_angelegt": ("Spalten des Assistenten in Excel angelegt", "excel"),
    "kalender_eingetragen": ("Termin im Outlook-Kalender eingetragen", "termine"),
    "kalender_verschoben": ("Termin im Outlook-Kalender verschoben", "termine"),
    "kalender_ausgetragen": ("Termin aus dem Outlook-Kalender genommen", "termine"),
    "kalender_abweichung": ("Termin in Outlook von Hand geändert", "termine"),
    "mail_gesendet": ("Mail gesendet – in „Gesendete Elemente“ bestätigt", "mails"),
    "mail_versand_unklar": ("Versand nicht bestätigt – Postfach prüfen", "mails"),
    "erinnerung_eingereiht": ("Erinnerung eingereiht", "mails"),
    "leiter_gestoppt": ("Erinnerungen gestoppt", "mails"),
    "leiter_am_limit": ("Keine Antwort – auf die Anrufliste", "mails"),
    "leiter_beendet_kontakt_sperre": ("Erinnerungen wegen Sperre beendet", "mails"),
    "leitermail_nicht_gesendet_kontakt_sperre": ("Mail wegen Sperre nicht gesendet", "mails"),
    "leitermail_nicht_gesendet_projekt_ruht": ("Mail nicht gesendet – Projekt ruht", "mails"),
    "inbound_reply": ("Antwort eingegangen", "mails"),
    "inbound_reply_sammel": ("Antwort auf Sammelmail eingegangen", "mails"),
    "inbound_bounce": ("Mail kam zurück", "mails"),
    "inbound_bounce_sammel": ("Sammelmail kam zurück", "mails"),
    "inbound_kalender": ("Kalenderantwort eingegangen", "mails"),
    "inbound_kalender_zusage": ("Kalenderzusage eingegangen", "mails"),
    "inbound_kalender_bereits_bestaetigt": ("Kalenderzusage zu bestätigtem Termin", "mails"),
    "sammelantwort_eingegangen": ("Sammelantwort eingegangen", "mails"),
    "sammelantwort_zugeordnet": ("Sammelantwort zugeordnet", "mails"),
    "eingang_zugeordnet": ("Post einem Objekt zugeordnet", "mails"),
    "eingang_kein_objekt": ("Post gehört zu keinem Objekt", "mails"),
    "kontakt_adresse_geaendert": ("Mail-Adresse geändert", "mails"),
    "kontakt_ungueltig_markiert": ("Kontakt als ungültig markiert", "mails"),
    "tageslink_ausgestellt": ("Tageslink ausgestellt", "mails"),
    "tageslink_gesperrt": ("Tageslink gesperrt", "mails"),
    # Klärfälle und Anrufe
    "klaerfall_freigegeben": ("Klärfall entschieden", "klaerung"),
    "klaerfall_abgelehnt": ("Klärfall abgelehnt", "klaerung"),
    "klaerfall_erledigt": ("Klärfall erledigt", "klaerung"),
    "klaerfall_zurueckgestellt": ("Klärfall zurückgestellt", "klaerung"),
    "klaerfall_wieder_geoeffnet": ("Klärfall wieder geöffnet", "klaerung"),
    "klaerfall_mit_interner_mail_geschlossen": ("Klärfall mit interner Mail geschlossen", "klaerung"),
    "klaerfaelle_nachgezogen": ("Klärfälle nachgezogen", "klaerung"),
    "proposal_reject": ("Vorschlag verworfen", "klaerung"),
    "proposal_accept": ("Vorschlag übernommen", "klaerung"),
    "proposal_accept_bereits_bestaetigt": ("Vorschlag übernommen (schon bestätigt)", "klaerung"),
    "anruf": ("Anruf eingetragen", "klaerung"),
    "anrufliste_kein_mailkontakt": ("Auf die Anrufliste (keine Mail)", "klaerung"),
    "anruf_nachfass_eroeffnet": ("Nachfass-Anruf eröffnet", "klaerung"),
    "anruf_meldung_gesendet": ("Anruf-Meldung gesendet", "klaerung"),
    "anruf_meldung_gespeichert": ("Anruf-Meldung geändert", "klaerung"),
    "anruf_meldung_fehlgeschlagen": ("Anruf-Meldung fehlgeschlagen", "klaerung"),
    "vorgang_abgelehnt": ("Vorgang abgelehnt", "klaerung"),
    "objekt_abgelehnt": ("Objekt abgelehnt", "klaerung"),
    "objekt_eskaliert": ("Objekt eskaliert", "klaerung"),
    "objekt_freigegeben": ("Objekt freigegeben", "klaerung"),
    "objekt_zurueck_auf_neu": ("Objekt zurück auf neu", "klaerung"),
    "vorgang_start": ("Vorgang gestartet", "klaerung"),
    "rueckmeldung": ("Rückmeldung", "klaerung"),
    # Terminplan
    "terminplan_freigegeben": ("Terminplan freigegeben", "plan"),
    "terminplan_gestoppt": ("Terminplan gestoppt", "plan"),
    "terminplan_fortgesetzt": ("Terminplan laufend fortgesetzt", "plan"),
    "vorschlag_nach_sperre_storniert": ("Vorschlag nach der Sperre storniert", "termine"),
    "vorschlag_zurueckgeholt": ("Vorschlag zurückgeholt", "termine"),
    "klaerfaelle_zusammengefuehrt": ("Gleiche Klärfälle zusammengeführt", "klaerung"),
    "m365_verbindung_getestet": ("Verbindung zu Microsoft 365 getestet", "betrieb"),
    "terminplan_vorschlaege_storniert": ("Offene Vorschläge eines gestoppten Terminplans storniert", "plan"),
    "terminplan_vorschlaege_storniert": ("Vorschläge eines gestoppten Plans storniert", "plan"),
    "terminplan_nachschub_lauf": ("Terminplan laufend fortgesetzt", "plan"),
    "terminplan_dauerlauf_freigegeben": ("Laufend fortsetzen freigegeben", "plan"),
    "terminplan_dauerlauf_geaendert": ("Laufend fortsetzen geändert", "plan"),
    "terminplan_dauerlauf_beendet": ("Laufend fortsetzen beendet", "plan"),
    "dauerlauf_geschaltet": ("Laufend fortsetzen geschaltet", "plan"),
    "terminplan_regel_geaendert": ("Regel für den Terminplan geändert", "plan"),
    "vorschlaege_erneuert_lauf": ("Vorschläge automatisch erneuert", "plan"),
    "frist_gesetzt": ("Frist gesetzt", "plan"),
    "liste_frist_gesetzt": ("Frist einer Liste gesetzt", "plan"),
    # Listen, Import und Sperren
    "import_lauf": ("Liste importiert", "liste"),
    "objekt_ergaenzt_aus_liste": ("Objekt aus der Liste ergänzt", "liste"),
    "import_lauf_entfernt": ("Import-Lauf entfernt", "liste"),
    "import_alarm": ("Großer Import gemeldet", "liste"),
    "listenabgleich": ("Mit der Liste abgeglichen", "liste"),
    "listenabgleich_freigegeben": ("Listenabgleich freigegeben", "liste"),
    "listenabgleich_uebernommen": ("Listenabgleich übernommen", "liste"),
    "listen_frage_geoeffnet": ("Frage zu einer Liste", "liste"),
    "listen_frage_beantwortet": ("Frage zu einer Liste beantwortet", "liste"),
    "liste_verworfen": ("Liste verworfen", "liste"),
    "spalten_legende_gesetzt": ("Bedeutung von Spalten gesetzt", "liste"),
    "spalten_legende_zurueckgenommen": ("Bedeutung von Spalten zurückgenommen", "liste"),
    "spalten_felder_gesetzt": ("Spalten Feldern zugeordnet", "liste"),
    "zeilenfarben_bedeutung_gesetzt": ("Bedeutung einer Zeilenfarbe gesetzt", "liste"),
    "erkundung_laut_liste": ("Laut Liste erkundet", "liste"),
    "erkundung_laut_liste_zurueck": ("Erkundung laut Liste zurückgenommen", "liste"),
    "extern_feld_gesetzt": ("Listenfeld gesetzt", "liste"),
    "kontakt_sperre_gesetzt": ("Kontaktsperre gesetzt", "liste"),
    "kontakt_sperre_aufgehoben": ("Kontaktsperre aufgehoben", "liste"),
    "kontakt_sperren_aufgehoben": ("Kontaktsperren aufgehoben", "liste"),
    "sperrlistenkontakt_gesetzt": ("Kontakt auf die Sperrliste", "liste"),
    "sperrlistenkontakt_entfernt": ("Kontakt von der Sperrliste genommen", "liste"),
    # Excel-Rückschreiben
    "m365_rueckschreiben": ("In die Excel-Liste geschrieben", "excel"),
    "m365_rueckschreiben_an": ("Rückschreiben eingeschaltet", "excel"),
    "liste_treffer_beauftragt": ("Listentreffer beauftragt", "excel"),
    "liste_treffer_eingetragen": ("Listentreffer eingetragen", "excel"),
    "m365_datei_registriert": ("Excel-Datei angebunden", "excel"),
    "m365_datei_geaendert": ("Excel-Datei geändert", "excel"),
    "m365_eigene_spalten_angelegt": ("Eigene Spalten in der Excel angelegt", "excel"),
    "m365_eigene_spalten_abgelehnt": ("Eigene Spalten abgelehnt", "excel"),
    # Projekte, Team und Einstellungen
    "projekt_angelegt": ("Projekt angelegt", "stamm"),
    "projekt_geordnet": ("Projekt einem Hauptprojekt zugeordnet", "stamm"),
    "projekt_umbenannt": ("Projekt umbenannt", "stamm"),
    "projekt_status": ("Projektstatus geändert", "stamm"),
    "projekt_geloescht": ("Leeres Projekt gelöscht", "stamm"),
    "aktuelles_projekt_gewechselt": ("Projekt gewechselt", "stamm"),
    "einstellungen_gespeichert": ("Einstellungen gespeichert", "stamm"),
    "schalter_gespeichert": ("KI und Automatik geändert", "stamm"),
    "umbau_schalter": ("Funktionsschalter umgelegt", "stamm"),
    "erkundung_eingeschaltet": ("Erkundung eingeschaltet", "stamm"),
    "interne_post_eingestellt": ("Interner Posteingang eingeschaltet", "stamm"),
    "terminart_geaendert": ("Terminart geändert", "stamm"),
    "kapazitaetsregel_gespeichert": ("Kapazitätsregel gespeichert", "stamm"),
    "trupps_geaendert": ("Trupps geändert", "stamm"),
    "einsatzfenster_angelegt": ("Einsatzfenster angelegt", "stamm"),
    "erkunder_angelegt": ("Erkunder angelegt", "stamm"),
    "erkunder_geaendert": ("Erkunder geändert", "stamm"),
    "erkunder_aktiviert": ("Erkunder aktiviert", "stamm"),
    "erkunder_deaktiviert": ("Erkunder deaktiviert", "stamm"),
    "erkunder_abwesenheit_angelegt": ("Abwesenheit eingetragen", "stamm"),
    "erkunder_abwesenheit_entfernt": ("Abwesenheit entfernt", "stamm"),
    "erkunder_abwesenheit_geaendert": ("Abwesenheit geändert", "stamm"),
    "ressource_angelegt": ("Erkunder oder Trupp angelegt", "stamm"),
    "ressource_geaendert": ("Erkunder oder Trupp geändert", "stamm"),
    "ressource_aktiv": ("Wieder im Einsatz", "stamm"),
    "ressource_inaktiv": ("Nicht mehr im Einsatz", "stamm"),
    "einsatzfenster_entfernt": ("Einsatzfenster entfernt", "stamm"),
    "einsatzfenster_geaendert": ("Einsatzfenster geändert", "stamm"),
    "aufwand_tabelle_vorgeschlagen": ("Erfahrungstabelle vorgeschlagen", "stamm"),
    "aufwand_tabelle_freigegeben": ("Erfahrungstabelle freigegeben", "stamm"),
    "aufwand_tabelle_verworfen": ("Erfahrungstabelle verworfen", "stamm"),
    "feiertage_eingetragen": ("Feiertage eingetragen", "stamm"),
    "feiertag_entfernt": ("Feiertag entfernt", "stamm"),
    "vorlage_gespeichert": ("Vorlage gespeichert", "stamm"),
    "vorlage_freigegeben": ("Vorlage freigegeben", "stamm"),
    "vorlage_widerrufen": ("Freigabe einer Vorlage zurückgenommen", "stamm"),
    "logo_gespeichert": ("Logo hochgeladen", "stamm"),
    "logo_entfernt": ("Logo entfernt", "stamm"),
    "operator_angelegt": ("Benutzerkonto angelegt", "stamm"),
    "verbindung_gespeichert": ("Microsoft 365 geändert", "stamm"),
    "m365_konto_verbunden": ("Microsoft-365-Konto verbunden", "stamm"),
    "tagesreport_download": ("Tagesreport heruntergeladen", "stamm"),
    "tagesreport_erzeugt": ("Tagesreport erzeugt", "stamm"),
    "support_meldung": ("Supportmeldung angelegt", "stamm"),
    "anruf_meldung_geaendert": ("Neue Anrufe per E-Mail: Empfänger geändert", "stamm"),
    "support_status": ("Supportmeldung: Status", "stamm"),
    "support_rueckmeldung": ("Rückmeldung zum Supportfall", "stamm"),
    "support_nachricht": ("Nachricht zur Supportmeldung", "stamm"),
    "support_antwort_mail_gesendet": ("Antwort zum Supportfall gesendet", "stamm"),
    # Assistent
    "assistent_aktion_ausgefuehrt": ("Assistent-Aktion ausgeführt", "assistent"),
    "agent_freigabe_freigegeben": ("Vorschlag des Assistenten freigegeben", "assistent"),
    "agent_freigabe_abgelehnt": ("Vorschlag des Assistenten abgelehnt", "assistent"),
    "chat_regel_entscheidung": ("Regel des Assistenten entschieden", "assistent"),
    "agent_regel_geaendert": ("Regel des Assistenten geändert", "assistent"),
    "agent_regel_deaktiviert": ("Regel des Assistenten abgeschaltet", "assistent"),
    "agent_regel_wirkung": ("Regel des Assistenten wirkt", "assistent"),
    # Betrieb und System
    "lifecycle_purge": ("Alte Daten gelöscht", "betrieb"),
}

# Mass events written by machines: hidden by default, one click shows them. 7 985 Excel writes in Cockpit
# buried everything else.
ROUTINE = frozenset({"m365_rueckschreiben", "outbox_dispatch", "listenabgleich", "lifecycle_purge",
                     "liste_treffer_beauftragt", "liste_treffer_eingetragen", "aktuelles_projekt_gewechselt"})

AKTEURE: dict[str, str] = {
    "buero": "Büro", "automatik": "Automatisch", "eigentuemer": "Eigentümer", "postfach": "Postfach",
    "erkunder": "Erkunder", "betrieb": "Betrieb (Skript)", "assistent": "Assistent",
}


def label(art: str) -> str:
    if art in ARTEN:
        return ARTEN[art][0]
    return art.replace("_", " ").strip().capitalize()  # never the raw key


def gruppe(art: str) -> str:
    return ARTEN.get(art, ("", "betrieb"))[1]


def akteur_typ(akteur: str, erkunder: set[str]) -> str:
    a = akteur.strip()
    k = a.lower()
    if k in ("system", "automatisch") or "(bot)" in k:
        return "automatik"
    if k == "betrieb":
        return "betrieb"
    if k in ("kunde", "eigentuemer", "eigentümer"):
        return "eigentuemer"
    if k == "graph":
        return "postfach"
    if k == "agent":
        return "assistent"
    if k == "erkunder" or a in erkunder:
        return "erkunder"
    return "buero"  # "Büro", "operator" and named staff accounts


def akteur_text(akteur: str, typ: str) -> str:
    """A person's name stays; machine keys become words."""
    return akteur if typ in ("buero", "erkunder") and akteur.lower() not in ("operator", "erkunder", "büro") else AKTEURE[typ]


# ---------------------------------------------------------------- summaries ---

STATUS = {"aktiv": "aktiv", "abgeschlossen": "abgeschlossen", "archiviert": "archiviert"}
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-")


def _datum(v: Any) -> str:
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return str(v)
    if d.tzinfo:
        d = d.astimezone(ZoneInfo("Europe/Berlin"))
        return d.strftime("%d.%m.%Y %H:%M")
    return d.strftime("%d.%m.%Y")


def _n(d: dict, k: str) -> int | None:
    v = d.get(k)
    return v if isinstance(v, int) and not isinstance(v, bool) else None


LEITUNGSWEG = {"schacht": "Schacht", "wohnungssteiger": "Steiger durch Wohnungen", "treppenhaus": "Treppenhaus / Metallkanal",
               "fassade": "Fassade", "leerrohr": "Leerrohr", "sonstiges": "Sonstiges"}
# states that appear as vorher/nachher; anything else is shown with spaces instead of underscores
ZUSTAND = {"offen": "offen", "in_terminierung": "Termin angefragt", "terminiert": "Termin steht", "erkundet": "erkundet",
           "nicht_noetig": "nicht nötig", "frei": "frei", "erledigt": "erledigt", "abgelehnt": "abgelehnt", "aktiv": "aktiv",
           "zugang_gescheitert": "kein Zugang", "gesperrt": "gesperrt", "kontakt_ungueltig": "Kontakt ungültig",
           "abgeschlossen": "abgeschlossen", "archiviert": "archiviert", "neu": "neu"}


def _wort(x: str) -> str:
    from app.vorgang.klaerung import ERGEBNISSE
    from app.vorgang.sperren import SPERRGRUND
    return ZUSTAND.get(x) or SPERRGRUND.get(x) or ERGEBNISSE.get(x) or x.replace("_", " ")


def _csv_wert(x: str | None) -> str:
    return "" if not x else x if _UUID.match(x) or x.isdigit() else _wort(x)


def zusammenfassung(art: str, vorher: str | None, nachher: str | None, d: dict) -> str | None:
    """One line of what happened, from the details. None when there is nothing to add to the label."""
    teile: list[str] = []
    if isinstance(d.get("satz"), str) and art not in ("listenabgleich", "liste_treffer_beauftragt", "liste_treffer_eingetragen"):
        return d["satz"]
    if art in ("buchung_bestaetigt", "terminiert") and d.get("termin"):
        teile.append(_datum(d["termin"]))
    elif art == "buchung_umgebucht" and d.get("termin"):
        teile.append(f"{_datum(d['termin_alt'])} → {_datum(d['termin'])}" if d.get("termin_alt") else _datum(d["termin"]))
    elif art == "erkundung_erfasst":
        if d.get("we_bestaetigt") is not None:
            teile.append(f"{d['we_bestaetigt']} WE bestätigt")
        if d.get("aufwand_personenstunden") is not None:
            teile.append(f"{d['aufwand_personenstunden']} Personenstunden")
        if d.get("leitungsweg"):
            teile.append(LEITUNGSWEG.get(str(d["leitungsweg"]), str(d["leitungsweg"])))
    elif art in ("erkundung_kein_zugang", "erkundung_laut_liste", "erkundung_laut_liste_zurueck", "kontakt_sperre_gesetzt",
                 "kontakt_sperre_aufgehoben", "erkundung_vorschlag_zurueckgeholt", "vorgang_abgelehnt") and d.get("grund"):
        g = str(d["grund"])
        teile.append({"legende_geaendert": "Bedeutung der Spalten geändert", "zeilenfarbe_entfernt": "Zeilenfarbe entfernt",
                      "farbe_keine_fuellung": "Farbe zählt als keine Füllung", "farbsperre_aufgehoben": "Farbsperre aufgehoben"}.get(g, g))
    elif art == "kontakt_sperren_aufgehoben" and _n(d, "anzahl") is not None:
        teile.append(f"{d['anzahl']} Objekte" + (" · aus der Zeilenfarbe" if d.get("aus_farbe") else ""))
    elif art == "import_lauf":
        if d.get("datei"):
            teile.append(f"{d['datei']}" + (f" · {d['blatt']}" if d.get("blatt") else ""))
        if _n(d, "angenommen") is not None:
            teile.append(f"{d['angenommen']} übernommen")
        if d.get("fehler"):
            teile.append(f"{d['fehler']} zur Korrektur")
    elif art == "m365_rueckschreiben":
        teile.append(f"{d.get('spalte', 'Zelle')}: {d.get('vorher') or 'leer'} → {d.get('nachher') or 'leer'}")
        if d.get("datei"):
            teile.append(str(d["datei"]))
    elif art in ("liste_treffer_beauftragt", "liste_treffer_eingetragen"):
        teile.append(f"{d.get('spalte', '')}: {d.get('vorher') or 'leer'} → {d.get('nachher') or 'leer'}" + (f" · Zelle {d['zelle']}" if d.get("zelle") else ""))
    elif art == "outbox_dispatch":
        teile.append({"send_submitted": "gesendet", "failed": "fehlgeschlagen", "superseded": "ersetzt"}.get(nachher or "", nachher or ""))
        if d.get("operation"):
            teile.append(str(d["operation"]))
    elif art in ("terminplan_freigegeben",) and _n(d, "angelegt") is not None:
        teile.append(f"{d['angelegt']} Vorschläge")
    elif art == "terminplan_nachschub_lauf":
        teile.append(f"{d['angelegt']} Vorschläge" if d.get("gelaufen") and _n(d, "angelegt") is not None else "nicht gelaufen")
    elif art in ("terminplan_dauerlauf_freigegeben", "terminplan_dauerlauf_geaendert") and _n(d, "max_je_tag") is not None:
        teile.append(f"höchstens {d['max_je_tag']} je Tag · {d.get('horizont_tage')} Tage")
    elif art == "erkunder_abwesenheit_angelegt" and d.get("von"):
        teile.append(f"{_datum(d['von'])} bis {_datum(d['bis'])}" + (f" · {d['grund']}" if d.get("grund") else ""))
    elif art in ("vorlage_gespeichert", "vorlage_freigegeben", "vorlage_widerrufen") and (d.get("vorlage") or d.get("art")):
        teile.append(str(d.get("vorlage") or d["art"]).replace("_", " "))
        if d.get("freigabe_zurueckgenommen"):
            teile.append("Freigabe zurückgenommen")
    elif art.startswith(("ressource_", "einsatzfenster_", "erkunder_abwesenheit_entfernt", "erkunder_abwesenheit_geaendert")) and (d.get("ressource") or d.get("erkunder")):
        teile.append(str(d.get("ressource") or d.get("erkunder")))
        if d.get("termine_zu_klaeren") or d.get("vorschlaege_ersetzt"):
            teile.append(f"{d.get('vorschlaege_ersetzt', 0)} Vorschläge neu, {d.get('termine_zu_klaeren', 0)} Termine zu klären")
    elif art == "feiertage_eingetragen" and d.get("von"):
        teile.append(f"{_datum(d['von'])} bis {_datum(d['bis'])}")
    elif art == "einstellungen_gespeichert" and d.get("label"):
        teile.append(str(d["label"]))
    elif art in ("projekt_angelegt", "projekt_geloescht") and d.get("name"):
        teile.append(str(d["name"]))
    elif art == "projekt_status":
        teile.append(f"{d.get('name', '')}: {STATUS.get(vorher or '', vorher)} → {STATUS.get(nachher or '', nachher)}".strip(": "))
    elif art == "trupps_geaendert" and d.get("vorher") is not None:
        teile.append(f"{d['vorher']} → {d['nachher']} Trupps")
    elif art == "tageslink_ausgestellt" and d.get("tag"):
        teile.append(f"{d.get('erkunder', '')} · {_datum(d['tag'])}".strip(" ·"))
    elif art == "frist_gesetzt":
        teile.append(f"bis {_datum(d['frist'])}" if d.get("frist") else "ohne Frist")
    elif art == "anruf" and (d.get("ergebnis") or nachher):
        from app.vorgang.klaerung import ERGEBNISSE
        e = d.get("ergebnis") or nachher
        teile.append(ERGEBNISSE.get(e, str(e).replace("_", " ")) + (f" · {d['notiz']}" if d.get("notiz") else ""))
    elif art in ("klaerfall_erledigt",) and d.get("grund"):
        teile.append(str(d["grund"]))
    if not teile and vorher and nachher and vorher != nachher and not _UUID.match(vorher) and not _UUID.match(nachher) \
            and not (vorher.isdigit() and nachher.isdigit()):
        teile.append(f"{_wort(vorher)} → {_wort(nachher)}")
    text = " · ".join(t for t in teile if t)
    return text or None


# ---------------------------------------------------------------- queries ---

@dataclass
class Filter:
    arten: list[str] | None = None
    gruppe: str | None = None
    akteur_typ: str | None = None
    person: str | None = None
    projekt_ids: list[uuid.UUID] | None = None
    objekt_id: uuid.UUID | None = None
    von: date | None = None
    bis: date | None = None
    q: str | None = None
    routine: bool = False


def _cursor(zeit: datetime, pid: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{zeit.isoformat()}|{pid}".encode()).decode()


def _aus_cursor(c: str) -> tuple[datetime, uuid.UUID]:
    try:
        z, i = base64.urlsafe_b64decode(c.encode()).decode().split("|")
        return datetime.fromisoformat(z), uuid.UUID(i)
    except (ValueError, UnicodeDecodeError) as e:
        raise Abgelehnt("ungueltige_eingabe", "Die Seite ist nicht mehr gültig. Bitte neu laden.", 422) from e


async def _erkunder(s: AsyncSession) -> set[str]:
    return set((await s.execute(select(Ressource.name))).scalars())


def _bedingungen(f: Filter, tz: ZoneInfo, erkunder: set[str]) -> list:
    b = []
    arten = set(f.arten or [])
    if f.gruppe:
        arten_g = {a for a, (_, g) in ARTEN.items() if g == f.gruppe}
        arten = arten & arten_g if arten else arten_g
        if f.gruppe == "betrieb":  # unknown kinds live here too
            b.append(or_(Protokoll.art.in_(arten), Protokoll.art.notin_(list(ARTEN))))
            arten = set()
    if arten:
        b.append(Protokoll.art.in_(arten))
    if not f.routine and not (f.arten and set(f.arten) & ROUTINE) and f.gruppe != "excel":
        b.append(Protokoll.art.notin_(ROUTINE))
    if f.person:
        b.append(Protokoll.akteur == f.person)
    if f.akteur_typ:
        namen = {
            "automatik": ["System", "system", "TLI Terminierung (Bot)", "Automatisch"], "betrieb": ["betrieb"],
            "eigentuemer": ["kunde", "eigentuemer", "Eigentümer"], "postfach": ["graph"], "assistent": ["agent"],
            "erkunder": ["erkunder", *erkunder],
        }
        klein = func.lower(Protokoll.akteur)  # stored as „Erkunder“ as well as „erkunder“
        if f.akteur_typ == "buero":
            alle = [n.lower() for v in namen.values() for n in v]
            b.append(and_(klein.notin_(alle), ~Protokoll.akteur.ilike("%(bot)%")))
        elif f.akteur_typ in namen:
            b.append(klein.in_([n.lower() for n in namen[f.akteur_typ]]))
    if f.objekt_id:
        b.append(Protokoll.objekt_id == f.objekt_id)
    if f.projekt_ids is not None:
        b.append(Protokoll.objekt_id.in_(select(Objekt.id).where(Objekt.projekt_id.in_(f.projekt_ids))))
    if f.von:
        b.append(Protokoll.zeit >= datetime.combine(f.von, time.min, tz))
    if f.bis:
        b.append(Protokoll.zeit < datetime.combine(f.bis + timedelta(days=1), time.min, tz))
    if f.q and f.q.strip():
        like = f"%{f.q.strip()}%"
        treffer_arten = [a for a, (l, _) in ARTEN.items() if f.q.strip().lower() in l.lower()]
        b.append(or_(Protokoll.art.ilike(like), Protokoll.art.in_(treffer_arten), Protokoll.akteur.ilike(like),
                     Protokoll.vorher.ilike(like), Protokoll.nachher.ilike(like), cast(Protokoll.details, String).ilike(like),
                     Protokoll.objekt_id.in_(select(Objekt.id).where(or_(Objekt.strasse.ilike(like), Objekt.extern_id.ilike(like))))))
    return b


def _eintrag(p: Protokoll, o: Objekt | None, erkunder: set[str]) -> dict:
    typ = akteur_typ(p.akteur, erkunder)
    d = p.details or {}
    return {
        "id": p.id, "zeit": p.zeit, "art": p.art, "label": label(p.art), "gruppe": gruppe(p.art),
        "akteur": akteur_text(p.akteur, typ), "akteur_typ": typ,
        "objekt_id": p.objekt_id, "objekt": f"{o.strasse}, {o.plz} {o.ort}" if o else None,
        "zusammenfassung": zusammenfassung(p.art, p.vorher, p.nachher, d),
        "vorher": p.vorher, "nachher": p.nachher, "details": {k: v for k, v in d.items() if k != "cockpit_objekt"},
        "quelle": p.quelle,
    }


async def seite(s: AsyncSession, f: Filter, tz: ZoneInfo, cursor: str | None, limit: int) -> dict:
    erkunder = await _erkunder(s)
    b = _bedingungen(f, tz, erkunder)
    q = select(Protokoll, Objekt).outerjoin(Objekt, Objekt.id == Protokoll.objekt_id).where(*b)
    if cursor:
        z, i = _aus_cursor(cursor)
        q = q.where(or_(Protokoll.zeit < z, and_(Protokoll.zeit == z, Protokoll.id < i)))
    rows = (await s.execute(q.order_by(Protokoll.zeit.desc(), Protokoll.id.desc()).limit(limit + 1))).all()
    mehr = len(rows) > limit
    rows = rows[:limit]
    gesamt = None
    if not cursor:  # the count only on the first page; the filter does not change while paging
        gesamt = (await s.execute(select(func.count()).select_from(Protokoll).where(*b))).scalar_one()
    return {
        "eintraege": [_eintrag(p, o, erkunder) for p, o in rows], "gesamt": gesamt,
        "next_cursor": _cursor(rows[-1][0].zeit, rows[-1][0].id) if mehr and rows else None,
    }


async def katalog(s: AsyncSession) -> dict:
    """Every kind with its label, group and how often it occurs; the people who appear as actors."""
    erkunder = await _erkunder(s)
    zahlen = dict((await s.execute(select(Protokoll.art, func.count()).group_by(Protokoll.art))).all())
    arten = [{"art": a, "label": l, "gruppe": g, "anzahl": zahlen.get(a, 0), "routine": a in ROUTINE} for a, (l, g) in ARTEN.items()]
    arten += [{"art": a, "label": label(a), "gruppe": "betrieb", "anzahl": z, "routine": False} for a, z in zahlen.items() if a not in ARTEN]
    personen = sorted({a for a in (await s.execute(select(Protokoll.akteur).distinct())).scalars()
                       if akteur_typ(a, erkunder) in ("buero", "erkunder") and a.lower() not in ("operator", "erkunder", "büro")})
    return {"gruppen": [{"code": k, "text": v} for k, v in GRUPPEN.items()],
            "arten": sorted(arten, key=lambda x: (list(GRUPPEN).index(x["gruppe"]), x["label"])),
            "akteure": [{"code": k, "text": v} for k, v in AKTEURE.items()], "personen": personen}


async def export_csv(s: AsyncSession, f: Filter, tz: ZoneInfo, max_zeilen: int = 200_000) -> str:
    """CSV for Excel (semicolon, BOM). Same filter as the screen; at most 200 000 rows."""
    erkunder = await _erkunder(s)
    q = (select(Protokoll, Objekt).outerjoin(Objekt, Objekt.id == Protokoll.objekt_id).where(*_bedingungen(f, tz, erkunder))
         .order_by(Protokoll.zeit.desc(), Protokoll.id.desc()).limit(max_zeilen))
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["Zeit", "Art", "Was", "Wer", "Objekt", "Details", "Vorher", "Nachher", "Quelle"])
    for p, o in (await s.execute(q)).all():
        e = _eintrag(p, o, erkunder)
        w.writerow([p.zeit.astimezone(tz).strftime("%d.%m.%Y %H:%M"), p.art, e["label"], e["akteur"], e["objekt"] or "",
                    e["zusammenfassung"] or "", _csv_wert(p.vorher), _csv_wert(p.nachher), "Cockpit" if p.quelle == "cockpit" else "TLI"])
    return "﻿" + buf.getvalue()
