// Status vocabulary — mirrors backend/app/domain/status.py. Colour never carries meaning alone:
// every chip has its label, every bar has a legend.

export const STATUS: Record<string, { label: string; farbe: string; aktiv: boolean }> = {
  offen: { label: "Offen", farbe: "var(--color-st-neutral)", aktiv: false },
  angefragt: { label: "Angefragt", farbe: "var(--color-st-angefragt)", aktiv: true },
  klaerung: { label: "Klärung", farbe: "var(--color-st-klaerung)", aktiv: true },
  erkundung_bestaetigt: { label: "Erkundung bestätigt", farbe: "var(--color-st-erkundung)", aktiv: true },
  erkundet: { label: "Erkundet", farbe: "var(--color-st-erkundet)", aktiv: true },
  installation_bestaetigt: { label: "Installation bestätigt", farbe: "var(--color-st-installation)", aktiv: true },
  abgeschlossen: { label: "Abgeschlossen", farbe: "var(--color-st-abgeschlossen)", aktiv: true },
  ausgeschlossen: { label: "Ausgeschlossen (1 WE)", farbe: "var(--color-st-neutral)", aktiv: false },
  gesperrt: { label: "Gesperrt", farbe: "var(--color-st-neutral)", aktiv: false },
  kontakt_ungueltig: { label: "Kontakt ungültig", farbe: "var(--color-st-kritisch)", aktiv: false },
  abgelehnt: { label: "Abgelehnt", farbe: "var(--color-st-kritisch)", aktiv: false },
};

export const AKTIVE_STATUS = Object.entries(STATUS).filter(([, v]) => v.aktiv).map(([k]) => k);

export const BUCHUNG: Record<string, { label: string; farbe: string }> = {
  vorgeschlagen: { label: "Vorgeschlagen", farbe: "var(--color-st-klaerung)" },
  bestaetigt: { label: "Bestätigt", farbe: "var(--color-st-angefragt)" },
  erledigt: { label: "Erledigt", farbe: "var(--color-st-installation)" },
  abgesagt: { label: "Abgesagt", farbe: "var(--color-st-kritisch)" },
  konflikt: { label: "Konflikt", farbe: "var(--color-st-kritisch)" },
};

// Postausgang: until Microsoft 365 is connected, "simuliert" is the final state of a sent mail.
export const MAILSTATUS: Record<string, { label: string; farbe: string }> = {
  wartet: { label: "Wartet", farbe: "var(--color-st-klaerung)" },
  zurueckgestellt: { label: "Zurückgestellt", farbe: "var(--color-st-klaerung)" },
  simuliert: { label: "Versand simuliert", farbe: "var(--color-st-angefragt)" },
  sendet: { label: "Wird gesendet", farbe: "var(--color-st-angefragt)" },
  unbestaetigt: { label: "Versand unbestätigt", farbe: "var(--color-st-klaerung)" },
  gesendet: { label: "Gesendet", farbe: "var(--color-st-installation)" },
  ueberholt: { label: "Überholt", farbe: "var(--color-st-neutral)" },
  blockiert: { label: "Blockiert", farbe: "var(--color-st-kritisch)" },
};

export const MAILART: Record<string, string> = {
  erkundung_anfrage: "Anfrage Erkundung", erkundung_erinnerung_1: "1. Erinnerung", erkundung_erinnerung_2: "2. Erinnerung",
  erkundung_ersatz: "Neuer Vorschlag", erkundung_zweite_runde: "Zweite Runde", erkundung_bestaetigung: "Bestätigung",
  erkundung_storno: "Absage", tageslink: "Tageslink an Erkunder", erstanschreiben: "Anfrage Installation",
  erinnerung_1: "1. Erinnerung Installation", erinnerung_2: "2. Erinnerung Installation", ersatz: "Ersatztermin Installation",
  bestaetigung: "Bestätigung Installation", storno: "Absage Installation",
  erkunder_abendmail: "Abendmail an Erkunder", link_umzug: "Neuer Link (Umstellung)",
  support_meldung: "Support-Meldung", support_antwort: "Support-Antwort", anruf_meldung: "Neue Anrufe (intern)", tageslink_aenderung: "Tageslink: Änderung",
};

export const KLAERGRUND: Record<string, string> = {
  antwort_lesen: "Antwort lesen", sammelantwort_zuordnen: "Sammelantwort zuordnen", rueckruf: "Rückruf erbeten",
  kalender_abgelehnt: "Kalendereinladung abgelehnt", absage_nachfass: "Nach Absage neuen Termin klären",
  erkundung_kein_zugang: "Kein Zugang bei der Erkundung", anrufen: "Anrufen – keine Antwort", doppelbuchung: "Doppelbuchung",
  erkunder_abwesend: "Erkunder abwesend", feiertag: "Termin am Feiertag", kein_mailkontakt: "Keine Mail-Adresse", sonstiges: "Sonstiges",
};

export const EIGENTUEMER: Record<string, string> = {
  privat: "Privat", weg: "WEG", hausverwaltung: "Hausverwaltung", unternehmen: "Unternehmen", unbekannt: "Unbekannt",
};

