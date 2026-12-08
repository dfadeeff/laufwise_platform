# Parität 05 – Einstellungen, Kommunikation, Vorlagen, Konto & Sicherheit, öffentliche Seiten

Bereich: Konfiguration (Einstellungen mit allen Reitern außer den fachlichen Details von Terminarten/Erkunder/Aufwand), Absender & Logos, Automatik & Mail-Leiter, Vorlagen (alle 13 Mailtexte), Microsoft-365-Verbindung & Assistenten-Konto, Support, Anmeldung/2FA/Sitzungen/Geräte, Kontaktsperrliste, öffentliche Buchungsseite für Eigentümer, öffentlicher Erkunder-Tageslink.

Quellen im Archiv (nur lesend genutzt): `screenshots/desktop_17…25*`, `mobil_17…25*`, Bundle-Module `EinstellungenBereich`, `einstellungen`, `CockpitApp` (Einstellungsformular), `VorlagenBereich`, `vorlagen`, `Verbindung`, `verbindung`, `AssistentenKonto`, `m365`, `Support`, `support-mock`, `AnmeldungZweitfaktor`, `ProfilZweitfaktor`, `auth-zweitfaktor`, `ListenFragen` (Sperrliste), `Erkunder`/`erkundung` (Tageslinks), `Terminarten`/`terminarten`, `Playbook` (Dauerlauf/Stopp), `Objektansicht` (Sammelmail), `index` (API-Client, Feldabbildungen, Platzhalter-Engine, Routen); Dumps `api_v1_einstellungen*.json`, `api_v1_vorlagen.json`, `api_v1_verbindung.json`, `api_v1_m365_konto.json`, `api_v1_me*.json`, `api_v1_support_meldungen.json`, `api_v1_vorgang_laeufe.json`, `api_v1_terminarten.json`, `api_v1_kontakt-sperrliste.json`, `daten/projekte/*/…auftritt.json`, `…vorlagen_projekt_id=….json`; `daten/merged/protokoll_alle.json` (Ereignisse) und `objekte_details.json` (Postausgang, zitierte gerenderte Mails); `kundenanforderungen/*.pdf`.

Konventionen: Platzhalter für Personen-/Kontaktdaten: `<Ansprechpartner TLI>`, `<Telefon TLI>`, `<E-Mail Ansprechpartner>`, `<Terminpostfach>`, `<Assistenten-Konto>`, `<Eigentümer>`, `<Straße 1>`, `<PLZ Ort>`, `<Tenant-GUID>`, `<App-Client-ID>`, `<SharePoint-Host>`, `<Buchungsdomain>`, `<Cockpit-Domain>`. Firmennamen (TLI-Technik GmbH, Boxler GmbH, RheinFibre GmbH, OXG Glasfaser GmbH) sind keine Personendaten und bleiben stehen, weil sie Teil der Mailtexte sind. Regeln sind mit **R-Nummern** durchnummeriert, Fehler mit **F-Nummern**.

---

## 1. Übersicht der Screens

| # | Screen / Sicht | Route (Hash) | Modul | Daten | Rolle |
|---|---|---|---|---|---|
| S1 | Einstellungen-Rahmen: Reiterleiste + „Einrichten“-Checkliste | `#einstellungen`, `#absender`, `#automatik`, `#terminarten`, `#erkunder`, `#aufwand`, `#vorlagen`, `#verbindung` | EinstellungenBereich | echt | alle sehen, Admin ändert |
| S2 | Reiter **Absender**, Mandantenebene (Projektwähler = „alle“) | `#absender` | CockpitApp (Teil `absender`) + Logo-Karte | echt | Admin |
| S3 | Reiter **Absender**, Projektebene („Absender für <Projekt>“) + ggf. Tourtage-Schalter | `#absender` bei gewähltem Projekt | EinstellungenBereich (Projektauftritt) | echt | Admin |
| S4 | Reiter **Automatik**: „KI und Automatik“ + „Neue Anrufe per E-Mail“ | `#automatik` | EinstellungenBereich | echt | Admin |
| S5 | Reiter **Termine & Trupps** (desktop_18) | `#einstellungen` | CockpitApp (Teil `termine`) | echt | Admin |
| S6 | Reiter **Terminarten** – nur die Mail-Leiter-Felder (Rest: Bereich Terminarten) | `#terminarten` | Terminarten | echt | Admin |
| S7 | Reiter **Vorlagen** inkl. Vorschau, Bearbeiten, Freigabe | `#vorlagen` | VorlagenBereich | echt | Admin |
| S8 | Reiter **Microsoft 365**: Verbindung (3 Schritte) + Assistenten-Konto | `#verbindung` | Verbindung, AssistentenKonto | echt (Mock nur ohne API) | nur Admin |
| S9 | **Support** (desktop_17) | `#support` | Support | echt (Mock nur ohne API) | alle melden, Admin antwortet |
| S10 | **Anmeldung** (E-Mail + Passwort) | vor App | index (Login) | echt | – |
| S11 | **Code eingeben** (2. Faktor) | vor App | AnmeldungZweitfaktor | echt | – |
| S12 | **Profilmenü** „Angemeldet als …“ mit Dialogen Sitzungen / Überall abmelden | Kopfzeile | index | echt | alle |
| S13 | Dialog **Gemerkte Geräte** | Profilmenü | ProfilZweitfaktor | echt | alle (nur bei 2FA-Pflicht) |
| S14 | Dialog **Mobilnummer** | Profilmenü | ProfilZweitfaktor | echt | alle (nur bei 2FA-Pflicht + SMS) |
| S15 | Hinweis **Sitzungsablauf** („Angemeldet bleiben“) | Kopfzeile | index | echt | alle |
| S16 | Karte **Anmeldung** auf „Heute“ (2FA-Pflicht wirkt nicht) | `#heute` | HeuteUmbau | echt | Admin |
| S17 | **Kontaktsperrliste** (Auswahl im Assistenten-Panel „Fragen zu Listen“) | Assistent-Seitenleiste | ListenFragen | echt | alle (Freigabe-Karte) |
| S18 | Abschnitt **Tageslinks** (Verwaltung im Reiter Erkunder) | `#erkunder` | Erkunder | echt | Admin |
| S19 | **Öffentliche Buchungsseite** für Eigentümer | `https://<Buchungsdomain>/booking/<token>` | nicht im Archiv | erschlossen | öffentlich (Token) |
| S20 | **Öffentliche Erkunder-Tagesseite** (Tageslink) | Link aus Vorabendmail | nicht im Archiv | erschlossen | öffentlich (Token) |

Mock-Module in diesem Bereich: `support-mock`, `m365-mock`, Zweitfaktor-Mock in `auth-zweitfaktor` (fester Code `123456`, Demo-Zugang `operator@example.invalid`), `erkunder-mock`, `terminarten-mock`. Alle werden **nur** in der Demo-Ansicht ohne API geladen. Die archivierten Screens liefen gegen die echte API; das belegen die Dumps mit echten Daten.

---

## 2. Screens im Detail

### S1 Einstellungen-Rahmen

**Zweck:** Ein Ort für alle Mandanten-Einstellungen mit Reitern und einer Checkliste für die Einrichtung.

**Layout:** Titel „Einstellungen“. Darunter bei Nicht-Admins ein Info-Banner „Ändern kann die Verwaltung.“. Danach die Einrichten-Checkliste (oder eine Zeile „Alles eingerichtet.“ mit Häkchen). Darunter die Reiterleiste in dieser Reihenfolge: **Absender · Automatik · Termine & Trupps · Terminarten · Erkunder · Aufwand · Vorlagen · Microsoft 365**. Es gibt einen Hilfe-Knopf mit der Frage „Was muss ich hier einmal einrichten?“. Er öffnet den Assistenten mit genau dieser Frage.

**Sichtbarkeit der Reiter** (R1): Terminarten, Erkunder und Aufwand erscheinen nur bei Betriebsschalter `oberflaeche_neu = true`. Alle anderen Reiter sind immer sichtbar. Der Hash bestimmt den Reiter. `#einstellungen` ist der Reiter „Termine & Trupps“, ein unbekannter Hash fällt auf „termine“ zurück.

**Einrichten-Checkliste** (R2): Quelle ist `GET /api/v1/heute` → `fehlende_angaben[] {code, satz, ziel}`. Es gibt 4 feste Zeilen und eine 5. Zeile für die Automatik:

| Zeile | ziel | Reiter | Text erledigt | Knopf offen / erledigt |
|---|---|---|---|---|
| 1 | verbindung | Microsoft 365 | „Microsoft 365 verbunden“ | „Verbinden“ / „Ansehen“ |
| 2 | absender | Absender | „Kontaktperson benannt“ | „Eintragen“ / „Ansehen“ |
| 3 | einstellungen | Termine & Trupps | „Trupp-Tage für die nächsten vier Wochen geplant“ | „Eintragen“ / „Ansehen“ |
| 4 (vor Vorlagen eingeschoben) | – | Automatik | „Automatik an“ / „Automatik aus“ (an, wenn einer der 3 Automatik-Schalter an ist) | „Einstellen“ (zählt immer als erledigt) |
| 5 | vorlagen | Vorlagen | „Alle Vorlagen freigegeben“ | „Freigeben“ / „Ansehen“ |

Ist eine Zeile offen, steht dort statt des Erledigt-Textes der `satz` aus dem Server. Ein Badge zeigt „noch N offen“ (Bernstein). Sind 0 Zeilen offen, erscheint nur „Alles eingerichtet.“. Hinweise mit anderen `ziel`-Werten (`import`, `playbook`) zeigt die Checkliste **nicht** (siehe F1).

**Mobil:** Die Reiter brechen als umlaufende Zeile um. Statt der Seitenleiste gibt es eine Kopfzeile mit Projekt, „Suchen“, „Hilfe“, „Assistent“ und „Angemeldet als …“. Inhalte stehen einspaltig untereinander (alle `sm:grid-cols-*` werden einspaltig). Die Speicherleiste von „Termine & Trupps“ klebt mobil unten am Bildschirm (`sticky bottom-0`), auf dem Desktop steht sie statisch.

---

### S2 Absender – Mandantenebene

Wird gezeigt, wenn im Projektwähler kein einzelnes Projekt gewählt ist. Gespeichert wird über das gemeinsame Einstellungsobjekt (`PUT /api/v1/einstellungen`) mit Knopf **„Absender speichern“**.

**Karte „Absender“** – Hilfetext: „Das steht in jeder Mail und auf dem Info-Blatt.“

| Feld (Label) | Schlüssel | Typ | Platzhaltertext | Validierung | aktueller Wert |
|---|---|---|---|---|---|
| Absendername | `absender.absendername` | Text | „Name des Postfachs“ | – | „TLI Technik Terminierung“ |
| Ansprechpartner | `absender.kontakt_name` | Text | – | R3 | `<Ansprechpartner TLI>` |
| Telefon | `absender.kontakt_telefon` | Text | – | R3, R4 | `<Telefon TLI>` |
| E-Mail (freiwillig) | `absender.kontakt_email` | Text | – | R5 | `<E-Mail Ansprechpartner>` |
| Impressum | `absender.impressum` | Text (einzeilig) | – | – | leer |
| Datenschutz | `absender.datenschutz` | Text (einzeilig) | – | – | leer |
| Hinweis unter der Mail | `absender.kennzeichnung` | Text | „Kein Hinweis“ | – | „Falls Mobil nicht erreichbar bitte per WhatsApp kontaktieren.“ |

**Karte „Aushang“** – Hilfetext: „Das steht auf dem Aushang im Treppenhaus, zusammen mit dem Ansprechpartner von oben.“

| Feld | Schlüssel | Platzhaltertext | aktuell |
|---|---|---|---|
| Im Auftrag von | `absender.auftraggeber` | „z. B. OXG / Vodafone“ | leer |
| Ausführende Firma | `absender.ausfuehrende_firma` | „z. B. TLI Technik GmbH“ | leer |
| Erreichbar | `absender.erreichbarkeit` | „z. B. Montag bis Freitag, 10:00–15:00 Uhr“ | leer |

**Karte „Aushang nach Eigentümer“** (nur bei Betriebsschalter `aushang_nach_eigentuemer`, aktuell **aus**). Text: „Private Eigentümer bekommen den Aushang als PDF mit der Bestätigung. Bei Unternehmen und Hausverwaltungen hängen Sie ihn selbst aus (Objekte › Aushang). Im Zweifel lieber PDF: ein doppelter Aushang schadet weniger als ein fehlender.“
- Auswahl „Eigentümergemeinschaft (WEG)“ → `dokumente.aushang_weg_weg` ∈ {`pdf` = „PDF an der Bestätigung“, `liste` = „Selbst aushängen (Aushang-Liste)“}, aktuell `pdf`.
- Auswahl „Eigentümer unbekannt“ → `dokumente.aushang_weg_unbekannt`, gleiche Optionen, aktuell `pdf`.
- Zahl „Unternehmen ab (Wohneinheiten)“ → `eigentuemer.unternehmen_ab_we`, 0–999, Standard 13, aktuell 13. Hinweis: „Gilt nur, wenn weder Objektliste noch Erkundung den Eigentümer nennen. 0 schaltet die Regel ab.“ (R6: Ist der Eigentümertyp unbekannt und hat das Objekt mindestens so viele WE, gilt es als Unternehmen und bekommt keinen PDF-Aushang.)

**Karte „Logos auf Aushang und E-Mail“** (eigene Endpunkte, speichert sofort, nicht über „Absender speichern“). Hilfetext: „PNG oder SVG, höchstens 500 kB. Ohne Logo bleibt die Stelle leer. Im Kopf der E-Mails erscheint ein Logo nur als PNG bis 300 kB — ein SVG steht nur auf dem Aushang.“
- Zwei Kacheln: „Logo links (Netzbetreiber)“ und „Logo rechts (Firma)“. Jede Kachel zeigt eine Vorschau oder „Kein Logo“.
- Knöpfe: „Hochladen“ (ohne Logo) bzw. „Ersetzen“, dazu „Entfernen“ (nur wenn ein Logo da ist). Während des Uploads steht „Lädt …“.
- Clientprüfung (R7): MIME `image/png` oder `image/svg+xml`. Fehlt der Typ, entscheidet die Endung `.png`/`.svg`. Meldungen: „Bitte ein PNG oder SVG wählen.“, „Das Logo ist größer als 500 kB.“, „Die Datei ist leer.“
- R8: Im Mailkopf erscheinen nur PNG ≤ 300 kB. SVG oder ein größeres PNG erscheint nur auf Aushang und Info-Blatt.
- Aktuell: links PNG mit 7,3 kB, rechts PNG mit 65,6 kB (`daten/logos/*.png`).

**Validierung des Absenders** (clientseitig in `pruefeEinstellungen`, blockiert Speichern):
- R3: Ist ein Ansprechpartner eingetragen, ist auch ein Telefon Pflicht („Absender: Bitte auch eine Telefonnummer eintragen.“). Sind Telefon oder E-Mail eingetragen, ist auch ein Name Pflicht („Absender: Bitte auch den Namen der Kontaktperson eintragen.“).
- R4: Das Telefon besteht nur aus Ziffern, Leerzeichen und `+ - / ( ) .` mit mindestens 5 Ziffern („Absender: Die Telefonnummer enthält Zeichen, die keine Nummer hat.“ – Grammatikfehler im Original).
- R5: Die E-Mail muss „@“ enthalten und darf keine Leerzeichen und keine `, ; < > "` enthalten („Absender: Die E-Mail-Adresse ist ungültig.“).
- R9: Absender und „Termine & Trupps“ teilen **ein** Speicherobjekt. Fehler im jeweils anderen Reiter blockieren das Speichern mit „Speichern geht erst, wenn Termine & Trupps stimmen.“ und einem Link „Termine & Trupps öffnen“ (bzw. umgekehrt „… wenn der Absender stimmt.“ mit „Absender öffnen“).

**Wie der Absender in Mails wirkt** (aus Vorlagen-Dump und gerenderten Mails):
- R10: Der Versand hängt an jede Mail Fußzeilen an (`appended_footer_lines`): (1) der Text aus „Hinweis unter der Mail“, (2) „Ihr Ansprechpartner: `<Name>`, Tel. `<Telefon>`, E-Mail `<E-Mail>`“. Eine Zeile, die schon wörtlich im Text steht, entfällt. Ohne Absenderdaten lautet die Standard-Fußzeile „Fragen? Antworten Sie einfach auf diese E-Mail.“
- R11: Im Kopf stehen beide Logos (`header_logos: ["links","rechts"]`). Gerendert erscheint das als „[Logo] [Logo]“.
- Impressum und Datenschutz erscheinen in keiner archivierten Mail (beide Felder sind leer).

**Mobil:** alle Felder einspaltig, die Logo-Kacheln untereinander.

---

### S3 Absender – Projektebene („Absender für <Projekt>“)

Erscheint, wenn im Projektwähler ein Projekt gewählt ist (Screenshot desktop_19: „Absender für Mittelmeiderich“). Hilfetext: „Für Dokumente sind PNG und SVG bis 500 kB möglich. In E-Mails erscheinen PNG-Logos bis 300 kB.“

**Felder** (zweispaltiges Raster, Reihenfolge wie im Screen): Firmenname (`ausfuehrende_firma`), Absendername (`absendername`), Telefon für Rückfragen (`kontakt_telefon`), Ansprechpartner (`kontakt_name`), Kontakt-E-Mail (`kontakt_email`), Auftraggeber (`auftraggeber`), Erreichbarkeit (`erreichbarkeit`), Hinweis unter der Mail (`kennzeichnung`), Impressum (`impressum`), Datenschutz (`datenschutz`), Linkes Logo (`logo_links`, Datei), Rechtes Logo (`logo_rechts`, Datei).

Je Feld gibt es:
- eine Herkunftszeile: „eigener Wert“ (`eigen`), „vom Hauptprojekt“ (`hauptprojekt`) oder „vom Mandanten“ (`mandant`);
- einen Knopf „Speichern“, nur aktiv bei Änderung bzw. wenn eine Datei gewählt ist;
- nur bei Herkunft `eigen` einen zweiten Knopf: „Wert des Hauptprojekts verwenden“ (wenn das Projekt einem Hauptprojekt folgt) bzw. „Mandantenwert verwenden“. Dieser sendet den Wert `null` und setzt damit auf Vererbung zurück.
- R12: Vererbung läuft Projekt → Hauptprojekt → Mandant. Alle 16 Projekte erben aktuell alles vom Mandanten (13 Projekte folgen einem von 2 Hauptprojekten).
- Logo-Upload auf Projektebene: Die Datei geht Base64-kodiert im JSON `{content_type, inhalt}`. Prüfung wie R7.
- Logo-URL: `GET /api/v1/einstellungen/logos/{links|rechts}?v=<sha256>&projekt_id=<id>`.

**Tourtage-Schalter** (nur für Admins und nur bei Projekten **ohne** Hauptprojekt). Überschrift „Tourtage eingeschaltet/ausgeschaltet“. Ist die Betriebsfreigabe nicht erteilt, steht dort „Die Betriebsfreigabe steht noch aus.“ Dazu kommen „N offene Vorschläge, M bestätigte Termine.“, ein Folgen-Satz vom Server und der Knopf „Tourtage ausschalten/einschalten“.

