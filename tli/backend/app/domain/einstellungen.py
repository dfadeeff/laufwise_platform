"""The tenant's settings: one typed view over the JSON row (`Einstellungen.werte`).

Defaults are Cockpit's live values on 07.12.2026 (docs/paritaet/03 §3.1, 05 §3.1) unless marked NEU.
Unknown keys in the row are kept; missing keys fall back to these defaults.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass

from app.domain import aufwand

STANDARD: dict = {
    "zeitzone": "Europe/Berlin",
    "oeffentliche_url": "http://localhost:8077",  # where owners and Erkunder open their links
    "erstkontakt_ab_we": 2,
    "fruehester_termin_werktage": 1,
    "vorschlag_erneuern_max": 1,
    "anruf_vorlauf_tage": 2,
    "buchungsseite_horizont_tage": 42,
    "wegeplanung_tage": 7,  # a day where the Erkunder is already nearby may be up to N days later
    "terminart": {
        "erkundung": {"dauer_minuten": 30, "puffer_minuten": 0, "stufen_abstand_tage": 2,
                      "link_gueltig_tage": 30, "antwortfrist_tage": 4, "erste_stufe_minuten": 15},
        "installation": {"dauer_minuten": None, "puffer_minuten": 0, "stufen_abstand_tage": 3,
                         "link_gueltig_tage": 30, "antwortfrist_tage": 0, "erste_stufe_minuten": 15},
    },
    "support": {"email": ""},  # who gets new reports by mail; empty = only in the app
    "versand": {
        "sendelimit_je_tag": 300,  # Anfragen + Erinnerungen; Bestätigungen/Absagen zählen nicht
        # NEU: Cockpit sent 21 % of its mails on weekends and ~200 at night. Mails due outside this
        # window wait for the next one; confirmations and cancellations are exempt (the owner acted).
        "fenster_wochentage": [1, 2, 3, 4, 5],
        "fenster_von": "08:00",
        "fenster_bis": "19:00",
        # NEU: hard cap per object and round (Anfrage + 2 Erinnerungen); Cockpit reached 12 mails.
        "max_leitermails_je_runde": 3,
    },
    "automatik": {"erkunder_abendmail": True, "tageslink_mail": True, "vorschlag_erneuern": True},
    # Stage 3. Off until TLI decides: owners' replies would go to the language service (data processing
    # agreement first). On, a reply gets a suggestion; a person still decides every action.
    "ki": {"antwortauswertung": False, "assistent": False},
    "vorlagen": {"vier_augen": True},
    # Stage 4. Off until the day Cockpit stops: both systems mailing the same owners would double every mail.
    "m365": {"versand": False, "empfang": False, "kalender": False, "excel": False},
    "absender": {"absendername": "", "firma": "", "kontakt_name": "", "kontakt_telefon": "", "kontakt_email": "", "kennzeichnung": "",
                 # NEU (Cockpit F18): no archived mail carried the GmbH's mandatory details (§ 35a GmbHG).
                 "anschrift": "", "registergericht": "", "geschaeftsfuehrung": "", "impressum_url": "", "datenschutz_url": ""},
    "aufwand": copy.deepcopy(aufwand.STANDARD),
    # Stage 2: the installation planner (app/planung/installation.py). Standard V1 §6: two objects a day,
    # 09–14 and 14–19; 6–12 WE per Trupp-Tag; more than 12 WE alone. Optimierung §9: 2–3 weeks ahead, up to 8.
    "we_regel": {"min_pro_trupp_tag": 6, "max_pro_trupp_tag": 12, "exklusiv_ab_we": 13},
    "kapazitaet": {"max_objekte_je_einsatztag": 2, "personen_je_trupp": 2, "stunden_je_tag": 9},
    "installation_tag": {"beginn": "09:00", "teilung": "14:00", "ende": "19:00", "horizont_tage": 56, "vorlauf_werktage": 10},
    "eigentuemer": {"unternehmen_ab_we": 13},
    # Audit 06 #20, edited on its own card (accounts, not free addresses); `melden_ab` is set when first switched on.
    "anruf_meldung": {"empfaenger": [], "melden_ab": None, "intervall_minuten": 30, "ab_stunde": 7, "bis_stunde": 18},
    # Audit 06 #19. Off as in Cockpit's defaults (TLI had both on); the Aushang layout still waits for TLI's template.
    "dokumente": {"aushang_an_bestaetigung": False, "infoblatt_an_bestaetigung": False, "aushang_weg_weg": "pdf", "aushang_weg_unbekannt": "pdf"},
    "anrede": "Sehr geehrte Damen und Herren",
    "fallback_ohne_vorschlag": "Bitte wählen Sie selbst einen Termin aus:\n{{buchungslink}}",
}


def mit_standard(werte: dict | None) -> dict:
    """Deep-merge the stored values over the defaults."""
    out = copy.deepcopy(STANDARD)

    def merge(ziel: dict, quelle: dict) -> None:
        for k, v in quelle.items():
            if isinstance(v, dict) and isinstance(ziel.get(k), dict):
                merge(ziel[k], v)
            else:
                ziel[k] = v

    merge(out, werte or {})
    return out


# --- The catalogue the settings screen is built from (Cockpit F4, F16, F19: no client-side copy) --------
@dataclass(frozen=True)
class Feld:
    pfad: str
    bereich: str
    label: str
    typ: str  # ganz | zahl | schalter | text | langtext | email | url | zeit | wochentage | auswahl
    hilfe: str = ""
    min: float | None = None
    max: float | None = None
    leer_ok: bool = False
    stufe: int = 1  # 2 = read by the installation planner (stage 2), not yet
    optionen: tuple[tuple[str, str], ...] = ()  # auswahl: (value, label)
    schritt: float | None = None  # zahl: only multiples of this


_AUSHANGWEG = (("pdf", "PDF an der Bestätigung"), ("liste", "Selbst aushängen (Aushang-Liste)"))

BEREICHE = {"allgemein": "Allgemein", "versand": "Versand & Automatik", "absender": "Absender", "terminarten": "Terminarten",
            "aufwand": "Aufwand", "installation": "Installation (Etappe 2)"}

_T = "Terminart Erkundung"
_I = "Terminart Installation"
FELDER: tuple[Feld, ...] = (
    Feld("erstkontakt_ab_we", "allgemein", "Anschreiben ab Wohneinheiten", "ganz", "Objekte mit weniger WE bekommen keine Mail (Cockpit-Regel: 1 WE nie anschreiben). 0 = alle anschreiben.", 0, 99),
    Feld("fruehester_termin_werktage", "allgemein", "Frühester Termin nach", "ganz", "Werktage zwischen Mail und dem ersten vorgeschlagenen Termin.", 0, 20),
    Feld("buchungsseite_horizont_tage", "allgemein", "Buchungsseite zeigt Termine für", "ganz", "Tage ab heute. Die Kundenanforderung nennt bis zu 8 Wochen (56 Tage).", 7, 120),
    Feld("wegeplanung_tage", "allgemein", "Wegeplanung: Nähe-Tag bis zu", "ganz", "Ein Tag, an dem der Erkunder schon in der Straße ist, darf so viele Tage später liegen.", 0, 30),
    Feld("anruf_vorlauf_tage", "allgemein", "Anruf vor dem Termin", "ganz", "Tage vor einem Termin ohne Antwort erscheint das Objekt in der Anrufliste.", 0, 30),
    Feld("vorschlag_erneuern_max", "allgemein", "Neue Vorschläge höchstens", "ganz", "Wie oft ein abgelaufener Vorschlag je Objekt erneuert wird.", 0, 10),
    Feld("anrede", "allgemein", "Anrede ohne Namen", "text", "Wenn die Liste keinen Personennamen hat."),
    Feld("fallback_ohne_vorschlag", "allgemein", "Text, wenn kein Termin frei ist", "langtext", "Ersetzt den Vorschlag in der Mail. Muss {{buchungslink}} enthalten."),
    Feld("oeffentliche_url", "allgemein", "Adresse der Buchungsseite", "url", "Unter dieser Adresse öffnen Eigentümer und Erkunder ihre Links."),

    Feld("support.email", "versand", "Support-Meldungen per Mail an", "email", "Neue Meldungen gehen zusätzlich an diese Adresse. Leer = nur in der App.", leer_ok=True),
    Feld("versand.sendelimit_je_tag", "versand", "Mails je Tag höchstens", "ganz", "Anfragen und Erinnerungen. Bestätigungen und Absagen zählen nicht.", 0, 5000),
    Feld("versand.fenster_wochentage", "versand", "Versand an", "wochentage", "Fällige Mails außerhalb warten auf das nächste Fenster. Bestätigungen und Absagen gehen sofort."),
    Feld("versand.fenster_von", "versand", "Versand ab", "zeit"),
    Feld("versand.fenster_bis", "versand", "Versand bis", "zeit"),
    Feld("versand.max_leitermails_je_runde", "versand", "Mails je Objekt und Runde höchstens", "ganz", "Anfrage + bis zu zwei Erinnerungen. Cockpit kam auf bis zu 12.", 1, 3),
    Feld("automatik.vorschlag_erneuern", "versand", "Abgelaufene Vorschläge erneuern", "schalter", "Bis zur Grenze „Neue Vorschläge höchstens“."),
    Feld("ki.antwortauswertung", "versand", "Antworten mit KI auswerten", "schalter",
         "Liest Antworten von Eigentümern mit einem Sprachdienst (Anthropic) und schlägt Absicht, Aktion und Antwort vor. Entscheiden tut immer ein Mensch. Vorher Auftragsverarbeitung klären."),
    Feld("m365.versand", "versand", "Mails wirklich senden (Microsoft 365)", "schalter",
         "Aus: Mails bleiben im Postausgang als „simuliert“. An: sie gehen aus dem Postfach termin@ hinaus und gelten erst als gesendet, wenn sie in „Gesendete Elemente“ stehen. Erst einschalten, wenn Cockpit nicht mehr sendet."),
    Feld("m365.empfang", "versand", "Posteingang termin@ lesen (Microsoft 365)", "schalter",
         "Liest neue Mails in termin@, ordnet sie Objekten zu und öffnet Klärfälle – nur lesend, im Postfach wird nichts verschoben. Ältere Mails bleiben außen vor (die kamen aus dem Cockpit-Archiv)."),
    Feld("m365.kalender", "versand", "Outlook-Kalender abgleichen (Microsoft 365)", "schalter",
         "Bestätigte Termine stehen im Outlook-Kalender des Erkunders bzw. Trupps; Belegtes aus Outlook wird nicht mehr angeboten. Von Hand in Outlook verschobene Termine werden zum Klärfall, nicht überschrieben. Gilt für Ressourcen mit eingetragenem Kalender (Team)."),
    Feld("m365.excel", "versand", "In die Excel-Listen zurückschreiben (Microsoft 365)", "schalter",
         "Status und Termine stehen in den Excel-Listen im SharePoint. Je Liste zusätzlich mit Vorschau einschalten (Daten › Excel). Fremde Eingaben werden nie überschrieben."),
    Feld("vorlagen.vier_augen", "versand", "Vorlagen nach dem Vier-Augen-Prinzip freigeben", "schalter",
         "Eine Vorlage gibt nur frei, wer diese Fassung nicht selbst gespeichert hat. Ohne Anmeldung (nur lokal) gilt das nicht – dort gibt es nur einen Nutzer."),
    Feld("ki.assistent", "versand", "Assistent einschalten", "schalter",
         "Beantwortet Fragen zu Objekten, Terminen und Klärfällen mit einem Sprachdienst (Anthropic) und schlägt Änderungen als Karten zur Freigabe vor. Adressen, Stände und Kontaktnamen gehen an den Dienst, Mail-Adressen und Telefonnummern nicht. Vorher Auftragsverarbeitung klären."),
    Feld("automatik.tageslink_mail", "versand", "Tageslink an Erkunder", "schalter", "Ab 18:00 bekommt jeder Erkunder mit Terminen den Link für morgen per Mail."),
    Feld("automatik.erkunder_abendmail", "versand", "Abendmail an Erkunder", "schalter", "Nach 18:00: Erinnerung an fehlende Ergebnisse von heute. Der Tageslink hat einen eigenen Schalter."),

    Feld("dokumente.aushang_an_bestaetigung", "absender", "Aushang als PDF an die Installations-Bestätigung", "schalter",
         "Private Eigentümer bekommen den Aushang mit der Bestätigung, auch nach einer Umbuchung. Unternehmen und Hausverwaltungen hängen selbst aus (Aushänge)."),
    Feld("dokumente.aushang_weg_weg", "absender", "Aushang bei Eigentümergemeinschaft (WEG)", "auswahl", optionen=_AUSHANGWEG),
    Feld("dokumente.aushang_weg_unbekannt", "absender", "Aushang bei unbekanntem Eigentümer", "auswahl",
         "Im Zweifel lieber PDF: ein doppelter Aushang schadet weniger als ein fehlender.", optionen=_AUSHANGWEG),
    Feld("dokumente.infoblatt_an_bestaetigung", "absender", "Info-Blatt als PDF an die Installations-Bestätigung", "schalter"),
    Feld("absender.firma", "absender", "Firma", "text", "Erscheint als Absender in jeder Mail. Eine Marke für die ganze Leiter (Cockpit mischte TLI und Boxler).", leer_ok=True),
    Feld("absender.absendername", "absender", "Absendername", "text", "Wirkt erst mit Microsoft 365 (Etappe 4); bis dahin nur in der Vorschau.", leer_ok=True),
    Feld("absender.kontakt_name", "absender", "Ansprechpartner", "text", leer_ok=True),
    Feld("absender.kontakt_telefon", "absender", "Telefon", "text", leer_ok=True),
    Feld("absender.kontakt_email", "absender", "E-Mail", "email", leer_ok=True),
    Feld("absender.kennzeichnung", "absender", "Zusatzzeile", "text", "Eine Zeile unter jeder Mail.", leer_ok=True),
    Feld("absender.anschrift", "absender", "Anschrift / Sitz", "text", "Pflichtangabe in geschäftlichen Mails einer GmbH.", leer_ok=True),
    Feld("absender.registergericht", "absender", "Registergericht und HRB", "text", "z. B. Amtsgericht Duisburg, HRB 12345", leer_ok=True),
    Feld("absender.geschaeftsfuehrung", "absender", "Geschäftsführung", "text", leer_ok=True),
    Feld("absender.impressum_url", "absender", "Impressum (Link)", "url", leer_ok=True),
    Feld("absender.datenschutz_url", "absender", "Datenschutz (Link)", "url", leer_ok=True),

    Feld("terminart.erkundung.dauer_minuten", "terminarten", f"{_T}: Dauer", "ganz", "Minuten je Termin. Die Mail nennt diese Dauer über {{dauer}}.", 10, 480),
    Feld("terminart.erkundung.puffer_minuten", "terminarten", f"{_T}: Puffer danach", "ganz", "Minuten für den Weg zum nächsten Termin.", 0, 120),
    Feld("terminart.erkundung.erste_stufe_minuten", "terminarten", f"{_T}: Erste Mail nach", "ganz", "Minuten nach dem Start des Terminplans – so lange lässt sich noch abbrechen.", 0, 1440),
    Feld("terminart.erkundung.stufen_abstand_tage", "terminarten", f"{_T}: Abstand der Erinnerungen", "ganz", "Tage.", 1, 14),
    Feld("terminart.erkundung.antwortfrist_tage", "terminarten", f"{_T}: Vorschlag reserviert für", "ganz", "Tage; danach wird der Termin wieder frei.", 1, 30),
    Feld("terminart.erkundung.link_gueltig_tage", "terminarten", f"{_T}: Link gültig", "ganz", "Tage.", 1, 90),
    Feld("terminart.installation.dauer_minuten", "terminarten", f"{_I}: Dauer", "ganz", "Leer = aus dem Aufwand berechnet.", 30, 4320, leer_ok=True, stufe=2),
    Feld("terminart.installation.stufen_abstand_tage", "terminarten", f"{_I}: Abstand der Erinnerungen", "ganz", "Tage.", 1, 14, stufe=2),
    Feld("terminart.installation.link_gueltig_tage", "terminarten", f"{_I}: Link gültig", "ganz", "Tage.", 1, 90, stufe=2),

    Feld("aufwand.sockel_stunden", "aufwand", "Sockel je Objekt", "zahl", "Personenstunden, unabhängig von der Größe.", 0, 100),
    Feld("aufwand.je_we_stunden", "aufwand", "Je bestätigter WE", "zahl", "Personenstunden, mal Faktor des Leitungswegs.", 0, 50),
    Feld("aufwand.ohne_erkundung_je_we_stunden", "aufwand", "Je WE ohne Erkundung", "zahl", "Vorläufige Schätzung, solange keine Erkundung vorliegt.", 0, 50),
    *(Feld(f"aufwand.faktoren.{w}", "aufwand", f"Faktor {w.capitalize()}", "zahl", min=0, max=10) for w in aufwand.LEITUNGSWEGE),
    Feld("aufwand.mindest_vergleichsobjekte", "aufwand", "Erfahrung gilt ab", "zahl", "Vergleichsobjekten in einer Zelle der freigegebenen Tabelle.", 1, 100),

    Feld("we_regel.min_pro_trupp_tag", "installation", "WE je Trupp-Tag mindestens", "ganz", min=1, max=100, stufe=2),
    Feld("we_regel.max_pro_trupp_tag", "installation", "WE je Trupp-Tag höchstens", "ganz", min=1, max=100, stufe=2),
    Feld("we_regel.exklusiv_ab_we", "installation", "Eigener Tag ab WE", "ganz", "Objekte ab dieser Größe bekommen einen Trupp-Tag für sich.", 1, 500, stufe=2),
    Feld("kapazitaet.max_objekte_je_einsatztag", "installation", "Objekte je Einsatztag höchstens", "ganz", "Ein Trupp-Tag hat zwei Halbtage: höchstens 2.", min=1, max=2, stufe=2),
    Feld("kapazitaet.personen_je_trupp", "installation", "Personen je Trupp", "ganz", min=1, max=10, stufe=2),
    Feld("kapazitaet.stunden_je_tag", "installation", "Stunden je Trupp-Tag", "zahl", "In halben Stunden.", min=0.5, max=12, stufe=2, schritt=0.5),
    Feld("installation_tag.beginn", "installation", "Trupp-Tag beginnt", "zeit", stufe=2),
    Feld("installation_tag.teilung", "installation", "Zweites Zeitfenster ab", "zeit", "Teilt den Tag in Vormittag und Nachmittag (Kundenanforderung: 09–14 und 14–19 Uhr).", stufe=2),
    Feld("installation_tag.ende", "installation", "Trupp-Tag endet", "zeit", stufe=2),
    Feld("installation_tag.vorlauf_werktage", "installation", "Frühester Installationstermin nach", "ganz", "Werktage ab heute. Damit der Aushang 10 Tage vorher hängen kann, nicht unter 10.", 0, 40, stufe=2),
    Feld("installation_tag.horizont_tage", "installation", "Installationstermine bis", "ganz", "Tage ab heute (Kundenanforderung: bis zu 8 Wochen).", 14, 120, stufe=2),
    Feld("eigentuemer.unternehmen_ab_we", "installation", "Eigentümer gilt als Unternehmen ab WE", "ganz", min=1, max=500, stufe=2),
)
NACH_PFAD = {f.pfad: f for f in FELDER}
NICHT_HIER = {"m365_pruefung", "anruf_meldung", "terminplan_nachschub", "terminplan_nachschub_installation", "lage_durch", "zeitzone"}  # edited elsewhere or internal

_ZEIT = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_MAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PH = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


def lies(werte: dict, pfad: str):
    x = werte
    for teil in pfad.split("."):
        if not isinstance(x, dict) or teil not in x:
            return None
        x = x[teil]
    return x


def setze(werte: dict, pfad: str, wert) -> None:
    *weg, letzter = pfad.split(".")
    x = werte
    for teil in weg:
        x = x.setdefault(teil, {})
    x[letzter] = wert


def wert_pruefen(f: Feld, v):
    """Return (clean value, error text or None)."""
    if v is None or (isinstance(v, str) and not v.strip() and f.typ not in ("schalter",)):
        if f.leer_ok:
            return (None if f.typ in ("ganz", "zahl") else ""), None
        return None, "Bitte ausfüllen."
    if f.typ in ("ganz", "zahl"):
        if isinstance(v, bool):
            return None, "Bitte eine Zahl eingeben."
        try:
            z = float(str(v).replace(",", "."))
        except ValueError:
            return None, "Bitte eine Zahl eingeben."
        if f.typ == "ganz":
            if z != int(z):
                return None, "Bitte eine ganze Zahl eingeben."
            z = int(z)
        if (f.min is not None and z < f.min) or (f.max is not None and z > f.max):
            return None, f"Erlaubt sind {_z(f.min)} bis {_z(f.max)}."
        if f.schritt and abs(z / f.schritt - round(z / f.schritt)) > 1e-9:
            return None, f"Bitte in Schritten von {_z(f.schritt)}."
        return z, None
    if f.typ == "schalter":
        return (v, None) if isinstance(v, bool) else (None, "Bitte an oder aus wählen.")
    if f.typ == "auswahl":
        return (v, None) if v in dict(f.optionen) else (None, "Bitte eine der Möglichkeiten wählen.")
    if f.typ == "wochentage":
        if not isinstance(v, list) or not v or any(not isinstance(t, int) or isinstance(t, bool) or not 1 <= t <= 7 for t in v):
            return None, "Bitte mindestens einen Wochentag wählen."
        return sorted(set(v)), None
    if not isinstance(v, str):
        return None, "Bitte Text eingeben."
    v = v.strip()
    if len(v) > (2000 if f.typ == "langtext" else 300):
        return None, "Der Text ist zu lang."
    if f.typ == "zeit" and not _ZEIT.match(v):
        return None, "Bitte als HH:MM eingeben, z. B. 08:00."
    if f.typ == "email" and not _MAIL.match(v):
        return None, "Das ist keine gültige E-Mail-Adresse."
    if f.typ == "url" and not re.match(r"^https?://[^\s]+$", v):
        return None, "Bitte mit http:// oder https:// beginnen."
    return v, None


def _z(x) -> str:
    return f"{x:g}".replace(".", ",")


def gesamt_pruefen(werte: dict, platzhalter: set[str]) -> dict[str, str]:
    """Rules across fields. Keys are field paths."""
    f: dict[str, str] = {}
    if lies(werte, "versand.fenster_von") >= lies(werte, "versand.fenster_bis"):
        f["versand.fenster_bis"] = "Das Ende muss nach dem Beginn liegen."
    fb = werte.get("fallback_ohne_vorschlag") or ""
    if "{{buchungslink}}" not in fb:
        f["fallback_ohne_vorschlag"] = "Der Text braucht {{buchungslink}}, sonst kann niemand buchen."
    elif unbekannt := sorted(set(_PH.findall(fb)) - platzhalter):
        f["fallback_ohne_vorschlag"] = "Unbekannter Platzhalter: " + ", ".join(f"{{{{{x}}}}}" for x in unbekannt)
    t = werte.get("installation_tag") or {}
    if t and not (t["beginn"] < t["teilung"] < t["ende"]):
        f["installation_tag.teilung"] = "Das zweite Zeitfenster muss nach dem Beginn und vor dem Ende des Trupp-Tags anfangen."
    if lies(werte, "we_regel.min_pro_trupp_tag") > lies(werte, "we_regel.max_pro_trupp_tag"):
        f["we_regel.max_pro_trupp_tag"] = "Das Höchstmaß muss mindestens so groß sein wie das Mindestmaß."
    if lies(werte, "we_regel.exklusiv_ab_we") > lies(werte, "we_regel.max_pro_trupp_tag") + 1:
        f["we_regel.exklusiv_ab_we"] = ("Höchstens eins über dem WE-Höchstmaß je Trupp-Tag: sonst passen Objekte dazwischen "
                                        "weder neben ein anderes noch auf einen eigenen Tag.")
    return f