/** Where each phase stands, for the object panel (audit 06 #30). */
export const PHASE_ERKUNDUNG: Record<string, string> = {
  offen: "Noch offen", in_terminierung: "In Terminierung", terminiert: "Termin steht", erkundet: "Erkundet", nicht_noetig: "Nicht nötig",
};
export const PHASE_INSTALLATION: Record<string, string> = {
  gesperrt: "Wartet auf die Erkundung", offen: "Freigegeben, noch kein Termin", in_terminierung: "In Terminierung",
  terminiert: "Termin steht", erledigt: "Installiert", zugang_gescheitert: "Kein Zugang",
};
export const LEITUNGSWEG: Record<string, string> = {
  schacht: "Schacht", wohnungssteiger: "Steiger durch Wohnungen", treppenhaus: "Treppenhaus / Metallkanal",
  fassade: "Fassade", leerrohr: "Leerrohr", sonstiges: "Sonstiges",
};

export const EREIGNIS: Record<string, string> = {
  buchung_bestaetigt: "Termin bestätigt", erkundung_erfasst: "Erkundung erfasst", inbound_reply: "Antwort erhalten",
  erkundung_angefragt: "Erkundung angefragt", buchung_umgebucht: "Termin umgebucht", klaerfall_freigegeben: "Klärfall entschieden",
};

export const VERLAUF: Record<string, string> = {
  ...EREIGNIS,
  installation_freigegeben: "Installation freigegeben", installation_angefragt: "Installationstermin angefragt",
  installation_bestaetigt: "Installationstermin bestätigt", installation_umgebucht: "Installationstermin umgebucht",
  installation_storniert: "Installationstermin abgesagt", installation_erledigt: "Installation erledigt",
  installation_kein_zugang: "Kein Zugang bei der Installation", aushang_abgehakt: "Aushang abgehakt", aushang_haken_entfernt: "Aushang-Haken entfernt", m365_rueckschreiben: "In Excel-Liste zurückgeschrieben", outbox_dispatch: "Mail versendet",
  erkundung_terminiert: "Erkundung terminiert", erkundung_laut_liste: "Laut Liste erkundet",
  erkundung_laut_liste_zurueck: "Erkundung wieder offen", listenabgleich: "Mit Liste abgeglichen",
  kontakt_sperre_gesetzt: "Kontakt gesperrt", kontakt_sperre_aufgehoben: "Kontaktsperre aufgehoben",
  inbound_bounce: "Mail kam zurück", inbound_reply_sammel: "Sammel-Antwort erhalten",
  anrufliste_kein_mailkontakt: "Auf Anrufliste (keine Mail)", erkundung_vorschlag_zurueckgeholt: "Vorschlag zurückgeholt",
  extern_feld_gesetzt: "Listenfeld gesetzt", liste_treffer_eingetragen: "In Liste eingetragen",
  liste_treffer_beauftragt: "Aus Liste beauftragt", agent_freigabe_freigegeben: "Vorschlag freigegeben",
  erkundung_storniert: "Termin abgesagt", erkundung_kein_zugang: "Kein Zugang", erkundung_nicht_noetig: "Ohne Erkundung freigegeben",
  erkundung_wieder_noetig: "Erkundung wieder nötig", tour_rueckruf: "Rückruf erbeten", erinnerung_eingereiht: "Erinnerung eingereiht",
  leiter_am_limit: "Keine Antwort – auf die Anrufliste", kontakt_adresse_geaendert: "Mail-Adresse geändert",
};
export const tagKurz = (iso: string) => new Date(iso).toLocaleDateString("de-DE", { weekday: "short", day: "numeric", month: "short", timeZone: "Europe/Berlin" });
export const tagVoll = (iso: string) => new Date(iso).toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "Europe/Berlin" });

const zahl = new Intl.NumberFormat("de-DE");
export const n = (x: number) => zahl.format(x);
/** „1 Mail“, „3 Mails“. */
export const anz = (x: number, eins: string, viele: string) => `${zahl.format(x)} ${x === 1 ? eins : viele}`;
export const datum = (iso: string) => new Date(iso).toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" });
export const uhr = (iso: string) => new Date(iso).toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Berlin" });
export const tagLang = (d: Date) => d.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" });
export function relativ(iso: string): string {
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (min < 1) return "gerade eben";
  if (min < 60) return `vor ${min} Min.`;
  const h = Math.round(min / 60);
  if (h < 24) return `vor ${h} Std.`;
  return datum(iso);
}
export function isoTag(d: Date): string {
  const z = (x: number) => String(x).padStart(2, "0");
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
}

/** What taking time away does, in one sentence with correct singular/plural. */
export const folgenSatz = (v: number, b: number) =>
  `${anz(v, "offener Vorschlag bekommt", "offene Vorschläge bekommen")} einen neuen Termin; ${anz(b, "bestätigter Termin kommt", "bestätigte Termine kommen")} als Klärfall zum Umbuchen.`;
export const folgenKurz = (v: number, b: number) => `${anz(v, "neuer Vorschlag", "neue Vorschläge")}, ${anz(b, "Termin", "Termine")} als Klärfall.`;