**Aktionen → API:**
- Laden: `GET /api/v1/projekte/{id}/auftritt` → `{name, projekt_id, haupt_id, version, werte{<schluessel>: {wert, herkunft}}}`. Logos werden als `{sha256, updated_at, content_type}` geliefert.
- Speichern: `PUT /api/v1/projekte/{id}/auftritt` `{expected_version, schluessel, wert}`. `wert` ist ein String, `null` (zurücksetzen) oder `{content_type, inhalt}` (Logo).
- Tourtage: `GET /api/v1/projekte/{id}/tourtage` → `{projekt_id, aktiv, betriebsfreigabe, vorschlaege, termine, folgen, version}`. Umschalten mit `PUT` und `{aktiv, expected_version, vorschlaege, termine}`. Die Zahlen gehen als Erwartungswert mit; damit erkennt der Server veraltete Folgen-Angaben.

---

### S4 Automatik

#### 4a „KI und Automatik“ (`/api/v1/einstellungen/schalter`)

Liste von Kippschaltern (role=switch). Jedes Umschalten öffnet einen **Bestätigungsdialog**. Titel „<Kurzname> einschalten?/ausschalten?“, Text = Folgesatz, Knopf „Einschalten“/„Ausschalten“, dazu „Abbrechen“. Erfolg zeigt „Gespeichert.“. Bei Fehler steht „Die Schalter konnten nicht geladen oder gespeichert werden.“, danach wird neu geladen.

| Label | Schlüssel | Kurzname | Satz beim Einschalten | Satz beim Ausschalten | aktuell | verfügbar |
|---|---|---|---|---|---|---|
| KI liest Antworten und schlägt vor, was zu tun ist | `ki.antwortauswertung` | Antworten auswerten | „Die KI liest ab jetzt jede Antwort und schlägt vor, was zu tun ist. Entscheiden bleibt bei Ihnen.“ | „Die KI liest keine Antworten mehr. Klärfälle kommen ohne KI-Vorschlag.“ | an | ja |
| KI prüft jede Objektliste vor dem Import | `ki.importpruefung` | Importe prüfen | „Die KI prüft ab jetzt jede Objektliste, bevor sie eingelesen wird.“ | „Objektlisten werden ohne KI-Prüfung eingelesen.“ | an | ja |
| Assistent beantwortet Fragen im Cockpit | `ki.assistent` | Assistent | „Der Assistent beantwortet ab jetzt Fragen im Cockpit.“ | „Der Assistent antwortet nicht mehr.“ | an | ja |
| Erkunder abends an fehlende Ergebnisse erinnern | `automatik.erkunder_abendmail` | Abendmail an Erkunder | „Ab 18 Uhr erhält jeder Erkunder nach seinem letzten Termin eine Mail mit den Besuchen, für die noch ein Ergebnis fehlt.“ | „Die Abendmail zu fehlenden Ergebnissen entfällt.“ | an | – |
| Klare Zusagen selbst bestätigen | `automatik.eindeutige_zusagen` | Klare Zusagen bestätigen | „Ab jetzt bestätigt das System eindeutige Zusagen selbst und schickt die Bestätigungsmail – ohne Klärfall.“ | „Jede Zusage wird wieder ein Klärfall, den Sie bestätigen.“ | an | – |
| Angenommene Kalendereinladungen buchen | `automatik.kalenderzusagen` | Kalenderzusagen buchen | „Nimmt ein Kunde die Kalendereinladung an, ist der Termin ab jetzt gebucht – ohne Klärfall.“ | „Eine angenommene Kalendereinladung wird wieder ein Klärfall.“ | an (Standard **an**, wenn das Feld fehlt) | – |
| Vorschläge automatisch erneuern | Betriebsschalter `vorschlag_erneuern_automatisch` | – | nur Anzeige, **gesperrt**: „Ein- und ausschalten kann nur der Betrieb.“ | | an | |
| Listenabgleich | Betriebsschalter `listenabgleich` | – | nur Anzeige, gesperrt: „Der Betrieb schaltet den Abgleich verbundener Listen für diesen Mandanten ein.“ | | an | |

Hilfetext unter „Vorschläge automatisch erneuern“ (wörtlich): „Werktags um 20:00 bekommt jeder Eigentümer, dessen Terminvorschlag ohne Antwort verstrichen ist (auch am selben Tag), einen neuen Vorschlag per Mail; höchstens zweimal je Objekt, danach ist ein Mensch dran (Anrufliste oder Akte). Die Einstellung „Erneuerungen je Objekt“ legt die Zahl fest.“ (Widerspruch dazu: F4.)

Regeln:
- R13: „Klare Zusagen selbst bestätigen“ lässt sich nur einschalten, wenn „KI liest Antworten“ an ist. Der Schalter ist sonst gesperrt; der Assistent meldet „Klare Zusagen brauchen „Antworten auswerten".“ Umgekehrt verhindert nichts, dass man die Antwortauswertung ausschaltet, während Zusagen an ist (F5).
- R14: Sind `verfuegbar.<ki>` = false, steht unter dem KI-Schalter „Im Betrieb nicht eingerichtet.“. Der Schalter bleibt schaltbar, wirkt aber erst nach Einrichtung durch den Betrieb.
- R15: Speichern sendet immer alle 6 Werte (`PUT {expected_version, ki{3}, automatik{3}}`). Jede Änderung schreibt ein Protokoll-Ereignis `schalter_gespeichert` mit vorher/nachher je Schalter.
- R16: Der Assistent kann diese Schalter ändern (Aktion `automatik_schalten`, Knopf „Ja, umschalten“, Wirkung „Gilt ab sofort. Lässt sich in den Einstellungen zurückschalten.“), ebenso numerische Einstellungen (Aktion `einstellung_setzen`, Stufe „direkt“) für `anruf_vorlauf_tage` und die drei WE-Regel-Werte (F17).

#### 4b „Neue Anrufe per E-Mail“ (`/api/v1/einstellungen/anruf-meldung`)

Hilfetext: „Angehakte Konten bekommen neue Fälle der Anrufliste gesammelt per E-Mail – höchstens alle {intervall_minuten} Minuten, Mo–Fr {ab_stunde}–{bis_stunde} Uhr.“ (aktuell 30 Minuten, 7–18 Uhr).
- Checkbox-Liste aller aktiven Konten (Name + E-Mail). Aktuell 4 Konten, darunter das Bot-Konto. Angehakt ist 1 Konto.
- Knopf „Auswahl speichern“ ist nur aktiv, wenn sich die Auswahl geändert hat und höchstens `max_empfaenger` (20) Konten angehakt sind. Sonst erscheint „Höchstens 20 Konten.“
- Meldungen: von 0 auf ≥1 Konto „Gespeichert. Gemeldet wird, was ab jetzt neu auf die Anrufliste kommt.“, von ≥1 auf 0 „Gespeichert. Niemand bekommt mehr eine E-Mail.“, sonst „Gespeichert.“. Bei Konflikt (409): „Die Auswahl wurde inzwischen geändert. Sie ist neu geladen; bitte prüfen und noch einmal speichern.“ Weitere Texte: „Es gibt kein aktives Konto.“, „Die Anruf-Meldung konnte nicht geladen werden.“, „Die Auswahl konnte nicht gespeichert werden.“
- R17: Es wird nur gemeldet, was **nach** `melden_ab` neu auf die Anrufliste kam (aktuell seit 28.10.2026). Ein Sammelversand je Empfänger höchstens alle 30 Minuten, nur Mo–Fr 7–18 Uhr. Protokoll: `anruf_meldung_gesendet {empfaenger_id, faelle, klaerfaelle, sammlung_id}`.
- API: `GET` → `{version, empfaenger[id], konten[{id,name,email}], melden_ab, intervall_minuten, ab_stunde, bis_stunde, max_empfaenger}`. `PUT` mit `{expected_version, empfaenger[]}`.

**Mobil:** identisch, einspaltig.

---

### S5 Termine & Trupps (desktop_18)

Ein Formular, ein Speicherknopf „Einstellungen speichern“ (im eingebetteten Modus links daneben „Gespeichert am <Datum, Uhrzeit>“, Tooltip „Version N“). Bei ungespeicherten Änderungen erscheint ein Bernstein-Badge „Ungespeicherte Änderungen“ und der Knopf wird primär. Ohne Admin-Recht ist der Knopf deaktiviert mit Tooltip/Text „Ändern kann die Verwaltung.“.

Abschnitte (Reihenfolge wie im Screen):

1. **Zeitfenster** – „Aus diesen Fenstern entstehen die Trupp-Tage.“ Liste mit Checkbox (aktiv) und „<Wochentag> HH:MM–HH:MM“. Neues Fenster: Wochentag (Select Montag … Sonntag, Standard Montag), Beginn und Ende (Text `HH:MM`, Standard 08:00/16:00), Knopf „Zeitfenster hinzufügen“. Leerzustand: „Noch keine Kapazitätsregeln — ohne Zeitfenster entsteht kein Trupp-Tag und es kann kein Termin angeboten werden. Legen Sie das erste an.“ mit Knopf „Montag bis Freitag 08:00–16:00 anlegen“. Es gibt **keinen Löschen-Knopf** für Fenster, nur Deaktivieren (F8).
2. **Trupps** – eingebettetes Modul (Trupp-Verwaltung). Hilfetext „Jeder Trupp arbeitet in den Zeitfenstern oben und hat im Kalender seine eigene Ansicht.“ Einträge „Trupp Standard 1/2 – Tage bis 30.06.2027“, Knöpfe „Entfernen“ und „Trupp hinzufügen“. Details im Bereich Trupps/Kapazität.
3. **WE-Regel** (nur wenn `kapazitaet_in_stunden` aus): Minimum WE je Trupp-Tag, Maximum WE je Trupp-Tag, Exklusiv ab WE. Hinweis: „Ab {n} WE belegt ein Objekt den ganzen Trupp-Tag allein.“
4. **Kapazität in Stunden** (sichtbar, wenn `kapazitaet_in_stunden` an ist oder `oberflaeche_neu` + Admin): Personen je Trupp, Stunden je Tag, Höchstens Objekte je Einsatztag. Text: „Ein Trupp schafft {P×S} Personenstunden am Tag, höchstens {n} Objekte je Einsatztag. Was nicht in einen Tag passt, bekommt die folgenden Werktage dazu.“ Ist der Betriebsschalter noch aus, folgt „ Das gilt ab der Umstellung auf Stunden.“ Darunter das Modul „Umstellung“ (KapazitaetStunden, Vorschau). Details im Bereich Kapazität.
5. **Frühester Termin** – „Frühester Termin in Werktagen“. Hinweis: „Heute zählt nicht mit. Erlaubt sind 0 bis 20.“
6. **Vorschläge erneuern** – „Erneuerungen je Objekt“. Hinweis: „Nach {einer Erneuerung | n Erneuerungen} ohne Antwort bekommt ein Objekt keinen neuen Vorschlag mehr; dann ist ein Mensch dran. {Werktags um 20:00 erneuert das System von selbst (Schalter unter Automatik). | Von selbst erneuert das System nicht, der Schalter unter Automatik ist aus.} Erlaubt sind 1 bis 10.“
7. **Listenabgleich** – „Bei einer Grenze von 0 wartet jede Änderung auf Freigabe.“ Felder: „Wartezeit in Minuten“, „Objekte ohne Freigabe (höchstens)“.
8. **Erstkontakt** – „Erstkontakt ab WE“. Hinweis bei >0: „Objekte mit weniger als {n} WE bekommen keine erste Mail und keinen Anruf und kommen nicht in den Terminplan. Was schon in Terminierung ist, läuft weiter.“ Bei 0: „Aus: die Zahl der WE hält keine erste Mail an.“ Danach „Erlaubt sind 0 bis 99; 0 schaltet die Regel aus.“
9. **Anrufliste** – „Unbestätigte Termine kommen so viele Tage vorher auf die Anrufliste.“ Feld „Anrufen ab … Tagen vor dem Termin“, „Erlaubt sind 1 bis 30 Tage.“
10. **Dokumente** – drei Checkboxen: „Info-Blatt an jede Bestätigung hängen“, „Aushang an jede Bestätigung hängen (auch nach Umbuchung)“, „Aushänge 10 Tage vorher in den SharePoint legen“.
11. **Wellen** (einklappbar, Badge mit Anzahl, aktuell 0) – Liste „<Bezeichnung>: von bis bis“ mit Knopf „<Bezeichnung> entfernen“. Neu: Bezeichnung, Von, Bis (Text `JJJJ-MM-TT`), Knopf „Welle hinzufügen“ (aktiv, sobald die Bezeichnung nicht leer ist).
12. **Sperrzeiten** (einklappbar, Anzahl 0) – Von, Bis, Grund. Knopf „Sperrzeit hinzufügen“ (aktiv, sobald der Grund nicht leer ist).
13. **Feiertage** (einklappbar, Anzahl 23) – Liste „<Datum> <Bezeichnung>“ mit „… entfernen“. Neu: Datum, Bezeichnung, Knopf „Feiertag hinzufügen“.
14. **Kapazität erzeugen** – „Macht aus den Regeln buchbare Termine. Die Vorschau schreibt nichts.“ Von/Bis (Standard heute bis heute + 56 Tage). Knöpfe „Vorschau“ (Trockenlauf) und „Kapazität erzeugen“ (nur Admin). Das Ergebnis steht in einem Info-Kasten: „{Vorschau|Lauf} von bis bis: **n** {Trupp-Tage würden entstehen|Trupp-Tage angelegt}, m Termine, k unverändert, j mit Buchung unberührt gelassen.“ Dazu ggf. „… freie Termine/Tage {würden|sind} abgeschaltet, weil es das Zeitfenster dafür nicht mehr gibt. Was einen Vorschlag oder Termin trägt, bleibt.“, die Erkunder-Zeile „Erkunder-Tage (n Erkunder): … angelegt, … Termine, … schon da.“, eine Aufschlüsselung je Welle und Warnungen.

**Nach dem Speichern** (Antwortfeld `wirkung`): Erfolgskasten „Gespeichert. Ab **{wirksam_ab}** erzeugen die neuen Regeln im Zeitraum {von} bis {bis} **n** Trupp-Tage, davon m neue.“ Gibt es bestehende Tage, die nicht mehr zur Regel passen: „n bereits erzeugte Trupp-Tage entsprechen der neuen Regel nicht mehr. Sie bleiben im Kalender. Änderungen wirken nach vorne. Feiertage und Sperrzeiten gelten sofort, darunter m mit bestätigter Buchung.“

**Folgenabschätzung** (R18): Ändern sich Feiertage oder Sperrzeiten im Entwurf, ruft der Client `POST /api/v1/einstellungen/tagfolgen {zeitraeume:[{von,bis}]}` auf (alle Feiertage als eintägige Zeiträume plus alle Sperrzeiten). Er zeigt „Die betroffenen Termine werden gezählt.“ und danach „Offene Vorschläge ersetzen: n. Bestätigte Termine umbuchen: m.“. Schlägt das fehl, erscheint „Die Folgen konnten nicht geladen werden.“ mit „Erneut laden“. **Speichern ist gesperrt, bis die Folgen geladen sind.**

**Warnungen:**
- Werden alle Feiertage entfernt: „Sie entfernen alle N Feiertage. Nach dem Speichern erzeugt die Planung auch an Feiertagen Trupp-Tage — auch an Weihnachten.“
- 409 `stale_rule`: „Die Einstellungen wurden inzwischen von jemand anderem geändert. Bitte neu laden und die Änderung erneut vornehmen — nichts wurde überschrieben.“
- Server-`hinweise[]` erscheinen als Warnliste.
- Fehlerliste aus `pruefeEinstellungen` (siehe 3.1). Zahlenfelder zeigen bei Fehler „Bitte eine ganze Zahl eingeben.“ bzw. „Erlaubt sind {min} bis {max}.“

---

### S6 Terminarten – Mail-Leiter-Felder (nur soweit sie die Kommunikation steuern)

Je Terminart (Installation, Erkundung) gibt es diese Felder, jeweils mit Einheitenwahl Minuten/Stunden/Tage. Leer bedeutet Standard aus dem Betrieb, angezeigt als „Standard aus dem Betrieb: …“ bzw. „Eigener Wert. Leer lassen für den Standard (…).“ Gespeichert wird als ISO-8601-Dauer.

| Feld | Schlüssel | Installation wirksam | Erkundung wirksam | Standard |
|---|---|---|---|---|
| Dauer eines Termins („Minuten, mit Fahrt“) | `termin_dauer_minuten` | – | **30** (Mandant) | 60 |
| Erste Erinnerung nach dem Start | `erste_stufe_in` | PT15M (Umgebung) | PT15M (Umgebung) | PT15M |
| Abstand zwischen den Erinnerungen | `stufen_abstand` | P3D (Umgebung) | **P2D** (Mandant) | P3D |
| Gültigkeit des Buchungslinks | `link_gueltigkeit` | P30D | P30D | P30D |
| Antwortfrist für Vorschläge (nur Erkundung) | `antwortfrist` | PT0S | **P4D** (Mandant) | PT0S (aus) |

Hilfetext zur Antwortfrist: „So lange bleibt ein vorgeschlagener Termin für den Eigentümer reserviert und bestätigbar. Vorschläge liegen entsprechend später. 0 schaltet es aus.“ Der Rest des Reiters (Erkundung ein/aus, Bereitschaft) gehört zum Bereich Terminarten. Hinweis: `erkundung_bereit.vorlagen_noetig = 5`, im Vorlagen-Reiter steht aber „7 von 7 freigegeben“ (F12).

---

### S7 Vorlagen (desktop_24)

**Zweck:** Alle Mailtexte an Eigentümer pflegen, vorab ansehen und freigeben. Ohne Freigabe geht keine Mail hinaus.

**Layout:** Titel „Vorlagen“, Untertitel „Ohne Freigabe verlässt keine E-Mail den Postausgang. Jede Änderung an einer Vorlage hebt die Freigabe auf.“ Bei `oberflaeche_neu` und vorhandenen Erkundungsvorlagen gibt es zwei Gruppen: **Installation** (offen) und **Erkundung**. Die Erkundung ist als Klappbereich eingeklappt, mit der Zeile „Erst nötig, wenn die Erkundung eingeschaltet ist. {f} von {n} freigegeben.“ Sonst steht nur die Installationsliste da.

Reihenfolge der Karten (Server-Reihenfolge, Installation): Terminbestätigung, Erinnerung 1, Erinnerung 2, Ersatzvorschlag, Erstanschreiben, Stornierung. Erkundung: Anfrage, Terminbestätigung, Erinnerung 1, Erinnerung 2, Ersatzvorschlag, Stornierung, Zweite Einladung.

**Karte je Vorlage:**
- Titel (Label, siehe 3.4) und Badge „Freigegeben“ (grün) bzw. „Nicht freigegeben – nicht versendbar“ (Bernstein).
- Herkunft „vom Mandanten“ / „vom Hauptprojekt“ / „eigener Wert“. Bei „eigener Wert“ (Admin) gibt es den Knopf „Geerbte Vorlage verwenden“ (`PUT /vorlagen/{id} {expected_version, zuruecksetzen:true}`).
- „Geändert <Datum, Uhrzeit>“ (Tooltip „Version N“).
- „Betreff:“ mit dem Betreff, Platzhalter mit Beispielwerten gefüllt (z. B. „Ihr Termin am Montag, 07.09.2026, ab 09:00 Uhr ist bestätigt“).
- Knöpfe: „Vorschau“ (Umschalter), „Bearbeiten“, „Standardtext übernehmen“. Letzterer erscheint nur, wenn ein Standard existiert und vom aktuellen Text abweicht; er lädt den Standard in den Editor und öffnet die Vorschau.
- Info-Kasten mit dem Kalender-Satz der Vorlage (ICS-Verhalten, siehe 3.4).
- Freigabe: „Freigabe zurückziehen“ (Umriss) oder „Vorlage freigeben“ (primär). Ohne Admin-Recht sind beide gesperrt, mit dem Text „Ändern kann die Verwaltung.“

**Editor** (nach „Bearbeiten“): Feld „Betreff“, Textfeld „Text“ (8 Zeilen). Darunter der Katalog „Erlaubte Platzhalter“: je Platzhalter `{{name}}`, Bedeutung und „Beispiel: …“, bei Status `offen` das Badge „noch nicht ersetzt“. Danach die Gestaltungsregeln (wörtlich): „Gestaltung ohne HTML: Steht {{terminvorschlag}} oder {{termin}} allein in einer Zeile, erscheint der Termin groß in einem Kasten; ein Absatz, der mit „# “ beginnt, wird zur Überschrift, mit „## “ zur kleinen Kopfzeile darüber; alles nach einer Grußformel wie „Mit freundlichen Grüßen“ wird zur Signatur.“ Knöpfe „Änderung speichern“ (zeigt beim Speichern „Wird gespeichert …“) und „Verwerfen“.

**Prüfungen im Editor** (blockierend = Speichern gesperrt):
- R19 (blockierend): Unbekannte Platzhalter oder unvollständige `{{…}}`-Klammern. Titel „Unbekannte Platzhalter“, Text „{{x}}, … — nur die oben gelisteten Platzhalter sind erlaubt. Speichern ist gesperrt, damit das nicht beim Kunden auffällt.“
- R20 (blockierend): „Betreff und Text dürfen nicht leer sein.“
- R21 (blockierend): `{{terminvorschlag}}`/`{{bestaetigungslink}}` im Betreff: „Der Terminvorschlag gehört in den Text, nicht in den Betreff.“ Im Text einer Vorlage, die kein Anschreiben, keine Erinnerung und kein Ersatz ist: „Den Terminvorschlag gibt es nur im Erstanschreiben und in den Erinnerungen.“ Erlaubte Arten: `erstanschreiben`, `erinnerung_1`, `erinnerung_2`, `ersatz`, `erkundung_anfrage`, `erkundung_erinnerung_1`, `erkundung_erinnerung_2`, `erkundung_ersatz`.
- R22 (blockierend): `{{objektliste}}` im Betreff: „Die Objektliste gehört in den Text, nicht in den Betreff.“ Im Text nur bei Anschreiben und Erinnerungen (also die Liste aus R21 ohne beide Ersatz-Arten), sonst „Die Objektliste gibt es nur im Erstanschreiben und in den Erinnerungen.“
- R23 (Warnung): Eine Vorlage aus der Liste in R21 ohne `{{kontaktname}}` führt zu „Diese Vorlage spricht niemanden persönlich an. Für eine Anrede mit Namen {{kontaktname}} verwenden — {{anrede}} ist nur die allgemeine Floskel. Speichern bleibt möglich; der Wortlaut ist Ihre Entscheidung.“
- R24 (Warnung): Platzhalter mit Status `offen`: „{{x}} wird beim Versand noch nicht aufgelöst. Die Vorschau zeigt Beispielwerte; eine Mail mit diesen Platzhaltern wird derzeit gar nicht erst verschickt.“
- R25 (Warnung bei Änderung): „Speichern hebt die Freigabe auf. Die Vorlage ist danach nicht versendbar, bis jemand den neuen Text gelesen und erneut freigegeben hat; bereits eingereihte Mails dieser Vorlage werden nicht mehr versendet.“
- R26 (Konflikt 409, `stale_template`/`veraltet`): „Ihr Entwurf steht noch — nichts davon ist verloren. „Neu laden" holt den fremden Stand; Ihre Felder behalten dabei Ihren Text. Vergleichen Sie vor dem Speichern — sonst überschreiben Sie die fremde Änderung.“ Nach dem Neuladen: „Der fremde Stand ist geladen (Version N). Ihre Felder zeigen weiter Ihren Text — beim Speichern überschreiben Sie damit die fremde Änderung. Die Betreffzeile oben zeigt den fremden Betreff; den fremden Text zeigt dieser Schirm noch nicht.“ (F14)

**Vorschau** (Umschalter): „Vorschau mit Beispieldaten (synthetisch) — Platzhalter sind ausgefüllt.“ Optionen:
- Checkbox „Ansprechpartner ist eine Firma“: `{{kontaktname}}` wird zu „Ahornweg Hausverwaltung GmbH“ statt eines Personennamens.
- Checkbox „Kein Termin frei“ (nur wenn die Vorlage `{{terminvorschlag}}`/`{{bestaetigungslink}}` enthält): simuliert den Ersatzabsatz (R28).
- Kopfzeile „Von: Terminierung (Absenderpostfach des Mandanten) · An: Ansprechpartner des Objekts“, der Betreff, ggf. „Logos des Mandanten stehen im Kopf der Mail.“, dann die Bausteine (Absatz, Überschrift, Kopfzeile, Terminbox mit der Beschriftung „Unser Terminvorschlag für Ihr Objekt“ bzw. „Ihr Termin“, Signatur mit fetter erster Zeile und grauen Zeilen ab der dritten). Am Ende die Fußzeilen mit dem Hinweis „Diese Zeilen hängt der Versand an; sie stehen nicht in der Vorlage.“

**Render-Regeln** (für den Nachbau des Mail-Renderers):
- R27: Absätze trennt eine Leerzeile. Eine Zeile, die nur aus `{{terminvorschlag}}` oder `{{termin}}` besteht, wird zur Terminbox. „# “/„## “ am Absatzanfang (nur vor normalem Text) ergeben Überschrift/Kopfzeile. Der erste Absatz, der genau einer Grußformel entspricht („Mit freundlichen Grüßen“, „Freundliche Grüße“, „Viele Grüße“, „Herzliche Grüße“, „Beste Grüße“, Komma am Ende erlaubt), beginnt die Signatur, aber nur, wenn danach kein Link-Platzhalter mehr kommt.
- R28: Ist kein Termin frei, ersetzt der Versand den **ersten** Absatz mit `{{terminvorschlag}}`/`{{bestaetigungslink}}` durch „Bitte wählen Sie selbst einen Termin aus:\n{{buchungslink}}“ (`fallback_without_proposal`). Weitere solche Absätze entfallen.
- R29: `{{bestaetigungslink}}` wird als Knopf „Diesen Termin bestätigen“ gerendert (URL mit `?vorschlag=1`). `{{buchungslink}}` wird je Vorlage als „Anderen Termin wählen“, „Termin auswählen“ oder „Termin ansehen oder ändern“ beschriftet (in gerenderten Mails beobachtet). Wie das Label gewählt wird, ist nicht im Client (Server).
- R30: `{{objektliste}}` wird je Objekt zu einer Karte: „<Straße>, <PLZ Ort>“ / „<n> Wohneinheiten · Referenz TLI-<8 Hex>“ / „Unser Terminvorschlag“ / „<Wochentag, T. Monat JJJJ, HH:MM–HH:MM Uhr>“ / [Diesen Termin bestätigen] [Anderen Termin wählen]. Fehlt der Platzhalter, setzt der Versand die Liste in einer Sammelmail an die Stelle des ersten Absatzes, der ein einzelnes Objekt nennt.
- R31: In einer Sammelmail wird `{{adresse}}` im Text zur Aufzählung („<Straße 1>, <Straße 2> und <Straße 3>, <PLZ Ort>“) und im Betreff zu „<Straße 1> und N weitere, <PLZ Ort>“.
- R32: Die Referenz hat das Format `TLI-` plus die ersten 8 Hexzeichen der Objekt-ID in Großbuchstaben (beobachtet; der Platzhalter `{{referenz}}` hat das Beispiel `TLI-SYN-0001`).

**Aktionen → API:**
- Laden: `GET /api/v1/vorlagen[?projekt_id=…]` → `{items[], placeholders[], appended_footer_lines[], fallback_without_proposal, header_logos[]}`. Jedes Item: `{id, kind, subject, body, approved, version, ai_disclosure, updated_at, projekt_id, herkunft, standard_subject?, standard_body?}`. Der Client filtert auf die 13 bekannten Arten.
- Speichern: `PUT /api/v1/vorlagen/{id}` `{subject, text, expected_version}`. Achtung: Das Feld heißt beim Schreiben `text`, beim Lesen `body`.
- Freigeben/Zurückziehen: `POST /api/v1/vorlagen/{id}/freigabe` `{approved, expected_version}`.
- Vererbung wiederherstellen: `PUT /api/v1/vorlagen/{id}` `{expected_version, zuruecksetzen:true}`.
- Protokoll: `vorlage_gespeichert` (Freigabe vorher/nachher, version_alt/neu), `vorlage_freigegeben` (entwurf → freigegeben), `vorlage_widerrufen`. R33: Auch der Betrieb (Akteur `betrieb`) speichert Vorlagen; dabei blieb in 2 Fällen der Status „freigegeben“ → „freigegeben“, also **ohne** dass die Freigabe aufgehoben wurde (F13).

**Mobil:** Karten untereinander, Knöpfe umbrechend, Vorschau in voller Breite.

---

### S8 Microsoft 365 (desktop_25)

Nur für Admins. Nicht-Admins sehen „Der Administration vorbehalten“ und „Ändern kann die Verwaltung.“. Ohne API steht dort „Nur mit echter API – Dieser Schirm liest und schreibt die Verbindung eines echten Mandanten. In der Demo-Ansicht ohne API gibt es nichts anzuzeigen.“

#### 8a Abschnitt „Stand“
- Badge „konfiguriert“ (`verbunden=true`) oder „nicht verbunden“ (Bernstein).
- Fester Hinweis: „Der Versandprozess übernimmt Änderungen erst nach einem Neustart durch den Betreiber. Der Test prüft den Lesezugriff auf das Postfach, keinen Mailversand. Der Report nutzt weiterhin die SharePoint-Site aus der Betreiber-Konfiguration.“
- Definitionsliste mit Verzeichnis-ID, Postfach und SharePoint-Site, jeweils mit dem wirksamen Wert (oder „—“) und der Quelle „von Ihnen eingetragen“ (`mandant`), „aus der Betreiber-Konfiguration“ (`umgebung`) oder „nicht gesetzt“ (`fehlt`). Aktuell: Tenant und Postfach vom Mandanten, die SharePoint-Site aus der Betreiber-Konfiguration (`<SharePoint-Host>,<GUID>,<GUID>`).
- Satz: „Zuletzt erfolgreich geprüft am {verbunden_seit}. Admin-Consent vermerkt am {consent_bestaetigt_am}.“ bzw. „Es wurde noch nie geprüft, ob Microsoft Graph mit diesen Werten antwortet.“

#### 8b „Schritt 1 — Zustimmung Ihrer IT“
- Text: „Geben Sie diesen Link an eine Person mit **globalen Administratorrechten** in Ihrem Microsoft 365. Sie meldet sich damit an und bestätigt die Berechtigungen einmalig für Ihre gesamte Organisation.“
- Ein schreibgeschütztes Feld mit dem Consent-Link `https://login.microsoftonline.com/organizations/adminconsent?client_id=<App-Client-ID>&redirect_uri=https://<Cockpit-Domain>/verbindung/consent`. Knopf „Link kopieren“ mit Rückmeldung „Link kopiert.“
- Nummerierte Anleitung (6 Schritte, wörtlich im Screen): IT öffnet den Link → bestätigt die Berechtigungen → GUID aus `tenant=…` eintragen → Postfach eintragen → optional SharePoint-Site → „Speichern, dann „Verbindung testen“.“
- Ohne Link: Warnung „Kein Consent-Link“ mit `consent.hinweis` oder „Der Betreiber hat die App-Registrierung noch nicht hinterlegt.“

#### 8c „Schritt 2 — Ihre Werte“
„Ein leeres Feld ist kein Fehler: es bedeutet, dass für diesen Wert weiterhin die Konfiguration des Betreibers gilt.“

| Feld | Schlüssel | Hinweis | Validierung (R34) |
|---|---|---|---|
| Verzeichnis-ID (Tenant-ID) | `graph_tenant_id` | „Die GUID aus der Rückmeldung des Consent-Links.“ | GUID 8-4-4-4-12 hex: „Die Verzeichnis-ID (Tenant-ID) ist eine GUID der Form 00000000-0000-0000-0000-000000000000.“ |
| Postfach | `mailbox` | „Aus dieser Adresse gehen die Terminmails, und dort kommen die Antworten an.“ | genau ein „@“, kein Leerzeichen, Domain mit Punkt: „Das Postfach ist eine E-Mail-Adresse, zum Beispiel terminierung@ihre-firma.de.“ |
| SharePoint-Site (optional) | `sharepoint_site_id` | „Form "host,GUID,GUID" oder "host:/sites/Name". Ohne Site bleibt der Tagesreport in der Anwendung.“ | `host,GUID,GUID` oder `host:/…`, ohne Leerzeichen, `?` oder `#` |
| Checkbox „Der Admin-Consent wurde erteilt“ | `consent_erteilt` | – | reine Selbstauskunft (F20) |

Knopf „Verbindung speichern“ („Wird gespeichert …“), Badge „Ungespeicherte Änderungen“. Bei 409: „Nicht gespeichert – Die Verbindung wurde inzwischen an anderer Stelle geändert. Bitte neu laden und noch einmal eintragen.“ mit Knopf „Neu laden“. Feldfehler vom Server erscheinen am jeweiligen Feld.

#### 8d „Schritt 3 — Prüfen“
„Der Test liest ein einziges Mal das konfigurierte Postfach. Er verschickt nichts und ändert nichts.“ Knopf „Verbindung testen“ („Wird geprüft …“). Ergebniskasten: Erfolg „Microsoft Graph hat geantwortet“, sonst „Noch nicht verbunden“ mit `meldung`. `grund` ∈ {`ok`, `graph_fehler` (rot), `unvollstaendig`, `nicht_konfiguriert`, `veraltet` (gelb)}.

#### 8e Assistenten-Konto (bei Betriebsschalter `m365_assistent`)
- Titel „Assistenten-Konto“ mit Status-Badge: `nicht_eingerichtet` „nicht verbunden“, `verbunden` „verbunden“ (grün), `neu_anmelden` „neu anmelden“ (Bernstein), `getrennt` „getrennt“.
- Text: „Der Assistent arbeitet als eigener Microsoft-365-Benutzer. Ihre Kollegen geben ihm Excel-Dateien frei wie einem Menschen; er findet sie, liest sie ein und trägt später Termine zurück.“
- Verbunden: Konto `<Assistenten-Konto>`, „Verbunden seit“, „Letzte Auffrischung“. Knöpfe „Testen“ und „Trennen“. Trennen fragt mit dem Kasten „Konto wirklich trennen? – Der Assistent vergisst die Anmeldung. Er liest und schreibt danach nichts mehr, bis sich jemand neu anmeldet.“ nach, Knöpfe „Ja, trennen“/„Abbrechen“. Erfolg: „Das Konto ist getrennt. Der Assistent liest und schreibt nichts mehr in Microsoft 365.“
- Nicht verbunden: Feld „Adresse des Assistenten-Kontos“ (Platzhalter `assistent@ihre-firma.de`) mit dem Hinweis „Melden Sie sich bei Microsoft genau mit diesem Konto an. Ein anderes Konto wird abgewiesen.“ Checkbox „Auch Freigabe-Mails durchsuchen (der Assistent liest dafür das Postfach des Kontos)“ (`mit_mail`). Knopf „Mit Microsoft anmelden“ („Weiter zu Microsoft …“) leitet per `window.location` zur Microsoft-URL weiter.
- `neu_anmelden`: Warnung „Bitte neu anmelden – {letzter_fehler | Die Anmeldung ist abgelaufen oder wurde widerrufen.} Bis dahin liest und schreibt der Assistent nichts in Microsoft 365.“
- Fehlende Rechte: Warnung „Postfach und Kalender fehlen noch – Der Assistent darf Postfach und Kalender dieses Kontos noch nicht nutzen. Ein Admin bei Ihnen stimmt dafür einmal in Microsoft zu; danach hier neu anmelden. …“ mit Knopf „Neu anmelden für Kalender/Mail“ (sendet `mit_kalender:true`).
- `fehlend[]` (Einrichtungsvoraussetzungen): „Noch nicht einrichtbar“ mit Liste. Der Anmeldeknopf ist dann gesperrt.
- Rückkehr von Microsoft: `#verbindung?m365=ok` ergibt „Das Assistenten-Konto ist verbunden.“, `?m365=fehler&grund=…` ergibt diese Texte: `funktion_aus` „Der Assistent für Microsoft 365 ist für Ihr Unternehmen noch nicht eingeschaltet.“, `nicht_eingerichtet`, `unbekannt` („Diese Anmeldung gehört nicht zu Ihrer Sitzung …“), `abgelaufen` (länger als 10 Minuten), `verbraucht`, `falsches_konto`, `abgelehnt`, sonst „Die Anmeldung hat nicht geklappt. Bitte in ein paar Minuten noch einmal versuchen.“ Danach wird der Hash auf `#verbindung` zurückgesetzt.
- Testergebnis: „Microsoft antwortet – Angemeldet als <upn>. Das Konto kann Dateien lesen.“ oder „Test nicht bestanden“.

**Was die M365-Anbindung braucht** (aus Code und Protokoll):
1. **App-Registrierung des Betreibers** (mandantenfähig, `organizations`) mit Admin-Consent im Kundentenant. Damit läuft das **Terminpostfach** (`<Terminpostfach>`) per Microsoft Graph: Lesen eingehender Antworten (Ereignisse `inbound_reply`, `inbound_bounce`, `inbound_kalender`, `inbound_kalender_zusage`) und Versand über **Entwürfe** (Postausgangszustände `draft_created` → `send_submitted`, mit `graph_draft_id`). Nötig sind also mindestens Lese- und Schreibrechte auf Mail sowie Senden (vermutlich Anwendungsrechte `Mail.ReadWrite` + `Mail.Send`, genaue Scopes nicht im Archiv). Kalenderzusagen erkennt das System an den Antwortmails auf die ICS-Einladung.
2. **SharePoint-Site** (optional) für den Tagesreport und die Ablage der Aushänge (`aushaenge_nach_sharepoint`). Aktuell kommt sie aus der Betreiber-Konfiguration (ein Tenant der Agentur!, F21).
3. **Assistenten-Konto** (delegiert, eigener Benutzer): Scopes laut Protokoll `m365_konto_verbunden`: `User.Read`, `Files.ReadWrite.All` (Excel lesen und zurückschreiben), optional `Mail.Read` (Freigabe-Mails durchsuchen) und `Calendars.ReadWrite`. Das Token wird regelmäßig aufgefrischt (`letzter_refresh_am`).

---

### S9 Support (desktop_17)

Sichtbar bei Betriebsschalter `support_eingang` (an). Ist er aus, steht dort „Der Support-Eingang im Cockpit ist noch nicht eingeschaltet. Bitte schreiben Sie wie bisher eine E-Mail an den Support.“ plus der Notbetrieb-Block.

**Layout** (Desktop zweispaltig, mobil gestapelt):
- Kopf: „Support – Melden Sie hier eine Störung, einen Fehler, eine Frage oder einen Wunsch. Wir antworten hier im Cockpit.“
- Links: Block **„Wenn etwas ausfällt“** (wörtlich):
  - „Bestätigte Termine bleiben gültig. Sichern Sie morgens die Excel-Datei: Knopf „Excel vom …“ unten auf der Seite Heute.“
  - „Die freigegebenen Mailtexte stehen unter Einstellungen › Vorlagen und lassen sich vorübergehend von Hand verschicken.“
  - „Nichts doppelt verschicken: Sobald alles wieder läuft, sagen wir Ihnen, wer in der Zwischenzeit angeschrieben werden muss.“
  - „Eine Störung bekommt werktags 8–18 Uhr binnen 8 Arbeitsstunden eine erste Rückmeldung. Geht das Cockpit gar nicht, schreiben Sie eine E-Mail an den Support.“
  - Info-Kasten „Bitte nicht mitschicken – Keine Passwörter und keine ganzen Excel-Listen. Wenn wir Daten brauchen, sagen wir, wie.“
- Rechts: Formular **„Neue Meldung“**:
  - „Was ist passiert?“ (Radio-Kacheln, groß): `stoerung` Störung – „Etwas Wichtiges geht gerade nicht. Rückmeldung binnen 8 Arbeitsstunden.“; `fehler` Fehler – „Etwas ist falsch, aber die Arbeit geht weiter.“; `frage` Frage – „Sie wissen nicht, wie etwas geht.“; `wunsch` Wunsch – „Etwas fehlt, das Ihnen helfen würde.“
  - „Welcher Bereich?“: `datenuebernahme` Datenübernahme – „Listen einlesen, Import“; `versand` Versand – „Mails an Eigentümer“; `buchungsseite` Buchungsseite – „Seite, auf der Eigentümer buchen“; `tagesuebersicht` Tagesübersicht – „Tagesreport, Excel“; `cockpit` Cockpit – „diese Oberfläche“; `sonstiges` Sonstiges – „passt nirgends“.
  - „Was ist passiert, und was hätte passieren sollen?“ (Textarea, 5 Zeilen, max. 4000 Zeichen).
  - „Ein Beispiel“ (Text, max. 1000, Platzhalter „Adresse oder Liste und Uhrzeit“).
  - Automatisch: „Seite: <Titel der zuletzt besuchten Seite> – geht automatisch mit.“ bzw. „Die Seite, auf der Sie waren, ist nicht bekannt.“
  - Knopf „Meldung senden“ („Wird gesendet …“).
  - R35: Pflicht sind Art („Bitte wählen Sie, was passiert ist.“), Bereich („Bitte wählen Sie den Bereich.“) und eine Beschreibung mit mindestens 10 Zeichen nach Trim („Bitte beschreiben Sie das Problem in mindestens 10 Zeichen.“). Der Idempotency-Key bleibt bis zum Erfolg stabil (kein Doppel-Ticket bei Wiederholung).
  - Erfolgsansicht: „Meldung ist eingegangen – Eingegangen um HH:MM – {Rückmeldung spätestens <relativ: heute/morgen/Wochentag/Datum> HH:MM. | Wir melden uns, sobald wir sie angesehen haben.}“, „<Art> · <Bereich>. Die Antwort steht unten bei Ihren Meldungen.“ und Knopf „Weitere Meldung schreiben“.
  - R36: Eine Störung bekommt `frist_bis` = Eingang + 8 Arbeitsstunden (Mo–Fr 08–18 Uhr, Europe/Berlin, **Feiertage nicht berücksichtigt**). Andere Arten haben keine Frist.
- Unten: **„Ihre Meldungen“** (alle Meldungen des Mandanten, neueste zuerst). Leerzustand: „Noch keine Meldungen. Was Sie oben schicken, steht danach hier mit Stand und Antwort.“ Fehler: „Die Meldungen konnten nicht geladen werden. Bitte die Seite neu laden.“ mit „Noch einmal versuchen“. Je Meldung: Badge Art (Störung in Rose), Bereich, Status-Badge (Offen Bernstein, In Arbeit Blau, Gelöst Grün), Beschreibung, „Beispiel: …“, „Eingegangen <Datum> von <Name> · Rückmeldung spätestens …“ (Frist nur solange keine Rückmeldung da ist), dann „Noch keine Rückmeldung.“ oder „Erste Rückmeldung <Datum>“ mit Text.
  - Für Admins zusätzlich: Feld „Antwort“ (max. 4000), Knopf „Antwort senden“ und Statusknöpfe „Auf „Offen“/„In Arbeit“/„Gelöst“ setzen“ (jeweils die zwei anderen Status). Fehlertexte: „Das darf nur ein Admin.“, „Die Meldung hat sich inzwischen geändert. Die Liste ist neu geladen; bitte noch einmal versuchen.“
- Statusübergänge (R37): `offen` → `in_arbeit` automatisch bei der ersten Antwort, sonst frei per Knopf zwischen `offen`/`in_arbeit`/`geloest`. Beim Setzen auf `geloest` wird `geloest_am` gesetzt, beim Verlassen von `geloest` gelöscht. Wird geantwortet, geht eine Mail an den Meldenden (`support_antwort_mail_gesendet`).
- Der Assistent legt ebenfalls Meldungen an (zwei Meldungen mit `seite: "Assistent"`).

**API:** `GET /api/v1/support/meldungen[?status=]` → `{items[{id, art, bereich, beschreibung, beispiel, seite, status, eingegangen_am, frist_bis, erste_rueckmeldung_am, erste_rueckmeldung_text, geloest_am, gemeldet_von, version}]}`; `POST /api/v1/support/meldungen` `{expected_version:1, art, bereich, beschreibung, beispiel, seite}`; `POST /api/v1/support/meldungen/{id}/rueckmeldung` `{expected_version, text}`; `POST /api/v1/support/meldungen/{id}/status` `{expected_version, status}`. Fehlercode `funktion_aus` → Servertext.

---

### S10 Anmeldung

Vollbild „TLI Cockpit — Anmeldung“. Felder „E-Mail“ (type=email, autocomplete username) und „Passwort“ (autocomplete current-password), Knopf „Anmelden“ (aktiv, sobald beide Felder gefüllt sind). Nach Sitzungsablauf steht oben „Anmeldung abgelaufen. Bitte neu anmelden; nichts wurde gespeichert.“
- `POST /api/v1/login {email, password}`:
  - 200: Sitzungs-JSON wie `/me`.
  - 202: Code-Schritt (S11) mit `zweiter_faktor{challenge_id, kanal email|sms, ziel_maskiert, laeuft_ab, neu_senden_ab, versuche_uebrig (5), neu_senden_uebrig (3), rueckfall_email}`.
  - 401/sonst: „E-Mail oder Passwort ist falsch.“ Das Passwortfeld wird geleert.
  - 429/503 mit `code_nicht_gesendet`/`zu_viele_versuche`: Servertext.
- Es gibt **kein** „Passwort vergessen“, keine Passwortänderung und keine Registrierung im Bundle (F23).
- `POST /api/v1/logout` beim Abmelden.

### S11 Code eingeben (2FA)

„Code eingeben – Wir haben einen Code {per E-Mail an <maskiert> | per SMS an <maskiert>} geschickt. Er gilt 10 Minuten.“
- Feld „Code“ (numerisch, autocomplete one-time-code, max. 9 Zeichen, Nichtziffern werden entfernt). R38: genau 6 Ziffern („Der Code hat 6 Ziffern.“).
- Checkbox „Dieses Gerät 30 Tage merken“ (Standard **an**) → `geraet_merken`.
- Knöpfe „Anmelden“, „Zurück zur Anmeldung“, „Code erneut senden“ mit Countdown „(n s)“ bis `neu_senden_ab`. Höchstens `neu_senden_uebrig` (3) Mal.
- `POST /api/v1/login/code {challenge_id, code, geraet_merken}` → Sitzung. Fehler:
  - `code_falsch` → „Der Code stimmt nicht. Noch n Versuche.“ (5 Versuche)
  - `code_abgelaufen`/410 → „Der Code ist abgelaufen. Bitte fordern Sie einen neuen an.“
  - `zu_viele_versuche`/429 → „Zu viele falsche Versuche. Bitte melden Sie sich neu an.“ (Formular gesperrt)
  - `zu_frueh`, `code_nicht_gesendet`/`sms_fehlgeschlagen` → Servertext
  - Netzwerk → „Keine Verbindung zum Server. Bitte noch einmal versuchen.“
- `POST /api/v1/login/code/erneut {challenge_id, kanal?}` → 202 neuer Schritt. Rückmeldung „Ein neuer Code ist unterwegs. Der alte gilt nicht mehr.“ oder bei SMS-Ausfall „Die SMS ging nicht raus. Der neue Code kam per E-Mail.“ (R39: SMS fällt automatisch auf E-Mail zurück.)

### S12 Profilmenü und Sitzungen

Knopf „Angemeldet als <Anzeigename>“ öffnet ein Menü (Escape oder Klick außerhalb schließt es):
- (nur Admin bei 2FA-Pflicht und `warnung_fuer_admin`) Warnung „Der zweite Faktor ist Pflicht, wirkt aber nicht: kein Weg für Codes ist eingerichtet. Anmeldungen laufen ohne Code. Bitte den Support informieren.“
- „Sitzungen“ öffnet einen Dialog mit Liste: Gerät (oder „Unbekanntes Gerät“), Badge „Dieses Gerät“, „Zuletzt aktiv: …“, „Angemeldet am: …“. Text: „Eine Sitzung endet nach 8 Stunden ohne Aktivität, spätestens nach 7 Tagen.“ Knopf „Überall abmelden“. Fehler: „Die Sitzungen konnten nicht geladen werden.“ `GET /api/v1/me/sitzungen` → `{items[{id, geraet, angemeldet_am, zuletzt_aktiv, aktuelle}]}`.
- „Überall abmelden“ fragt nach: „Überall abmelden? – Alle Sitzungen dieses Kontos enden, auch diese hier. Auf jedem Gerät ist danach eine neue Anmeldung nötig.“ → `POST /api/v1/me/abmelden-ueberall`. Fehler: „Abmelden auf allen Geräten hat nicht geklappt. Bitte noch einmal versuchen.“
- „Gemerkte Geräte“ (nur bei 2FA-Pflicht), „Mobilnummer“ (nur bei 2FA-Pflicht und SMS-Kanal verfügbar), „Abmelden“.
- R40: Einzelne fremde Sitzungen lassen sich **nicht** beenden, nur alle (F24).

### S13 Gemerkte Geräte
Dialog „Gemerkte Geräte“. Je Gerät: Name (oder „Unbekanntes Gerät“), Badge „Dieses Gerät“, „Zuletzt genutzt: …“, „Gemerkt bis: …“ und Knopf „Vergessen“. Bei mehr als einem Gerät zusätzlich „Alle vergessen“. Leer: „Kein Gerät gemerkt. Jede Anmeldung fragt nach einem Code, wenn Ihr Betrieb das verlangt.“ Fußtext: „Ein vergessenes Gerät fragt bei der nächsten Anmeldung wieder nach einem Code.“ API: `GET /api/v1/me/geraete` → `{items[{id, name, erstellt_am, bekannt_bis, zuletzt_genutzt_am, dieses_geraet}]}`, `POST /api/v1/me/geraete/{id}/vergessen`, `POST /api/v1/me/geraete/vergessen` (alle). Aktuell keine Geräte.

### S14 Mobilnummer
Dialog „Mobilnummer“. Status: „Keine Nummer hinterlegt. Codes kommen per E-Mail.“ oder „Hinterlegt: <maskiert>. Codes kommen per SMS, sonst per E-Mail.“ Feld „Neue Mobilnummer“ (tel, Platzhalter „0151 23456789“) mit Knopf „Code senden“, dazu „Nummer entfernen“. Danach Feld „Code aus der SMS an <maskiert>“ (6 Ziffern) und Knopf „Nummer bestätigen“. Erfolg: „Die Nummer <maskiert> ist bestätigt. Codes kommen ab jetzt per SMS.“ bzw. „Die Mobilnummer ist entfernt. Codes kommen per E-Mail.“ API: `PUT /api/v1/me/mobil {mobil}` → 200 (leer = entfernt), 202 `{challenge_id, ziel_maskiert, laeuft_ab}`, 502 SMS nicht gesendet, sonst Feldfehler. `POST /api/v1/me/mobil/bestaetigen {challenge_id, code}` → `{mobil_maskiert}`.

### S15 Sitzungsablauf
Jede API-Antwort kann den Header `X-Sitzung-Ablauf` (ISO-Zeit) tragen; `/me` liefert `expires_at`. R41: 5 Minuten vor Ablauf erscheint in der Kopfzeile „Ohne Aktivität endet die Sitzung um HH:MM Uhr.“ mit dem Link „Angemeldet bleiben“ (verlängert). Ist das absolute Maximum erreicht, steht dort „Die Sitzung endet um HH:MM Uhr. Danach bitte neu anmelden.“ Bei Ablauf wird automatisch einmal verlängert, sonst geht es zur Anmeldung. Die Restzeit wird alle 15 s und bei Sichtbarkeitswechsel neu berechnet.

### S16 Karte „Anmeldung“ auf Heute
Für Admins bei 2FA-Pflicht: Ist `warnung_fuer_admin=true`, erscheint auf „Heute“ eine Bernstein-Karte „Anmeldung“ mit dem Satz „Der zweite Faktor ist Pflicht, wirkt aber nicht: kein Weg für Codes ist eingerichtet. Anmeldungen laufen ohne Code.“ und dem Link „Support informieren“ (bzw. „Bitte ADAS Bescheid geben.“ ohne Support-Eingang).

**Konto-Datenmodell** (`GET /api/v1/me`): `{csrf_token, expires_at, operator{id, display_name, email, role: admin|operator, tenant_id, aktuelles_projekt_id}, umbau_schalter{…}}`. R42: Schreibende Aufrufe senden `X-CSRF-Token` und ein `Idempotency-Key` (UUID), alle mit Cookie (`credentials: include`). R43: Nur `role=admin` darf verwalten (Einstellungen, Vorlagen, M365, Support-Antworten). Operatoren lesen. Das aktuelle Projekt merkt sich der Server je Benutzer: `PUT /api/v1/me/projekt {expected_version, projekt_id}` → `{aktuelles_projekt_id}`.

`GET /api/v1/me/zweiter-faktor` → `{pflicht, wirksam, kanaele{email, sms}, mobil_maskiert, warnung_fuer_admin}`. Aktuell: Pflicht aus, kein Kanal, nicht wirksam. **2FA war im Betrieb also faktisch aus** (Betriebsschalter `zweiter_faktor_pflicht=false`).

---

### S17 Kontaktsperrliste (Sammelsperre je Kontakt)

Lebt im Assistenten-Panel unter den „Fragen zu Listen“. Auswahlfeld „Kontaktsperrliste“ („Kontakt wählen“) mit allen gesperrten Kontakten (aktuell 1 Wohnungsgesellschaft). Nach der Auswahl folgen eine Vorschau „n Objekte im Bestand betroffen.“ und der Knopf „Kontakt von der Sperrliste entfernen“. Gesperrt wird über eine Freigabe-Karte des Assistenten „Kontakt für alle Projekte und künftigen Importe sperren“.
- R44: Eine Kontaktsperre gilt für alle Projekte **und künftige Importe**. Offene Vorschläge an diesen Kontakt werden pausiert: Der Termin bleibt reserviert, der Buchungslink zeigt „zurzeit nicht buchbar“. Es geht keine Mail mit Terminvorschlag mehr an ihn, und laufende Erinnerungsleitern enden (`leiter_beendet_kontakt_sperre`).
- R45: Freigabe-Karten des Assistenten darf jeder angemeldete Mitarbeiter klicken. Sie verfallen nach 24 Stunden.
- API: `GET /api/v1/kontakt-sperrliste` → `{items:[Kontaktname]}`; `GET /api/v1/kontakt-sperrliste?kontakt=…&aufheben=true|false` → `{objekte:n}`; `POST /api/v1/kontakt-sperrliste {kontakt, erwartet:n, aufheben}` → `{satz}`. Der Server lehnt ab, wenn sich die erwartete Anzahl geändert hat.
- Die objektbezogenen Sperren (Seite „Gesperrte Objekte“, `/kontaktsperren*`) gehören zum Bereich Import/Korrektur.

---

### S18 Tageslinks (Verwaltung)

Abschnitt „Tageslinks“ im Reiter Erkunder. Text: „Je Erkunder und Tag ein Link fürs Handy, gültig vom Vorabend 18 Uhr bis zum Folgetag 12 Uhr. Er geht am Vorabend von selbst per E-Mail raus. Kommt die Mail nicht an, stellen Sie ihn hier aus und kopieren ihn; gerät er in falsche Hände, sperren Sie ihn.“
- Auswahl Erkunder und Tag, Knopf „Link ausstellen“ („Stellt aus …“).
- 409 `tageslink_vorhanden` öffnet den Dialog „Für diesen Tag gibt es schon einen Link – Neu ausstellen sperrt den alten – auch den aus der Vorabendmail. Der Erkunder braucht dann den neuen Link.“ mit Knopf „Sperren und neu ausstellen“ (`ersetzen:true`).
- Der neue Link steht in einem Kasten „Link für <Erkunder> am <Tag> – Gilt von … bis …. Den Link sehen Sie nur jetzt.“ (R46: Der Klartext-Link wird nur einmal angezeigt.) Knopf „Link kopieren“, danach „Link kopiert. Bitte nur an den Erkunder selbst weitergeben.“
- Liste der Links des Tages: „<Tag> · n Termine“, Badge „aktiv“/„gesperrt“, „Noch nicht per E-Mail verschickt.“ bzw. „Per E-Mail verschickt am …, n× Änderung gemeldet.“ bzw. „Gesperrt am … von …“. Knopf „Sperren“ mit Ergebnis „Der Link ist gesperrt. Wer ihn öffnet, sieht nur noch „gesperrt".“
- Leer: „Für diesen Tag gibt es noch keinen Link. Die Vorabendmail stellt ihn um 18 Uhr aus, wenn Termine anstehen.“ Ohne Erkundung: „Tageslinks gibt es, sobald die Erkundung eingeschaltet ist (Einstellungen › Terminarten).“ Ohne aktiven Erkunder: „Kein aktiver Erkunder. Legen Sie oben zuerst einen an.“
- API: `GET /api/v1/erkunder/{id}/tageslinks[?tag=JJJJ-MM-TT]` → `{items[{id, erkunder_id, tag, gueltig_ab, gueltig_bis, gesperrt_am, gesperrt_von, gesendet_am, aenderungen, termine, aktiv, version, link}]}`; `POST /api/v1/erkunder/{id}/tageslinks {expected_version:1, tag, ersetzen}`; `POST /api/v1/tageslinks/{id}/sperren {expected_version}`. Fehlercodes `funktion_aus`, `tageslink_nicht_konfiguriert`.

---

### S19 Öffentliche Buchungsseite (erschlossen; Code nicht im Archiv)

Die Buchungsseite ist eine eigene Anwendung unter `https://<Buchungsdomain>/booking/<token>`. Das Token ist eine zufällige 43-stellige Base64url-Zeichenkette je Objekt und Vorgang (`vorgang_token_id`). Das Cockpit-Bundle enthält sie nicht. Erschlossen aus Vorlagen, gerenderten Mails, Protokoll-Ereignissen mit Akteur `kunde` und Cockpit-Texten:

**Einstiege aus den Mails:**
| Link | Beschriftung in der Mail | Wirkung |
|---|---|---|
| `…/booking/<token>?vorschlag=1` | „Diesen Termin bestätigen“ | Bestätigt den vorgeschlagenen Slot (Ein-Klick, vermutlich mit Bestätigungsseite) |
| `…/booking/<token>` | „Anderen Termin wählen“ / „Termin auswählen“ | Slot-Auswahl |
| `…/booking/<token>` (aus der Bestätigungsmail) | „Termin ansehen oder ändern“ | Zeigt den gebuchten Termin; Umbuchen/Absagen |

**Was ein Eigentümer tun kann** (Ereignisse mit Akteur `kunde`):
- **Bestätigen / Buchen** → `buchung_bestaetigt {buchung_id, slot_id, slot_alt, termin}` und bei Erkundung `erkundung_terminiert` (in_terminierung → terminiert). Lage des Objekts: „Erkundungstermin bestätigt – durch: Eigentümer über den Link“. Folge: Bestätigungsmail (`erkundung_bestaetigung`/`bestaetigung`) mit ICS-Eintrag. (374 Buchungen im Archiv.)
- **Umbuchen** → `buchung_umgebucht {termin_alt, termin, slot_alt, slot_id, klaerfaelle_erledigt}`. Offene Klärfälle des Objekts werden dabei erledigt („über den Link gebucht“). Folge: erneute Bestätigungsmail (44 Umbuchungen).
- **Absagen** → `buchung_storniert` / `erkundung_storniert` (terminiert → offen). Folge: Storno-Mail mit ICS-Absage (4 Fälle).
- **Rückruf erbitten** → `tour_rueckruf {buchung_id, slot_id}` (8 Fälle). Danach entsteht vermutlich ein Anruflisten-Eintrag („Rückruf erforderlich“).

**Zustände der Seite** (aus Cockpit-Texten):
- R47: Ist der Vorschlag durch eine Kontaktsperre pausiert, zeigt der Link „zurzeit nicht buchbar“. Die Kapazität bleibt reserviert.
- R48: Nach einem Storno des Vorschlags (Terminplan stoppen / Vorschläge stornieren) „gilt der Link danach nicht mehr“. Er antwortet wie ein ungültiger Link.
- R49: Der Link läuft nach `link_gueltigkeit` ab (30 Tage, `link_gueltig_bis` je Anfrage protokolliert).
- R50: Nach der Frist der Liste (`frist_setzen`) „bietet die Buchungsseite für diese Liste keinen Termin mehr an“.
- R51: Die Slot-Auswahl zeigt Termine im Terminfenster des Objekts zuerst. Bei aktiver Wegeplanung (`wegeplanung`) zeigt sie zuerst Termine an Tagen, an denen der Erkunder schon in der Nähe ist („Ihre Buchungsseite zeigt solche Termine zuerst“). Der frühestmögliche Tag folgt `fruehester_termin_werktage`. Wie weit die Seite vorausschaut, steuert vermutlich `buchungsseite_horizont_tage` (42 Tage, nicht in der UI).
- R52: Ein vorgeschlagener Termin bleibt `antwortfrist` lang (Erkundung 4 Tage) reserviert und bestätigbar. Danach erneuert das System (S4/Mail-Leiter).
- R53: Jedes Objekt einer Sammelmail hat einen **eigenen** Link. Der Eigentümer muss je Objekt klicken.
- Die Support-Kategorie „Buchungsseite – Seite, auf der Eigentümer buchen“ bestätigt, dass die Seite als eigener Störungsbereich galt.

### S20 Öffentliche Erkunder-Tagesseite (erschlossen)

Der Tageslink (S18) öffnet eine mobile Seite für **einen** Erkunder und **einen** Tag. Die Vorabendmail geht um 18 Uhr nur raus, wenn Termine anstehen. Gültig ist der Link vom Vorabend 18:00 bis zum Folgetag 12:00. Ein gesperrter Link zeigt nur „gesperrt“. Ändern sich die Termine nach dem Versand, zählt `aenderungen` hoch („Änderung gemeldet“). Der Erkunder erfasst je Termin (Ereignisse `erkundung_erfasst` / `erkundung_kein_zugang`, `erfasst_ueber: "tageslink"`, `tageslink_id`):
- Ergebnis `erfasst`: Leitungsweg (`schacht`, `wohnungssteiger`, `treppenhaus`, `fassade`, `leerrohr`, `sonstiges`), Geschosse (Zahl), bestätigte WE (Zahl), Zugang Keller/Treppenhaus/Wohnung (ja/nein), Eigentümerart (`privat`, `weg`, `hausverwaltung`, `unternehmen`, `unbekannt`), Aufwand in Personenstunden (mit Systemvorschlag und Quelle `erkundung`/`erfahrung`/`faustformel`/`vorlaeufig`), Notiz.
- Ergebnis `kein_zugang` mit Grund („Kein Zugang“ / „Niemand angetroffen“ / Freitext). Den neuen Termin klärt dann die Anrufliste.
- Um 18 Uhr nach dem letzten Termin kommt die Abendmail mit fehlenden Ergebnissen (Schalter S4).
- Das Erfassungsformular selbst gehört zum Bereich Erkunder/Erkundung. Hier zählt nur: öffentliche, tokenbasierte, zeitlich begrenzte, sperrbare Seite ohne Login.

---

## 3. Datenmodell und Enums

### 3.1 Einstellungen (`GET/PUT /api/v1/einstellungen`) – alle Schlüssel

Antwort: `{settings{…}, version (22), hinweise[], standardwerte[], wirkung?}`.

| Schlüssel | Typ | Client-Standard | Bereich/Validierung | aktueller Wert | Was er steuert | in UI |
|---|---|---|---|---|---|---|
| `geaendert_am` | ISO-Zeit | 1970 → „Noch nie gespeichert“ | – | 2026-12-03 21:24 | Anzeige „Gespeichert am“ | Anzeige |
| `zeitzone` | String | Europe/Berlin | – | Europe/Berlin | Zeitzone aller Fenster | Badge (nur nicht eingebettet) |
| `zeitfenster[]` | `{id, wochentag 1–7, beginn, ende, aktiv}` | [] | HH:MM, beginn < ende; mindestens 1 aktiv | 10 Fenster: Mo–Fr 08–16 (inaktiv), Mo–Fr 09–18 (aktiv) | Aus aktiven Fenstern entstehen Trupp-Tage/Slots | S5 |
| `we_regel.min_pro_trupp_tag` | int | 6 | ≥ 1, ≤ max | 6 | Mindest-WE je Trupp-Tag | S5 (nur WE-Modus) |
| `we_regel.max_pro_trupp_tag` | int | 12 | ≥ 6 („darunter erzeugt die Planung keinen Trupp-Tag“) | 12 | Höchst-WE je Trupp-Tag | S5 |
| `we_regel.exklusiv_ab_we` | int | 13 | ≥ 1 | 13 | Ab dieser WE-Zahl ganzer Tag für ein Objekt | S5 |
| `kapazitaet.personen_je_trupp` | int | 2 | 1–12 | 2 | Stundenmodell | S5 |
| `kapazitaet.stunden_je_tag` | Zahl (0,5er-Schritte) | 8 | 0,5–12 | 9 | Stundenmodell | S5 |
| `kapazitaet.max_objekte_je_einsatztag` | int | 2 | 1–10 | 3 | Stundenmodell | S5 |
| `wellen[]` | `{id, bezeichnung, von, bis}` | [] | gültige Daten, bis ≥ von | [] | Bauwellen für die Kapazitätserzeugung | S5 |
| `sperrzeiten[]` | `{id, von, bis, grund}` | [] | gültige Daten, bis ≥ von | [] | Gesperrte Tage (mandantenweit!) | S5 |
| `feiertage[]` | `{datum, bezeichnung}` | [] | gültiges Datum | 23 Einträge NRW 2026–2027 | Keine Kapazität an diesen Tagen | S5 |
| `anruf_vorlauf_tage` | int | 7 | 1–30 | 2 | Unbestätigte Termine kommen n Tage vorher auf die Anrufliste | S5 |
| `fruehester_termin_werktage` | int | 2 | 0–20 | 1 | Frühester anbietbarer Termin (heute zählt nicht) | S5 |
| `erstkontakt_ab_we` | int | 0 (aus) | 0–99 | 2 | Objekte mit weniger WE: keine erste Mail, kein Anruf, kein Terminplan | S5 |
| `vorschlag_erneuern_max` | int | 2 | 1–10 | 1 | Wie oft ein verstrichener Vorschlag automatisch erneuert wird | S5 |
| `listen_wartezeit_minuten` | int | 60 | 1–10080 | 60 | Wartezeit, bevor eine Listenänderung übernommen wird | S5 |
| `listen_freigabe_ab` | int | 50 | 0–100000 | 50 | Ab so vielen betroffenen Objekten braucht der Listenabgleich eine Freigabe (0 = immer) | S5 |
| `tour_horizont_tage` | int | – | – | 14 | vermutlich der Vorausschau-Horizont der Tour-/Gebietsplanung | **keine UI** |
| `buchungsseite_horizont_tage` | int | – | – | 42 | vermutlich: wie weit die Buchungsseite Termine anbietet | **keine UI** |
| `dokumente.infoblatt_an_bestaetigung` | bool | false | – | true | Info-Blatt-PDF an jede Installations-Bestätigung | S5 |
| `dokumente.aushang_an_bestaetigung` | bool | false | – | true | Aushang-PDF an jede Bestätigung, auch nach Umbuchung | S5 |
| `dokumente.aushaenge_nach_sharepoint` | bool | false | – | true | Aushänge 10 Tage vorher in SharePoint ablegen | S5 |
| `dokumente.aushang_weg_weg` | `pdf`\|`liste` | – | – | pdf | Aushangweg bei WEG | S2 (Schalter aus) |
| `dokumente.aushang_weg_unbekannt` | `pdf`\|`liste` | – | – | pdf | Aushangweg bei unbekanntem Eigentümer | S2 (Schalter aus) |
| `eigentuemer.unternehmen_ab_we` | int | 13 | 0–999 | 13 | Unbekannter Eigentümer ab n WE gilt als Unternehmen | S2 (Schalter aus) |
| `absender.absendername` | String | "" | – | „TLI Technik Terminierung“ | Absendername (Wirkung fraglich, F10) | S2/S3 |
| `absender.kontakt_name` | String | "" | R3 | `<Ansprechpartner TLI>` | Fußzeile „Ihr Ansprechpartner …“, Aushang | S2/S3 |
| `absender.kontakt_telefon` | String | "" | R3/R4 | `<Telefon TLI>` | Fußzeile, Aushang | S2/S3 |
| `absender.kontakt_email` | String | "" | R5 | `<E-Mail Ansprechpartner>` | Fußzeile | S2/S3 |
| `absender.kennzeichnung` | String | "" | Assistent: max. 160 Zeichen, einzeilig | „Falls Mobil nicht erreichbar bitte per WhatsApp kontaktieren.“ | 1. Fußzeile jeder Mail | S2/S3 |
| `absender.impressum` | String | – | – | – | Impressum (in Mails nicht beobachtet) | S2/S3 |
| `absender.datenschutz` | String | – | – | – | Datenschutz (in Mails nicht beobachtet) | S2/S3 |
| `absender.auftraggeber` | String | "" | – | "" | Aushang „Im Auftrag von“ | S2/S3 |
| `absender.ausfuehrende_firma` | String | "" | – | "" | Aushang „Ausführende Firma“ | S2/S3 |
| `absender.erreichbarkeit` | String | "" | – | "" | Aushang „Erreichbar“ | S2/S3 |

Weitere Prüfregeln aus `pruefeEinstellungen` (alle blockieren das Speichern):
- R54: „Es ist kein aktives Zeitfenster vorhanden; damit entsteht keine einzige Kapazität und es kann kein Termin angeboten werden.“
- R55: „Zeitfenster <Tag>: Uhrzeit muss als HH:MM angegeben sein.“ / „… Beginn X liegt nicht vor Ende Y.“
- R56: Die WE-Regel-Meldungen wie in der Tabelle.
- R57: „Bitte 1 bis 10080 Minuten und 0 bis 100000 Objekte für den Listenabgleich wählen.“
- R58: Bereichsmeldungen für Frühester Termin, Erstkontakt, Erneuerungen und Anrufliste.
- R59: „Welle/Sperrzeit „<Name>“: Datum muss als JJJJ-MM-TT angegeben sein.“ / „… Ende liegt vor Beginn.“; „Feiertag „<Name>“: <Datum> ist kein gültiges Datum.“

`wirkung` (nur nach PUT): `{horizont_von, horizont_bis, wirksam_ab, trupp_tage_geplant, trupp_tage_neu, bestehende_trupp_tage, bestehende_trupp_tage_unberuehrt, gebuchte_trupp_tage_unberuehrt}`.

### 3.2 Schalter (`/api/v1/einstellungen/schalter`, Version 27)

`ki{antwortauswertung, importpruefung, assistent}`, `automatik{eindeutige_zusagen, kalenderzusagen, erkunder_abendmail}`, `verfuegbar{antwortauswertung, importpruefung, assistent}` (alle true) und `umbau{…}` (Betriebsschalter, nur lesbar; auch in `/me.umbau_schalter`; Änderungen protokolliert als `umbau_schalter` mit Akteur `betrieb`):

| Betriebsschalter | aktuell | Wirkung (aus Bundle erschlossen) |
|---|---|---|
| `erkunder_abendmail` | an | Funktion Abendmail verfügbar (fehlt in der Client-Liste, F16) |
| `anrufquellen` | an | erweiterte Anruflisten-Quellen |
| `zweiter_faktor_pflicht` | **aus** | 2FA Pflicht für Anmeldungen; schaltet Menüpunkte Geräte/Mobilnummer und Warnkarten frei |
| `support_eingang` | an | Support-Seite im Cockpit |
| `oberflaeche_neu` | an | Reiter Terminarten/Erkunder/Aufwand, Gruppierung der Vorlagen, Stundenkapazität für Admins, Projekt anlegen |
| `aushang_nach_eigentuemer` | aus | Karte „Aushang nach Eigentümer“, Unterseite Aushang |
| `erkundung_aktiv` | an | Erkundungsstufe vor der Installation |
| `kapazitaet_in_stunden` | aus | Kapazität in Personenstunden statt WE |
| `m365_assistent` | an | Assistenten-Konto, Excel-Seite |
| `m365_rueckschreiben` | an | Zurückschreiben in Excel |
| `assistent_projektbezug` | an | Assistent arbeitet projektbezogen |
| `agent_v2`, `agent_excel` | an | Assistent-Generation/Excel-Fähigkeit |
| `sprache_eingabe` | an | Spracheingabe im Assistenten |
| `excel_im_original`, `excel_neue_dateien` | an / aus | Excel-Funktionen |
| `buendelung_aus` | aus | **Notbremse**: keine Sammelmails, jedes Objekt eigene Mail |
| `vorschlag_erneuern_automatisch` | an | 20-Uhr-Erneuerungslauf |
| `terminplan_nachschub` | an | „Terminplan laufend fortsetzen“ (Dauerlauf) |
| `wegeplanung` | an | Planung nach Gebiet/Straße |
| `hinweis_spalte` | an | Hinweisspalte (fehlt in der Client-Liste) |
| `listenabgleich` | an | Abgleich verbundener Listen |

### 3.3 Platzhalter (14, Server-Katalog; alle Status `aktiv`)

| Platzhalter | Bedeutung (sinngemäß) | Beispiel |
|---|---|---|
| `{{kontaktname}}` | Ansprechpartner wörtlich aus der Objektliste (Person oder Firma). Es wird keine Anredeform abgeleitet. | `<Eigentümer>` / „Ahornweg Hausverwaltung GmbH“ |
| `{{anrede}}` | Generische Anrede ohne Namen | „Sehr geehrte Damen und Herren“ |
| `{{adresse}}` | Vollständige Objektadresse; in Sammelmails eine Aufzählung (R31) | „Ahornweg 12, 30161 Musterstadt“ |
| `{{wohneinheiten}}` | Anzahl WE | „8“ |
| `{{termin}}` | Gebuchter Termin mit Uhrzeit; erst gefüllt, wenn eine Buchung existiert | „Montag, 07.09.2026, ab 09:00 Uhr“ |
| `{{frist}}` | Frist der Terminwahl: Ende des Terminfensters, spätestens Ablauf des Links (das frühere gilt). Ohne Fenster das Link-Ablaufdatum. | „15.09.2026“ |
| `{{referenz}}` | Referenz des Vorgangs | „TLI-<8 Hex>“ |
| `{{zeitraum}}` | Tag(e) des gebuchten Termins, bei mehreren Tagen von–bis | „Montag, 12.10., bis Dienstag, 13.10.2026“ |
| `{{dauer}}` | Mehrtägig die Zahl der Arbeitstage, sonst Stunden | „2 Arbeitstage“ |
| `{{trupp_tag}}` | Kennung des Trupp-Tags (bei Erkundung `erkunder-<id8>-<datum>`) | „synthetic-trupp-a“ |
| `{{buchungslink}}` | Link auf die Buchungsseite | `https://<Buchungsdomain>/booking/<token>` |
| `{{terminvorschlag}}` | Vorgeschlagener Termin; ist keiner frei, Ersatzabsatz (R28) | „Mittwoch, 14. Oktober 2026, 09:00–14:00 Uhr“ |
| `{{bestaetigungslink}}` | Knopf „Diesen Termin bestätigen“; gehört in denselben Absatz wie `{{terminvorschlag}}` | `…/booking/<token>?vorschlag=1` |
| `{{objektliste}}` | Je Objekt eine Karte (Adresse, WE, Vorschlag, Knöpfe); nur im Text | siehe R30 |

Der Client-Notkatalog (wenn der Server keinen liefert) kennt nur 12 davon: `zeitraum` und `dauer` fehlen (F15).

### 3.4 Vorlagen – Inventar und Volltexte

Alle 13 Vorlagen sind in allen 16 Projekten identisch (Herkunft `mandant`, alle freigegeben, `ai_disclosure=false`). `{{anrede}}` = „Sehr geehrte Damen und Herren“. Die Fußzeilen nach R10 hängt der Versand an jede Mail an.

| kind | UI-Label | Gruppe | Auslöser | Anhang (ICS) | Version / geändert |
|---|---|---|---|---|---|
| `erstanschreiben` | Erstanschreiben | Installation | Terminplan-Freigabe/Dauerlauf, Stufe 0 | termin.ics mit Vorschlag, „unverbindlich, bis der Kunde zusagt“ | v4 / 10.11.2026 |
| `erinnerung_1` | Erinnerung 1 | Installation | `stufen_abstand` nach Stufe 0 ohne Antwort | wie oben | v2 / 01.10.2026 |
| `erinnerung_2` | Erinnerung 2 | Installation | `stufen_abstand` nach Erinnerung 1 | wie oben | v2 / 01.10.2026 |
| `bestaetigung` | Terminbestätigung | Installation | Buchung bestätigt (Link, Klärfall, klare Zusage, Kalenderzusage) | termin.ics mit bestätigtem Termin; dazu Info-Blatt/Aushang laut `dokumente` | v2 / 01.10.2026 |
| `storno` | Stornierung | Installation | Buchung abgesagt | ICS-Absage, entfernt den Termin aus dem Kundenkalender | v4 / 10.11.2026 |
| `ersatz` | Ersatzvorschlag | Installation | Vorgeschlagener Installationstermin fällt aus (Sperrzeit, Ausfall) | – (Satz: „Wenn der vorgeschlagene Installationstermin ausfällt, erhält der Eigentümer einen neuen Termin zur Auswahl.“) | v1 / 02.12.2026 |
| `erkundung_anfrage` | Anfrage | Erkundung | Terminplan-Freigabe/Dauerlauf; **auch jede automatische Erneuerung** | termin.ics „Glasfaser-Erkundung“ mit Vorschlag | v9 / 27.10.2026 |
| `erkundung_erinnerung_1` | Erinnerung 1 | Erkundung | 2 Tage nach der Anfrage | wie Anfrage | v4 / 22.10.2026 |
| `erkundung_erinnerung_2` | Erinnerung 2 | Erkundung | 2 Tage nach Erinnerung 1 | wie Anfrage | v4 / 22.10.2026 |
| `erkundung_bestaetigung` | Terminbestätigung | Erkundung | Buchung bestätigt | ICS mit bestätigtem Termin; „Info-Blatt und Aushang gehören zur Installation und hängen hier nie an.“ | v3 / 22.10.2026 |
| `erkundung_storno` | Stornierung | Erkundung | Erkundung abgesagt | ICS-Absage | v3 / 22.10.2026 |
| `erkundung_ersatz` | Ersatzvorschlag | Erkundung | Vorgeschlagener Erkundungstermin fällt aus | – | v2 / 02.12.2026 |
| `erkundung_zweite_runde` | Zweite Einladung | Erkundung | „Wenn die erste Runde ohne Antwort endet, erhält der Eigentümer einen neuen Tourtermin.“ | – | v2 / 02.12.2026 |

Weitere Postausgangsarten ohne Vorlage: `einzelmail` (vom Assistenten formulierte Einzelmail nach Freigabe, z. B. Absagen bei Krankheit) und `kundenmail_antwort` (Antwort auf eine Kundenmail).

**Volltexte** (aktueller Wortlaut; „Standard“ = mitgelieferter Werkstext, falls abweichend):

#### `erstanschreiben` (Installation) – Betreff: `Termin für Ihre Inhouse-Verkabelung in {{adresse}}`
```
Guten Tag {{kontaktname}},

für Ihr Objekt {{adresse}} steht die Inhouse-Verkabelung an.

Wir schlagen Ihnen diesen Termin vor:
{{terminvorschlag}}
Passt der Termin, bestätigen Sie ihn mit einem Klick:
{{bestaetigungslink}}
Passt er nicht, wählen Sie hier einen anderen:
{{buchungslink}}

Der Termin dauert etwa einen halben Tag. Bitte sorgen Sie dafür, dass an diesem Tag jemand Zugang zum Haus gewähren kann.

Mit freundlichen Grüßen
```

#### `erinnerung_1` (Installation) – Betreff: `Erinnerung: Terminwahl für {{adresse}}`
```
Guten Tag {{kontaktname}},

für {{adresse}} steht die Terminwahl noch offen.

Unser Terminvorschlag für Sie:
{{terminvorschlag}}
Passt der Termin, bestätigen Sie ihn mit einem Klick:
{{bestaetigungslink}}
Passt er nicht, wählen Sie hier einen anderen:
{{buchungslink}}

Falls Sie den Anschluss nicht wünschen oder wir die falsche Ansprechperson haben, antworten Sie einfach auf diese E-Mail.

Mit freundlichen Grüßen
```

#### `erinnerung_2` (Installation) – Betreff: `Letzte Erinnerung: Termin für {{adresse}}`
```
Guten Tag {{kontaktname}},

für {{adresse}} haben wir bisher keine Terminwahl erhalten. Bitte melden Sie sich innerhalb der nächsten sieben Tage.

Unser Terminvorschlag für Sie:
{{terminvorschlag}}
Passt der Termin, bestätigen Sie ihn mit einem Klick:
{{bestaetigungslink}}
Passt er nicht, wählen Sie hier einen anderen:
{{buchungslink}}

Ohne Rückmeldung geben wir das Objekt an die Bauleitung zurück, und der Anschluss verschiebt sich auf einen späteren Bauabschnitt.

Mit freundlichen Grüßen
```

#### `bestaetigung` (Installation) – Betreff: `Ihr Termin am {{termin}} ist bestätigt`
```
Guten Tag {{kontaktname}},

Ihr Termin für {{adresse}} ist bestätigt: {{termin}}.

Bitte sorgen Sie dafür, dass an diesem Tag jemand Zugang zum Haus gewähren kann. Wenn Ihnen der Termin doch nicht passt, können Sie ihn hier ändern oder absagen:

{{buchungslink}}

Mit freundlichen Grüßen
```

#### `storno` (Installation) – Betreff: `Ihr Termin am {{termin}} wurde abgesagt`
```
Guten Tag {{kontaktname}},

Ihr Termin für {{adresse}} am {{termin}} ist abgesagt.

Die Inhouse-Verkabelung steht weiterhin an. Sie können jederzeit einen neuen Termin wählen:

{{buchungslink}}

Wenn Sie das lieber persönlich klären möchten, antworten Sie einfach auf diese E-Mail — dann melden wir uns bei Ihnen.

Mit freundlichen Grüßen
```

#### `ersatz` (Installation) – Betreff: `Neuer Terminvorschlag für die Inhouse-Verkabelung in {{adresse}}`
```
Guten Tag {{kontaktname}},

der bisher vorgeschlagene Termin für die Inhouse-Verkabelung in {{adresse}} fällt aus.

Wir schlagen Ihnen diesen neuen Termin vor:
{{terminvorschlag}}
Passt der Termin, bestätigen Sie ihn hier:
{{bestaetigungslink}}
Einen anderen Termin wählen Sie hier:
{{buchungslink}}

Mit freundlichen Grüßen
```

#### `erkundung_anfrage` – Betreff: `OXG Glasfaserausbau – Terminvereinbarung zur technischen Auskundung` (Standard: `Termin für die Glasfaser-Erkundung in {{adresse}}`)
```
Sehr geehrte Damen und Herren,

im Rahmen des geplanten Glasfaserausbaus der OXG Glasfaser GmbH möchten wir mit Ihnen einen Termin zur technischen Auskundung Ihrer Immobilie in der {{objektliste}} vereinbaren.

Die RheinFibre GmbH wurde mit der Umsetzung des Glasfaserausbaus beauftragt und hat uns als Boxler GmbH mit der Auskundung und anschließenden Installation beauftragt.

Bei der Auskundung prüfen unsere Techniker die baulichen Gegebenheiten vor Ort und ermitteln, wie die Glasfaserleitungen vom Keller bis in die einzelnen Wohnungen verlegt werden können.

Bitte wählen Sie über folgenden Link einen passenden Termin aus:

{{buchungslink}}

Sollten Sie den Termin nicht persönlich wahrnehmen können, kann auch ein Hausmeister oder eine andere von Ihnen beauftragte Vertrauensperson vor Ort sein.

Bitte wählen Sie erst einen Termin über den Link aus, damit Sie alles weitere mit dem Auskunder vor Ort besprechen bzw. erfragen können.

Wichtig ist lediglich, dass unsere Techniker Zugang zum Keller, Treppenhaus und gegebenenfalls zu vorhandenen Installationsschächten erhalten.

Die Auskundung dient ausschließlich der technischen Vorbereitung. Die eigentlichen Installationstermine werden zu einem späteren Zeitpunkt gesondert abgestimmt.

Vielen Dank für Ihre Unterstützung. Bei Rückfragen stehen wir Ihnen gerne zur Verfügung.

Mit freundlichen Grüßen

Terminierungsabteilung | NE4 Glasfaserausbau
TLI-Technik GmbH
Im Auftrag der RheinFibre GmbH
OXG Glasfasernetz
```
Standardtext:
```
Guten Tag {{kontaktname}},

bevor Ihr Objekt {{adresse}} Glasfaser bekommt, sieht sich ein Mitarbeiter von uns das Gebäude an: wo die Leitungen verlaufen können und wie wir in Keller und Treppenhaus kommen. Das ist die Glasfaser-Erkundung.

Wir schlagen Ihnen diesen Termin vor:
{{terminvorschlag}}
Passt der Termin, bestätigen Sie ihn mit einem Klick:
{{bestaetigungslink}}
Passt er nicht, wählen Sie hier einen anderen:
{{buchungslink}}

Die Erkundung dauert etwa eine Stunde. Bitte sorgen Sie dafür, dass eine Ansprechperson vor Ort ist, die uns Keller und Treppenhaus zeigen kann.

Mit freundlichen Grüßen
```

#### `erkundung_bestaetigung` – Betreff: `OXG Glasfaserausbau – Bestätigung Ihres Auskundungstermins am {{termin}}` (Standard: `Ihr Termin zur Glasfaser-Erkundung am {{termin}} ist bestätigt`)
```
{{anrede}},

vielen Dank für Ihre Terminbuchung. Hiermit bestätigen wir den Termin zur technischen Auskundung für das Objekt {{adresse}}:

{{termin}}

Die Auskundung dauert in der Regel etwa eine Stunde. Bitte stellen Sie sicher, dass uns zum vereinbarten Zeitpunkt Zugang zu den relevanten Gebäudebereichen ermöglicht wird, insbesondere zu den Kellerräumen, dem Hausanschlussbereich, den Treppenhäusern sowie gegebenenfalls vorhandenen Technik- und Installationsschächten. Sollten Sie den Termin nicht persönlich wahrnehmen können, kann selbstverständlich auch eine von Ihnen beauftragte Vertrauensperson vor Ort sein.

Falls Ihnen der Termin doch nicht passt, können Sie ihn über den folgenden Link ändern oder absagen:

{{buchungslink}}

Mit freundlichen Grüßen

Terminierungsabteilung | NE4 Glasfaserausbau
Boxler GmbH
Im Auftrag der RheinFibre GmbH
Glasfasernetz: OXG Glasfaser GmbH
E-Mail: <Terminpostfach>
```
Standardtext:
```
Guten Tag {{kontaktname}},

Ihr Termin zur Glasfaser-Erkundung für {{adresse}} ist bestätigt: {{termin}}.

Die Erkundung dauert etwa eine Stunde. Bitte sorgen Sie dafür, dass eine Ansprechperson vor Ort ist, die uns Keller und Treppenhaus zeigen kann. Wenn Ihnen der Termin doch nicht passt, können Sie ihn hier ändern oder absagen:

{{buchungslink}}

Mit freundlichen Grüßen
```

#### `erkundung_erinnerung_1` – Betreff: `OXG Glasfaserausbau – Erinnerung: Terminvereinbarung zur technischen Auskundung` (Standard: `Erinnerung: Glasfaser-Erkundung in {{adresse}}`)
```
{{anrede}},

vor einigen Tagen haben wir Sie im Rahmen des Glasfaserausbaus der OXG Glasfaser GmbH über die technische Auskundung für {{adresse}} informiert. Bisher ist dafür noch kein Termin vereinbart.

Bitte bestätigen Sie den vorgeschlagenen Termin mit einem Klick oder wählen Sie einen anderen Termin mit Datum und Uhrzeit:

{{objektliste}}

Sollten Sie den Termin nicht persönlich wahrnehmen können, kann selbstverständlich auch eine von Ihnen beauftragte Vertrauensperson, beispielsweise ein Hausmeister oder Objektbetreuer, vor Ort sein.

Sollten Sie nicht die richtige Ansprechperson für dieses Objekt sein oder Fragen zum Ablauf haben, antworten Sie einfach auf diese E-Mail.

Mit freundlichen Grüßen

Terminierungsabteilung | NE4 Glasfaserausbau
Boxler GmbH
Im Auftrag der RheinFibre GmbH
Glasfasernetz: OXG Glasfaser GmbH
E-Mail: <Terminpostfach>
```
Standardtext:
```
Guten Tag {{kontaktname}},

für die Glasfaser-Erkundung in {{adresse}} steht die Terminwahl noch offen.

Unser Terminvorschlag für Sie:
{{terminvorschlag}}
Passt der Termin, bestätigen Sie ihn mit einem Klick:
{{bestaetigungslink}}
Passt er nicht, wählen Sie hier einen anderen:
{{buchungslink}}

Die Erkundung dauert etwa eine Stunde. Falls wir die falsche Ansprechperson haben, antworten Sie einfach auf diese E-Mail.

Mit freundlichen Grüßen
```

#### `erkundung_erinnerung_2` – Betreff: `OXG Glasfaserausbau – Letzte Erinnerung: technische Auskundung für {{adresse}}` (Standard: `Letzte Erinnerung: Glasfaser-Erkundung in {{adresse}}`)
```
{{anrede}},

für {{adresse}} ist bisher leider noch kein Termin zur technischen Auskundung vereinbart.

Die Auskundung ist Voraussetzung für den weiteren Glasfaserausbau der OXG Glasfaser GmbH: Ohne sie können die Leitungswege im Gebäude nicht geplant und die Installation nicht vorbereitet werden.

Bitte melden Sie sich bis zum {{frist}}: Bestätigen Sie den vorgeschlagenen Termin mit einem Klick oder wählen Sie einen anderen Termin mit Datum und Uhrzeit:

{{objektliste}}

Haben Sie Fragen oder sind Sie nicht die richtige Ansprechperson für dieses Objekt, antworten Sie bitte einfach auf diese E-Mail.

Mit freundlichen Grüßen

Terminierungsabteilung | NE4 Glasfaserausbau
Boxler GmbH
Im Auftrag der RheinFibre GmbH
Glasfasernetz: OXG Glasfaser GmbH
E-Mail: <Terminpostfach>
```
Standardtext:
```
Guten Tag {{kontaktname}},

für die Glasfaser-Erkundung in {{adresse}} haben wir bisher keine Terminwahl erhalten. Bitte melden Sie sich innerhalb der nächsten sieben Tage.

Unser Terminvorschlag für Sie:
{{terminvorschlag}}
Passt der Termin, bestätigen Sie ihn mit einem Klick:
{{bestaetigungslink}}
Passt er nicht, wählen Sie hier einen anderen:
{{buchungslink}}

Ohne Erkundung können wir die Glasfaser für Ihr Gebäude nicht planen.

Mit freundlichen Grüßen
```

#### `erkundung_storno` – Betreff: `OXG Glasfaserausbau – Ihr Auskundungstermin am {{termin}} wurde abgesagt` (Standard: `Ihr Termin zur Glasfaser-Erkundung am {{termin}} wurde abgesagt`)
```
{{anrede}},

Ihr Termin zur technischen Auskundung für das Objekt {{adresse}} am {{termin}} wurde abgesagt.

Die Auskundung ist für den weiteren Glasfaserausbau der OXG Glasfaser GmbH weiterhin erforderlich. Bitte wählen Sie über den folgenden Kalenderlink einen neuen Termin aus:

{{buchungslink}}

Wenn Sie Fragen haben oder den neuen Termin lieber persönlich abstimmen möchten, antworten Sie einfach auf diese E-Mail. Wir melden uns dann bei Ihnen.

Mit freundlichen Grüßen

Terminierungsabteilung | NE4 Glasfaserausbau
Boxler GmbH
Im Auftrag der RheinFibre GmbH
Glasfasernetz: OXG Glasfaser GmbH
E-Mail: <Terminpostfach>
```
Standardtext:
```
Guten Tag {{kontaktname}},

Ihr Termin zur Glasfaser-Erkundung für {{adresse}} am {{termin}} ist abgesagt.

Die Erkundung steht weiterhin an. Sie können jederzeit einen neuen Termin wählen:

{{buchungslink}}

Wenn Sie das lieber persönlich klären möchten, antworten Sie einfach auf diese E-Mail — dann melden wir uns bei Ihnen.

Mit freundlichen Grüßen
```

#### `erkundung_ersatz` – Betreff: `OXG Glasfaserausbau – Neuer Terminvorschlag für die technische Auskundung` (kein Standard)
```
{{anrede}},

der Ihnen vorgeschlagene Termin zur technischen Auskundung für das Objekt {{adresse}} kann leider nicht stattfinden.

Wir schlagen Ihnen deshalb diesen neuen Termin vor:
{{terminvorschlag}}
Bitte bestätigen Sie den Termin mit einem Klick:
{{bestaetigungslink}}
Passt der Termin nicht, wählen Sie hier einen anderen Termin mit Datum und Uhrzeit:
{{buchungslink}}

Sollten Sie den Termin nicht persönlich wahrnehmen können, kann selbstverständlich auch eine von Ihnen beauftragte Vertrauensperson, beispielsweise ein Hausmeister oder Objektbetreuer, vor Ort sein.

Wenn Sie Fragen haben oder den Termin lieber persönlich abstimmen möchten, antworten Sie einfach auf diese E-Mail. Wir melden uns dann bei Ihnen.

Mit freundlichen Grüßen

Terminierungsabteilung | NE4 Glasfaserausbau
Boxler GmbH
Im Auftrag der RheinFibre GmbH
Glasfasernetz: OXG Glasfaser GmbH
E-Mail: <Terminpostfach>
```

#### `erkundung_zweite_runde` – Betreff: `OXG Glasfaserausbau – Wir sind wieder in Ihrem Gebiet: Termin zur technischen Auskundung` (kein Standard)
```
{{anrede}},

im Rahmen des Glasfaserausbaus der OXG Glasfaser GmbH hatten wir Sie um einen Termin zur technischen Auskundung für {{adresse}} gebeten. Bisher ist dafür noch kein Termin vereinbart.

Unsere Techniker sind am {{termin}} wieder in Ihrem Gebiet. Diesen Termin haben wir für Sie vorgesehen. Bitte bestätigen Sie ihn oder wählen Sie einen anderen Termin in Ihrem Gebiet:

{{buchungslink}}

Sollten Sie den Termin nicht persönlich wahrnehmen können, kann selbstverständlich auch eine von Ihnen beauftragte Vertrauensperson, beispielsweise ein Hausmeister oder Objektbetreuer, vor Ort sein.

Sollten Sie nicht die richtige Ansprechperson für dieses Objekt sein oder Fragen zum Ablauf haben, antworten Sie einfach auf diese E-Mail.

Mit freundlichen Grüßen

Terminierungsabteilung | NE4 Glasfaserausbau
Boxler GmbH
Im Auftrag der RheinFibre GmbH
Glasfasernetz: OXG Glasfaser GmbH
E-Mail: <Terminpostfach>
```

**Angehängte Fußzeilen** (jede Mail, aktuell):
```
Falls Mobil nicht erreichbar bitte per WhatsApp kontaktieren.

Ihr Ansprechpartner: <Ansprechpartner TLI>, Tel. <Telefon TLI>, E-Mail <E-Mail Ansprechpartner>
```

**Logos:** Kopf links (Netzbetreiber-Logo) und rechts (Firmenlogo), PNG.

**Beobachtetes Rendering** (aus zitierten Mails): Absenderanzeige „Terminierung <Terminpostfach>“. Die Terminbox trägt die Beschriftung „Ihr Termin“ bzw. „Unser Terminvorschlag“. Die Slots der Erkundung sind 30 Minuten lang (z. B. „14:00–14:30 Uhr“).

### 3.5 Mail-Leiter (Follow-up) – Erkundung (im Betrieb genutzt) und Installation

Abgeleitet aus Terminarten-Werten, Schalter-Texten, Protokoll (`vorschlaege_erneuert_lauf`, `terminplan_nachschub_lauf`, `erkundung_angefragt`) und den Postausgängen aller 9.157 Objekte:

| Stufe | Erkundung | Installation | Zeitpunkt |
|---|---|---|---|
| 0 | `erkundung_anfrage` | `erstanschreiben` | bei Freigabe eines Terminplans (`/vorgang/start`) oder im werktäglichen Dauerlauf („ab morgen früh“). `erste_stufe_in` = 15 min (Bedeutung siehe F11) |
| 1 | `erkundung_erinnerung_1` | `erinnerung_1` | `stufen_abstand` nach Stufe 0: Erkundung 2 Tage (beobachtet 534× 2,0 d, 70× 3,0 d), Installation 3 Tage |
| 2 | `erkundung_erinnerung_2` | `erinnerung_2` | weitere 2 (bzw. 3) Tage (beobachtet 326× 2,0 d, 52× 3,0 d) |
| danach | Anrufliste „Rückruf: zweite Erinnerung unbeantwortet“ (Objektstatus `erinnerung_2`) | dito | – |
| Erneuerung | **neue `erkundung_anfrage`** mit neuem Slot und neuem Link, danach erneut Erinnerung 1/2 | (Installation: analog) | werktags 20:00 für Vorschläge, die ohne Antwort verstrichen sind (Antwortfrist 4 Tage abgelaufen oder Slot-Tag vorbei), höchstens `vorschlag_erneuern_max` (= 1) Mal je Objekt; danach „am Limit (Mensch dran)“ |

- R60: **Anzahl Mails ohne Reaktion:** 3 je Runde (Anfrage + 2 Erinnerungen). Mit 1 Erneuerung also bis zu 6 Mails. Beobachtet wurden aber Folgen bis 12 Mails, etwa Anfrage-E1-E2-Anfrage-E1-E2-Anfrage-… (F7).
- R61: **Stopp-Bedingungen** der Leiter: Buchung über den Link oder per Klärfall; Antwortmail (erzeugt Klärfall, KI-Auswertung); Kontaktsperre (`leiter_beendet_kontakt_sperre` = „Erinnerungen wegen Kontaktsperre beendet“); manueller Stopp (`leiter_gestoppt` = „Erinnerungen gestoppt“, `/vorgang/stopp`); fehlende freigegebene Vorlage (`leiter_vorlagen_fehlen`); Unzustellbarkeit (Status `kontakt_ungueltig`); Projekt ruht; Objekt unter „Erstkontakt ab WE“ (nur vor dem Start); `leiter_laeuft_bereits` verhindert einen Doppelstart.
- R62: **Sammelmails je Kontakt** („Bündel“): Hat ein Kontakt mehrere offene Objekte, bekommt er **eine** Mail je Stufe mit `{{objektliste}}`, je Objekt mit eigenem Vorschlag und Link. Beobachtet: Bündel mit 2 bis 21 Objekten. Ein Objekt fällt aus dem Bündel, sobald es nicht mehr offen ist („nicht mehr dabei“). Abschlussgründe: `versandt` „Alle Mails der Leiter sind verschickt.“, `ein_objekt` „Aufgelöst: nur noch ein Objekt war offen, es läuft mit eigener Leiter weiter.“, `kein_offenes_objekt`, `notbremse` „Aufgelöst: die Bündelung ist ausgeschaltet, jedes Objekt bekommt wieder seine eigene Mail.“ Neue Vorschläge an einen Kontakt mit laufendem Bündel kommen in die nächste Sammelmail („Die Vorschläge sind in den nächsten Sammelmails enthalten“). Erfordert ein Plan eine zusätzliche Mail an einen Kontakt mit offenem Klärfall, wird das Objekt übersprungen (`zusaetzliche_kontaktmail`).
- R63: **Tagesgrenzen:** Der Dauerlauf („Terminplan laufend fortsetzen“) je Projekt und Terminart hat `max_je_tag` (1–500, Standard 50; aktuell Erkundung in einem Projekt 150, Installation 50) und `horizont_tage` (7–90, Standard 21; Erkundung 21, Installation 30). Er läuft nur werktags, und jede Mail geht ohne weiteren Klick hinaus. Überspringgründe im Lauf: `weniger_we_als_erstkontakt_ab_we`, `kontakt_gesperrt`, `kontakt_ist_keine_mailadresse`, `zusaetzliche_kontaktmail`, `installation_nicht_freigegeben`, kein freier Erkunder-Termin. Für Erinnerungen und Erneuerungen gibt es **keine** Tagesgrenze.
- R64: **Postausgang-Zustände** (`outbox.state`): `pending` „Wartet auf Versand“, `draft_created` „Entwurf angelegt“, `draft_unknown` „Entwurf unklar — vor jedem erneuten Senden abgleichen“, `send_submitted`/`sent` „Gesendet“, `delivery_unknown` „Zustellung unklar — Rückmeldung abwarten, nicht blind wiederholen“, `failed` „Versand fehlgeschlagen“, `reconciled` „Abgeglichen“, `superseded` „Nicht gesendet — überholt“. Eine eingereihte Mail ohne gültige Vorlagenfreigabe wird `superseded`.
- R65: **Abendmail an Erkunder** (Schalter): ab 18 Uhr nach dem letzten Termin, Liste der Besuche ohne Ergebnis. **Vorabendmail mit Tageslink**: 18 Uhr, nur wenn Termine anstehen.
- R66: **Anruflisten-Mail an Mitarbeiter**: S4b.
- R67: **Kalenderzusage:** Nimmt der Eigentümer die ICS-Einladung an (`inbound_kalender_zusage`), bucht das System bei eingeschaltetem Schalter automatisch, sonst entsteht ein Klärfall. `inbound_kalender_bereits_bestaetigt`: Zusage zu einem schon bestätigten Termin.

### 3.6 Weitere Enums

- Objektstatus: `neu`, `in_terminierung`, `erinnerung_1`, `erinnerung_2`, `terminiert`, `eskaliert`, `kontakt_ungueltig`, `abgelehnt`, `storniert`, `zugang_gescheitert`, `erledigt`.
- Erkundungsstand: `offen` („fehlt“/„offen“), `in_terminierung` („Termin in Klärung“/„angefragt, Antwort offen“), `terminiert` („Termin steht“/„Termin bestätigt“), `erkundet`, `nicht_noetig`. Ergebnis: `offen`, `erfasst`, `kein_zugang`, `nicht_noetig`.
- Support: Art `stoerung|fehler|frage|wunsch`; Bereich `datenuebernahme|versand|buchungsseite|tagesuebersicht|cockpit|sonstiges`; Status `offen|in_arbeit|geloest`.
- Verbindung: Quelle `mandant|umgebung|fehlt`; Testgrund `ok|graph_fehler|unvollstaendig|nicht_konfiguriert|veraltet`.
- M365-Konto: `nicht_eingerichtet|verbunden|neu_anmelden|getrennt`.
- Rolle: `admin|operator`. Protokoll-Akteure: `operator|kunde|system|graph|agent|betrieb|erkunder`.
- 2FA-Kanal `email|sms`; Fehlerarten `code_falsch|code_abgelaufen|zu_frueh|zu_viele_versuche|nicht_gesendet|unbekannt`.
- API-Fehlerabbildung (R68): 401/403 → `nicht_angemeldet` (403 `forbidden_role` → `keine_berechtigung`), 404 → `nicht_gefunden`, 409 mit `stale_object|stale_rule|stale_template|plan_veraltet|proposal_mismatch|invalid_transition` → `veraltet`, sonst `konflikt`, 422 `requires_manual_decision` → `manuell_entscheiden`, 400/422 → `ungueltige_eingabe` (mit `field_errors[{field,message}]`), sonst `server`. Fehlerkörper `{error{code, message, correlation_id, field_errors}}`.

### 3.7 Vorgang-Läufe (Kommunikations-Steuerung)

`GET /api/v1/vorgang/laeufe` → `{laeufe[{lauf, art, objekte, seit, projekte[], listen[]}], gestoppte[{… , einzeln, adresse, gestoppt_am, mails_draussen, offene_vorschlaege}], verwaltung[Namen]}`. Aktuell laufen 5 Erkundungs-Läufe, 1 Einzelvorschlag ist gestoppt. Stopp: `POST /vorgang/stopp {expected_version:1, lauf}`. Hinweis: „Offene Vorschläge und ihre Links bleiben gültig, der Eigentümer kann weiter buchen, die Termine bleiben belegt. Für diese Objekte gibt es keine Anruf-Erinnerung mehr, auch nicht für schon Angeschriebene.“ Vorschläge stornieren: `POST /vorgang/stopp/vorschlaege {expected_version:1, lauf, erwartet}` → `{storniert, links_entwertet, zurueck_auf_neu, nicht_storniert}`. Dauerlauf: `GET /vorgang/dauerlauf?projekt_id&art`, `GET /vorgang/dauerlaeufe?art`, `PUT /vorgang/dauerlauf {expected_version, projekt_id, art, aktiv, max_je_tag?, horizont_tage?}`. Entwurf und Freigabe: `POST /vorgang/entwurf`, `POST /vorgang/start {expected_version, plan_hash, …}` (abgelehnt, wenn sich der Plan geändert hat). Details im Bereich Playbook/Terminplan.

---

## 4. Endpunkte

Alle unter `/api/v1`, Cookie-Sitzung. Schreibende Aufrufe tragen `X-CSRF-Token` und meist `Idempotency-Key`. Optimistische Sperre per `expected_version`.

| Methode | Pfad | Zweck | Request | Response |
|---|---|---|---|---|
| GET | `/einstellungen` | Mandanten-Einstellungen | – | `{settings, version, hinweise[], standardwerte[]}` |
| PUT | `/einstellungen` | speichern | `{expected_version, settings}` | wie GET + `wirkung` |
| POST | `/einstellungen/tagfolgen` | Folgen von Feiertagen/Sperrzeiten | `{zeitraeume[{von,bis}]}` | `{vorschlaege_ersetzen, termine_umbuchen}` |
| POST | `/kapazitaet/erzeugen` | Trupp-/Erkunder-Tage erzeugen (Vorschau/Lauf) | `{expected_version, von, bis, ausfuehren}` | `{dry_run, von, bis, trupp_tage{…}, slots{…}, arbeitstage, wellen_zuordnung[], warnungen[], erkunder{…}}` |
| GET | `/einstellungen/schalter` | KI/Automatik/Betriebsschalter | – | `{version, ki, automatik, verfuegbar, umbau}` |
| PUT | `/einstellungen/schalter` | Schalter setzen | `{expected_version, ki{3}, automatik{3}}` | wie GET |
| GET | `/einstellungen/anruf-meldung` | Empfänger der Anruf-Mails | – | `{version, empfaenger[], konten[], melden_ab, intervall_minuten, ab_stunde, bis_stunde, max_empfaenger}` |
| PUT | `/einstellungen/anruf-meldung` | Empfänger speichern | `{expected_version, empfaenger[]}` | wie GET |
| GET | `/einstellungen/logos` | Logo-Metadaten | – | `{links|rechts: {content_type, groesse, sha256, geaendert_am}|null}` |
| PUT | `/einstellungen/logos/{links|rechts}` | Logo hochladen (Rohdaten) | Body = Datei, `Content-Type` png/svg | wie GET |
| DELETE | `/einstellungen/logos/{links|rechts}` | Logo entfernen | – | wie GET |
| GET | `/einstellungen/logos/{pos}?v=<sha>[&projekt_id=]` | Logo-Bild | – | Bild |
| GET | `/projekte/{id}/auftritt` | Projekt-Absender | – | `{name, projekt_id, haupt_id, version, werte{k:{wert, herkunft}}}` |
| PUT | `/projekte/{id}/auftritt` | Projektwert setzen/zurücksetzen | `{expected_version, schluessel, wert|null|{content_type, inhalt}}` | – |
| GET | `/projekte/{id}/tourtage` | Tourtage-Status | – | `{projekt_id, aktiv, betriebsfreigabe, vorschlaege, termine, folgen, version}` |
| PUT | `/projekte/{id}/tourtage` | Tourtage schalten | `{aktiv, expected_version, vorschlaege, termine}` | – |
| GET | `/vorlagen[?projekt_id=]` | Vorlagen + Katalog | – | `{items[], placeholders[], appended_footer_lines[], fallback_without_proposal, header_logos[]}` |
| PUT | `/vorlagen/{id}` | Text speichern / Vererbung zurücksetzen | `{subject, text, expected_version}` bzw. `{expected_version, zuruecksetzen:true}` | – |
| POST | `/vorlagen/{id}/freigabe` | freigeben/zurückziehen | `{approved, expected_version}` | – |
| GET | `/terminarten` | Leiter-Parameter je Art | – | `{items[{art, termin_dauer_minuten, erste_stufe_in, stufen_abstand, link_gueltigkeit, antwortfrist, version, wirksam{}, standard{}}], erkundung_aktiv, erkundung_bereit{…}}` |
| GET | `/verbindung` | M365-Verbindung | – | `{version, verbunden, konfiguration{…}, effektiv{…}, consent{verfuegbar, link, hinweis}}` |
| PUT | `/verbindung` | Werte speichern | `{expected_version, graph_tenant_id?, mailbox?, sharepoint_site_id?, consent_erteilt?}` | wie GET |
| POST | `/verbindung/test` | Lesetest Postfach | `{}` | `{ok, grund, meldung, geprueft_am, mailbox, graph_tenant_id}` |
| GET | `/verbindung/consent` (Redirect-Ziel, Server) | Rückkehr vom Admin-Consent | `?tenant=…&admin_consent=…` | Weiterleitung (nicht im Client) |
| GET | `/m365/konto` | Assistenten-Konto | – | `{status, upn, verbunden_am, letzter_refresh_am, letzter_fehler, mit_mail, fehlende_rechte[], fehlend[], version}` |
| POST | `/m365/konto/anmelden` | OAuth-Start | `{expected_version, upn, mit_mail, mit_kalender?}` | `{url}` |
| POST | `/m365/konto/test` | Test | – | `{ok, upn, meldung}` |
| POST | `/m365/konto/trennen` | Trennen | `{expected_version}` | `{version}` |
| GET | `/me` | Sitzung/Benutzer | – | `{csrf_token, expires_at, operator{…}, umbau_schalter{…}}` |
| PUT | `/me/projekt` | aktuelles Projekt merken | `{expected_version, projekt_id}` | `{aktuelles_projekt_id}` |
| GET | `/me/sitzungen` | Sitzungen | – | `{items[{id, geraet, angemeldet_am, zuletzt_aktiv, aktuelle}]}` |
| POST | `/me/abmelden-ueberall` | alle Sitzungen beenden | – | – |
| GET | `/me/geraete` | gemerkte Geräte | – | `{items[{id, name, erstellt_am, bekannt_bis, zuletzt_genutzt_am, dieses_geraet}]}` |
| POST | `/me/geraete/{id}/vergessen` | Gerät vergessen | – | – |
| POST | `/me/geraete/vergessen` | alle vergessen | – | – |
| GET | `/me/zweiter-faktor` | 2FA-Status | – | `{pflicht, wirksam, kanaele{email,sms}, mobil_maskiert, warnung_fuer_admin}` |
| PUT | `/me/mobil` | Mobilnummer setzen/entfernen | `{mobil}` | 200 / 202 `{challenge_id, ziel_maskiert, laeuft_ab}` / 502 |
| POST | `/me/mobil/bestaetigen` | SMS-Code bestätigen | `{challenge_id, code}` | `{mobil_maskiert}` |
| POST | `/login` | Anmelden | `{email, password}` | 200 Sitzung / 202 `{zweiter_faktor{…}}` / 401 / 429 / 503 |
| POST | `/login/code` | 2FA-Code prüfen | `{challenge_id, code, geraet_merken}` | Sitzung / Fehler |
| POST | `/login/code/erneut` | Code neu senden | `{challenge_id, kanal?}` | 202 `{zweiter_faktor}` |
| POST | `/logout` | Abmelden | – | – |
| GET | `/support/meldungen[?status=]` | Meldungen | – | `{items[…]}` |
| POST | `/support/meldungen` | neue Meldung | `{expected_version:1, art, bereich, beschreibung, beispiel, seite}` | Meldung |
| POST | `/support/meldungen/{id}/rueckmeldung` | Antwort | `{expected_version, text}` | Meldung |
| POST | `/support/meldungen/{id}/status` | Status | `{expected_version, status}` | Meldung |
| GET | `/kontakt-sperrliste[?kontakt=&aufheben=]` | Sperrliste / Vorschau Anzahl | – | `{items[]}` / `{objekte}` |
| POST | `/kontakt-sperrliste` | Kontakt sperren/entsperren | `{kontakt, erwartet, aufheben}` | `{satz}` |
| GET | `/erkunder/{id}/tageslinks[?tag=]` | Tageslinks | – | `{items[…]}` |
| POST | `/erkunder/{id}/tageslinks` | Link ausstellen | `{expected_version:1, tag, ersetzen}` | Tageslink inkl. `link` (einmalig) |
| POST | `/tageslinks/{id}/sperren` | Link sperren | `{expected_version}` | Tageslink |
| GET | `/vorgang/laeufe` | laufende/gestoppte Läufe | – | siehe 3.7 |
| POST | `/vorgang/stopp` | Lauf stoppen | `{expected_version:1, lauf}` | Stopp-Ergebnis |
| POST | `/vorgang/stopp/vorschlaege` | Vorschläge stornieren | `{expected_version:1, lauf, erwartet}` | `{storniert, links_entwertet, zurueck_auf_neu, nicht_storniert}` |
| GET/PUT | `/vorgang/dauerlauf`, GET `/vorgang/dauerlaeufe?art=` | Terminplan laufend fortsetzen | siehe 3.7 | siehe 3.7 |
| GET | `/heute` | u. a. `fehlende_angaben[]`, `postfach{aktiv}`, `support_offen`, `m365_hinweise[]` | – | – |
| öffentlich | `https://<Buchungsdomain>/booking/<token>[?vorschlag=1]` | Buchungsseite | – | HTML (nicht im Archiv) |
| öffentlich | Tageslink (Pfad unbekannt) | Erkunder-Tagesseite | – | HTML (nicht im Archiv) |

Die in `api_endpunkte.txt` fehlenden, aber im Bundle aufgebauten Pfade (`/m365/konto/anmelden|test|trennen`, `/support/meldungen/{id}/rueckmeldung|status`) sind oben ergänzt.

---

## 5. Schwächen / Fehler (mit Belegen)

**F1 – Checkliste zeigt „Alles eingerichtet.“, obwohl Hinweise offen sind.** `/heute.fehlende_angaben` enthielt `{code: "pausierte_vorschlaege", ziel: "import"}`. Die Einstellungs-Checkliste filtert auf 4 Ziele und meldete trotzdem „Alles eingerichtet.“ (desktop_18).

**F2 – Absender-Marke wechselt innerhalb derselben Leiter.** `erkundung_anfrage` schreibt im Text „hat uns als **Boxler GmbH** … beauftragt“, unterschreibt aber mit „**TLI-Technik GmbH** … OXG Glasfasernetz“. Alle Folgemails unterschreiben mit „Boxler GmbH … Glasfasernetz: OXG Glasfaser GmbH“. Das Absenderpostfach gehört TLI. Für Eigentümer ist unklar, wer schreibt (Phishing-Anmutung).

**F3 – `{{objektliste}}` mitten im Satz zerstört die Erstmail.** Die Anfrage enthält „… Ihrer Immobilie in der {{objektliste}} vereinbaren.“ Gerendert wird daraus: „… in der <Adresse> (9 Wohneinheiten · Referenz …) / Unser Terminvorschlag / … / [Diesen Termin bestätigen] / [Anderen Termin wählen] vereinbaren.“ (zitierte Mail im Archiv). Die Validierung (R22) erkennt nicht, dass der Platzhalter im Fließtext steht. Zusätzlich doppelt sich der Buchungslink („Termin auswählen“ unten).

**F4 – Widersprüchliche Erneuerungszahl.** Der Automatik-Text sagt fest „höchstens zweimal je Objekt“. Eingestellt ist `vorschlag_erneuern_max = 1`, und „Termine & Trupps“ sagt korrekt „Nach einer Erneuerung …“. Der Text ist hartkodiert.

**F5 – Abhängige Schalter nicht konsistent erzwungen.** „Klare Zusagen“ setzt „Antworten auswerten“ voraus (R13). Das Ausschalten der Antwortauswertung bei eingeschalteten Zusagen ist aber nicht gesperrt. Ergebnis ist ein unklarer Zustand.

**F6 – Dauer-Widersprüche Erkundung.** Terminart Erkundung: 30 Minuten **inklusive Fahrt**. Gerenderte Slots sind 30 Minuten lang (z. B. 14:00–14:30). Alle Mailtexte sagen „dauert (in der Regel) etwa eine Stunde“. Der Standardwert in Terminarten ist 60. Das Erstanschreiben der Installation sagt „etwa einen halben Tag“, obwohl der Platzhalter `{{dauer}}` existiert und die Kapazität mehrtägige Objekte kennt.

**F7 – Übermäßige Mailfolgen trotz Grenze 1.** Postausgänge zeigen bis zu 12 Mails je Objekt (Anfrage/E1/E2 bis zu 4 Runden), obwohl `vorschlag_erneuern_max=1`. Mögliche Ursachen: neue Terminpläne starten neue Leitern, Erneuerung je Bündel statt je Objekt. Kein harter Deckel „max. Mails je Kontakt“.

**F8 – Zeitfenster lassen sich nicht löschen.** Nur Deaktivieren ist möglich. Aktuell liegen 5 tote Fenster (08–16) neben 5 aktiven. Bei Fehlern wächst die Liste ohne Ende.

**F9 – Feiertagsliste unvollständig und uneinheitlich.** Heiligabend (kein gesetzlicher Feiertag) steht nur für 2026 drin, nicht für 2027. Silvester fehlt. Die Liste endet am 26.12.2027, ab 2028 entstehen Trupp-Tage an Feiertagen. Es gibt keinen Import nach Bundesland. Sperrzeiten gelten laut Assistent mandantenweit für Erkundung **und** Installation; eine Sperre je Terminart oder Ressource fehlt.

**F10 – Absendername wirkungslos.** Eingestellt ist „TLI Technik Terminierung“. Alle zitierten Mails zeigen als Absender „Terminierung <Terminpostfach>“, also den Postfachnamen aus M365. Die Vorschau sagt „Von: Terminierung (Absenderpostfach …)“. Das Feld suggeriert eine Wirkung, die es nicht gibt.

**F11 – „Erste Erinnerung nach dem Start: 15 Minuten“ ist irreführend.** Die erste Erinnerung kam nachweislich nach 2 Tagen. Die 15 Minuten sind offenbar der Versandverzug der **ersten** Mail, also die Stornierbarkeit nach dem Start.

**F12 – Zählwidersprüche bei Erkundungsvorlagen.** Der Vorlagen-Reiter sagt „7 von 7 freigegeben“, `/terminarten.erkundung_bereit` sagt `vorlagen_noetig: 5`. `erkundung_ersatz` und `erkundung_zweite_runde` sind für die Bereitschaft nicht nötig, werden aber als nötig gezählt. `erkundung_zweite_runde` und beide `ersatz`-Vorlagen wurden **nie** versendet. Die Erneuerung verschickt stattdessen erneut die Anfrage („vor einigen Tagen haben wir Sie …“ passt dann nicht).

**F13 – Freigabe-Garantie durchbrochen.** Laut UI hebt jede Änderung die Freigabe auf (R25). Der Betrieb hat `erkundung_zweite_runde` und `erkundung_ersatz` aber mit Status „freigegeben → freigegeben“ geändert (Protokoll `vorlage_gespeichert`, Akteur `betrieb`). Texte gingen also ungelesen in den Versand.

**F14 – Konfliktauflösung zeigt den fremden Text nicht.** Wörtlich: „den fremden Text zeigt dieser Schirm noch nicht“. Der Nutzer überschreibt blind.

**F15 – Platzhalter-Katalog doppelt gepflegt.** Der Client-Notkatalog hat 12 Einträge, der Server 14 (`zeitraum`, `dauer` fehlen). Die `frist`-Bedeutung weicht ab.

**F16 – Betriebsschalter-Liste im Client unvollständig.** Der Client kennt 20 Schalter. Der Server liefert 22 (`erkunder_abendmail`, `hinweis_spalte` fehlen im Client und werden als `false` gelesen).

**F17 – Assistent ändert Einstellungen ohne Klick.** Die Aktion `einstellung_setzen` hat die Stufe „direkt“ (WE-Regel, Anruf-Vorlauf). Absender und Schalter brauchen dagegen einen Knopf. Freigabe-Karten darf **jeder** Mitarbeiter klicken (R45), auch Nicht-Admins, obwohl die Einstellungen sonst nur Admins ändern.

**F18 – Impressum/Datenschutz lassen sich nicht leeren und fehlen in Mails.** Der Client sendet `impressum`/`datenschutz` nur, wenn sie nicht leer sind. Ein Leeren wird nie übertragen. Keine archivierte Mail enthält Impressum oder Pflichtangaben der GmbH (Sitz, Registergericht, Geschäftsführung), obwohl es geschäftliche Massenmails sind.

**F19 – Versteckte Schlüssel gehen beim Speichern ggf. verloren.** `tour_horizont_tage` und `buchungsseite_horizont_tage` kommen vom Server, werden vom Client aber nicht zurückgesendet (PUT schickt ein neu gebautes Objekt). Ob der Server sie dann auf Standard zurücksetzt, ist unklar. Sie sind in keiner UI pflegbar.

**F20 – Consent ist Selbstauskunft, Änderungen brauchen einen Neustart.** „Der Admin-Consent wurde erteilt“ ist eine Checkbox ohne Prüfung. Der Test prüft nur Lesen, nicht Senden. Wörtlich: „Der Versandprozess übernimmt Änderungen erst nach einem Neustart durch den Betreiber.“ Das Label „Zuletzt erfolgreich geprüft am“ zeigt `verbunden_seit` (Zeitpunkt des Speicherns), nicht den letzten Test.

**F21 – SharePoint-Site gehört der Agentur.** Die wirksame SharePoint-Site kommt aus der Betreiber-Konfiguration auf einem Tenant der Agentur (`<SharePoint-Host>` der Agentur). Tagesreports und Aushänge des Kunden lagen damit außerhalb seines Tenants. Datenschutz/AVV-Risiko, beim Abschalten Datenverlust.

**F22 – Support-Prozess ohne Verlauf.** Pro Meldung gibt es nur **eine** Rückmeldung (`erste_rueckmeldung_text`); jede weitere Antwort überschreibt sie. Kein Dialog. Der Kunden-Admin sieht im Cockpit selbst die Felder „Antwort senden“ und die Statusknöpfe (kann eigene Meldungen auf „Gelöst“ setzen). Zwei Fehlermeldungen wurden am 02.12. um 03:19 in einem Rutsch auf „Gelöst“ gesetzt, **ohne jede Rückmeldung** („Noch keine Rückmeldung.“, desktop_17). Die 8-Stunden-Frist ignoriert Feiertage.

**F23 – Kontoverwaltung fehlt.** Kein „Passwort vergessen“, keine Passwortänderung, keine Benutzerverwaltung im Cockpit (Konten tauchen nur in der Anruf-Meldung auf), keine Rollenpflege.

**F24 – Sitzungen nur pauschal beendbar.** Es gibt nur „Überall abmelden“, kein Beenden einzelner Sitzungen. Die Sitzungsliste zeigt keine IP und keinen Ort.

**F25 – 2FA im Betrieb aus.** `zweiter_faktor_pflicht=false`, keine Kanäle. Admin-Konten mit Zugriff auf 9.157 Eigentümerkontakte waren nur per Passwort geschützt. Die Pflicht schaltet nur der Betrieb.

**F26 – Mails zu ungünstigen Zeiten.** Postausgänge wurden auch Sa/So angelegt (473 von 2.287) und nachts (23–01 Uhr: rund 200). Beispiel aus dem Archiv: eine Erinnerung am Sonntag 20:16. Eine letzte Erinnerung um 21:44 schlägt einen Termin am **nächsten Tag** vor (kurzfristig, kaum wahrnehmbar). Es gibt keine Ruhezeiten-Einstellung.

**F27 – `{{frist}}` widerspricht dem Vorschlag.** Erinnerung 2 sagt „Bitte melden Sie sich bis zum 26.11.2026“ (Link-Ablauf), schlägt aber einen Termin am 03.11. vor, dessen Reservierung nach 4 Tagen verfällt. Die Installations-Erinnerung 2 nennt fest „sieben Tage“ und droht „geben wir das Objekt an die Bauleitung zurück“. Eine Funktion dazu gibt es nicht.

**F28 – `{{termin}}` in „Zweite Einladung“ ist leer.** `erkundung_zweite_runde` verwendet `{{termin}}` („Unsere Techniker sind am {{termin}} wieder in Ihrem Gebiet“). `{{termin}}` ist laut Katalog aber erst „gefüllt, sobald das Objekt eine Buchung hat“. `{{terminvorschlag}}` ist dort durch R21 verboten. Die Vorlage kann so nicht korrekt rendern.

**F29 – Unpersönliche Anrede trotz Namen.** Alle 7 Erkundungsvorlagen nutzen `{{anrede}}` („Sehr geehrte Damen und Herren“), obwohl Namen vorliegen. Die Warnung R23 wurde übergangen. Die Kundenanforderung (Version 1, Punkt 8/9) verlangt außerdem, Eigentümer zu bitten, die **Mieter** zu informieren, und klarzustellen, dass keine Kosten oder Verträge entstehen. Das fehlt in allen Installationstexten.

**F30 – Buchungshorizont kürzer als gefordert.** Die Anforderung sagt „Terminvereinbarung bis zu 8 Wochen im Voraus“. Eingestellt ist `buchungsseite_horizont_tage = 42` (6 Wochen), der Dauerlauf läuft 21–30 Tage. Laut Assistent „gibt es [nach dem 21-Tage-Horizont] für ihn keine Termine“.

**F31 – Bestätigung absagen nicht möglich, Ausfall-Szenario ungelöst.** Laut Assistenten-Dialog (desktop_18) kann man einen bestätigten Termin im System nicht absagen. Eine Absage-Mail lässt die Buchung bestätigt stehen, und der Eigentümer sieht sie weiter auf der Buchungsseite. Beim Ausfall eines Erkunders gibt es keine Sammelabsage bzw. -umbuchung (nur einzeln je Freigabe).

**F32 – Kontaktsperre vs. Assistentenregel verwirrend.** Regeln des Assistenten („X nicht kontaktieren“) sind nur Hinweise, die Versand und Terminplan nicht lesen. Wirksam ist nur die Sperrliste. Der Assistent hat dabei selbst falsch berichtet: 0 neu gesperrt wurde als „Sperre gilt nicht“ gelesen (desktop_18).

**F33 – Mehrfache Bestätigungsmails ohne Hinweis auf Umbuchung.** 25 von 372 bestätigten Objekten bekamen 2–3 Bestätigungsmails. Bei Umbuchung geht dieselbe Bestätigungsvorlage ohne Hinweis „ersetzt Ihren Termin vom …“ raus. Eine Umbuchungsvorlage fehlt.

**F34 – Kleinere Text- und UX-Fehler.** „Die Telefonnummer enthält Zeichen, die keine Nummer hat.“ (Grammatik); „Faelle“, „zurueckgibt“ ohne Umlaute in Hilfetexten; „Hinweis unter der Mail“ wird zur Fußzeile **und** steht beim Aushang; die Herkunftsanzeige ist bei Projektfeldern ohne Wertvorschau (Screens zeigen nur „vom Mandanten“, nicht den geerbten Wert).

---

## 6. Verbesserungsvorschläge

1. **Ein Absender, eine Marke:** Ein Absenderprofil je Projekt (Firma, Auftraggeber, Netzbetreiber, Signatur, Impressum mit Pflichtangaben) als **strukturierte Felder**, aus denen die Signatur generiert wird, statt Signaturen in Vorlagentexten. Der Absendername wird beim Graph-Versand tatsächlich gesetzt (oder das Feld entfällt).
2. **Vorlagen-Engine mit Struktur statt Freitext-Fallen:** Block-Platzhalter wie `{{objektliste}}` nur als eigener Absatz zulassen (Validierung: allein in der Zeile). Platzhalter-Verfügbarkeit je Vorlagenart serverseitig definieren (auch `{{termin}}` nur dort, wo eine Buchung existiert). Ein Katalog, der nur vom Server kommt.
3. **Freigabe-Garantie technisch erzwingen:** Jede Textänderung, auch durch den Betrieb, setzt `approved=false`. Vier-Augen-Option (Ändernder ≠ Freigebender), Versionshistorie mit Diff und „fremden Text anzeigen“ bei Konflikten.
4. **Mail-Leiter als sichtbare, konfigurierbare Regel:** Je Terminart Stufen, Abstände, Ruhezeiten (keine Mails Sa/So/nachts, konfigurierbares Versandfenster), maximale Mails je Kontakt und Zeitraum (harter Deckel), Erneuerung mit eigener Vorlage („Neuer Vorschlag“) statt erneuter Erstmail, Mindestvorlauf zwischen Mail und vorgeschlagenem Termin (z. B. ≥ 2 Werktage).
5. **Konsistente Dauer:** Die Mail nimmt die Dauer aus der Terminart (`{{dauer}}`), Fahrtzeit getrennt modelliert, damit Text und Slot nie auseinanderlaufen.
6. **Einstellungen mit Typ-Metadaten vom Server** (Label, Bereich, Standard, Hilfetext). Keine hartkodierten Zahlen in Texten (F4), keine verlorenen Schlüssel (F19), alle Schlüssel in der UI sichtbar (auch Buchungs- und Tour-Horizont).
7. **Zeitfenster löschen können**; Feiertage per Bundesland und Jahr generieren (mit Vorschau); Sperrzeiten je Terminart/Ressource (Erkunder, Trupp) statt mandantenweit.
8. **M365 ehrlich prüfen:** Der Test prüft Lesen **und** Senden (Testmail an sich selbst), Consent über den Redirect verifizieren statt per Checkbox, Konfigurationsänderungen ohne Betreiber-Neustart wirksam. Die SharePoint-Site muss im Kundentenant liegen (Pflicht bei Nutzung). Scopes dokumentiert und angezeigt.
9. **Sicherheit:** 2FA für Admins Pflicht (TOTP/Passkey statt nur Mail/SMS), Passwort-Reset und -Änderung, Benutzer- und Rollenverwaltung (Admin/Operator/Lesend) mit Einladung, einzelne Sitzungen beendbar mit IP und Ort, Audit „wer hat welche Einstellung geändert“ sichtbar. Freigabe-Karten mit sensiblen Wirkungen (Einstellungen, Sperren) nur für Admins.
10. **Support als echtes Ticket mit Verlauf** (mehrere Nachrichten, Anhänge ohne personenbezogene Listen). Status „Gelöst“ nur durch den Bearbeiter mit Pflichtkommentar, der Melder kann wieder öffnen. Fristen mit Feiertagen.
11. **Buchungsseite neu spezifizieren und testen** (siehe S19): eine Seite je Kontakt für Sammelmails (alle Objekte, je Objekt bestätigen/wählen), barrierearm und mobil, klare Zustände (bestätigt, abgelaufen, pausiert, storniert mit Kontaktweg), Rückruf-Wunsch mit Telefonfeld und Zeitfenster, Absage mit Grund, ICS-Download, Horizont = Anforderung (8 Wochen).
12. **Ausfallmanagement:** „Ressource fällt aus“ (Erkunder/Trupp, Zeitraum) als ein Vorgang: betroffene Termine anzeigen, Sammelumbuchung mit Vorschlägen und **eine** Ausfallvorlage, bestätigte Termine im System absagbar, Buchungsseite zeigt den neuen Stand.
13. **Kontaktsperre einheitlich:** Assistentenregeln, die wie Sperren klingen, als echte Sperre anlegen (mit Admin-Freigabe), statt als wirkungslose „Hinweise“.
14. **Mieterinformation und Kostenklarheit** (Kundenanforderung 8/9) als Pflichtbaustein in Installationsvorlagen; persönliche Anrede bevorzugen, wenn ein Personenname vorliegt.
15. **Checkliste „Einrichten“** zeigt alle offenen Hinweise (inkl. Import/Playbook) oder verlinkt sie. Nie „Alles eingerichtet.“ bei offenen Punkten.

---

## 7. Offene Fragen (aus dem Archiv nicht bestimmbar)

1. Aufbau, Texte und Ablauf der **Buchungsseite** (Slotliste, Filter, Bestätigungsschritt, Absage-Dialog, Rückruf-Formular, Darstellung bei Sammelmails, Fehlerseiten „zurzeit nicht buchbar“/abgelaufen/ungültig). Der Code liegt nicht im Archiv. Liegen dort Pflichtfelder (Telefon, Name des Vor-Ort-Kontakts)?
2. Aufbau der **Erkunder-Tagesseite** (Pfad, Layout, Offline-Fähigkeit, Pflichtfelder beim Erfassen) und genauer Text der Vorabend- und Abendmail an Erkunder sowie der Anruf-Meldemail an Mitarbeiter.
3. Genaue **Graph-Berechtigungen** der Postfach-App (Anwendungs- vs. delegierte Rechte, `Mail.Send`/`Mail.ReadWrite`/`Calendars`) und ob die ICS als echte Einladung (METHOD:REQUEST) aus dem Kalender des Postfachs oder als Dateianhang ging.
4. Bedeutung und Wirkung von `tour_horizont_tage` (14) und `buchungsseite_horizont_tage` (42); ob ein PUT ohne diese Schlüssel sie zurücksetzt.
5. Ob `erste_stufe_in` (15 min) den Versandverzug der ersten Mail oder tatsächlich die erste Erinnerung meint (Daten sprechen für Ersteres).
6. Warum Objekte bis zu 4 Anfrage-Runden bekamen, obwohl die Erneuerungsgrenze 1 ist (Neustart durch neue Terminpläne? Zählung je Lauf?).
7. Nach welcher Regel der Versand das Label des Buchungslinks wählt („Anderen Termin wählen“ / „Termin auswählen“ / „Termin ansehen oder ändern“) und ob Impressum/Datenschutz bei gefülltem Feld angehängt worden wären.
8. Wer genau „Betrieb“ ist (Agentur-Backoffice) und welche Betriebsschalter der Kunde künftig selbst schalten können soll.
9. Inhalt von `standardwerte[]` und `hinweise[]` der Einstellungen (im Dump leer).
10. Ob der Kunden-Admin Support-Antworten und Status setzen **sollte** (UI erlaubt es) oder ob das ein Fehler der Rollenprüfung ist.
11. Passwortrichtlinien, Sperre nach Fehlversuchen beim Passwort und das Anlegen neuer Konten (Protokoll `operator_angelegt` durch `system`, keine UI).
12. Ob die Installationsleiter (`erstanschreiben` usw.) je produktiv lief. Im Archiv wurde keine einzige Installationsmail versendet, die Texte sind ungeprüft.
