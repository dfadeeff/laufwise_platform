# TLI Cockpit – Paritäts-Spezifikation 04: Daten rein und raus

**Bereich:** Projekte · Playbook · Import · Excel (Microsoft 365) · Korrekturliste · Tagesreport · Protokoll
**Grundlage:** Read-only-Archiv `TLI_Cockpit_Export_2026-12-07` (Screenshots desktop_10–16 / mobil_10–16 mit Textauszug, lesbar gemachtes Frontend-Bundle, API-Dumps, Protokoll mit 21 180 Einträgen, Tagesreports 02.10.–07.12.2026).
**Stand:** 07.12.2026. Sprache: Deutsch. Personenbezogene Daten sind durch Platzhalter ersetzt (`<Eigentümer>`, `<Straße 1>`, „Erkunder A“). Projekt- und Excel-Dateinamen des Auftraggebers sind keine Personendaten und bleiben stehen.

Die Beschreibung ist in eigenen Worten verfasst. Quellcode der Agentur wird nicht wiedergegeben; Bezeichner, Feldnamen, Endpunkte, Enum-Werte und UI-Texte werden zitiert, damit der Neubau sie treffen kann.

## 1. Übersicht der Screens

| # | Screen (Route) | Screenshots | Hauptmodule | Zweck in einem Satz |
|---|---|---|---|---|
| 10 | **Projekte** (`#projekte`) + Header-Projektumschalter | desktop_10, mobil_10 | `index` (Seite/Karte), `ProjektWaehler`, `ProjektNeu`, `HauptprojektWahl`, `ProjektRuheFrage`, `ErkundungTerminierenPhasen` | Projekte (Haupt-/Teilprojekte) anlegen, umbenennen, zuordnen, abschließen/archivieren (Ruhe), Phasenfortschritt sehen, Installation freigeben |
| 11 | **Playbook** (`#playbook?art=erkundung\|installation`) + Assistent › Gelernt | desktop_11, mobil_11 | `Playbook`, `playbook`, `useTerminplanFreigabe`, `AssistentGelernt` | 6-Schritte-Leitstand Objektliste → Kapazität → Vorlagen → Terminplan-Entwurf → Freigabe/Versand → Zusagen; Regeln des Terminplans; Agent-Regeln und -Playbooks |
| 12 | **Import** (`#import`) | desktop_12, mobil_12 | `ImportBereich`, `ArbeitsbuchImport`, `arbeitsbuch`, `NeueListen`, `NeueListeKarte`, `ListenFragen`, `M365ImportKarte` | OXG-/Kundenlisten einlesen (Upload, SharePoint, M365-Arbeitsbuch), Spalten zuordnen, Listen-Fragen beantworten, Listenabgleich, Historie |
| 13 | **Excel** (`#excel`) | desktop_13, mobil_13 | `M365Dateien`, `M365Rueckschreiben`, `M365Zeilenfarben`, `m365` | Kunden-Excel in M365 anbinden, Status/Termine und Zeilenfarben zurückschreiben, Zeilenfarben lesen und deuten |
| 14 | **Korrekturliste** (`#korrekturliste`) | desktop_14, mobil_14 | `Korrekturliste`, `Kontaktsperren`, `ListenFragen` (Pausierte Vorschläge) | Import-Befunde je Zeile; gesperrte Objekte und pausierte/stornierte Vorschläge verwalten |
| 15 | **Tagesreport** (`#tagesreport`) | desktop_15, mobil_15 | `TagesreportBereich` | Tägliche Status-Übersicht (Erkundung + Installation) mit versionierter Excel |
| 16 | **Protokoll** (`#protokoll`) | desktop_16, mobil_16 | `Protokoll`, `protokoll` | Revisionsjournal aller Ereignisse mit Person/Art-Filter |

**Gemeinsame Rahmenbedingungen (alle Screens):**
- Alle Screens liegen in der Navigationsgruppe „Experte“ (außer Projekte, die oben stehen) und sind lazy geladene Module. Die Titelzeile lautet „TLI Cockpit – <Screen>“; die H2 trägt ein Projektsuffix aus der Header-Auswahl („· Mittelmeiderich“).
- **Projektfilter:** Die Header-Auswahl (ein Projekt, Hauptprojekt oder „alle“) wird vom API-Client als `projekt_id` an die meisten Lese-Endpunkte gehängt (Ausnahme: Protokoll).
- **Mobil:** Auf dem Handy fehlt die Seitennavigation (Menü über den Header); Inhalte sind einspaltig, Tabellen scrollen horizontal. Inhaltlich gibt es auf diesen Screens keine mobilen Sonderfunktionen.
- **Rechte:** Rollen `admin` und `operator`; mutierende Verwaltungsaktionen (`darfVerwalten`) nur für `admin`, sonst deaktiviert mit Tooltip.
- **Mutationen:** senden einen `Idempotency-Key` (UUID, bei Wiederholung derselbe) und meist `expected_version` (optimistische Sperre). HTTP 409 heißt im Client `veraltet` und führt zu einer Meldung plus Neuladen; 401 heißt `nicht_angemeldet` und führt zur Anmeldung.
- **Mock-Mechanik:** Jedes Modul hat neben dem echten API-Client eine Mock-Fabrik (`*-mock-*.js`). Gewählt wird zur Laufzeit: Modus `api`, wenn `?api=<loopback-URL>` gesetzt ist oder das Build-Flag `VITE_POLICY_API_SAME_ORIGIN="1"` gilt, sonst `mock`. Das ausgelieferte Bundle hat das Flag fest auf „1“. **Produktiv liefen also alle hier beschriebenen Screens gegen die echte API.** Die Mocks (`listen-fragen-mock`, `m365-mock`, `m365-rueckschreiben-mock`, `m365-zeilenfarben-mock`, `tagesreport-erkundung-mock` sowie die Playbook-/Terminplan-Mocks) enthalten nur synthetische Beispieldaten.

## 2. Screens im Detail

### Projekte (desktop_10, mobil_10)

Quellen: `screenshots/desktop_10_projekte.*`, `mobil_10_projekte.*`; Code `index-Cc33NtZE.js` (Seite `xz`, Karte `Vb`, API-Client `ladeProjekte`/`legeProjektAn`/`aendereProjekt`/`hauptprojektFolgen`/`setzeAktuellesProjekt`/`gibInstallationFrei`/`hebeProjektSperrenAuf`/`ladeProjektStrassen`/Tourtage/Auftritt), `ProjektWaehler-*.js` (Header-Umschalter; 95 % des Moduls sind Radix-Select-Bibliothekscode, die App-Logik steht nur am Dateiende), `ProjektNeu-*.js`, `HauptprojektWahl-*.js`, `ProjektRuheFrage-*.js`, `ErkundungTerminierenPhasen-*.js` (Phasen-Kacheln + Dialog „Installation freigeben“), `Kontaktsperren-*.js` (Sperren aufheben), `EinstellungenBereich-*.js` (Tourtage/Auftritt); Daten `daten/dump/api_v1_projekte.json`, `daten/projekte/<Projekt>/*`.

Rollen: Es gibt `admin` und `operator`. Alle Verwaltungsaktionen („darfVerwalten“) setzen `rolle === "admin"` voraus; Operatoren sehen Karten, Zähler und „Auswählen“, sonst nichts.

#### Projektübersicht (Seite „Projekte“, Route `#projekte`)

**Zweck.** Liste aller Projekte (Arbeitspakete, meist ein Stadtteil, z. B. `Krefeld_Fischeln_01`) mit Kennzahlen zum Kontakt- und Phasenstand; Einstieg zum Auswählen, Anlegen, Umbenennen, Zuordnen zu einem Hauptprojekt, Ruhestellen (Abschließen/Archivieren) und zur Freigabe der Installation.

**Layout.**
- Kopfzeile: H1 „Projekte“; rechts (ab `sm` rechtsbündig) Knopf „Alle Projekte zeigen“ (outline, nur wenn ein Einzelprojekt gewählt ist) und Knopf „+ Neues Projekt“ (primär; nur Admin, nur mit Feature-Schalter `oberflaeche_neu` und wenn der Client `legeProjektAn` kennt; ausgeblendet, solange das Anlegeformular offen ist).
- Darunter optional das Inline-Formular „Neues Projekt“ (siehe eigene Unteransicht).
- Meldungsbereich (eine Meldung zur Zeit; `erfolg` als `role=status`, `fehler` als `role=alert`).
- Kartenraster: `ul`, 1 Spalte mobil, 2 Spalten ab `md`. Nur nicht-archivierte Projekte, in Server-Reihenfolge (im Dump alphabetisch nach Name).
- Unter dem Raster ggf. Hinweis „N Objekte gehören zu keinem Projekt — sie stehen unter „Alle Projekte".“ (Singular „1 Objekt gehört …“), nur wenn `ohne_projekt > 0`.
- Ganz unten ein aufklappbarer Bereich „Archiviert (N)“ (Ghost-Knopf mit Chevron + Archiv-Icon, `aria-expanded`), der die archivierten Projekte im selben Kartenlayout zeigt (ohne Phasen-Kacheln, siehe unten). Standard: zugeklappt.
- Rechts daneben dockt (Desktop ≥ xl) das globale Assistenten-Panel an; nicht Teil dieser Seite.

**Zustände.**
- Laden: Text „Die Projekte werden geladen …“.
- Ladefehler: Banner „Keine Verbindung zum Server. Bitte später neu laden.“ (Netzwerk) bzw. „Die Projekte konnten nicht geladen werden.“
- Leer (0 Projekte): Leerzustand mit Icon, Text „Noch kein Projekt. Ein Projekt ist ein Arbeitspaket, meist ein Stadtteil; der Import legt es mit der Liste an.“ und Knopf „Zum Import“ (navigiert zu `import`).
- Sitzung abgelaufen (`nicht_angemeldet`) bei jeder Aktion: globale Abmeldung/Anmeldedialog.
- Die Liste wird beim Öffnen der Seite und beim Aufklappen des Header-Umschalters neu geladen; nach jeder erfolgreichen Änderung ebenfalls.

**Mobil.** Karten einspaltig untereinander; die Phasen-Kacheln „Erkundung“/„Installation“ stehen untereinander statt nebeneinander (`sm:grid-cols-2`); Kopfzeilen-Knöpfe umbrechen unter die Überschrift. Alle 16 Projekte ergeben eine sehr lange Seite (Screenshot 404×13 930 px) – es gibt weder Suche noch Filter noch Sortierung.

#### Projektkarte

**Elemente (von oben nach unten).**
1. **Titel** (`h2`, abgeschnitten mit Ellipse, z. B. „Krefeld_Diessem_Lehmheide…“), darunter **Gebiet** (`gebiet`, nur wenn nicht leer, z. B. „Duisburg“, „Krefeld“, „Oberhausen“).
2. **Abzeichen** rechts: „Gewählt“ (blau, nur bei aktuell gewähltem Projekt); Status-Abzeichen „Aktiv“ (grün) / „Abgeschlossen“ (blau) / „Archiviert“ (neutral); ggf. Text „ruht seit <Datum>“ (wenn `ruht_seit` gesetzt).
3. **Zählerraster** (3 Spalten × 2 Zeilen, `dl`):
   | Label | Feld | Anzeige wenn null |
   |---|---|---|
   | Objekte | `objekte` | – (immer Zahl) |
   | Gesperrt | `gesperrt` | – |
   | Ohne E-Mail | `ohne_email` | – |
   | Anschreibbar | `anschreibbar` | „–“ |
   | Terminiert | `terminiert` | – |
   | Erledigt | `erledigt` | „–“ |
   Alle Werte kommen fertig vom Server; der Client rechnet nichts. Aus den Daten ableitbar: Summe `objekte` aller Projekte = 9 157 = Objekte des Mandanten; Summe `gesperrt` = 1 769 = `objektliste.gesperrt` des Playbooks. `Anschreibbar + Gesperrt + Ohne E-Mail` ist **keine** Zerlegung von `Objekte` (z. B. Bruckhausen_Beeck 212+230+149=591 ≠ 523), d. h. Kategorien überlappen bzw. es gibt weitere (z. B. „unter Erstkontakt ab WE“). „Terminiert“ war in allen Projekten 0, obwohl Erkundungstermine bestätigt sind – der Zähler bezieht sich offenbar nur auf Installationstermine (Vermutung, siehe Offene Fragen).
4. **Sperr-Aufschlüsselung** (nur wenn mindestens ein Grund > 0): „Gesperrt: <n> <Grund>, <n> <Grund> …“ in fester Reihenfolge der Gründe (siehe Enum `kontakt_sperre`), nur Gründe mit Anzahl > 0. Beispiele aus dem Archiv: „Gesperrt: 230 Laut Liste schon bearbeitet“; „Gesperrt: 26 Laut Liste schon bearbeitet, 54 Von Hand gestoppt“; „Gesperrt: 8 Baukickoff ausstehend, 167 Investorenbestand, 1 Storniert, 85 Laut Liste schon bearbeitet, 2 Von Hand gestoppt“. Unbekannte Server-Schlüssel werden clientseitig auf `unbekannt` („Unklare Freigabe“) addiert. Summe der Gründe = `gesperrt`.
5. **Hauptprojekt-Auswahl** (siehe Unteransicht „Hauptprojekt zuordnen“) – nur Admin, nur wenn das Projekt selbst kein Hauptprojekt anderer Projekte ist.
6. **Phasen-Kacheln „Erkundung“ und „Installation“** + Knopf „Installation freigeben“ (siehe Unteransicht „Phasen & Installation freigeben“) – nur für nicht archivierte Projekte und nur wenn der Server `phasen` liefert.
7. **Umbenennen-Formular** (inline, nur im Bearbeitungsmodus).
8. **Aktionsleiste** (umbrechend):
   - „Auswählen“ (primär) bzw. „Ist gewählt“ (outline, deaktiviert) für das gewählte Projekt – für alle Rollen.
   - „Umbenennen“ (outline) – Admin; ausgeblendet während das Formular offen ist.
   - „Abschließen“ (outline) – Admin, nur bei Status `aktiv`.
   - „Archivieren“ (outline) – Admin, bei Status ≠ `archiviert` (also auch aus `abgeschlossen`).
   - „Wieder aktiv“ (outline) – Admin, bei Status ≠ `aktiv`; ohne Rückfrage.
   - Während eine Aktion läuft (`laeuft`) sind die Verwaltungs-Knöpfe aller Karten deaktiviert.
9. **Ruhe-Rückfrage** (inline unter der Aktionsleiste; siehe Unteransicht „Abschließen / Archivieren“).

Gewählte Karte: zusätzlich Rahmen in Vordergrundfarbe + 1 px Ring.

**Aktionen → API.**
| Aktion | Aufruf | Payload | Erfolgsmeldung |
|---|---|---|---|
| Auswählen | `PUT /api/v1/me/projekt` | `expected_version: 1`, `projekt_id` | keine Meldung; danach Wechsel auf Seite **Heute** |
| Umbenennen → Speichern | `PUT /api/v1/projekte/{id}` | `expected_version: <projekt.version>`, `name` | „Umbenannt in „<Name>".“ |
| Wieder aktiv | `PUT /api/v1/projekte/{id}` | `expected_version`, `status: "aktiv"` | „„<Name>" ist wieder aktiv.“ |
| Abschließen/Archivieren (nach Rückfrage) | `PUT /api/v1/projekte/{id}` | `expected_version`, `status: "abgeschlossen"|"archiviert"` | siehe Rückfrage |
Alle schreibenden Aufrufe tragen `Idempotency-Key` (UUID), `Content-Type: application/json`, Cookie-Session + CSRF.

**Fehlertexte bei Änderungen** (`aendereProjekt`): `projekt_existiert` → „Ein Projekt mit diesem Namen gibt es schon.“; `folgen_geaendert` → „Die betroffenen Buchungen haben sich geändert. Bitte wählen Sie das Hauptprojekt erneut.“; `veraltet` (Versionskonflikt) → „Das Projekt wurde inzwischen geändert. Die Übersicht ist neu geladen — bitte noch einmal.“ (Liste wird neu geladen); `keine_berechtigung` → „Nur die Verwaltung ändert Projekte.“; Netzwerk → „Keine Verbindung zum Server. Nichts wurde geändert.“; sonst „Das Projekt konnte nicht geändert werden.“

**Umbenennen – Felder.** Label „Neuer Name“, Textfeld, vorbelegt mit aktuellem Namen, Autofokus; „Speichern“ deaktiviert bei leerem/whitespace-Namen oder laufender Aktion; „Abbrechen“ setzt den Wert zurück. Ist der getrimmte Name unverändert oder leer, schließt Speichern das Formular ohne Request. Keine Längenbegrenzung im Umbenennen-Feld (beim Anlegen max. 120) – Inkonsistenz.

#### Neues Projekt (Inline-Formular)

**Zweck.** Leeres Projekt anlegen; Objekte kommen später über den Import.

**Öffnen.** Knopf „Neues Projekt“ auf der Seite, oder Eintrag „Neues Projekt …“ im Header-Umschalter (setzt Hash `#projekte?neu=1`; die Seite öffnet dann das Formular). Beim Schließen wird der Hash auf `#projekte` zurückgesetzt.

**Felder.**
| Label | Typ | Validierung | Default |
|---|---|---|---|
| Name | Text | Pflicht, getrimmt nicht leer, `maxLength 120`, Autofokus | leer |
| Gebiet (freiwillig) | Text | `maxLength 120` | leer |
| Auftritt und Vorlagen übernehmen | Select (nur wenn es Projekte gibt) | Optionen: „Mandantenwerte verwenden“ (Wert leer) + alle Projekte **ohne** Hauptprojekt (also nur Haupt- und Einzelprojekte) | „Mandantenwerte verwenden“ |
Erklärtext: „Ein Projekt ist ein Arbeitspaket, meist ein Stadtteil. Objekte kommen über den Import dazu.“ Knöpfe „Anlegen“ (deaktiviert bei leerem Namen oder laufend) und „Abbrechen“.

**API.** `POST /api/v1/projekte` mit `expected_version: 1`, `name`, optional `gebiet` (nur wenn nicht leer), optional `kopie_von` (Projekt-ID, deren Auftritt/Absender und Vorlagen übernommen werden). Antwort: das neue Projektobjekt (Form wie Listeneintrag). Erfolg: „„<Name>" ist angelegt.“, Formular schließt, Liste lädt neu.
Fehler: `projekt_existiert` → „Ein Projekt mit diesem Namen gibt es schon.“ (Name ist also mandantenweit eindeutig); `keine_berechtigung` → „Nur die Verwaltung legt Projekte an.“; Netzwerk → „Keine Verbindung zum Server. Es wurde nichts angelegt.“; sonst „Das Projekt konnte nicht angelegt werden.“

#### Hauptprojekt zuordnen (HauptprojektWahl)

**Modell.** Zweistufige Hierarchie: ein Projekt hat optional `haupt_id`. Hauptprojekte im Archiv: `Duisburg` (6 Unterprojekte: Bruckhausen_Beeck, Laar, Mittelmeiderich, Obermeiderich, Ruhrort, Untermeiderich) und `Krefeld` (7 Unterprojekte `Krefeld_*`). `Oberhausen-Ost` ist eigenständig. Hauptprojekte haben selbst 0 Objekte; der Server aggregiert für sie die Objekte/Kennzahlen der Unterprojekte (Playbook Erkundung „Duisburg“ = 3 217 Objekte = Summe der 6 Unterprojekte). Tourtage, Einsatzfenster und Erkunder-Kapazität hängen am Hauptprojekt (Tourtage-Endpunkt nur für Projekte ohne `haupt_id`).

**Element.** Label „Hauptprojekt“, natives `select`:
- Option „Kein Hauptprojekt“ (Wert leer) + alle anderen Projekte, die selbst **kein** Hauptprojekt haben (keine Verschachtelung > 1 Ebene). Archivierte/abgeschlossene Projekte werden nicht herausgefiltert.
- Sichtbar nur für Admin und nur, wenn kein anderes Projekt dieses Projekt als Hauptprojekt nutzt (ein Hauptprojekt kann also nicht selbst untergeordnet werden).
- Deaktiviert während der Folgenprüfung oder einer laufenden Änderung.

**Ablauf.**
1. Auswahl ändern → sofort `POST /api/v1/projekte/{id}/folgen` mit `expected_version: <projekt.version>`, `haupt_id: <Ziel-ID | null>`. Antwort `{ folgen: { stand, vorschlaege_ersetzen, termine_umbuchen } }`. Fehlen `stand` oder sind die Zahlen keine Ganzzahlen → Fehlermeldung „Die Folgen konnten nicht geprüft werden. Bitte wählen Sie das Hauptprojekt erneut.“
2. Bestätigungsdialog: Titel „„<Projekt>“ dem Hauptprojekt „<Ziel>“ zuordnen?“ bzw. „„<Projekt>“ vom Hauptprojekt lösen?“; Satz „Offene Vorschläge ersetzen: <n>. Bestätigte Termine umbuchen: <m>.“; Knöpfe „Zuordnung speichern“ / Abbrechen.
3. Speichern → `PUT /api/v1/projekte/{id}` mit `expected_version`, `haupt_id`, `folgen_stand` (der Stand-Token aus Schritt 1; der Server lehnt mit `folgen_geaendert` ab, wenn sich die betroffenen Buchungen seitdem geändert haben). Erfolg: „Die Projektzuordnung ist gespeichert.“
Hintergrund: Der Wechsel des Hauptprojekts verschiebt die Kapazitäts-/Tourtag-Zuordnung, deshalb werden offene Vorschläge ersetzt und bestätigte Termine umgebucht.
Hinweis: Das Select zeigt nach Abbrechen wieder den gespeicherten Wert (kontrolliert über `projekt.hauptId`).

#### Phasen & „Installation freigeben“ (ProjektPhasenAnsicht)

**Sichtbarkeit.** Kacheln werden gezeigt, wenn der Mandanten-Schalter `erkundung_aktiv` an ist. Ist er aus, erscheint stattdessen (nur wenn Freigabe möglich und Admin) der Text „Vor dem Einschalten der Erkundung freigeben: <n> Objekte sind noch nicht für die Installation freigegeben.“ Freigabe möglich (`freigabe`) heißt: `installation.nicht_freigegeben` (Fallback `gesperrt`) > 0 **und** (`erkundung_aktiv` **oder** (`oberflaeche_neu` und `erkunder_angelegt` aus der Projektliste)).

**Kachel „Erkundung“.** Kopf „Erkundung“, rechts Prozent; Fortschrittsbalken (`role=progressbar`, aria „Erkundung: <fertig> von <gesamt> fertig“); Zeilen:
| Label | Feld `phasen.erkundung.*` |
|---|---|
| Offen | `offen` |
| In Terminierung | `in_terminierung` |
| Terminiert | `terminiert` |
| Erkundet | `erkundet` |
| Ohne Erkundung | `nicht_noetig` |
Prozent = round((erkundet + nicht_noetig) / Summe aller 5 Zeilen × 100), 0 bei Summe 0. Beispiele: Bruckhausen_Beeck 277/523 = 53 %; Oberhausen-Ost 393/396 = 99 %.

**Kachel „Installation“.** Kopf „Installation“, Abzeichen „Freigegeben“ (grün), sobald `installation_freigegeben_am` gesetzt ist (auch bei Teilfreigabe), Prozent; Zeilen:
| Label | Feld `phasen.installation.*` |
|---|---|
| Wartet auf Freigabe | `gesperrt` |
| Offen | `offen` |
| In Terminierung | `in_terminierung` |
| Terminiert | `terminiert` |
| Erledigt | `erledigt` |
Prozent = round(erledigt / Summe × 100). Zusätzlich liefert der Server `nicht_freigegeben` (bestimmt die Sichtbarkeit des Freigabe-Knopfs, wird aber nicht angezeigt).

**Knopf „Installation freigeben“** (outline) – Admin + Freigabe möglich + Client kennt `gibInstallationFrei`. Öffnet modalen Dialog.

**Dialog „Installation freigeben · <Projekt>“** (auf Mobil als Bottom-Sheet, ab `sm` zentriert; Fokusfalle, Escape schließt):
- Fieldset „Was wird freigegeben?“: Radio „Das ganze Projekt“ (Default) / „Einzelne Straßen“.
- Bei „Einzelne Straßen“: lädt `GET /api/v1/projekte/{id}/strassen` (Antwort `items[]` mit `strasse`, `objekte`, `erkundet`, `offen`, `freigegeben`). Zustände: „Die Straßen werden geladen …“, „Die Straßen konnten nicht geladen werden.“, „Das Projekt hat noch keine Objekte.“; sonst scrollbare Checkbox-Liste (max. 16 rem hoch, `aria-label` „Straßen“) mit „<Straße>“ + „<n> Objekte · <m> erkundet“.
- Checkbox „Ohne Erkundung: offene Objekte brauchen keine.“ – Default an, wenn `erkundung_aktiv` aus ist, sonst aus.
- Knöpfe „Abbrechen“ und „Freigeben“ (während Request „Wird freigegeben …“); „Freigeben“ deaktiviert, wenn „Einzelne Straßen“ ohne Auswahl.
- API: `POST /api/v1/projekte/{id}/installation-freigeben` mit `expected_version: <projekt.version>`, entweder `ganz: true` oder `strassen: [..]` (der Client unterstützt zusätzlich `objekt_ids`, die UI nutzt es nicht), `ohne_erkundung: bool`. Antwort: `freigegeben` (Anzahl), `auf_nicht_noetig_gesetzt` (Anzahl Objekte, deren Erkundung auf „nicht nötig“ gesetzt wurde).
- Erfolg (Meldung unter der Kachel): „Installation freigegeben: <n> Objekte, davon <k> ohne Erkundung.“ (Zusatz nur bei k > 0), Projektliste lädt neu.
- Fehler: `veraltet` → Dialog schließt, Meldung „Das Projekt wurde inzwischen geändert. Die Übersicht ist neu geladen — bitte noch einmal.“; `keine_berechtigung` → „Nur die Verwaltung gibt die Installation frei.“; Netzwerk → „Keine Verbindung zum Server. Nichts wurde freigegeben.“; `auswahl_leer` → „In dieser Auswahl liegt kein Objekt des Projekts.“; sonst „Die Installation konnte nicht freigegeben werden.“ Der Idempotency-Key bleibt bei Netzwerk-/Serverfehlern erhalten (sicherer Retry), sonst wird ein neuer erzeugt.
- Fachliche Bedeutung: Erst nach Freigabe gehen Objekte in die Installations-Terminierung; vorher überspringt der Terminplan sie mit Grund `installation_nicht_freigegeben` („Wartet auf Erkundung oder Freigabe“). Mit „ohne Erkundung“ werden offene Erkundungen auf `nicht_noetig` gesetzt.

#### Abschließen / Archivieren („Projekt ruht“, ProjektRuheFrage)

**Bedeutung von „Ruhe“.** Ein Projekt mit Status `abgeschlossen` oder `archiviert` „ruht“ (globales Abzeichen „Projekt ruht“, Tooltip: „Das Projekt ist abgeschlossen oder archiviert: Es bekommt keine Anfragen und Erinnerungen mehr. Was danach neu kommt, steht weiter hier.“). Wirkung laut Bestätigungstext:
- An seine Objekte gehen **keine neuen Mails** mehr (keine Anfragen, keine Erinnerungen), nur noch Mails zu bestehenden Terminen.
- Seine Objekte stehen auf **keiner Anrufliste** mehr.
- Bisher offene **Klärfälle** stehen nur noch im Projekt; neue Klärfälle zählen weiter auf „Heute“.
- **Termine bleiben** bestehen.
- Neue Antworten der Eigentümer erscheinen weiter unter „Alle Projekte“.
- Ein aktives „Terminplan laufend fortsetzen“ lässt das Projekt aus (Playbook-Warnung), Freigaben dafür sind gesperrt; der Terminplan überspringt mit Grund `projekt_ruht` („Projekt abgeschlossen oder archiviert“).
- Unterschied: `archiviert` verschwindet zusätzlich aus dem Projektwähler im Header (außer es ist gerade gewählt) und wandert in den Archiv-Bereich der Seite.

**Inline-Rückfrage** (gestrichelte Box unter der Aktionsleiste, `role=group`, Escape = Abbrechen, Fokus auf Ja-Knopf):
- Frage: „„<Name>" abschließen?“ bzw. „… archivieren?“
- Zahlenzeile (aus Listenfeldern `warten_auf_termin`, `termine_kommend`; bei `null` weggelassen):
  - 0: „Kein Objekt wartet mehr auf einen Termin.“ / 1: „1 Objekt wartet noch auf einen Termin: Es bekommt keine Anfragen und Erinnerungen mehr.“ / n: „<n> Objekte warten noch auf einen Termin: Sie bekommen keine Anfragen und Erinnerungen mehr.“
  - 0: „Es kommt kein Termin mehr.“ / 1: „1 Termin kommt noch: Er bleibt.“ / n: „<n> Termine kommen noch: Sie bleiben.“
- Klärfallzeile (`klaerfaelle_offen`): „Kein Klärfall ist offen.“ / „1 offener Klärfall steht danach nur noch im Projekt.“ / „<n> offene Klärfälle stehen danach nur noch im Projekt.“ + „Neue Antworten der Eigentümer erscheinen weiter unter „Alle Projekte“.“
- Hinweis: abgeschlossen → „Die Objekte bleiben, und „Wieder aktiv" holt es zurück.“; archiviert → „Es verschwindet aus dem Projektwähler. Die Objekte bleiben, und „Wieder aktiv" holt es zurück.“
- Knöpfe „Ja, abschließen“ / „Ja, archivieren“ und „Abbrechen“ (Fokus zurück auf den auslösenden Knopf).
- API: `PUT /api/v1/projekte/{id}` mit `status`. Erfolgsmeldung: „„<Name>" ist abgeschlossen.“ bzw. „… ist archiviert.“ + der volle Wirkungstext (siehe oben).
- Der Server setzt dabei `ruht_seit` (Anzeige „ruht seit <Datum>“). Im Archiv waren alle Projekte `aktiv`, `ruht_seit` überall `null`.

#### Header-Projektumschalter (ProjektWaehler)

**Zweck.** Globaler Projektfilter für alle Bereiche; Konstante `NEUES_PROJEKT_WERT = "__neues_projekt__"` für den Anlege-Eintrag, Wert `alle` (= `xn`) für „Alle Projekte“.

**Sichtbarkeit.** Nur wenn mindestens ein Projekt existiert. Desktop (≥ 640 px): breite Variante (max. 16 rem, Ordner-Icon, Name gekürzt). Mobil (< 640 px): Kompaktvariante (max. 7,5 rem, ohne Icon, Name stark abgekürzt, z. B. „Mi…“) – mobil nur mit Schalter `oberflaeche_neu`.

**Inhalt der Liste.**
- „Alle Projekte“ + Zahl = Summe `objekte` aller Projekte + `ohne_projekt`.
- Jedes Projekt außer archivierten (ein archiviertes bleibt sichtbar, solange es gewählt ist). Reihenfolge: Hauptprojekt, direkt gefolgt von seinen Unterprojekten (eingerückt); Unterprojekte, deren Hauptprojekt fehlt, erscheinen auf oberster Ebene. Rechts je Eintrag die Objektzahl; bei Hauptprojekten **inklusive** der Unterprojekte.
- Nur für Admin (+ `oberflaeche_neu`): letzter Eintrag „+ Neues Projekt …“ (Trennlinie) → öffnet `#projekte?neu=1`.
- Beim Öffnen wird die Projektliste neu geladen; während eines Wechsels ist der Umschalter deaktiviert.

**Wechsel.** `PUT /api/v1/me/projekt` mit `expected_version: 1`, `projekt_id` (`null` für „Alle Projekte“). Antwort `aktuelles_projekt_id`. Danach setzt der Client den Filter: alle weiteren GETs vieler Bereiche (Heute, Playbook-Erkundung, Listen, Kalender …) bekommen `?projekt_id=<id>` angehängt. Fehler: „Das Projekt konnte nicht gewechselt werden. Bitte noch einmal versuchen.“ Die Auswahl ist serverseitig pro Benutzer gespeichert (`aktuelles_projekt_id` in `GET /api/v1/projekte`) und wird beim Start übernommen; zeigt sie auf ein nicht (mehr) vorhandenes Projekt, fällt der Client auf „Alle Projekte“ zurück. Ist ein Projekt gewählt, zeigen Seitenüberschriften den Zusatz „ · <Projektname>“ (z. B. „Playbook · Mittelmeiderich“).

#### Projekt-Unterressourcen (nicht auf dieser Seite bedient, aber Teil des Projektmodells)

- **Kontaktsperren aufheben** (Bereich „Gesperrte Objekte“/Kontaktsperren, nicht auf der Projektkarte): Gruppenaktion „Alle mit diesem Grund aufheben“ bzw. „Alle aus der Zeilenfarbe aufheben“; Dialog „Alle Sperren mit diesem Grund aufheben?“ / „Alle Sperren aus der Zeilenfarbe aufheben?“ mit Text „<n> Objekte in <Projekt> bekommen danach Mails. …“, Knopf „Alle aufheben“. API `POST /api/v1/projekte/{id}/sperren-aufheben` mit `expected_version: 1`, `kontakt_sperre: <Grund>`, optional `aus_farbe: true`; Antwort `projekt_id`, `kontakt_sperre`, `aufgehoben`. Meldung: „<n> Sperren „<Grund>"[ aus der Zeilenfarbe] in <Projekt> aufgehoben.“ Einzelobjekt: `POST /api/v1/objekte/{id}/sperre-aufheben`.
- **Tourtage** (Einstellungen › Absender, nur Hauptprojekt/Einzelprojekt, nur Admin): `GET /api/v1/projekte/{id}/tourtage` → `projekt_id`, `aktiv`, `betriebsfreigabe`, `version`, `vorschlaege`, `termine`, `folgen` (Erklärtext). Anzeige „Tourtage eingeschaltet/ausgeschaltet“, ggf. „Die Betriebsfreigabe steht noch aus.“, „<n> offene Vorschläge, <m> bestätigte Termine.“, Folgentext; Knopf „Tourtage einschalten/ausschalten“ → `PUT …/tourtage` mit `aktiv`, `expected_version`, `vorschlaege`, `termine` (Erwartungswerte als Konfliktschutz). Im Archiv nur für Duisburg, Krefeld, Oberhausen-Ost vorhanden, alle `aktiv: false`.
- **Auftritt/Absender je Projekt**: `GET /api/v1/projekte/{id}/auftritt` → `name`, `haupt_id`, `projekt_id`, `version`, `werte{schluessel: {wert, herkunft}}` mit Schlüsseln `absendername`, `kontakt_name`, `kontakt_email`, `kontakt_telefon`, `erreichbarkeit`, `kennzeichnung`, `auftraggeber`, `ausfuehrende_firma`, `impressum`, `datenschutz`, `logo_links`, `logo_rechts` (Logo-Wert: `sha256`, `updated_at`, `content_type`); `herkunft` z. B. `mandant` (geerbt). Schreiben: `PUT …/auftritt` mit `expected_version`, `schluessel`, `wert` (`null` = zurück auf geerbten Wert). Logos: PNG/SVG bis 500 kB für Dokumente, PNG bis 300 kB in Mails.
- **Straßen**: `GET /api/v1/projekte/{id}/strassen` (siehe Freigabe-Dialog).
- **Folgen**: `POST /api/v1/projekte/{id}/folgen` (siehe Hauptprojekt).
- Weitere projektbezogene Abfragen per Query `projekt_id` (Einsatzplan, Heute, Kapazität, Kontaktsperren, Listen, Playbook, Vorlagen, Zusagen) – in eigenen Abschnitten spezifiziert.

---

### Playbook (desktop_11, mobil_11)

Quellen: `screenshots/desktop_11_playbook.*`, `mobil_11_playbook.*`; Code `Playbook-*.js` (Seite `ht`, Schritte, Regeln, Läufe, Dauerlauf), `playbook-*.js` (Terminart-Labels, Übersprung-Gründe), `useTerminplanFreigabe-*.js` (Entwurf/Freigabe-Logik, Plantabelle, Bestätigungsdialog), `terminarten-*.js` (Antwortfrist), `index-*.js` (`ladePlaybook`, `entwirfTerminplan`, `gibTerminplanFrei`, Mapper `m2`/`cb`/`rb`, Komponente „Erkunder in diesem Projekt“), `AssistentGelernt-*.js` + `AgentFreigaben-*.js` (Agent-Regeln/-Playbooks); Daten `daten/dump/api_v1_playbook*.json`, `api_v1_agent_*.json`, `daten/projekte/*/api_v1_playbook*`.

Begriffsklärung: Im Cockpit heißen **zwei verschiedene Dinge** „Playbook“: (a) die Seite **Playbook** (Experten-Navigation, Route `#playbook`, `#playbook?art=erkundung|installation`) – ein 6-Schritte-Leitstand von der Objektliste bis zu den Zusagen inkl. „Regeln für den Terminplan“; (b) **Agent-Playbooks** („Abläufe (Playbooks)“) und **Arbeitsregeln** („eigene Regeln“) des Assistenten, gepflegt unter Assistent › „Was der Assistent über TLI gelernt hat“. Beide werden hier beschrieben.

#### Playbook-Seite: Rahmen und Kopf

**Zweck.** Geführter Ablauf zum Anschreiben der Eigentümer: prüfen, ob Liste, Kapazität und Vorlagen bereit sind, Terminplan entwerfen (Trockenlauf), freigeben (Versand), laufende Pläne stoppen, automatisches Fortsetzen steuern, Antworten verfolgen.

**Layout.**
- H2 „Playbook“ + Projektzusatz „ · <Projekt>“.
- Karte **„Erkunder in diesem Projekt“** (nur bei gewähltem Projekt): lädt `GET /api/v1/einsatzplan?projekt_id=…`. Für jedes (Unter-)Projekt (Zwischenüberschrift nur bei >1): Wochenzeilen „<von> – <bis> · <Erkunder A>, <Erkunder B>“ nur für Wochen mit Erkundern. Zustände: „Der Einsatzplan wird geladen …“, „Für dieses Projekt liegt kein Einsatzplan vor.“, „Im Planungszeitraum sind keine Einsätze eingetragen.“, Warnung „Kein Einsatzfenster deckt dieses Projekt. Es gehen keine Erkundungseinladungen hinaus.“ (`hat_fenster=false`), Fehler „Der Einsatzplan konnte nicht geladen werden.“ Zeitraum im Archiv: 6 Wochen (bis 17.01.2027).
- **Terminart-Umschalter** (Segmentknöpfe „Installation“ | „Erkundung“, `aria-pressed`) – nur bei Schalter `erkundung_aktiv`; sonst gilt fest `installation`. Default aus Hash `?art=`, sonst `installation`. Umschalten verwirft einen offenen Entwurf; deaktiviert während Entwurf/Freigabe läuft. Hash-Änderungen werden live übernommen.
- Globale Meldung (Erfolg/Warnung des letzten Entwurfs/der Freigabe).
- Geordnete Liste von **6 Schritt-Karten**. Jede Karte: Nummernkreis, Icon, Titel (`h3`, für Screenreader „Schritt n: “), optional blaues Zusatzabzeichen, **Ampel-Abzeichen** und ein Server-Satz (`satz`) als Erklärung.

**Ampel (`status` je Schritt).** `fertig` → „Erledigt“ (grün, Häkchen); `offen` → „Offen“ (bernstein, Uhr); `blockiert` → „Blockiert“ (rosa, durchgestrichener Kreis); unbekannte Werte → `offen`. Der Status kommt vollständig vom Server.

**Laden.** `GET /api/v1/playbook` (Installation) bzw. `GET /api/v1/playbook?art=erkundung[&projekt_id=…]`. Neu geladen bei Terminartwechsel, Projektwechsel, nach Freigabe/Stopp. Parallel: `GET /api/v1/imports` (nur Läufe mit `status=completed`, für die Listenauswahl in Schritt 4) und `GET /api/v1/imports/sharepoint/hinweis`. Während das Playbook lädt: „Der Stand wird geladen …“ – darunter werden bereits die Lauf-Liste (Stopp) und „Terminplan laufend fortsetzen“ angezeigt. Ladefehler: generisches API-Fehlerbanner mit „Neu laden“/„Erneut“.

**Rechte.** Seite für alle sichtbar; alle schreibenden Aktionen nur Admin. Nicht-Admins sehen: „Ändern dürfen hier nur Admins. Sie können alles einsehen; zum Ändern wenden Sie sich an einen Admin.“ (als Text bzw. Tooltip an deaktivierten Knöpfen).

**Mobil.** Einspaltig; alle Aktionsknöpfe mindestens 44 px hoch (`max-sm:min-h-11`) und mit Zeilenumbruch; Dialoge als Bottom-Sheet; die Wertepaare (dl) umbrechen; Header-Umschalter kompakt. Inhaltlich identisch zur Desktop-Ansicht (Screenshot mobil = gleicher Text).

#### Schritt 1 – Objektliste

- Satz z. B. „9157 Objekte sind importiert, davon warten 9152 auf ein Erstanschreiben.“ (Installation) bzw. „313 Objekte, davon brauchen 205 eine Erkundung, 108 laut Liste schon erkundet.“ (Erkundung).
- Zeile „Projekt: **<Name>** · <Gebiet> · <n> Objekte“ (bei „Alle Projekte“: „Projekt: Alle Projekte“). Objektzahl: bei Erkundung `objektliste.objekte`, bei Installation die Objektzahl der Projektkarte.
- Werte „Letzter Lauf <herkunft>“ (z. B. „Upload“/„SharePoint“), „Zeilen <n>“, „Importiert am <Datum, Zeit>“ – nur wenn `letzter_lauf` gesetzt.
- Abzeichen „NEU im SharePoint“ + Satz „Im SharePoint-Ordner liegt eine noch nicht importierte Liste: <Dateiname>“, wenn der SharePoint-Hinweis `konfiguriert && neu` meldet.
- Knopf „Zum Import“.
- Datenfelder: `status`, `satz`, `objekte`, `offen`, `offen_per_mail`, `gesperrt`, `unter_erstkontakt_ab_we`, `erkundet_laut_liste` (Erkundung), `letzter_lauf{id, dateiname, quelle, herkunft, status, zeilen, gestartet_am}`.

#### Schritt 2 – Kapazität

- Satz z. B. „278 Trupp-Tage mit 278 buchbaren Terminen von 08.12.2026 bis 30.06.2027.“ (Installation) / „137 Erkunder-Tage mit 2371 freien Terminen …“ (Erkundung). Blockiert-Satz: „Kein aktiver Erkunder — legen Sie unter Einstellungen › Terminarten zuerst einen Erkunder an.“
- Werte: „Regeln“ (`regeln`), „Trupp-Tage“ (`trupp_tage`; Label auch bei Erkundung „Trupp-Tage“), „Buchbare Termine“ (`slots`), „Zeitraum“ (`von` bis `bis` als TT.MM.JJJJ, sonst „—“).
- Knopf „Zu den Einstellungen“.

#### Schritt 3 – Vorlagen

- Satz „Alle 5 Vorlagen sind freigegeben.“ / „Alle 5 Vorlagen der Erkundung sind freigegeben.“
- Wert „Freigegeben <freigegeben> von <gesamt>“; bei `fehlend[]` zusätzlich „Ohne Freigabe: <Vorlagenname, …>“.
- Knopf „Zu den Vorlagen“.
- Vorlagen-Arten Installation: `erstanschreiben`, `erinnerung_1`, `erinnerung_2`, `bestaetigung`, `storno`, `ersatz`; Erkundung: `erkundung_anfrage`, `erkundung_erinnerung_1`, `erkundung_erinnerung_2`, `erkundung_bestaetigung`, `erkundung_storno`, `erkundung_ersatz`, `erkundung_zweite_runde`.

#### Schritt 4 – Terminplan-Entwurf

**Satz** (Server), z. B. „Bereit: 3352 Objekte warten auf einen Terminvorschlag per E-Mail (520 weitere warten telefonisch auf die Anrufliste). Der Entwurf rechnet den Plan, ohne etwas zu schreiben. 1769 Objekte sind gesperrt und bekommen keine Mail (Kontaktsperre). 3511 Objekte haben weniger WE als „Erstkontakt ab WE“ und bekommen keine erste Mail.“ Weitere Varianten: „Kein Objekt wartet auf ein Erstanschreiben — es gibt nichts zu entwerfen.“ (`hindernis=keine_offenen_objekte`), „Ohne freie Erkundungstermine in der Zukunft schlägt der Entwurf für jedes Objekt „kein freier Termin“ vor.“ (`hindernis=keine_kapazitaet`, Status `blockiert`).

**Konfiguration (nur Anzeige)** aus `entwurf.konfiguration`: „Vorlage <Name>“ (`vorlage_art`), „Erinnerung nach <Dauer>“ (`stufen_abstand`, z. B. 72h → „3 Tage“; Erkundung 48h → „2 Tage“), „Erste Mail in <Dauer>“ (`erste_stufe_in`, „15 Minuten“), „Link gültig <Dauer>“ (`link_gueltigkeit`, 720h → „30 Tage“), „Höchstens <max> Objekte auf einmal“ (500). Dauern werden als Tage/Stunden/Minuten formatiert, wenn ganzzahlig teilbar. Geändert werden diese Werte unter Einstellungen › Terminarten, nicht hier.

**Unterkarte „Regeln für den Terminplan“** (siehe eigene Unteransicht).

**Objektauswahl + Entwurf.**
- Select „Objekte“ (nur wenn abgeschlossene Importläufe existieren): „Alle offenen“ (Default) oder ein Importlauf „<Dateiname> vom <Datum>“ (z. B. „Duisburg_Auskundung_Bot.xlsx · Tabelle1 vom 18.11.2026, 08:55“). Änderung verwirft den Entwurf.
- Knopf „Entwurf erzeugen“ (primär) – deaktiviert, wenn `entwurf.status = blockiert` oder etwas läuft; während der Rechnung Spinner + „Entwurf wird gerechnet …“ und Hinweis „Bei 500 Objekten kann das eine Minute dauern.“
- Sperrhinweis (wenn gesperrte Objekte im gewählten Projekt + Unterprojekten): „<n> Objekte gesperrt (<Aufschlüsselung wie Projektkarte>), sie bekommen keine Mail.“ + Link-Knopf „Zur Korrekturliste“.
- API: `POST /api/v1/vorgang/entwurf` mit optional `import_run_id`, `projekt_id` (gewähltes Projekt), `art: "erkundung"` (nur bei Erkundung), `vergangene_erneuern: true`. Kein Schreiben (Trockenlauf, `dry_run=true`). Wird während der Rechnung eine Regel geändert/der Entwurf verworfen, verwirft der Client das Ergebnis mit „Seit dem Entwurf hat sich etwas geändert – bitte den Terminplan neu ansehen.“

**Entwurfsergebnis** (Mapper `cb`): Werte „Kandidaten“, „Geplant“ (Trockenlauf) bzw. „Angelegt“, „Übersprungen“ (Summe), „Erste Mail fällig <Zeitpunkt>“; Zeile „Plan je Tag: Di 08.12.: 12 · Mi 09.12.: 9 …“; optional „Empfänger mit den meisten Objekten“ (`empfaenger_spitze`, Text vom Server); optional Wegeplanungssatz; Tabelle „Vorgeschlagener Terminplan“ / „Freigegebener Terminplan“ mit Spalten Adresse, WE, Vorgeschlagener Termin, Trupp-Tag, Hinweis/Buchung (Abzeichen „Außerhalb des Terminfensters“ bzw. Buchungs-ID). Paging: 60 Zeilen, „Weitere <n≤120> anzeigen“, Satz „<x> von <y> Zeilen angezeigt — die Zähler oben gehen über den ganzen Lauf.“ Erklärung „„Außerhalb des Terminfensters“: Im gewünschten Zeitraum war kein Termin frei — der Vorschlag liegt auf dem nächstmöglichen. Über den Buchungslink kann der Eigentümer jederzeit einen anderen Termin wählen.“ Leerer Plan: „Der Entwurf schlägt für kein Objekt einen Termin vor. Die Gründe stehen unten.“ Abschnitt „Übersprungen“: „<n> – <Grund>“ absteigend sortiert. Warnungen (gelb) und Fehler („<n> Objekte konnten nicht angelegt werden“ + Liste).
- Checkbox (nur im Trockenlauf und wenn Grund `vorschlag_vergangen` > 0 oder bereits aktiv): „Vergangene Vorschläge erneuern (<n>): alter Link wird ungültig, der Eigentümer bekommt eine neue Anfrage“ → rechnet den Entwurf mit `vergangene_erneuern: true` neu. Nur Admin.

#### Regeln für den Terminplan (Unterkarte in Schritt 4)

Daten: `GET /api/v1/playbook/regeln?art=<art>` (Dump: Installation, `version 27`). Jede Regel: Name, aktueller Wert, Wirkungssatz, optional Aktionsknopf rechts (Admin).

1. **Antwortfrist für Vorschläge** (nur Erkundung, nur wenn `antwortfrist` geliefert):
   - Wert: „aus“ oder Dauer (z. B. „3 Tage“).
   - Wirkung: bei aus „Ein vorgeschlagener Termin ist nicht für den Eigentümer reserviert.“ bzw. „Ein Vorschlag von heute liegt frühestens am <Wt, TT.MM.>. Ein so früher Termin lässt sich nur bis heute Mitternacht online bestätigen und ist nicht reserviert.“; bei gesetzter Frist „Ein Vorschlag von heute liegt frühestens am <…> und bleibt bis <…> für den Eigentümer reserviert und bestätigbar. Ohne Frist läge er frühestens am <…>.“
   - Knopf „Antwortfrist ändern“ → lädt `GET /api/v1/terminarten` (Terminart `erkundung`), öffnet Inline-Feld „Antwortfrist in Tagen“ (Zahl, 0–14, ganzzahlig; Hinweis „0 schaltet sie aus. Die <n> Werktage bis zum frühesten Termin zählen ab dem Ende der Frist.“), „Antwortfrist speichern“ (deaktiviert wenn ungültig/unverändert) / „Abbrechen“.
   - Speichern: `PUT /api/v1/terminarten/erkundung` mit `expected_version` (der Terminart), `termin_dauer_minuten`, `erste_stufe_in`, `stufen_abstand`, `link_gueltigkeit` (unverändert mitgeschickt), `antwortfrist: "P<n>D"` bzw. `null`. Meldung „Gespeichert: Antwortfrist für Vorschläge aus / 1 Tag / <n> Tage.“
   - Felder: `antwortfrist{wert, vorlauf_werktage, gehalten_bis, fruehester_ohne_frist}`, `fruehester_vorschlagstag`.
2. **Wegeplanung**: Wert-Abzeichen „an“ (grün) / „aus“.
   - Wirkung an, Installation: „Die Objekte kommen nach Gebiet und Straße dran. Der Termin bleibt der erste freie.“; an, Erkundung: „… Eine Erkundung liegt möglichst auf einem Tag, an dem der Erkunder schon in der Straße oder im Gebiet ist, dafür bis zu 7 Tage später.“; aus: „Jedes Objekt bekommt den ersten freien Termin, gleich wo es liegt.“
   - Knopf „Wegeplanung ausschalten/einschalten“ → Bestätigungsdialog „Wegeplanung einschalten?“/„… ausschalten?“ mit Folgetext (einschalten: neue Terminpläne nach Gebiet/Straße, Erkundung bis zu 7 Tage später, Buchungsseite zeigt solche Termine zuerst, bestehende Vorschläge bleiben; ausschalten: wieder erster freier Termin, Buchungsseite nur nach Uhrzeit, bestehende bleiben), Knopf „Einschalten“/„Ausschalten“.
   - API `PUT /api/v1/playbook/regeln` mit `expected_version`, `art`, `wegeplanung: bool`. Meldung „Die Wegeplanung ist eingeschaltet/ausgeschaltet.“
3. **Sendelimit**: Wert „<je_tag> Mails je Tag (eigener Wert, Standard <standard>) · heute <heute_verbraucht> verschickt“ bzw. „noch nicht bekannt“.
   - Wirkung: „Anfragen und Erinnerungen zählen mit. Bestätigungen und Absagen zählen nicht und gehen immer sofort hinaus. Was darüber liegt, geht am nächsten Tag hinaus. Grobe Faustregel: Auf Dauer trägt das etwa <floor(je_tag / mails_je_anfrage)> neue Anfragen je Tag, denn zu einer Anfrage gehören bis zu <mails_je_anfrage> Mails.“ (Archiv: 300/3 → 100). Unbekannt: „Der Versanddienst hat sich noch nicht gemeldet. Bis dahin lässt sich das Sendelimit nicht ändern.“
   - Knopf „Sendelimit ändern“ (Admin, bekannt, und `min < max` oder eigener Wert gesetzt) → Feld „Mails je Tag“ (ganzzahlig, `min`..`max`, Archiv 1–300; Hinweis „Mehr als <max> Mails je Tag schaltet der Betrieb frei.“, wenn max ≤ Standard), Knöpfe „Sendelimit speichern“ (deaktiviert wenn ungültig/unverändert), „Zurück auf Standard“ (nur bei eigenem Wert, sendet `sendelimit_je_tag: null`), „Abbrechen“. Ist `min ≥ max` ohne eigenen Wert: „Ein anderes Sendelimit schaltet der Betrieb frei.“
   - API `PUT /api/v1/playbook/regeln` mit `expected_version`, `art`, `sendelimit_je_tag`. Meldungen „Gespeichert: Sendelimit <n> Mails je Tag.“ / „Gespeichert: Es gilt wieder der Standard, <n> Mails je Tag.“
   - Das Sendelimit ist mandantenweit (gilt für alle Projekte/Terminarten).
- Ist ein Entwurf bereits gerechnet, wird er bei jeder Regeländerung verworfen; Zusatz „Der Entwurf wurde mit der alten Regel gerechnet und ist verworfen. Bitte neu erzeugen.“
- `laufend.eingerichtet=false` → „„Terminplan laufend fortsetzen“ ist für dieses Konto noch nicht eingerichtet. Der Betrieb schaltet es frei.“
- Server-Fehlercodes mit Warnmeldung (Servertext): `stale_object`, `sendelimit_ausserhalb`, `sendelimit_unbekannt`; bei `ungueltige_eingabe` der Antwortfrist werden Feldfehler angezeigt.

#### Schritt 5 – Freigeben & Senden

- Satz z. B. „2 Mails sind gescheitert (von 1758 insgesamt) — 1740 versendet, 2 noch in der Warteschlange. 14 wurden gestoppt, weil eine Antwort oder ein neuer Termin dazwischenkam, und gehen nicht mehr raus. Für ein Objekt wurde ein Terminplan gestoppt.“ Status `blockiert` sobald Mails gescheitert sind. Leerzustand: „Noch keine Mail eingereiht. Mit der Freigabe des Terminplans gehen Anschreiben und Erinnerungen in den Versand.“
- Werte „Laufende Erinnerungen“ (`laufende_leitern`), „Eingereiht“, „Versendet“, „Gescheitert“.
- Liste der letzten 5 Mails: Vorlagenname (z. B. „Erkundung: Terminbestätigung“), Zustand (siehe Enum Versandzustand; `angehalten` → „Angehalten“), Zeitpunkt.
- Knopf **„Terminplan freigeben“** (primär) – aktiv nur wenn ein Trockenlauf mit `angelegt > 0` vorliegt, Schritt 4 nicht blockiert, Einstellungen seit dem Entwurf unverändert (`einstellungen_version`) und Admin. Bei veraltetem Entwurf daneben „Seit dem Entwurf hat sich etwas geändert – bitte den Terminplan neu ansehen.“
- **Bestätigungsdialog**: Titel „<n> Terminmails jetzt senden?“ (Installation) / „<n> Anfragen zur Erkundung jetzt senden?“ / bei 0 Erstmails (Bündelung) „Vorschläge in laufende Sammelmails aufnehmen?“; Text „Jeder Eigentümer bekommt einen (konkreten) Termin (für die Erkundung) vorgeschlagen und kann ihn bestätigen oder einen anderen wählen. Das lässt sich nicht zurückholen.“; ggf. „Darunter <n> erneuerte Vorschläge: ihr alter Link wird ungültig.“; Knöpfe „Abbrechen“ / „<n> Mails senden“ bzw. „Terminplan freigeben“ (während: „Wird gesendet …“).
- API `POST /api/v1/vorgang/start` mit `expected_version: <einstellungen_version>`, `plan_hash` (aus dem Entwurf; Server prüft, dass der Plan unverändert ist), plus dieselben Auswahlfelder wie der Entwurf. Antwort wie Entwurf mit `dry_run=false`. Erfolg: „<n> Mails gehen raus.“ bzw. „Die Vorschläge sind in den nächsten Sammelmails enthalten.“; mit Warnungen/Fehlern als gelbe Meldung „… Der Lauf meldet dazu:“ / „– <n> Objekte nicht angelegt:“ + Liste. `veraltet` → Entwurf verworfen, Warnung „Seit dem Entwurf …“.

**Laufende und gestoppte Terminpläne** (`GET /api/v1/vorgang/laeufe`, **nicht** projektgefiltert):
- Laufende: „<Terminart> · Projekt <P> · Liste <Datei · Blatt> · Freigabe vom <Datum> · <n> Objekte laufen · Nr. <letzte 6 Zeichen der Lauf-ID>“ (bei Einzelvorschlag „Einzelner Vorschlag · <Terminart> · <Adresse>“, „Klick vom“ statt „Freigabe vom“); roter Knopf „Terminplan stoppen“ (Admin).
- Stopp-Dialog: Titel „Terminplan für <n> Objekte stoppen?“; Kopfzeile des Laufs; Texte: „Diese Objekte bekommen keine Anfrage und keine Erinnerung mehr. Mails, die schon draußen sind, holt das nicht zurück.“, „Offene Vorschläge und ihre Links bleiben gültig, der Eigentümer kann weiter buchen, die Termine bleiben belegt. Für diese Objekte gibt es keine Anruf-Erinnerung mehr, auch nicht für schon Angeschriebene.“, (mit `terminplan_nachschub`) „Ist für ein Projekt dieses Laufs „Terminplan laufend fortsetzen“ freigegeben, endet das mit …“, „Einzeln ausgelöste Vorschläge fallen nicht darunter …“, „Einzelne Objekte kommen nur mit „Neuer Terminvorschlag“ am Objekt wieder in Gang; der fragt vorher nach. Einen neuen Terminplan gibt es erst, wenn die offenen Vorschläge storniert sind.“ Knopf „<n> Objekte stoppen“ (destruktiv).
  - API `POST /api/v1/vorgang/stopp` mit `expected_version: 1`, `lauf`. Antwort `gestoppt`, `neu_gestoppt`, `mails_draussen`, `mails_angehalten`, `mails_ungeklaert`, `mails_weiter`, `dauerlauf_beendet[]{projekt, art}`. Meldung „Terminplan gestoppt: <n> Objekte angehalten, <k> Mails waren schon draußen.“ (bzw. „Dieser Terminplan war schon gestoppt …“, „Hier war nichts mehr zu stoppen …“) + Detailsätze (angehaltene Warteschlangen-Mails, ungeklärte Mails, Sammelmails an andere Pläne, beendetes Fortsetzen).
- Gestoppte: „Gestoppt: <Kopf> · am <Datum> · <n> Objekte · <k> Mails waren draußen · <m> offene Vorschläge · Nr. …“; Knopf „Offene Vorschläge dieses Laufs stornieren“ (nur wenn m > 0, Admin).
  - Storno-Dialog: Titel „<m> offene Vorschläge stornieren?“; „Die Termine werden wieder frei. Die Links dieser Vorschläge gelten nicht mehr: Der Eigentümer sieht „Dieser Link ist ungültig“. Es geht keine Mail raus, auch nicht an die, die schon eine bekommen haben (<k> Mails waren draußen).“, „Bestätigte Termine bleiben. Danach können diese Objekte in einen neuen Terminplan.“, „Das Storno ist endgültig: Die Vorschläge und ihre Links kommen nicht zurück.“; Knopf „<m> Vorschläge stornieren“.
  - API `POST /api/v1/vorgang/stopp/vorschlaege` mit `expected_version: 1`, `lauf`, `erwartet: <m>` (Konfliktschutz). Antwort `storniert`, `links_entwertet`, `zurueck_auf_neu`, `nicht_storniert`. Meldung „<n> Vorschläge storniert. Die Termine sind wieder frei, die Links gelten nicht mehr, es ging keine Mail raus.“ + ggf. „<n> Objekte ohne je gesendete Mail stehen wieder auf „neu“.“ / „<n> Vorschläge gingen nicht: Sie wurden inzwischen zugesagt oder geändert.“
  - Fehlercodes `vorschlaege_geaendert`, `lauf_nicht_gestoppt` → Warnung mit Servertext + Neuladen.
- Nicht-Admin: „Das dürfen nur Admins. Bitten Sie <Admin A> oder <Admin B>.“ (Namen aus `verwaltung[]`).

**Terminplan laufend fortsetzen** (Dauerlauf; nur mit Schalter `terminplan_nachschub`):
- Kopf „Terminplan laufend fortsetzen“ + Abzeichen „Aktiv“ (grün) / „Aus“.
- Ohne gewähltes Projekt: „Die Freigabe gilt je Projekt und Terminart. Wählen Sie ein Projekt, um für die <Terminart> freizugeben oder die Zahlen zu ändern.“ + Liste aller aktiven Dauerläufe dieser Terminart (`GET /api/v1/vorgang/dauerlaeufe?art=`) je mit „Beenden“.
- Mit Projekt (`GET /api/v1/vorgang/dauerlauf?projekt_id=&art=`): aktiv → „Aktiv seit <Datum> · freigegeben von <Admin> · höchstens <n> je Tag · Termine in den nächsten <h> Tagen“; „Letzter Lauf <Zeit>: <n> neue Terminvorschläge · <a> auf die Anrufliste · <s> übersprungen · <f> mit Fehler“ (oder „nicht gelaufen. <Satz>“, „Noch kein Lauf.“); Übersprung-Liste „<n> – <Grund>“; bei Grund `max_erreicht`: „<n> Objekte warten noch, weil je Tag höchstens <max> drankommen. Das sind etwa <ceil(n/max)> Werktage.“; Warnungen „<Admin> ist nicht mehr als Admin aktiv. Das System schreibt erst wieder an, wenn ein Admin die Freigabe neu bestätigt.“ (`freigabe_gueltig=false`) und „Das Projekt ruht (abgeschlossen oder archiviert): Der Lauf lässt es aus, bis es wieder aktiv ist.“ Inaktiv: „Nicht freigegeben: Jeder Terminplan braucht hier einen Klick.“ bzw. bei ruhendem Projekt „Dieses Projekt ruht … Hier lässt sich nichts freigeben.“
- Felder „Höchstens je Tag“ (Zahl, 1–500, Default 50) und „Termine in den nächsten Tagen“ (Zahl, 7–90, Default 21; Grenzen können vom Server kommen: `grenzen.max_je_tag/horizont_tage{min,max,standard}`); Unterzeile „1 bis 500“ / „7 bis 90“, rot bei ungültig (nur Ziffern, 1–6 Stellen, im Bereich).
- Sendelimit-Warnung, wenn Summe aller aktiven Freigaben je Tag (`laufend.summe_je_tag`, angepasst um den Eingabewert) das Sendelimit übersteigt: „(Mit höchstens <x> je Tag für dieses Projekt dürften) Alle aktiven Freigaben zusammen <S> neue Anfragen je Tag anlegen. Das Sendelimit lässt <L> Mails je Tag hinaus. Der Rest geht am nächsten Tag hinaus, und Erinnerungen zählen mit.“
- Knöpfe: inaktiv → „Laufend fortsetzen“; aktiv → „Zahlen ändern“ (nur bei Änderung) oder „Freigabe neu bestätigen“ (wenn Freigabe ungültig und nichts geändert) + „Beenden“. Bestätigungsdialoge: „Terminplan laufend fortsetzen?“ / „Zahlen ändern?“ / „Freigabe neu bestätigen?“ mit „<Projekt> · <Terminart>“ und „Ab jetzt schreibt das System an Werktagen von selbst die nächsten Eigentümer an, höchstens <n> je Tag und nur für Termine in den nächsten <h> Tagen. Jede Mail geht ohne weiteren Klick hinaus. Beenden geht jederzeit.“ (+ „Sie stehen danach als Freigeber im Protokoll.“); „Laufendes Fortsetzen beenden?“ mit „Das System schreibt für dieses Projekt nicht mehr von selbst an. Ein Terminplan braucht dann wieder einen Klick.“ und „Was schon draußen ist, läuft weiter: offene Vorschläge, ihre Links und die Erinnerungen. Die hält „Terminplan stoppen“ an.“
- API `PUT /api/v1/vorgang/dauerlauf` mit `expected_version`, `projekt_id`, `art`, `aktiv`, bei aktiv zusätzlich `max_je_tag`, `horizont_tage`. Antwort: Dauerlauf-Stand (`projekt_id`, `projekt`, `projekt_ruht`, `art`, `aktiv`, `version`, `max_je_tag`, `horizont_tage`, `aktiv_seit`, `freigegeben_von`, `freigabe_gueltig`, `grenzen`, `letzter_lauf{am, gelaufen, satz, angelegt, auf_anrufliste, fehler, uebersprungen_erklaert[]}`). Erfolg: „„Terminplan laufend fortsetzen“ gilt für <Projekt>: höchstens … .“ + „Der nächste Lauf an einem Werktag schreibt die ersten Eigentümer an.“ bzw. Beenden-Meldung. Fehlercodes mit Warnung: `stale_object`, `funktion_aus`, `projekt_ruht`, `leiter_vorlagen_fehlen`, `horizont_zu_kurz`.
- Fachlich: Die Freigabe ist an die Person gebunden; verliert sie die Admin-Rolle, pausiert der Lauf bis zur Neubestätigung. Lauf nur an Werktagen (im Archiv 08:00).

#### Schritt 6 – Antworten & Zusagen

- Satz z. B. „135 Termine zugesagt, 212 Vorschläge noch offen, 0 Antworten im Posteingang. 2 Vorschläge sind pausiert; ihr Link ist zu.“ / Leer: „Noch keine Terminvorschläge unterwegs — Zusagen können erst nach der Freigabe eintreffen.“
- Werte „Zugesagt“, „Offene Vorschläge“, „Im Posteingang“; Knöpfe „Zu den Zusagen“, „Zum Posteingang“.
- Weitere Serverfelder (nicht angezeigt): `draussen`, `ungeklaert`, `gestoppt_ohne_mail`, `pausiert`.

#### Agent-Regeln, eigene Regeln und Agent-Playbooks (Assistent › Gelernt)

**Zweck.** Wissen, das der Assistent (LLM-Chat, „Agent v2“) über den Mandanten gelernt hat; Seite „Was der Assistent über TLI gelernt hat“ mit „Zurück zum Gespräch“. Einleitung: „Hier steht, was sich der Assistent für TLI gemerkt hat. Jede Änderung ist eine neue Version; eine frühere lässt sich ansehen und zurückholen. Was Kunden betrifft, ändert der Assistent nie selbst.“ Ist `agent_v2` aus: „Der Assistent als Agent ist für Ihr Unternehmen noch nicht eingeschaltet. Sie können alles ansehen; ändern geht, sobald er eingeschaltet ist.“

**Abschnitte** (alle parallel geladen):
1. **Warten auf Freigabe** – Regelvorschläge (`GET /api/v1/agent/regeln?status=vorgeschlagen`). Karte: Regeltext; ggf. Hinweis „Vorschlag nach dem Lesen einer Mail/Datei – Inhalt prüfen“ (`nach_fremdtext`, `fremdtext_art=gelesen`) bzw. „Die Nachricht kann eingefügten Text enthalten – Inhalt vor dem Freigeben prüfen.“ (`eingefuegt`); Abzeichen Bereich (Erinnerungen/Priorisierung/Kommunikation/Kapazität/Sonstiges) und Geltung („Alle Projekte“ / „Projekt: <Name>“); „<Datum> · vom Assistenten im Gespräch mit <Benutzer>“; Knöpfe „Regel freigeben“ / „Verwerfen“ → `POST /api/v1/agent/regeln` mit `regel_id`, `aktion: "freigeben"|"verwerfen"` (optional `geltung`). Meldungen „Regel freigegeben — sie wird ab jetzt als Kontext mitgegeben.“ / „Regel verworfen.“; Konflikt: „Darüber ist schon entschieden. Der aktuelle Stand ist geladen.“ Leer: „Kein Regelvorschlag wartet auf Freigabe.“
2. **Arbeitsregeln** (= „eigene Regeln“, `GET /api/v1/agent/regeln/eigene`): Karte mit Text, Abzeichen „Alle Projekte“/„Projekt: <Name>“, „Aus“, „Betrifft Kunden“, „Von der Verwaltung freigegeben“ (`aus_freigabe`), Wirkung „Wirkt“ (`wirkung=einstellung`) bzw. „Nur Hinweis“ (`hinweis`), „Version n · zuletzt <Datum>“; Wirkungstext vom Server (Archiv durchgehend: „Nur Hinweis: Der Assistent liest sie; Import, Terminplan und Versand nicht.“), bei `umsetzbar` Zusatz „Der Assistent kann sie in eine Einstellung umsetzen: Sagen Sie ihm „Setz die Regel um“; er zeigt eine Karte mit den Zahlen.“; bei Konflikt mit einer Einstellung Warnbox „Was gilt?“ (`frage`) mit Anleitung. Aktionen: „Versionen ansehen“ (lädt `GET …/eigene/{id}` mit `versionen[]`, Wortdiff „neu:“/„entfernt:“, je Version „Version n · angelegt/geändert/deaktiviert/wieder aktiviert/zurückgeholt/als Vorschlag freigegeben [aus Version m] · aus · gilt jetzt“, Knopf „Diese Version zurückholen“ → `POST …/eigene/{id}/zurueckholen` `{expected_version, version}`); „Wieder nur Hinweis“ (Admin, bei `einstellung`) → `POST …/eigene/{id}/wirkung` `{expected_version, wirkung:"hinweis"}`; „Deaktivieren“/„Wieder aktivieren“ → `PUT …/eigene/{id}` `{expected_version, aktiv}`. Regeln mit `betrifft_kunden` darf nur die Verwaltung ändern („Eine Regel über Kunden ändert nur die Verwaltung.“). Leer: „Noch keine Regel. Sagen Sie dem Assistenten zum Beispiel: „Merk dir als Regel: Erkundungen in Musterstadt nur vormittags.““
3. **Abläufe (Playbooks)** (`GET /api/v1/agent/playbooks`; Archiv: leer): Name, Beschreibung, Markdown-Ablauf, „Aus“, Version; „Ablauf und Versionen ansehen“ (`GET …/playbooks/{id}`), „Deaktivieren/Wieder aktivieren“ (`PUT …/playbooks/{id}` `{expected_version, aktiv}`), Zurückholen (`POST …/playbooks/{id}/zurueckholen`). Leer: „Noch kein Ablauf. Der Assistent schreibt einen, wenn Sie ihn darum bitten: „Leg als Playbook an, wie wir eine neue Liste einplanen.““
4. **Lektionen** (`/api/v1/agent/lektionen`) und 5. **Planungsstand** (`/api/v1/agent/planung`) – Querverweis, gehören zum Assistenten.

**Inhalt im Archiv** (`api_v1_agent_regeln.json`: 11 Regeln, 10 `freigegeben`, 1 `verworfen`, `offen: 0`; `api_v1_agent_regeln_eigene.json`: 10 aktive eigene Regeln, alle `wirkung=hinweis`, `umsetzbar=false`; 8 mandantenweit, 2 für Oberhausen-Ost), sinngemäß:
- Tagesziel Erkundung: je Werktag Vorschläge mit zusammen ca. 100 WE je Erkunder-Kalender, damit ≥ 35 WE/Tag bestätigt und erkundet werden (Bereich Kapazität).
- Objekte mit 1 WE gehören nicht zum Ausbau und werden weder zur Erkundung noch zur Installation bearbeitet; zusätzlich (Projekt Oberhausen-Ost) „Objekte mit nur 1 WE bekommen keine E-Mail“.
- Kontaktverbote für drei bestimmte Eigentümer/Verwalter: <Wohnungsgesellschaft A>, <Hausverwaltung B>, <Medienfirma C> („nicht kontaktieren“).
- Spaltenlogik der OXG-Liste: `NE3b_Begehung`/`NE3b_Abnahme` ignorieren; `NE4_Begehung = ja` ⇒ erkundet (keine Erkundungsanfrage), `nein` ⇒ Anfrage schicken; `NE4_Abnahme = ja` ⇒ keine Installationsanfrage, `nein` ⇒ auf Installationsfreigabe warten.
- Objekt in der Gesamtliste grün markiert oder „gebaut“ (z. B. 3 von 3 WE) ⇒ gilt als installiert, wird nicht angeschrieben.
- Farblegende der Originalliste: keine Füllung = keine Erkundung, Orange = erkundet, Gelb = Installation terminiert, Grün = installiert/abgemeldet, Rot = beim Termin nicht gebaut, Lila = Klärung; für Oberhausen-Ost zusätzlich zwei Türkis-Töne = keine Füllung.
- Verworfen: Priorisierung nur ungefärbter Objekte (Oberhausen-Ost).

**Wie Regeln den Agenten beeinflussen.** Freigegebene Regeln werden dem Assistenten als **Kontext** mitgegeben („sie wird ab jetzt als Kontext mitgegeben“). Mit `wirkung=hinweis` liest **nur der Assistent** sie – Import, Terminplan und Versand beachten sie nicht. Nur Regeln mit `wirkung=einstellung` („Wirkt“) sind in eine harte Einstellung umgesetzt (z. B. „Erstkontakt ab WE“, Kontaktsperren); der Assistent kann eine `umsetzbare` Regel auf Zuruf („Setz die Regel um“) als Aktionsvorschlag in eine Einstellung überführen, der wiederum vom Menschen freigegeben wird (Freigaben). Kontaktverbote wirken hart nur über Kontaktsperren (im Protokoll: „Kontakt für alle Projekte und künftigen Importe gesperrt“). Der Terminplan wendet die WE-Schwelle unabhängig von den Regeln über die Einstellung „Erstkontakt ab WE“ an (Übersprung-Grund `weniger_we_als_erstkontakt_ab_we`, z. B. 329 im letzten Dauerlauf).

---

### Import (desktop_12, mobil_12)

**Quellen dieser Analyse:** Screenshots `desktop_12_import.png/.txt`, `mobil_12_import.png/.txt`; Code `code/lesbar/ImportBereich-B3Az2vIU.js`, `ArbeitsbuchImport-Bu3i1E16.js`, `arbeitsbuch-C99ervpX.js`, `NeueListen-hDjjcquL.js`, `NeueListeKarte-dnQ3zA0S.js`, `ListenFragen-DZEj1Hl4.js`, `listen-fragen-mock-DAOJd6HW.js`, `M365ImportKarte-Liv3n_aG.js`, `m365-BZWNL-53.js`, API-Client in `index-Cc33NtZE.js` (Zeilen ca. 11120–11200, 11535–11640, 12230–12380, 12800–12830, 13120–13300); Daten `daten/dump/api_v1_imports*.json`, `api_v1_listen*.json`, `api_v1_listen-fragen.json`, `api_v1_listenabgleich.json`, `api_v1_kontakt-sperrliste.json`, `api_v1_m365_dateien.json`, `api_v1_einstellungen_schalter.json`, `daten/imports/api_v1_imports_<id>.json`, `daten/merged/imports_alle.json`, `objekte_details.json`, `protokoll_alle.json`, `daten/m365/*_zeilenfarben.json`.

**Navigation:** Seitenleiste › Experte › **Import** (Hash-Route `#import`). Die Seite heißt im Browser-Titel „TLI Cockpit – Import“, Überschrift „Import“.

**Echte API oder Mock?** Das Bundle hat zwei Betriebsarten (`modus: "api"` / `"mock"`, Funktion `Kv` in `index-Cc33NtZE.js`). Im ausgelieferten Build ist `VITE_POLICY_API_SAME_ORIGIN = "1"` fest eingebaut → **Produktiv läuft immer die echte API** (gleicher Ursprung). Die Mock-Module (`listen-fragen-mock-*.js`, `m365-mock-*.js`) werden nur im Mock-Modus (lokale Entwicklung/Demo) per Lazy-Import geladen. Belege für die echte Nutzung: `daten/dump/api_v1_listen-fragen.json` enthält 7 echte entschiedene Fragen mit realen Dateinamen und Zählern; Protokoll-Ereignisse `listen_frage_beantwortet` (11), `spalten_legende_gesetzt` (5).

**Aufbau der Seite (Reihenfolge von oben nach unten, wie im Code `ImportBereich` → Komponente `We`):**

| # | Sub-View | Sichtbar wenn | Im Screenshot |
|---|----------|---------------|---------------|
| 0 | Seitenkopf „Import“ + Zähler SharePoint | immer; Zähler nur wenn SharePoint konfiguriert | ja (ohne Zähler) |
| 1 | Fehlerbanner (Laden) | Ladefehler einer der drei Startabfragen | nein |
| 2 | Banner „Neue Objektliste im SharePoint“ | SharePoint hat nicht importierte Dateien und keine „Beobachtung“ aktiv | nein |
| 3 | Leerzustand „Noch keine Objektliste importiert …“ | Import-Historie leer | nein |
| 4 | **Neue Listen** | `/listen` liefert Beobachtung oder Listen | nein (`{"beobachtung":null,"listen":[]}`) |
| 5 | **Fragen zu Listen** (Region): Kontaktsperrliste, Listenabgleich, offene Listen-Fragen, „Entschieden: n Fragen zu Listen“ | sobald irgendeiner der Teile Daten hat | ja (Kontaktsperrliste + „Entschieden: 7 Fragen zu Listen“) |
| 6 | **Pausierte Vorschläge** | `pausiert > 0` oder Meldung vorhanden | ja (Textblock „2 offene Vorschläge pausieren …“) |
| 7 | **Aus SharePoint** | immer | ja („nicht konfiguriert“) |
| 8 | **Aus Microsoft 365** | Schalter `m365_assistent` = an | ja (3 Dateien) |
| 9 | **Arbeitsbuch mit mehreren Blättern** (Upload) | Client kann Arbeitsbuch | ja |
| 10 | **Objektliste hochladen** inkl. Dialog **„Zuordnung prüfen und bestätigen“** (Spalten-Zuordnung); auch für SharePoint-Datei | immer | ja (ohne Dialog) |
| 11 | Erfolgsbanner nach Einzel-Import | nach erfolgreichem Import | nein |
| 12 | **Bisher importiert** (Historie) | immer | ja (1 Zeile) |
| 13 | (verwandt, nicht auf dieser Seite) **Neue-Liste-Karte** auf „Heute“ | neue Liste wartet / übernommen ohne Anschreiben | — |

Wichtig: Sobald eine SharePoint-Datei zur Prüfung ausgewählt ist (`startAuswahl`/Zustand `a !== null`), werden alle Karten 2–9 ausgeblendet; nur der Prüf-Dialog (10) und die Historie (12) bleiben stehen.

Initial lädt die Seite parallel: `GET /api/v1/imports/sharepoint`, `GET /api/v1/imports`, `GET /api/v1/listen`. Nach jedem Import/jeder Änderung wird ein Zähler hochgesetzt und alle drei neu geladen. Ein 401/403 („nicht_angemeldet“) führt zur Abmeldung (Callback `onNichtAngemeldet`), alle anderen Fehler zeigen das generische Fehlerbanner mit „Neu laden“/„Erneut versuchen“.

---

#### 0. Seitenkopf und SharePoint-Hinweisbanner

- **Zweck:** Titel; Kurzüberblick, ob im SharePoint-Ordner neue Listen liegen.
- **Layout:** H2 „Import“ links; rechts (ab `sm`) graue Zeile mit tabellarischen Ziffern.
- **Elemente:**
  - Zähler-Text: „1 Liste im SharePoint“ bzw. „{n} Listen im SharePoint“, ergänzt um „ · {m} noch nicht importiert“ (nur wenn `konfiguriert = true`).
  - Info-Banner (Ton „info“) Titel **„Neue Objektliste im SharePoint“**, Text: „**{Dateiname}** vom {Datum} (und {k} weitere) — noch nicht importiert.“ Button **„Jetzt ansehen“** → öffnet die Prüfung (Sub-View 10 im SharePoint-Modus) für die *erste* nicht importierte Datei.
  - Leerzustand (Icon): „Noch keine Objektliste importiert — aus dem SharePoint-Ordner holen oder per Upload von Ihrem Rechner.“ (wenn Historie leer und keine Prüfung offen).
- **Regeln:** Banner nur, wenn keine Prüfung offen, mindestens eine Datei mit `bereits_importiert = false` und `/listen` keine `beobachtung` meldet (wenn die Ordner-Beobachtung aktiv ist, übernimmt „Neue Listen“ diese Rolle).
- **Mobil:** identisch, Zähler rutscht unter den Titel.

#### 1. Neue Listen (Ordner-Beobachtung)

- **Zweck:** Der Server beobachtet einen SharePoint-Ordner. Jede neu abgelegte Liste wird automatisch vorgeprüft und hier als Kandidat angezeigt; der Nutzer **übernimmt**, **verwirft** oder setzt eine **Frist** („Terminiert bis“).
- **Layout:** Karte, H3 „Neue Listen“, daneben „Zuletzt geprüft: {Datum/Zeit}“. Darunter Liste von Unterkarten (je Liste eine umrandete Box).
- **Elemente je Liste:**
  - Name der Datei; bei Status `wartet` „gefunden {Datum}“, sonst Badge grün **„übernommen“**.
  - Befundzeile (nur `wartet`): bei Analysefehler roter Text = `analyse_fehler`. Sonst „{neu} neu · {vorhanden} schon da · {fehlerhaft} fehlerhaft · {dubletten} doppelt“ (Teile mit 0 entfallen, „neu“ immer). Zusätzlich bernsteinfarben „Es fehlt: {Felder}.“ und „Eine Spalte ist unklar.“ / „{n} Spalten sind unklar.“. Wenn Felder fehlen, wird die Zählzeile unterdrückt.
  - Projektwahl (nur Schalter `oberflaeche_neu` = an, Status `wartet`, `bereit = true`): siehe Komponente „Projekt-Auswahl“ unten; Vorbelegung aus `projekt_vorschlag` („Vorschlag aus dem Ordner der Liste …“).
  - Datumsfeld **„Terminiert bis“** (`type=date`, Breite 11rem), Vorbelegung `frist` der Liste oder leer.
  - Buttons: **„Liste übernehmen“** (primär; nur `wartet` + `bereit`; gesperrt, wenn Projektwahl ungültig), **„Spalten prüfen“** (outline; nur `wartet`, nicht bereit, kein Analysefehler → öffnet Prüf-Dialog Sub-View 10 im SharePoint-Modus mit `item_id`), **„Verwerfen“** (ghost; nur `wartet`), **„Frist speichern“** (outline; nur übernommene Listen, wenn das Datum geändert wurde).
- **Aktionen → API:**
  - Übernehmen: `POST /api/v1/listen/{id}/uebernehmen`, Header `Idempotency-Key` (neu je Klick), Body `{expected_version: <liste.version>, frist?: "YYYY-MM-DD", projekt_id? | projekt_neu?}` → Antwort = Import-Lauf (wie `/imports/bestaetigt`). Fehlercode `liste_braucht_pruefung` → statt Fehlermeldung wird automatisch der Prüf-Dialog geöffnet.
  - Verwerfen: `POST /api/v1/listen/{id}/verwerfen`, Body `{expected_version}` → Listen-Objekt.
  - Frist: `PUT /api/v1/listen/{id}/frist`, Body `{expected_version, frist: "YYYY-MM-DD" | null}` → Listen-Objekt.
- **Daten (`GET /api/v1/listen`):** `beobachtung {geprueft_am, erfolgreich_am, fehler}` | null; `listen[] {id, item_id, name, ordner, geaendert_am, erkannt_am, status, zeilen, neu, vorhanden, fehlerhaft, dubletten, fehlende_felder[], ungeklaerte_spalten (Zahl), analyse_fehler, bereit, frist, import_run_id, entschieden_am, ohne_anschreiben, version, projekt_vorschlag {id, name}}`.
- **Enum `status`:** `wartet`, `uebernommen`, `verworfen`, `ersetzt` (unbekannte Werte → `ersetzt`).
- **Regeln:** Gleichzeitig nur eine Aktion (Sperre über Ref); alle Buttons während einer Aktion gesperrt. Beobachtungsfehler (`beobachtung.fehler`) als Warnbanner. Ohne Listen: „Keine neue Liste im Ordner.“. Die ganze Karte entfällt, wenn weder Beobachtung noch Listen existieren (Ist-Zustand im Archiv).
- **Zustände:** leer/ausgeblendet · wartet (bereit / nicht bereit / Analysefehler) · übernommen (nur Frist änderbar) · Fehlerbanner (rot) mit Servertext.
- **Mobil:** Buttons umbrechen (flex-wrap), Datum volle Breite nicht erzwungen.

**Komponente „Projekt-Auswahl“ (in Neue Listen, Neue-Liste-Karte und Spalten-Zuordnung, nur bei `oberflaeche_neu`):**
- Label „Projekt“, Select: erste Option **„Ohne Projekt“** (Wert leer), dann alle Projekte außer Status `archiviert` und außer dem Pseudo-Projekt „Ohne Projekt“, letzte Option **„Neues Projekt …“**.
- Bei „Neues Projekt …“: Textfeld **„Name des neuen Projekts“**, Pflicht, max. **120 Zeichen** (Feld erlaubt 121 zum Erkennen); Fehlermeldungen „Bitte einen Namen eingeben.“ / „Höchstens 120 Zeichen.“.
- Hinweistexte: „Die Objekte kommen nach „Ohne Projekt“. Bereits zugeordnete Objekte bleiben in ihrem Projekt.“ · „Neue Objekte und Objekte ohne Projekt kommen in dieses Projekt. Bereits zugeordnete bleiben, wo sie sind.“ · „Vorschlag aus dem Ordner der Liste. Sie können ein anderes Projekt wählen.“ · Bei Ladefehler: „Die Projekte konnten nicht geladen werden. Ohne Wahl kommen die Objekte nach „Ohne Projekt“.“
- Vorbelegung: Vorschlag mit vorhandener ID → diese; Vorschlag nur mit Name → „Neues Projekt …“ mit Name; sonst aktuelles Projekt des Nutzers; sonst leer.
- Request-Feld: `projekt_id` (bestehend) **oder** `projekt_neu` (Name), sonst nichts.

#### 2. Fragen zu Listen — Kontaktsperrliste

- **Zweck:** Kontakte (Eigentümer/Verwaltungen), die *nie* angeschrieben werden dürfen, projektübergreifend und für künftige Importe sperren bzw. entsperren.
- **Layout:** schmale Karte oben auf der Seite: Label „Kontaktsperrliste“ + Select „Kontakt wählen“ (Screenshot: ein Eintrag <Wohnungsgesellschaft A>).
- **Elemente:**
  - Select mit allen gesperrten Kontakten (Strings).
  - Nach Auswahl: Vorschau „{n} Objekte im Bestand betroffen.“ (bzw. „1 Objekt …“), Button **„Kontakt von der Sperrliste entfernen“**.
  - Sperren (Hinzufügen) erfolgt **nicht hier**, sondern im Arbeitsbuch-Prüfergebnis: Suchfeld „Soll ein Kontakt gesperrt werden?“ (Datalist aus `kontakte` der geprüften Datei, Platzhalter „Kontakt der Liste suchen“) → gleiche Vorschau + Button **„Kontakt für alle Projekte und künftigen Importe sperren“**. Daneben auch über den Assistenten (Freigabe-Karte).
- **Aktionen → API:**
  - Liste: `GET /api/v1/kontakt-sperrliste` → `{items: [string]}`.
  - Vorschau: `GET /api/v1/kontakt-sperrliste?kontakt={name}&aufheben={true|false}` → `{objekte: n}`.
  - Sperren/Entsperren: `POST /api/v1/kontakt-sperrliste`, Header `Idempotency-Key`, Body `{expected_version: 1, kontakt, erwartet: <Vorschau-Zahl>, aufheben: bool}` → `{satz}` (Erfolgstext, z. B. „Kontakt für alle Projekte gesperrt.“). `erwartet` dient als optimistische Prüfung: hat sich die betroffene Menge geändert, lehnt der Server ab; der Client lädt die Vorschau neu („Vorschau neu laden“).
- **Regeln:** Wirkung laut Texten: Kontakt gesperrt für alle Projekte und künftige Importe; offene Vorschläge an ihn pausieren, Link sagt „zurzeit nicht buchbar“. Abgleich des Kontakts vermutlich über Namensgleichheit des Kontakt-/Firmenfelds (siehe Offene Fragen).
- **Mobil:** Select volle Breite.

#### 3. Fragen zu Listen — Listenabgleich

- **Zweck:** Wenn eine bereits importierte Liste sich geändert hat (z. B. M365-Datei neu gelesen, nächtliches Skript), sammelt der Server die Abweichungen als „Stand“ und wartet auf eine Freigabe, bevor Objekte umgestellt werden (Schalter `listenabgleich`).
- **Layout:** je Datei eine Section mit H3 „Listenabgleich für {Dateiname}“.
- **Elemente:** Satz: „{n} Objekte. {erkundet} erkundet, {offen} wieder offen, {sperren} neue Sperren. {vorschlaege} Vorschläge werden zurückgezogen, {pausen} pausiert, {termine} bestätigte Termine müssen geprüft werden. {fortsetzungen} Vorschläge gelten wieder. Bei {erinnerungen} laufen die Erinnerungen weiter.“; aufklappbar **„Änderungen je Objekt“** mit Zeilen „{objekt_id} · {blatt} · {spalte} · {alt|leer} → {neu|leer}“; Button **„Listenabgleich freigeben“** (nach Freigabe deaktiviert, Text „Freigegeben“).
- **Aktionen → API:** `GET /api/v1/listenabgleich` → `{items: [{datei_id, name, stand, objekte, erkundet, offen, sperren, vorschlaege, pausen, termine, fortsetzungen, erinnerungen, aenderungen[{objekt_id, blatt, spalte, alt, neu}], freigegeben}]}`; `POST /api/v1/listenabgleich` Body `{expected_version: 1, datei_id, stand}` → `{satz}`.
- **Regeln:** Ist mindestens ein Eintrag freigegeben, pollt der Client alle **30 s** neu, bis der Server ihn verarbeitet hat. Protokoll: `import_alarm` „Listenabgleich wartet auf Freigabe für 255 Objekte.“ → `listenabgleich_freigegeben` (Operator) → `listenabgleich_uebernommen` (System) „Listenabgleich: 255 freigegebene Objekte übernommen, 0 wegen Änderung zurückgestellt. 0 Objekte weichen neu ab.“ Pro Objekt entsteht ein Protokoll `listenabgleich` mit Zellen (`blatt`, `spalte` bzw. `#farbe`, `gesehen {art, belegt, wert, grund}`) und Folgen (Sperre gesetzt, Termin zu prüfen).
- **Zustände:** keine Items → Section fehlt (Ist-Zustand: `{"items":[]}`); wartet; freigegeben (Polling); Fehler → rotes Banner.

#### 4. Fragen zu Listen — offene Listen-Fragen (KI-/Regel-Rückfragen)

- **Zweck:** Der Import stellt Rückfragen, wenn er die Bedeutung einer **Zeilenfarbe** oder einer **Spalte** nicht kennt oder wenn die **Liste dem widerspricht, was im System schon läuft**. Bis zur Antwort wirkt die betreffende Farbe/Spalte nicht (bzw. betroffene Objekte bekommen keine erste Mail).
- **Datenquelle:** `GET /api/v1/listen-fragen` → `{items: [offene Fragen], entschieden: [beantwortete]}`. Felder je Frage: `id, version, art (farbe|widerspruch|spalten), datei ("m365:<id>"), datei_name, blatt, schluessel, farben[{hex, name}], zeilen, gesamt, laufend, erinnerungen, zebra, beispiele[{zeile, adresse}], muster[], satz, grund, bedeutungen[{wert, text}], offen_seit, erinnerung (bool), status, antwort, aufteilung {liste_gilt, einladung_gilt}, objekte[], neue_zeilen, spalten[], bedeutungen_spalten[], zuordnung[], vorschlag_hinweis`.
- **Gemeinsame Elemente:** Badge bernstein „Wartet seit einem Tag“ / „Wartet seit {n} Tagen“ (wenn `erinnerung = true`; Tage = ab `offen_seit`, mind. 1). Farbfelder (Kästchen in der Zeilenfarbe, Tooltip Name+Hex). Fragesatz (`satz`). Fehlermeldung rot. Nach Antwort: grüne Erfolgszeile mit Server-`satz`.

**4a. Art `farbe`** (unbekannte Zeilenfarbe)
- Text: „{zeilen} von {gesamt} Zeilen in „{blatt}“.“ + „An {laufend} Objekten läuft schon etwas; sie bleiben unberührt.“ + „Die übrigen bekommen bis zur Antwort keine erste Mail.“; ggf. Liste `muster` und Beispiele „Zeile {n}: {Adresse}“.
- Hinweis: „Mit „Design“ oder „Sperrt nicht“ fallen die Sperren aus dieser Farbe: Die Objekte bekommen danach Mails wie jedes freie, auch die erste aus dem nächsten Terminplan.“
- Buttons: **„Design, keine Füllung“** (`antwort=design`), **„Sperrt nicht“** (`sperrt_nicht`), **„Sperrt“** (`sperrt`); zusätzlich Select „Bedeutung aus der Legende“ (Werte aus `bedeutungen`) + **„Bedeutung übernehmen“** (`antwort=bedeutung`, `bedeutung=<wert>`).

**4b. Art `widerspruch`** (Liste sagt z. B. „ausgekundet“, System hat bereits eingeladen)
- Beispiel aus Dump: „Die Liste markiert {n} Objekte als „ausgekundet“, wir haben sie am {Datum} zur Erkundung eingeladen. Was gilt?“
- Sonderfall: keine vorhandenen Objekte, aber neue Zeilen → nur Info „Diese {n} Zeilen sind noch nicht angelegt und bekommen bis zur Antwort keine erste Mail. Die Frage steht nach dem Import hier.“
- Sonst ggf. „Die Antwort gilt für die {n} vorhandenen Objekte. Für {m} neue Zeilen fragt der Import noch einmal.“
- Buttons: **„Die Einladung gilt: frei lassen“** (`einladung_gilt`) / **„Die Liste gilt: sperren, Vorschläge pausieren“** (`liste_gilt`). Bei `zebra = true` (Streifen-Design): „Nur Design: frei lassen“ / „Markierung: sperren“.

**4c. Art `spalten`** (welche Spalten belegen den Stand?)
- Kopf: Satz (Fallback „Welche Spalten in „{blatt}“ belegen den Stand eines Objekts?“), „Bis zur Antwort gelten in „{blatt}“ nur die Standardspalten.“, optional `vorschlag_hinweis` oder „Kein Vorschlag vom Sprachmodell; bitte die Bedeutung je Spalte selbst wählen.“
- Tabelle (Spalte | Bedeutung) je Spalte: Überschrift, „gefüllt {x} von {y}“, „Beispiele: …“; Select mit den drei Bedeutungen + „Weiß ich nicht: wirkt nicht, die Frage bleibt offen“:
  - `erkundet` – „belegt die Auskundung: gefüllt heißt ausgekundet“
  - `bearbeitet` – „belegt die Bearbeitung: gefüllt heißt installiert, abgerechnet oder gebaut; sperrt als „bereits bearbeitet““
  - `keine` – „nur Information, ändert den Stand nicht“
  - `weiss_nicht` (nur Client-Wert)
- Vorbelegung = KI-Vorschlag (`vorschlag.bedeutung`), Badge blau „Vorschlag“ (Tooltip Begründung), Text „Vorschlag: {ausgekundet|schon bearbeitet|nur Information} – {Begründung}“ oder „kein Vorschlag“.
- Ja/Nein-Spalten (`ja_nein = true`, `verteilung[{wert, anzahl}]`, `werte_vorgabe`): Wirkung zählt nur Zeilen mit den gewählten Werten (Vorgabe z. B. `["Ja"]`). Wirkungssatz je Spalte: „Zählt nur bei „Ja“. {n} Zeilen gelten dann als erkundet.“ bzw. „… als schon bearbeitet und bekommen keine Anfrage mehr.“
- Freitext je Spalte (Textarea, 2 Zeilen, **max. 500 Zeichen**, Platzhalter „In eigenen Worten, z. B.: Ja heißt Begehung durchgeführt“) + Button **„Assistent fragen“** („Wird gelesen …“) → `POST /api/v1/listen-fragen/spalte-verstehen` Body `{datei, schluessel, spalte, text}` (ohne Idempotency-Key) → `{verstanden, hinweis, regel {bedeutung, werte[], satz, zeilen, wirkung}}`. Bei Erfolg Box mit Regel-Satz, Wirkung und Button **„Regel für diese Spalte wählen“** (setzt Bedeutung und Werte); sonst `hinweis`.
- Live-Vorschau: bei jeder Änderung `POST /api/v1/listen-fragen/spalten-vorschau` Body `{datei, schluessel, expected_version, antwort: "spalten", zuordnung[{schluessel, bedeutung, werte?}]}` → `{satz, folgenstand}`; Anzeige des Satzes (aria-live), bis dahin „Die Vorschau wird berechnet …“. Hinweis „Die Antwort gilt für dieses Blatt der Datei und wirkt sofort auf die gespeicherten Werte.“
- Button **„Legende übernehmen“** („Legende wird übernommen …“), nur aktiv, wenn die Vorschau zur aktuellen Auswahl gehört und einen `folgenstand` hat → `POST /api/v1/listen-fragen/antwort` Body `{expected_version, datei, datei_name, blatt, schluessel, antwort: "spalten", folgenstand, zuordnung[]}` → `{satz, angewendet {zurueck_auf_offen, sperren_aufgehoben, erkundet, gesperrt, nicht_gesperrt_weil_laeuft, naechster_import[]}}`. Ergebnissatz z. B. „Legende übernommen: 31 Objekte gelten jetzt als erkundet, 9 sind als „schon bearbeitet“ gesperrt. … wirken erst beim nächsten Import.“ Bei 409 wird die Vorschau verworfen und neu berechnet. Alle Spalten „weiß nicht“ → „Die Frage bleibt offen. Bis zur Antwort wirken diese Spalten nicht.“; teilweise → „… Offen bleibt: „X“ und „Y“.“

- **Antwort-Endpoint für 4a/4b:** `POST /api/v1/listen-fragen/antwort`, Header `Idempotency-Key`, Body `{expected_version: <frage.version>, datei, datei_name, blatt, grund, objekte, neue_zeilen, schluessel, farben: [hex], antwort, bedeutung?}` → `{satz}`.
- **Enum `antwort`:** `design`, `sperrt_nicht`, `sperrt`, `bedeutung`, `einladung_gilt`, `liste_gilt`, `spalten`, `zuruecknehmen`.

#### 5. Fragen zu Listen — „Entschieden: n Fragen zu Listen“

- **Zweck:** Revisionsfähige Liste aller beantworteten Fragen mit Möglichkeit zur Rücknahme.
- **Layout:** `<details>`-Element, zugeklappt; Summary „Entschieden: 1 Frage zu einer Liste“ / „Entschieden: {n} Fragen zu Listen“ (Screenshot: 7).
- **Elemente je Eintrag:**
  - `widerspruch`/`farbe`: „Die Liste gilt für {n} Objekte, die Einladung für {m} in „{blatt}“.“ (gemischt) oder „{Die Liste gilt|Die Einladung gilt|Nur Design} für {n} Objekte in „{blatt}“.“ Buttons: bei gemischter Aufteilung „Für alle: Die Liste gilt (sperrt {m})“ und „Für alle: frei lassen (hebt {n} auf)“; sonst „Stattdessen frei lassen: Sperren aufheben“ bzw. „Stattdessen sperren: Vorschläge pausieren“; immer **„Zurücknehmen und neu fragen“**.
  - `spalten`: „Legende für „{blatt}“:“ + Liste „„{Spalte}“: gefüllt heißt ausgekundet|schon bearbeitet“ bzw. „nur Information“; Button **„Zurücknehmen und neu fragen“** (`antwort: zuruecknehmen`).
- **Dump-Inhalt (7):** 4× `widerspruch` (3× Oberhausen, 1× Duisburg; alle `liste_gilt`), 3× `spalten` (2× Krefeld, 1× Duisburg). Version-Zähler bis 73 → Fragen werden bei jedem Import neu versioniert.

#### 6. Pausierte Vorschläge

- **Zweck:** Zeigt offene Terminvorschläge, die wegen einer Kontaktsperre (aus Liste, Farbe oder Sperrliste) **pausiert** sind, und lässt Kapazität freigeben oder Vorschläge wieder gelten.
- **Layout:** Textblock (Region „Pausierte Vorschläge“), ggf. Aufgabenliste mit Buttons; Bestätigungsdialog.
- **Elemente:**
  - Satz: „{n} offene Vorschläge pausieren {in diesem Projekt|in allen Projekten}. Die Kapazität bleibt reserviert, und der Link sagt „zurzeit nicht buchbar“. Mit dem Aufheben der Sperren: {fortsetzung.satz}“ (Screenshot zeigt genau diesen Text mit Detailsatz zu Erinnerungen).
  - Bei Aufgaben: „{n} Vorschläge warten auf Ihre Entscheidung, nach {frist_tage} Tagen Pause, kurz vor dem Termin oder weil sie nicht wieder gelten können; je Vorschlag steht unten, warum. Von selbst läuft nichts ab: Sie entscheiden, ob die Kapazität frei wird.“
  - Je Aufgabe: „{Adresse}, Termin {Datum Zeit}. {satz}“, Buttons **„Wieder gelten lassen“** (nur `kann_wieder_gelten`) und **„Freigeben“**; unten **„Kapazität aller freigeben“**.
  - Dialog „Kapazität freigeben?“ Button „Kapazität freigeben“; Text: „{n} Vorschläge werden {…} storniert und der Termin frei. Der Link gilt danach nicht mehr, und die Erinnerungen enden. Fällt die Sperre, lässt er sich zurückholen, solange der Termin noch frei ist. Es geht keine Mail hinaus.“
- **API:** `GET /api/v1/kontaktsperren/pausiert[?objekt_id&projekt_id&kontakt_sperre&aus_farbe]` → `{projekt_id, pausiert, objekte, aufgaben, aufgaben_objekte, frist_tage (Default 14), fortsetzung{satz}, aufgaben_stand, aufgaben_liste[{buchung_id, adresse, termin, satz, kann_wieder_gelten}]}`; `POST /api/v1/kontaktsperren/pausiert/freigeben` Body `{expected_version:1, projekt_id|"alle", buchung_id | aufgaben_stand}` → `{freigegeben: n}`; `POST /api/v1/kontaktsperren/pausiert/fortsetzen` Body `{expected_version:1, buchung_id}`.
- **Meldungen:** „Die Kapazität von {n} Vorschlägen ist frei.“, „Es wartet kein ausgewählter Vorschlag mehr auf Freigabe.“, „Der Vorschlag für {Adresse} gilt wieder. Es geht keine Mail hinaus, und seine Erinnerungen bleiben beendet.“, bei veraltetem `aufgaben_stand`: „Die Aufgaben haben sich geändert. Bitte prüfen Sie die neue Rückfrage.“
- **Hinweis:** gehört fachlich zu „Kontaktsperren“; wird aber auf der Import-Seite eingebettet, weil Importe Sperren erzeugen.

#### 7. Aus SharePoint

- **Zweck:** Objektlisten direkt aus einem konfigurierten SharePoint-Ordner (Server-seitige Anbindung) lesen.
- **Layout:** Karte, H3 „Aus SharePoint“.
- **Zustände/Elemente:**
  - Laden: „Der SharePoint-Ordner wird gelesen …“
  - Nicht konfiguriert: Text = `hinweis` oder „Die SharePoint-Quelle ist nicht konfiguriert.“ (Ist-Zustand: „Die SharePoint-Quelle ist nicht konfiguriert. Solange sie aus ist, kommen Objektlisten nur über den Upload herein.“)
  - Konfiguriert, leer: Leerzustand (Icon Cloud-Download) „Im SharePoint-Ordner liegt zurzeit keine Objektliste (.xlsx).“
  - Tabelle (horizontal scrollbar): Spalten **Datei** (Name, darunter „in {Ordner}“), **Geändert** (Datum/Zeit), **Größe** („{n} KB“, min. 1 KB; ≤0 → „—“), **Stand** (Badge neutral „bereits importiert“ / „bereits importiert am {Datum}“ oder Badge blau **„NEU“**), Aktion: Button **„Prüfen und importieren“** bzw. **„Erneut importieren“**.
- **API:** `GET /api/v1/imports/sharepoint` → `{konfiguriert, hinweis, dateien[{item_id, name, ordner, pfad, groesse, geaendert_am, bereits_importiert, importiert_am}]}`. Der Klick öffnet Sub-View 10 im SharePoint-Modus. Zusätzlich (für „Heute“) `GET /api/v1/imports/sharepoint/hinweis` → `{konfiguriert, neu, anzahl_neu, name, item_id, geaendert_am}`.
- **Mobil:** Tabelle scrollt horizontal.

#### 8. Aus Microsoft 365

- **Zweck:** Excel-Dateien, die per Link mit dem Assistenten-Konto (Microsoft Graph) verbunden sind, prüfen und importieren. Das ist im Archiv der **tatsächlich genutzte Hauptweg** (alle 9 157 Objekte stammen aus drei M365-Dateien).
- **Sichtbar:** nur bei Schalter `m365_assistent` (Archiv: an).
- **Layout:** Karte H3 „Aus Microsoft 365“, Liste umrandeter Zeilen (max. **5** Dateien), Fußzeile „Weitere Dateien und neue Links unter Experte › Excel.“ (Link `#excel`).
- **Elemente je Datei:** Name; Unterzeile „{Quelle} · geändert {Datum, Uhrzeit}“ (Quelle-Labels: `link`→„Link“, `suche`→„Suche“, `freigabe_mail`→„Freigabe-Mail“, `teams`→„Teams“, `sharepoint_ordner`→„SharePoint-Ordner“); Badge neutral **„importiert“** oder blau **„neu“**; Button **„Prüfen und importieren“** (gesperrt bei `zugriff = kein_zugriff`).
- **Filter:** Dateien mit `rolle = ignorieren` werden ausgeblendet (Archiv: eine vierte Duisburger Adressdatei hat `rolle: ignorieren` → nicht sichtbar).
- **Zustände:** „Die Dateien werden geladen …“; Fehlertext; leer: „Noch keine Datei aus Microsoft 365. Unter Experte › Excel fügen Sie den Link zu einer Excel-Datei ein.“
- **Aktion:** Klick ersetzt die Karte durch den **Arbeitsbuch-Dialog im M365-Modus** (Sub-View 9 mit Titel „Aus Microsoft 365: {Dateiname}“, Text „Der Assistent liest die Mappe direkt aus Microsoft 365. …“, Statuszeile „Die Mappe wird aus Microsoft 365 geladen und geprüft …“, Button „Schließen“). Prüfung startet automatisch.
- **API:** `GET /api/v1/m365/dateien` → `{items[{id, name, web_url, quelle, geteilt_von, geaendert_am, groesse, projekt_id, projekt_name, rolle (unbestimmt|objektliste|arbeitsbuch|ignorieren), zugriff (lesen|schreiben|kein_zugriff|unbekannt), zuletzt_geprueft_am, letzter_fehler, importiert, zuletzt_importiert_am, rueckschreiben_aktiv, version}], vorschlaege[], vorschlaege_hinweis}`; `POST /api/v1/m365/dateien/{id}/pruefen` Body optional `{blaetter: [positionen]}` → Prüfergebnis wie Arbeitsbuch; `POST /api/v1/m365/dateien/{id}/import` Body `{expected_version: <datei.version>, blaetter[], farben_bestaetigt?: true, vorschlaege_stornieren?: n, folgen_fingerabdruck?, aufgehobene_wieder_sperren?: true}`; `POST …/{id}/spalten-felder` Body `{expected_version, blatt, zuordnung[{schluessel, feld}] | zuruecknehmen[schluessel]}`; `POST …/{id}/eigene-spalten` (Body: `expected_version, blatt, spalten[{feld, kopf, format}], farben {aktiv, abgestimmt, zuordnung[{hex, bedeutung}]} | null`) → `{angelegt[{kopf, zelle, neu}], kopfzeile, vorschau_fehler, zellen_aendern, zeilen_faerben, konflikte}`; `POST …/{id}/eigene-spalten/ablehnen` Body `{expected_version}`; `POST /api/v1/m365/dateien/link` Body `{expected_version:1, url, quelle: "link"}` (aus „Wo liegt das Original?“).
- **Mobil (Screenshot):** Dateiname bricht **zeichenweise** um („Krefeld / _Export / Neu.xls / x“), Badge „importiert“ überlappt den Namen — Layoutfehler.

#### 9. Arbeitsbuch mit mehreren Blättern (Upload oder M365)

- **Zweck:** Mehrblättrige Mappe des Netzbetreibers (OXG-Export + Begehungsprotokolle). Server erkennt Blätter, Kopfzeilen, Spalten und Zeilenfarben selbst; Nutzer wählt nur Blätter und Reihenfolge.
- **Layout (Upload):** Karte H3 „Arbeitsbuch mit mehreren Blättern“, Einleitung „Für die Mappe des Netzbetreibers mit OXG-Export und Begehungsprotokollen. Blätter, Kopfzeilen und Spalten werden erkannt; Sie wählen nur, welche Blätter in welcher Reihenfolge übernommen werden. Bis Sie den Import starten, ändert sich nichts.“ Datei-Input **„Arbeitsbuch (.xlsx)“** (`accept=".xlsx"`, keine Größenprüfung im Client), Button **„Datei prüfen“** (gesperrt ohne Datei; „Datei wird geprüft …“).
- **Schritt 1 – Prüfen:** `POST /api/v1/imports/arbeitsbuch/pruefen` (multipart: `file`, optional `blaetter` = JSON-Array der gewählten Positionen für Neuberechnung). Antwort: `{kontakte[], sha256, dateiname, abgelehnt (Text), blaetter[…], auswahl[], folgen_auswahl{… , fingerabdruck}, original{…}}`.
  - Blatt: `{name, position, typ (objektliste|uebersicht), kopfzeile, zeilen, grund, importierbar, vorausgewaehlt, spalten[{nummer, ueberschrift, feld, extern}], zaehler{zeilen, mappbar, fehlerhaft, ohne_email, ohne_kontakt, gesperrt{grund: n}, gesperrt_farbe, hinweise{gestattung_pruefen: n}, eigentuemer_arten{}, projekte{name: n}}, farben{stand, gelesen, unbekannt, zuletzt_mit_farben, bestaetigung_noetig, bestaetigt, sperren_neu, sperren_aufgehoben, teilgefuellt}, folgen{…}, fragen[Listen-Fragen], feld_frage{blatt, satz, hinweis, fehlerhaft, felder[{feld, text}], spalten[{schluessel, ueberschrift, gefuellt, zeilen, vorschlag{feld, text, begruendung}}]}, spalten_felder[{schluessel, ueberschrift, feld, text}], abgleich{gruppen[{code, liste_sagt, system_sagt, anzahl, hinweis, beispiele[{zeile, adresse, objekt_id}]}], hinweis}}`.
- **Prüfergebnis-Ansicht:**
  - Optional Kontakt-Sperre (Suchfeld mit Datalist, siehe Sub-View 2).
  - Ablehnung: rotes Banner `abgelehnt` (dann Import unmöglich).
  - Satz: „{n} Blätter in **{Datei}**. Importiert wird von oben nach unten; ein späteres Blatt ergänzt nur, was ein früheres offen ließ.“
  - **Blatt-Tabelle**, Spalten: *Übernehmen* (Checkbox; gesperrt wenn nicht importierbar) · *Blatt* (laufende Nummer der Auswahl „1.“, Name, Badge **„Objektliste“** blau / **„Übersicht“** neutral, „Kopfzeile {n}“, Grund) · *Zeilen* (nur Objektliste: „{n} Zeilen“, „{n} übernehmbar“, „{n} zur Korrektur“, „{n} nur per Telefon“) · *Spalten und Projekte* (aufklappbar „{x} von {y} Spalten erkannt“ mit „Überschrift → Feld-Label“; „Zusatzangaben für den Assistenten: …“ für unzugeordnete `extern`-Spalten; „{n} Projekte“ + Top-3-Namen „und {k} weitere“) · *Kontaktsperren* (Badges je Sperrgrund „{Label}: {n}“, Badge „Gestattung prüfen: {n}“ mit Tooltip „Anschreiben erlaubt, vorher die Gestattung prüfen“, sonst „keine“) · *Zeilenfarben* (siehe unten) · *Reihenfolge* (Pfeil hoch/runter; erstes/letztes gesperrt).
  - Zeilenfarben-Zelle: „Farben gelesen: ja“ + „{n} neu aus Farbe gesperrt“ + „{n} Sperren aus Farbe aufgehoben“ + „{n} Zeilen nur zum Teil gefüllt, gelten als gefärbt“; oder „Farben unbekannt“ + „Das Blatt ist zu groß, um jede Füllung zu lesen.“/„Die Füllungen ließen sich nicht lesen.“ + „Der Import sperrt nichts aus Farbe und hebt nichts auf.“ (+ „Import nur nach Bestätigung: gefärbte Zeilen würden frei und bekämen eine erste Mail.“); oder „Farben gelesen: nein“ + „Keine Zeile ist gefärbt. …“ (+ „Beim letzten Import trug das Blatt Farben[: Import nur nach Bestätigung].“).
  - **Farb-Bestätigung:** Wenn ein gewähltes Blatt `bestaetigung_noetig` hat oder der Server `farben_bestaetigen` meldet → Warnbanner (z. B. „Die Zeilenfarben in „X“ ließen sich nicht lesen. … Ohne Farben sperrt der Import keine gefärbte Zeile: sie würde frei und bekäme eine erste Mail. Sperren aus Farbe bleiben stehen.“) + Checkbox **„Trotzdem ohne Farben importieren“** (Pflicht zum Starten).
  - **Feld-Frage** (nur M365): „Spalten in {Blatt}“: je unbekannter Spalte Select mit Zielfeld (Optionen aus `felder` + „kein Feld, nicht wieder fragen“ = `keine`), Badge „Vorschlag“, Begründung; Button **„Zuordnung übernehmen“** → `…/spalten-felder`. Bereits zugeordnete Spalten: „Zugeordnete Spalten in „{Blatt}““ + Button **„Zuordnung zurücknehmen“**. Protokoll-Beleg: `spalten_felder_gesetzt` (z. B. „OXG Polygon ID“ → `pdp_polygon_id`; Eigentümer-/Vertreter-Spalten der Duisburg-Liste).
  - **Listen-Fragen des Blatts** (Komponenten aus Sub-View 4) inline; nach Antwort wird neu geprüft.
  - **„Was dieser Import träfe“** (Info- oder Warnbanner, aus `folgen`): „{n} Objekte werden neu gesperrt“; „{n} offene Vorschläge mit {m} Links: pausieren|wird storniert“; „{n} bestätigte Termine bleiben bestehen, ein Mensch prüft sie“; „{n} pausierte Vorschläge gelten wieder: bei {a} laufen die Erinnerungen weiter …, bei {b} nicht“; „{n} pausierte Vorschläge gelten nicht wieder: bleibt pausiert als Aufgabe, keine Erinnerungen mehr, storniert wird nichts“; „{n} Objekte gelten danach als erkundet, laut Liste“; „Welche Spalten den Stand belegen, fragt der Assistent; bis zur Antwort gelten die Standardspalten.“; „{n} Objekte bleiben frei: die Liste widerspricht dem, was schon läuft. Der Assistent fragt.“; „{n} Objekte bleiben unberührt: die Farbe ist unbekannt, und dort läuft schon etwas.“ Checkboxen: **„{n} offene Vorschläge stornieren und ihre Links entwerten“** (Default aus: pausieren) und **„Die Bedeutung hat sich geändert: {n} aufgehobene Sperren wieder setzen“**.
  - **„Abgleich mit dem System“**: je Blatt „Liste und System widersprechen sich nicht.“ oder Gruppen „{n} Objekte: Liste sagt {x}, System sagt {y} — {Hinweis}“ aufklappbar mit Beispielen „Zeile {n}: {Adresse}“ + Link „Akte öffnen“ (nur wenn Objekt-Schicht verfügbar) und „und {k} weitere“.
  - Fußleiste: „Kein Blatt gewählt.“ / „{n} Blätter gewählt · {Summe} Zeilen“; Buttons **„Verwerfen“** (outline) und **„Import starten“** („Import läuft …“). Bei geänderter Auswahl: „Die Zahlen werden für diese Auswahl neu gerechnet.“ (automatischer Re-Check). Während Import: „Die Blätter werden nacheinander übernommen. Bei großen Mappen dauert das bis zu einer Minute — bitte die Seite offen lassen.“
- **Schritt 2 – Import:** Upload: `POST /api/v1/imports/arbeitsbuch` (multipart: `file`, `expected_version=1`, `blaetter`=JSON-Array Positionen in gewählter Reihenfolge, optional `farben_bestaetigt="true"`, `vorschlaege_stornieren="<n>"` + `folgen_fingerabdruck`, `aufgehobene_wieder_sperren="true"`; Header `Idempotency-Key`). Antwort: `{dateiname, laeufe[{id, blatt, position, status, zusammenfassung{…}}], jev_sperren{gefragt, hinweis, objekte, vorschlaege{}}}`.
- **Start-Bedingungen:** ≥1 Blatt gewählt; Prüfung passt zur Auswahl; nicht abgelehnt; bei Farb-Unsicherheit Haken gesetzt.
- **Serverfehler-Codes:** `farben_bestaetigen` (→ Banner + Haken zurücksetzen), `folgen_geaendert` (→ automatische Neuprüfung + Meldung in „Was dieser Import träfe“), `veraltet`/`ungueltige_eingabe` (→ neuer Idempotency-Key).
- **Ergebnis-Ansicht:** Erfolgsbanner „{n} Blätter übernommen: {neu} Objekte neu, {aktualisiert} ergänzt, {k} Projekte angelegt. {n} Objekte sind gesperrt und bekommen keine Mail — die Korrekturliste zeigt, warum. Davon {n} wegen der Zeilenfarbe. … {n} offene Terminvorschläge sind storniert; ihre Buchungslinks gelten nicht mehr. … {n} Zeilen stehen zur Korrektur.“; Warnungen (Farben unbekannt; Teilfüllung „(Teilfüllung)“; „{n} neu gesperrte Objekte haben schon einen bestätigten Termin …“ mit Buttons „Objekt {i} öffnen“); Info KI-Freigabe-Einstufung („Die KI hat {n} Objekte mit unklarer Freigabe eingestuft: … Das ist nur ein Vorschlag, er steht beim Sperrgrund. Die Sperren bleiben, bis ein Admin sie aufhebt.“). Tabelle: Blatt | Neu | Ergänzt | Unverändert | Zur Korrektur | Neu gesperrt | Davon aus Farbe | Aus Farbe aufgehoben | Farben gelesen (ja/nein/unbekannt).
- **Unter-Dialog „Original“** (`original` im Prüfergebnis):
  - Upload ohne Verknüpfung → „Wo liegt das Original?“: Textfeld **„Link zur Originalliste“** (`type=url`, Platzhalter „https://ihre-firma.sharepoint.com/…“, Pflicht: „Bitte den Link zur Originalliste einfügen.“), Button **„Original verbinden“** → `POST /api/v1/m365/dateien/link`. Erfolg: „„{Name}“ ist verbunden. Prüfen Sie die Datei jetzt unter „Aus Microsoft 365“ … Noch darf ich sie nur lesen: bitte für {Konto} mit „Bearbeiten“ freigeben.“
  - M365 mit Frage → **„Im Original arbeiten“**: Blatt-Select (wenn mehrere), Fieldset **„Eigene Spalten“** (je fehlendem Feld Checkbox + Name; Felder `terminstatus`=„Stand der Terminierung“, `installation_termin`=„Installationstermin“, `erkundung_status`=„Stand der Erkundung“, `erkundung_termin`=„Erkundungstermin“; Validierung: nicht leer, ≤100 Zeichen, darf nicht als Spalte existieren, keine Doppelten), „Schon vorhanden: …“, Hinweis „Der Assistent schreibt nur die Kopfzellen rechts neben Ihre letzte Spalte …“; Fieldset **„Zeilenfarben“** mit Badge „Vorschlag – mit TLI abstimmen“, Checkbox „Zeilen nach Status einfärben“ (Default an), je Farbe Select „keine Statusfarbe“/Legende, Checkbox „Die Bedeutung ist mit TLI abgestimmt“, Warnungen zu Streifen-Design/Tabellenformat; Buttons **„Ja, im Original anlegen“** (nur Admin) und **„Nein, nicht fragen“**. Nicht-Admin: „Einrichten kann nur ein Admin.“
  - **Standard-Farblegende** (aus `bedeutungen`/Zeilenfarben-Dump): `erkundung_erkundet` „ausgekundet“ #FFC000 (Orange) → Status `erkundung_erkundet`; `installation_terminiert` „terminiert zur Installation“ #FFFF00 (Gelb) → `terminiert`; `installiert` „installiert und abgemeldet“ #92D050 (Grün) → `erledigt`; `nicht_gebaut` „beim Termin nicht gebaut“ #FF0000 (Rot) → `zugang_gescheitert`; `klaerung` „Klärung“ #7030A0 (Lila) → `eskaliert`; `keine_fuellung` „keine Füllung (zählt nicht)“. Text: „Neu, angeschrieben und eine angefragte oder terminierte Auskundung bleiben ohne Farbe. Nur Zeilen ohne Farbe schreibt der Assistent an.“
- **Mobil:** Tabellen in `overflow-x-auto`; Buttons stapeln.

#### 10. Objektliste hochladen + Dialog „Zuordnung prüfen und bestätigen“ (Spalten-Zuordnung)

- **Zweck:** Einfache, einblättrige Objektliste (Upload oder SharePoint-Datei) mit expliziter Spalten→Feld-Zuordnung importieren.
- **Layout:** Karte H3 **„Objektliste hochladen“** (SharePoint-Modus: „Aus SharePoint: {Name}“), Einleitung „Die Datei wird zuerst nur gelesen. Sie sehen, welche Spalte auf welches Feld zeigt, und können jede Zuordnung ändern. Importiert wird erst, wenn Sie bestätigen — bis dahin ändert sich nichts an den Vorgängen und nichts an Ihrer Datei.“
- **Elemente Schritt 1:** Datei-Input **„Objektliste (.xlsx)“** (`accept=".xlsx"`) bzw. im SharePoint-Modus Text „Diese Datei liegt im SharePoint-Ordner. Der Server liest sie von dort — hochladen müssen Sie nichts.“; Button **„Datei prüfen“** („Datei wird geprüft …“); SharePoint-Modus zusätzlich **„Andere Datei wählen“** (schließt). Dateiwechsel setzt alles zurück. SharePoint-Modus prüft automatisch beim Öffnen.
- **Analyse:** Upload `POST /api/v1/imports/analyse` (multipart `file`), SharePoint `POST /api/v1/imports/sharepoint/analyse` `{item_id}`. Antwort: `{sha256, dateiname, blatt, blatt_position (Default 1), kopfzeile (Default 1), erste_datenzeile (Default 2), datenzeilen, spalten{<feld>: {label, pflicht, quelle{nummer, bezeichner, ueberschrift}, konfidenz (0–1), grund, beispielwerte[]}}, ungeklaerte_spalten[{quelle, beispielwerte}], fehlende_pflichtfelder[], uebergangene_blaetter[{name, nummer, grund}], spaltenkatalog[{nummer, bezeichner, ueberschrift, beispielwerte}], ki_pruefung{verfuegbar, urteil (ok|korrekturvorschlag|warnung), korrekturvorschlaege[{feld, quellspalte, bezeichner, begruendung}], warnungen[{feld, befund}], hinweis}, jev_spalten{verfuegbar, hinweis, vorschlaege[{quelle, feld, label, zielfeld, sicherheit, vorausgewaehlt}]}}`.
- **Dialog (role=dialog) „Zuordnung prüfen und bestätigen“:**
  - Lesezeile: „Gelesen: Blatt {pos} „{Blatt}“ · Überschriften in Zeile {k} · Daten ab Zeile {d} · {n} Datenzeilen · Datei `{name}`“; ggf. „Nicht gelesen: Blatt {n} „{Name}“ — {Grund} · …“.
  - KI-Banner: grün „KI-Prüfung: keine Einwände — bestätigt wird die Zuordnung von Ihnen.“; gelb „KI-Prüfung: {n} Korrekturvorschläge und {m} Warnungen. Übernehmen Sie einen Vorschlag nur, wenn er zu Ihrer Datei passt.“; gelb „KI-Prüfung nicht verfügbar — die Zuordnung stammt allein aus der automatischen Erkennung. ({Hinweis}) Prüfen Sie die Zuordnung deshalb Zeile für Zeile.“ (Schalter `ki.importpruefung`).
  - **Zuordnungstabelle**, eine Zeile je Zielfeld, Spalten **Feld** (Label + Badge „Pflicht“ blau / „Optional“) · **Spalte** (Select „— nicht zuordnen —“ + „Spalte {Buchstabe} · {Überschrift}“ aus Katalog) · **Beispielwerte** (Code, sonst „—“) · **Konfidenz** („{n} %“ wenn unverändert = Vorschlag, „von Ihnen gesetzt“, sonst „—“) · **KI-Prüfung** (Badge „Korrekturvorschlag“ + Begründung + Button **„Vorschlag übernehmen“**; Badge „Warnung“ + Befund; Badge grün „ok“; „nicht geprüft“).
  - **Zielfelder** (fest im Client, Konstante `qi`):

    | feld | Label | Pflicht |
    |------|-------|---------|
    | `street` | Straße | ja |
    | `postal_code` | PLZ | ja |
    | `city` | Ort | ja |
    | `we` | Wohneinheiten | ja |
    | `contact_name` | Ansprechpartner | ja |
    | `contact_channel` | Kontaktweg | ja |
    | `contact_address` | E-Mail | ja |
    | `contact_phone` | Telefon | nein |
    | `appointment_window_start` | Terminfenster von | nein |
    | `appointment_window_end` | Terminfenster bis | nein |

  - **„Spalten ohne Feld“**: „Ordnen Sie jede einem Feld zu oder schließen Sie sie ausdrücklich aus.“; ggf. „Die KI hat für diese Spalten Felder vorgeschlagen. Ab 80 % Sicherheit ist der Vorschlag vorausgewählt, darunter bitte prüfen. Importiert wird erst, wenn Sie bestätigen.“; je Spalte „Spalte {B} · „{Überschrift}“ · Beispiele: …“, Badge „KI-Vorschlag: {Label} · {n} %[ · bitte prüfen]“ (blau vorausgewählt / bernstein), Status-Badge **„offen“** (bernstein) / **„zugeordnet: {Feld}“** (grün) / **„ausgeschlossen“** (neutral), Button **„Spalte {B} ausschließen“** bzw. **„Ausschluss für Spalte {B} aufheben“**.
  - Warnbanner: „Diese Pflichtfelder haben noch keine Spalte: {…}. Solange sie fehlen, bleibt „Import starten" gesperrt.“; „Noch offen: Spalte X, Spalte Y. Solange sie offen sind, bleibt „Import starten" gesperrt.“
  - Projektwahl (bei `oberflaeche_neu`).
  - Buttons **„Import starten“** („Import läuft …“), **„Vorschlag verwerfen“**, Hinweis „Verwerfen bricht nur diese Prüfung ab.“
- **Regeln:**
  - Vorbelegung: jedes Feld mit erkannter Spalte; danach vorausgewählte KI-Vorschläge für noch freie Felder, sofern die Quellspalte nicht schon belegt ist; KI-Vorschläge mit `feld = "ignorieren"` und vorausgewählt → Spalte ausgeschlossen.
  - Start nur, wenn alle 7 Pflichtfelder zugeordnet und keine ungeklärte Spalte „offen“ ist (jede ist zugeordnet oder ausgeschlossen) und Projektwahl gültig.
  - Eine Spalte kann im UI mehreren Feldern zugewiesen werden (keine Sperre im Select).
  - Request-Mapping: `{sha256, blatt_position, kopfzeile, spalten{feld: spaltennummer}, ausgeschlossene_spalten[nummern, sortiert, ohne zugeordnete]}`; `sha256` bindet die Bestätigung an exakt die geprüfte Datei.
  - Bei Farben in der Datei kann der Server `farben_im_arbeitsbuch` melden → gelbes Banner (Nutzer soll den Arbeitsbuch-Weg nehmen).
- **Bestätigen:** Upload `POST /api/v1/imports/bestaetigt` (multipart: `file`, `expected_version=1`, `mapping`=JSON, optional `projekt_id`/`projekt_neu`; Header `Idempotency-Key`, bei Wiederholung derselbe Key, außer nach `veraltet`). SharePoint `POST /api/v1/imports/sharepoint/bestaetigt` JSON `{item_id, mapping, expected_version, projekt_id?|projekt_neu?}`. Antwort = Import-Lauf `{id, snapshot_ref, status, source, started_at, row_count, validation_errors[{row, field, code, message, value?}], fehler_gesamt}`.
- **Client-Auswertung:** Fehler mit `row = 0` und Feld `snapshot` = Datei-Befund; gesamt = `row_count` + Anzahl verschiedener Fehlerzeilen (ohne `missing_column`). Erfolgstext: „Import ausgeführt: {gültig} von {gesamt} Zeilen gültig. [Eine ausgeschlossene Spalte wurde nicht übernommen.|{n} ausgeschlossene Spalten wurden nicht übernommen.] An Ihrer Datei wurde nichts geändert. [Die fehlerhafte Zeile steht …|Die {n} fehlerhaften Zeilen stehen in der Korrekturliste.]“ Zusätzlich unter der Karte: „{gültig} von {gesamt} Zeilen importiert. Die Korrekturliste zeigt, was beanstandet wurde.“
- **Zustände:** leer · Datei gewählt · prüft · Dialog · importiert (Erfolg) · Fehler (Banner mit „Neu laden“/„Erneut versuchen“).
- **Mobil:** Tabelle im Rahmen `overflow-hidden` (!) → auf schmalen Geräten werden Spalten abgeschnitten statt gescrollt.

#### 11. Bisher importiert (Historie)

- **Zweck:** Liste der Import-Läufe mit Mengengerüst.
- **Layout:** Karte H3 „Bisher importiert“, Tabelle in `overflow-x-auto`.
- **Spalten:** **Datei** (`dateiname`, Fallback `snapshot_ref`; Format „{Datei} · {Blatt}“) · **Quelle** („SharePoint“ wenn `source ≠ upload`, sonst „Upload“) · **Zeitpunkt** (`started_at`) · **Zeilen** („{gelesen} gelesen · {übernommen} übernommen“) · **Zur Korrektur** („—“ oder Badge bernstein „{n} zur Korrektur“ + „in der Korrekturliste“) · **Status** (Badge: `running` „Läuft“ bernstein, `completed` „Abgeschlossen“ grün, `failed` „Fehlgeschlagen“ rose).
- **Zustände:** „Die Import-Läufe werden geladen …“; leer „Noch kein Import gelaufen.“
- **API:** `GET /api/v1/imports` → `{items[{id, dateiname, snapshot_ref, source (upload|m365|sharepoint), herkunft, quelle_blatt, started_at, finished_at, status, row_count, gelesen, uebernommen, zur_korrektur, fehler_gesamt, fehler_vorschau[≤20], zusammenfassung{…}}]}` (Client-Cache mit `hoechstalter`); Details `GET /api/v1/imports/{id}?fehler_offset=&fehler_limit=1000` (seitenweise bis `fehler_gesamt`, genutzt von Korrekturliste).
- **Ist-Daten:** 1 Lauf „Duisburg_Auskundung_Bot.xlsx · Tabelle1“, 3 340 gelesen, 3 217 übernommen, 123 zur Korrektur, Abgeschlossen.
- **Mobil/Desktop:** Tabelle abgeschnitten — Desktop zeigt nur bis „Zeilen“ („3340 geles…“), mobil nur „Datei“; die Spalten „Zur Korrektur“ und „Status“ sind nur per horizontalem Scrollen erreichbar, ohne sichtbaren Scroll-Hinweis.

#### 12. (Verwandt) Neue-Liste-Karte auf „Heute“

- Nicht Teil der Import-Seite, aber derselbe Ablauf (`NeueListeKarte-*.js`, Karte „Neue Liste“, Pille „NEU“, „{Name} · seit {Zeit} im SharePoint“). Vier nummerierte Schritte: (1) Befund + Projektwahl + „Terminiert bis“ + „Liste übernehmen“/„Spalten prüfen“ → „Übernommen · {n} noch ohne Mail“ bzw. „{n} Objekte eingelesen · {m} zur Korrektur“ (Link `#korrekturliste`); (2) Frist „Frist fehlt“ + „Setzen“ → „Terminiert bis {TT.MM.}“; (3) „Terminplan ansehen“ (Trockenlauf mit `importLaufId`) → „{n} Objekte dieser Liste bekommen einen Terminvorschlag · {k} übersprungen · erste Mail {Datum}“, „Tabelle zeigen/schließen“; (4) „{n} Mails senden“/„Terminplan freigeben“ (nur Admin, nur mit Frist; sonst „Senden gibt die Verwaltung frei.“ / „Erst die Frist setzen.“). Danach Aushänge-Download (Fehler „In 10 Tagen ist kein Termin bestätigt.“, „PDFs gehen auf diesem Server noch nicht.“). Der Zähler `neue_listen` aus `/api/v1/heute` speist das Badge in der Navigation.

---

#### Fachliche Regeln: Wie Listenzeilen zu Objekten werden

**Schlüssel / Identität**
- Jedes Objekt trägt `import {id, snapshot_ref, status}` (Herkunfts-Lauf), `quelle_blatt` und `extern_id` (OXG-Objekt-ID, 1–7 Ziffern). Im Bestand: Krefeld-Blatt 5 544, Duisburg „Tabelle1“ 3 217, Oberhausen-Blatt 396 Objekte.
- Wiedererkennung bei Re-Import: über `extern_id` (Zähler `extern_id_belegt` = Konflikt, ID schon von anderem Objekt belegt) und/oder normalisierte Adresse. Im Bestand gibt es **0 doppelte Adressen** (Straße+PLZ+Ort, case-insensitive) → Adresse ist faktisch eindeutig.
- **Dedupe innerhalb einer Datei:** zweite Zeile mit gleicher Adresse → Fehler `duplicate`, Feld `address`, Meldung „Doppelte Objektadresse (Zeile {erste}).“, Wert = Adresse; Zeile geht in die Korrekturliste. In „Neue Listen“ als „{n} doppelt“ gezählt.
- **Zwischen Blättern eines Arbeitsbuchs:** Reihenfolge entscheidet; „ein späteres Blatt ergänzt nur, was ein früheres offen ließ“ (keine Überschreibung).
- **Gegen Bestand:** Zähler `neu`, `aktualisiert` („ergänzt“), `unveraendert`; „{n} schon da“ in Neue Listen.

**Adresse**
- Upload-Felder `street`, `postal_code`, `city` (Pflicht). Arbeitsbuch zusätzlich `strasse` + `hausnummer` + `zusatz` getrennt oder `adresse` (kombiniert) → gespeichert als `address {street (inkl. Hausnummer), postal_code, city}`. Für Anzeige wird an anderer Stelle „Straße, PLZ Ort“ zusammengesetzt und mit `split(", ")` wieder zerlegt (fragil, siehe Schwächen).

**WE-Anzahl**
- Upload: Feld `we` (Pflicht). Arbeitsbuch: Kandidaten `units`/`wohneinheiten`, `wes_mit_vertrag`, `permission_homes`, `planned_homes`. Im Bestand ist `we_count` bei **allen 9 157** Objekten identisch mit `extern_felder.units`.
- Verteilung: 1 WE: 3 653 (40 %); 2–5: 3 042; 6–12: 2 323; ≥13: 139.

**Eigentümer / Kontakte**
- Hauptkontakt `contact {display_name, channel (email|telefon), phone}` (+ E-Mail, nicht im Export sichtbar). Bestand: 7 961 `email`, 1 196 `telefon` („nur per Telefon“), 85 E-Mail-Kontakte ohne Telefon.
- Weitere Rollen als `zusatzkontakte[{rolle, firma, name, email, telefon}]`, Rollen `vertreter` (5 405), `eigentuemer` (822), `frueherer_kontakt` (5). Quellfelder `eigentuemer_*`, `vertreter_*`, `bevollmaechtigter_*` (Funktion/Firma/Anrede/Vorname/Nachname/E-Mail/Telefon).
- `eigentuemer_art`: `privat` (4 405), `unternehmen` (1 184), `weg` (44, „Eigentümergemeinschaft“), `hausverwaltung` (4), `unbekannt` (3 520). Duisburg-Import: alle 3 217 `unbekannt` → Klassifikation griff dort nicht.
- Pflichtprüfung: fehlender `contact_name` (95×) bzw. `contact_channel` (27×) im Duisburg-Lauf → Zeile abgewiesen (`missing_mandatory`, „Pflichtfeld fehlt.“). Zähler `ohne_kontakt`, `ohne_email`.

**Projektzuordnung**
- Upload/SharePoint/Neue Listen: per Projektwahl; bereits zugeordnete Objekte bleiben in ihrem Projekt.
- Arbeitsbuch: Projekt aus Spalte `polygon`/`cluster`/`pdp_polygon_id`; fehlende Projekte werden **automatisch angelegt** (`projekte_angelegt`; Protokoll `projekt_angelegt` mit `quelle: arbeitsbuch`, `gebiet`). Duisburg-Lauf: 6 Projekte angelegt; Krefeld: 7.

**Externe Felder**
- Alle nicht zugeordneten, aber erkannten Spalten landen als Strings in `extern_felder` (54 verschiedene Schlüssel im Bestand, z. B. `polygon`, `units`, `oxg_object_id`, `permission`, `buildout_decision`, `ne3b_site_visit`, `ne4_site_visit`, `ne4_inspection`, `ne4_begehung`, `ne4_abnahme`, `baustellenenddatum`, `installationsdatum`, `install_kw`, `gebaut`, `ak_ausgefuehrt`, `ak_abgerechnet`, `datum_auskundung`, `hp`, `duct_color`, `bundle_color`). Sie sind „Zusatzangaben für den Assistenten“ und Grundlage der „laut Liste“-Logik.

**„Laut Liste“-Zustände (Stand aus der Liste)**
- *Erkundet laut Liste* (`erkundung_laut_liste`): Objekt gilt als ausgekundet, wenn eine als `erkundet` belegte Spalte gefüllt ist (bei Ja/Nein-Spalten nur bei den gewählten Werten) oder die Zeile eine Statusfarbe trägt. Standardspalten laut Assistent: „AK ausgeführt“, „AK abgerechnet“, „Installationsdatum“, „Install. KW“, „gebaut“ sowie Farben Orange/Gelb/Grün/Rot. Protokoll-Grund z. B. „Erkundung laut Liste: NE4 Site Visit“, „… · Farbe Gelb (terminiert zur Installation)“. Bestand: 3 281 Ereignisse; Zähler `erkundet_laut_liste` je Lauf (Duisburg 2 503, Krefeld 582).
- *Gesperrt laut Liste* = Kontaktsperre `bereits_bearbeitet`, Label **„Laut Liste schon bearbeitet“**, Lage-Code `gesperrt_laut_liste` „Gesperrt laut Liste“ (1 249 Objekte). Auslöser: Spalte mit Bedeutung `bearbeitet` gefüllt (z. B. „NE4 Inspection: <Datum>“, „ne4_abnahme: Ja“, „Baustellenenddatum: <Datum>“) oder Farbe mit sperrender Bedeutung. Grund wird als Text „{Spalte}: {Wert} · {Spalte}: {Wert}“ gespeichert.
- Weitere Sperrgründe aus Listenspalten (Oberhausen, über Storno/Build-Out/Startfreigabe/Info-Spalten): `investorenbestand` „Investorenbestand“ (167), `kein_ausbau` „Kein Ausbau geplant“ (28; `Build Out: NO_BUILD`), `kickoff_ausstehend` „Baukickoff ausstehend“ (8), `storniert` „Storniert“ (1), `unbekannt` „Unklare Freigabe“ (17; KI-Einstufung `jev_sperren`), dazu `nur_objektbetreuer`, `nur_ueber_cm` (im Bestand 0) und `von_hand` „Von Hand gestoppt“ (374, nicht aus Import).
- Hinweis `gestattung_pruefen` „Vorher prüfen, ob die Gestattung vorliegt“ (anschreiben erlaubt).
- **Teilfüllung:** Zeile nur teilweise eingefärbt → wird wie gefärbt behandelt, Grund mit Suffix „(Teilfüllung)“ (Duisburg: 665 Zeilen).
- **Widerspruch:** Liste markiert ein Objekt als erledigt/ausgekundet, im System läuft aber schon ein Vorschlag/Termin → Objekt bleibt frei, Rückfrage `widerspruch`; Antwort `liste_gilt` sperrt und pausiert Vorschläge, `einladung_gilt` lässt frei.
- **Sperre mit bestätigtem Termin:** Termin bleibt bestehen, wird als „zu prüfen“ gemeldet (`gesperrt_mit_termin_ids`).
- **Offene Vorschläge bei neuer Sperre:** Default *pausieren* (Kapazität bleibt, Link „zurzeit nicht buchbar“); optional *stornieren* + Links entwerten.

**Re-Sync-Semantik (erneuter Import / Listenabgleich)**
- Erneuter Import derselben Datei ist erlaubt („Erneut importieren“, M365 „Prüfen und importieren“ trotz „importiert“). Oberhausen wurde 11× importiert (Protokoll `import_lauf` 15.10.–29.10.).
- Farbsperren werden aufgehoben, wenn die Farbe verschwindet (`farbsperren_aufgehoben`), außer das Blatt ist „ohne Markierung“, obwohl es zuletzt Farben trug → dann bleiben Sperren stehen und Import braucht Bestätigung.
- Änderung einer Spalten-Legende wirkt rückwirkend: am 02.12. setzte ein nächtlicher Lauf (`akteur: betrieb`, Grund `legende_geaendert`) 967 Objekte von „erkundet“ auf „offen“ zurück und hob 424 Sperren auf. Zurückgenommene Sperren können beim nächsten Import mit „aufgehobene Sperren wieder setzen“ erneut gesetzt werden.
- Server-Skripte (`liste-abgleichen.sh`, `bereits-bearbeitet.sh`, Quelle `auftraggebersystem`) setzen außerhalb der UI Stände und Sperren (`extern_feld_gesetzt`, `erkundung_laut_liste` „Laut Auftraggebersystem erkundet“).
- Rückschreiben in die Originaldatei (Statusspalten, Zeilenfarben) läuft separat (`m365_rueckschreiben`, 7 985 Ereignisse; `liste_treffer_eingetragen` z. B. „NE4_Abnahme auf Ja“, Zelle „AU591“).

**1-WE-Ausschlussregel**
- Wird **nicht beim Import** angewendet: 1-WE-Objekte werden normal importiert und zählen als „ohne Erkundung“.
- Wirkt erst beim Terminplan über die Einstellung `erstkontakt_ab_we` (Archiv: **2**, „Erstkontakt ab WE (auch erste Mail ab WE)“) → keine erste Mail, kein Anruf, kein Terminplan. Lage-Code `unter_erstkontakt` (3 196 Objekte). Die Agenten-Regel „Objekte mit 1 WE gehören nicht zu TLIs Ausbau …“ ist nur ein Hinweis für den Assistenten.

---

---

### Excel (desktop_13, mobil_13)

Der Menüpunkt **Experte › Excel** (Hash-Route `#excel`) ist die Schaltzentrale für die Microsoft-365-/SharePoint-Excel-Listen des Auftraggebers. Das Cockpit liest diese Listen mit einem eigenen M365-Benutzer („Assistenten-Konto“) ein, schreibt Status/Termine in vom Assistenten angelegte Spalten zurück und liest bzw. setzt **Zeilenfarben** nach TLIs Farblegende.

| Sub-View | Wo | Modul (Archiv) | Datenquelle im Produktivbetrieb |
|---|---|---|---|
| A. Excel-Dateiliste („Excel“) mit Link-Eingabe, „Ihre Dateien“, „Vorschläge“ | Hauptbereich `#excel` | `M365Dateien-*.js` + Client `m365-*.js` | echte API |
| B. Panel „Zurückschreiben: <Datei>“ (Spaltenzuordnung, Farbregel je Blatt, Vorschau, Ein/Aus, Konflikte, „Zuletzt eingetragen“) | inline über der Dateiliste, per Button „Zurückschreiben“ | `M365Rueckschreiben-*.js` (lazy) | echte API |
| C. Panel „Zeilenfarben: <Datei>“ (Lesart der Farben → Sperren/Status) | inline, per Button „Zeilenfarben“ | `M365Zeilenfarben-*.js` (lazy) | echte API |
| D. Panel „Prüfen und importieren“ (Arbeitsbuch-Import inkl. Frage „eigene Spalten anlegen?“ und Farbfrage) | inline, per Button | `ArbeitsbuchImport-*.js` (gehört zum Import-Kapitel; hier nur die Excel-Bezüge) | echte API |
| E. Karte „Assistenten-Konto“ (M365-Verbindung) | **nicht** auf der Excel-Seite, sondern Einstellungen › Verbindung (`#verbindung`) | `AssistentenKonto-*.js`, `Verbindung-*.js` | echte API |
| F. Karte „Aus Microsoft 365“ im Import-Bereich (max. 5 Dateien, Link nach `#excel`) | Experte › Import | `M365ImportKarte-*.js` | echte API |
| G. Excel-Aufträge im Assistenten-Chat (Datei-Upload, Auswertung/Erstellung) | Chat-Panel „Assistent“ | `ChatBereich-*.js`, Endpunkt `/api/v1/agent/excel` | echte API |

**Mock vs. echte API (alle Sub-Views):** Jede Ansicht holt ihren Client über einen gemeinsamen Hook, der eine Fabrik für die echte API und eine Fabrik für ein Mock-Modul bekommt. Welche genommen wird, entscheidet die globale Laufzeit-Konfiguration: Ist ein `?api=<loopback-URL>`-Parameter gesetzt **oder** ist das Build-Flag `VITE_POLICY_API_SAME_ORIGIN="1"` gesetzt, läuft der Modus `api` (Basis-URL = Seiten-Ursprung); sonst `mock`. Im ausgelieferten Bundle ist `VITE_POLICY_API_SAME_ORIGIN="1"` fest eingebaut → **im Produktivsystem wurden ausschließlich echte Endpunkte benutzt**; die Module `m365-mock-*`, `m365-rueckschreiben-mock-*`, `m365-zeilenfarben-mock-*` werden nur in Entwicklungs-/Demo-Builds dynamisch nachgeladen (sie enthalten synthetische Beispieldaten „Gesamtübersicht Beispielstadt.xlsx“, „Synthetic Disponent“ usw.). Lädt das Mock-Modul nicht, erscheint „Diese Ansicht konnte nicht geladen werden. Bitte die Seite neu laden“. Die Mocks bilden die Server-Validierungen nach und sind deshalb eine gute Quelle für die Regeln (unten jeweils als „laut Mock“ gekennzeichnet).

**Feature-Schalter** (aus `GET /api/v1/einstellungen/schalter` → `umbau.*`, auch in `/api/v1/me`; Stand Archiv):
- `m365_assistent` = true → ohne ihn zeigt die Seite nur den Hinweis „Der Assistent für Microsoft 365 ist noch nicht eingeschaltet. Bis dahin laden Sie Listen unter Experte › Import hoch.“
- `m365_rueckschreiben` = true → ohne ihn fehlt der Button „Zurückschreiben“ komplett.
- `agent_excel` = true (Excel-Aufträge im Chat), `excel_im_original` = true (eigene Spalten im Original), `excel_neue_dateien` = **false**, `listenabgleich` = true.
- Zusätzlich ein serverseitiger Mandanten-Schalter `schalter` in der Rückschreib-Antwort (siehe B).

**Hinweise auf „Heute“:** `GET /api/v1/heute` liefert `m365_hinweise[]` mit `code`, `satz`, `ziel` (`excel` | `verbindung`), die als Kacheln auf die Excel-Seite bzw. die Verbindung verlinken. Archiv-Stand: `m365_konflikte` „In 98 Excel-Zellen steht etwas anderes als im Cockpit. Bitte entscheiden.“ und `m365_neue_liste` „3 geteilte Listen warten darauf, dass Sie sagen, was sie sind.“

---

#### A. Excel-Dateiliste („Excel“)

**Zweck.** Excel-Dateien aus M365 registrieren (per geteiltem Link oder aus Suchvorschlägen), einem Projekt zuordnen, ausblenden, und die Folgeaktionen (Import, Rückschreiben, Zeilenfarben) starten. Untertitel: „Excel-Dateien aus Microsoft 365, die Ihre Kollegen dem Assistenten freigegeben haben. Er liest sie mit seinem eigenen Konto; nur hier eingetragene Dateien fasst er an.“

**Layout (Desktop).** Einspaltig, max. Inhaltsbreite ca. 5xl, untereinander:
1. Kopf `h1` „Excel“ + Untertitel.
2. Karte (Formular) „Excel-Link einfügen“: URL-Eingabe (Placeholder `https://ihre-firma.sharepoint.com/…`, Höhe 48 px) links, schwarzer Button „Hinzufügen“ (Link-Icon, Breite ~176 px) rechts; darunter Hilfetext „In Teams oder SharePoint: Datei › Teilen › Link kopieren. Nur .xlsx-Dateien.“; darunter ggf. rote Fehlzeile (role=alert).
3. Globale Statusmeldung (Erfolg/Fehler) der letzten Aktion.
4. Optional eingeblendete Panels B/C/D (immer nur je eines pro Typ; mehrere Typen gleichzeitig möglich), erscheinen **zwischen** Link-Karte und Dateiliste.
5. Karte „Ihre Dateien“ mit Button „Ignorierte zeigen (n)“ / „Ignorierte ausblenden“ rechts (nur wenn n > 0), darunter Liste der Dateikarten.
6. Karte „Vorschläge“ mit Button „Nach Excel-Dateien suchen“ (Lupe) rechts.
Rechts daneben kann das globale Assistenten-Chat-Panel offen sein (im Screenshot offen; gehört nicht zur Seite).

**Elemente einer Dateikarte.**
- Dateiname als externer Link auf `web_url` (neuer Tab, `noopener`), Icon „external-link“, Screenreader-Text „(öffnet in Microsoft 365)“. Ohne `web_url` nur Text.
- Metazeile: `<Quelle-Label> · geteilt von <Mitarbeiter> · geändert <TT.MM.JJJJ, HH:MM Uhr>`; Quelle-Labels: `link`→„Link“, `suche`→„Suche“, `freigabe_mail`→„Freigabe-Mail“, `teams`→„Teams“, `sharepoint_ordner`→„SharePoint-Ordner“.
- Badges (rechts oben, Desktop; unter dem Titel, Mobil):
  - Zugriff: `schreiben`→„lesen und schreiben“ (grün), `lesen`→„nur lesen“ (blau), `kein_zugriff`→„kein Zugriff“ (rosé), `unbekannt`→„unbekannt“ (neutral).
  - Import: `importiert=true`→„importiert“ (neutral, Tooltip „zuletzt <Datum>“), sonst „neu“ (blau).
  - `rueckschreiben_aktiv=true`→„schreibt zurück“ (grün).
  - `rolle=ignorieren`→„ignoriert“ (neutral); Karte dann mit 70 % Deckkraft.
- Fehlerzeile in Bernstein (`letzter_fehler`), z. B. „Microsoft 365 antwortet gerade nicht. Bitte in ein paar Minuten erneut versuchen.“
- Auswahl „Projekt“: Option „Kein Projekt“ + alle nicht archivierten Projekte (aus `client.ladeProjekte`); ist das zugeordnete Projekt nicht (mehr) in der Liste, wird es als Zusatzoption mit `projekt_name` (Fallback „Projekt“) angezeigt.
- Buttons (rechts, umbrechend): „Prüfen und importieren“ (primär, schwarz; nicht bei ignoriert; deaktiviert bei `zugriff=kein_zugriff`), „Zurückschreiben“ (outline; nur wenn Schalter `m365_rueckschreiben` an, nicht ignoriert und `importiert=true`), „Zeilenfarben“ (outline; nur wenn nicht ignoriert und `importiert=true`), „Ignorieren“ bzw. „Wieder anzeigen“ (outline). Während irgendeiner Aktion sind alle Buttons/Selects deaktiviert.

**Aktionen → API.**
| Aktion | Request | Ergebnis/UI |
|---|---|---|
| Seite laden | `GET /api/v1/m365/dateien` | Liste; Projekte parallel geladen. Fehler: rote Meldung + Link-Button „Neu laden“. Ladezustand „Die Dateien werden geladen …“. |
| „Hinzufügen“ (Link) | `POST /api/v1/m365/dateien/link`, Header `Idempotency-Key: <uuid>`, Body `{expected_version:1, url, quelle:"link"}` | Antwort `{datei:{…Datei-Objekt…}, blaetter:[…]}`. Neu, wenn `datei.version==1`: Erfolg „<Name> ist hinzugefügt. Der Assistent darf sie <lesen und schreiben|nur lesen|…>.“ Sonst „<Name> war schon da; der Stand ist aufgefrischt.“ Eingabefeld wird geleert, Liste neu geladen. Button-Text währenddessen „Wird gelesen …“. |
| Leeres Feld absenden | (kein Request) | Fehler „Bitte den Link zur Excel-Datei einfügen.“ |
| „Nach Excel-Dateien suchen“ | `GET /api/v1/m365/dateien?vorschlaege=1` | `vorschlaege[]` (quelle, name, web_url, geteilt_von, geaendert_am, drive_id, item_id) + `vorschlaege_hinweis`. Button „Wird gesucht …“. |
| Vorschlag „Hinzufügen“ | `POST /api/v1/m365/dateien/link`, Body `{expected_version:1, url:web_url, quelle, drive_id?, item_id?}` | wie oben; Vorschlag verschwindet aus der Liste; Fehler als globale Meldung. |
| Projekt wählen | `PUT /api/v1/m365/dateien/{id}`, `Idempotency-Key`, Body `{expected_version:<version>, projekt_id:<uuid|null>}` | Erfolg „<Name> ist dem Projekt zugeordnet.“ bzw. „<Name> hat kein Projekt mehr.“; danach immer Neuladen. |
| Ignorieren / Wieder anzeigen | `PUT /api/v1/m365/dateien/{id}`, Body `{expected_version, rolle:"ignorieren"|"unbestimmt"}` | „<Name> wird ignoriert.“ / „<Name> steht wieder in der Liste.“ |
| „Ignorierte zeigen (n)“ | rein clientseitig | Toggle; Text wechselt zu „Ignorierte ausblenden“. |
| „Prüfen und importieren“ | öffnet Panel D (`POST …/pruefen`, `POST …/import` usw.) | nach Schließen/Import: Liste neu laden. |
| „Zurückschreiben“ / „Zeilenfarben“ | öffnet Panel B / C | — |

Antwortfelder Datei-Objekt: `id, name, web_url, quelle, geteilt_von, geaendert_am, groesse (Bytes), projekt_id, projekt_name, rolle (unbestimmt|objektliste|arbeitsbuch|ignorieren), zugriff (lesen|schreiben|kein_zugriff|unbekannt), zuletzt_geprueft_am, letzter_fehler, importiert, zuletzt_importiert_am, rueckschreiben_aktiv, version`.

**Daten/Felder (Archiv-Stand, 4 Dateien).** Siehe Abschnitt „Excel-Spaltenstruktur“. Alle vier: `quelle=link`, `zugriff=schreiben`, `rolle=unbestimmt` (Boxler: `ignorieren`), Antwort `vorschlaege=[]`.

**Regeln.**
- Sichtbar sind nur Dateien, die nicht ignoriert sind (außer Toggle an). Leere Liste → Leerzustand mit Symbol: „Noch keine Datei eingetragen. Fügen Sie oben den Link zu einer Excel-Datei ein.“
- Reihenfolge = Serverreihenfolge; im Dump entspricht sie `zuletzt_importiert_am` absteigend, nie importierte zuletzt (Ableitung, nicht im Code).
- Optimistic Locking über `expected_version` + `Idempotency-Key` (UUID je Klick) bei jeder Schreibaktion; bei 409 `stale_object` Meldung „Die Datei wurde inzwischen geändert. Bitte neu laden.“ (laut Mock).
- Server-Validierung Link (laut Mock): muss `https://…` sein, sonst „Das ist kein Link auf eine Datei. Bitte den Link aus Teams oder der Mail kopieren.“; `.xls` → „Alte Excel-Dateien (.xls) gehen nicht. Bitte die Datei als .xlsx speichern und den neuen Link einfügen.“; gleicher Link nochmal → keine Dublette, nur Auffrischung (Version +1).
- 401/„nicht_angemeldet“ führt global zur Anmeldung.
- Die Rolle `objektliste`/`arbeitsbuch` kann auf dieser Seite nicht gesetzt werden (nur `ignorieren`↔`unbestimmt`).

**Zustände.** Laden, Ladefehler (+ „Neu laden“), leer, Liste; je Karte: normal / ignoriert (gedimmt) / mit Fehlerzeile; Busy-Zustand (alle Bedienelemente aus) während einer Aktion; Vorschläge: Ausgangstext „Der Assistent sucht auf Knopfdruck nach Excel-Dateien, die er sehen darf, und nach Freigabe-Mails.“, Info-Hinweis (`vorschlaege_hinweis`), „Keine neuen Excel-Dateien gefunden.“, Liste mit Name, `<Quelle> · von <Person> · <Datum>` und Button „Hinzufügen“ („Wird gelesen …“).

**Kein Polling.** Die Liste lädt beim Öffnen und nach jeder Aktion; keine automatische Aktualisierung (Fehlerzeilen/Badges können daher veraltet sein).

**Mobil (375 px).** Gleiche Reihenfolge; Eingabe und „Hinzufügen“ untereinander, Button volle Breite; Überschrift „Ihre Dateien“ und „Ignorierte zeigen (1)“ nebeneinander (umbrechend); Badges unter dem Dateinamen, umbrechend; Projekt-Select volle Breite; Buttons umbrechen (je nach Breite „Prüfen und importieren“ allein, dann „Zurückschreiben“+„Zeilenfarben“, dann „Ignorieren“); Vorschläge-Button linksbündig unter der Überschrift. Lange Dateinamen brechen an beliebiger Stelle um.

---

#### B. Panel „Zurückschreiben: <Dateiname>“

**Zweck.** Festlegen, welche Systemfelder in welche Excel-Spalten (je Blatt) geschrieben werden, ob und wie Zeilen nach Status gefärbt werden, Vorschau (Trockenlauf) ansehen, Rückschreiben ein-/ausschalten, Konflikte entscheiden, letzte Schreibvorgänge sehen. Untertitel: „Der Assistent trägt Termine in die Spalten ein, die Sie hier zuordnen. Standard: nur in leere Zellen, nie in Formeln.“

**Layout.** Karte mit Kopf (Titel, Badge „schreibt zurück“ grün bzw. „aus“ neutral, Button „Schließen“ mit X), darunter:
1. Warn-/Infozeilen (s. Zustände).
2. Kennzahlen-Leiste (`dl`, 4 Kacheln): „wartet“ (= offen + laeuft), „geschrieben“, „Konflikte“, „Fehler“ – aus `zaehler`.
3. Zeile mit Select „Blatt“ (+ Text „<n> Objekte sind in diesem Blatt einer Zeile zugeordnet.“) und Eingabe „Ankerspalte“ (Hinweis „Daran findet der Assistent die Zeile, auch wenn jemand die Liste sortiert. Meist „OXG Object ID“.“).
4. Abschnitt „Zuordnung“: Liste der Regeln; je Regel 4 Felder in einer Zeile + Papierkorb: „Systemfeld“ (Select), „Spalte in Excel“ (Text mit Datalist-Vorschlägen, Placeholder „z. B. Installationsdatum“, rot markiert wenn leer), „Format“ (Select, abhängig vom Feld), „Modus“ (Select); bei Feld `terminstatus`/`erkundung_status` und Format `text` ein aufklappbares „Statustexte“ mit je Status einem Textfeld „<Standardtext> (<status>)“. Leer: „Noch keine Spalte zugeordnet.“ Darunter Buttons „Spalte hinzufügen“ (+), je unbenutztem Server-Vorschlag „Vorschlag: <Spaltenkopf>“ (ghost), „Zuordnung speichern“.
5. Abschnitt „Eigene Spalten und Zeilenfarben“ (Farbregel für das gewählte Blatt), s. unten.
6. Abschnitt „Vorschau und Einschalten“: Button „Vorschau ansehen“, Erklärtext, Vorschau-Ergebnis, Button „Zurückschreiben einschalten“ / „Zurückschreiben ausschalten“.
7. Abschnitt „Konflikte (n)“.
8. Abschnitt „Zuletzt eingetragen“.

**Elemente/Enums.**
- Systemfelder (`feld`) → Label → erlaubte Formate (erstes = Default):
  - `installation_termin` „Installationstermin“ → datum, datum_uhrzeit, kw, text, ja_nein
  - `installation_zeitraum` „Installationszeitraum“ → text, datum, kw
  - `installation_kw` „Installations-KW“ → kw, datum, text
  - `terminstatus` „Terminstatus“ → text, ja_nein
  - `erkundung_termin` „Begehungstermin“ → datum, datum_uhrzeit, kw, text, ja_nein
  - `erkundung_status` „Begehungsstatus“ → text, ja_nein
  - `erledigt_am` „Erledigt am“ → datum, datum_uhrzeit, text, ja_nein
  - `zugang_gescheitert_grund` „Grund „kein Zugang““ → text
  - `hinweis` „Hinweis zum Objekt“ → text
  - `bemerkung` „Bemerkung“ → text
- Formate: `datum` „Datum (TT.MM.JJJJ)“, `datum_uhrzeit` „Datum mit Uhrzeit“ (real: `TT.MM.JJJJ HH:MM`), `kw` „Kalenderwoche (KW 42)“, `text` „Text“, `ja_nein` „ja / leer“.
- Modi: `nur_leer` „nur leere Zellen“ (Default), `eigene_ueberschreiben` „eigene Werte ersetzen“, `immer` „immer überschreiben“.
- Neue Regel-Defaults: feld `installation_termin`, format `datum`, modus `nur_leer`, aktiv true. Feldwechsel setzt das Format auf das erste erlaubte.
- Standard-Statustexte (Server liefert `statustexte` je Feld; laut Mock): `terminstatus`: neu→„offen“, in_terminierung→„angeschrieben“, terminiert→„Termin bestätigt“, storniert→„storniert“, erledigt→„erledigt“; `erkundung_status`: offen→„offen“, terminiert→„terminiert“, erkundet→„erkundet“. **Real geschrieben** wurden in `Erkundung (Assistent)`: „in Terminierung“, „terminiert“, „erkundet“, „“ (leer) und in `Terminstatus (Assistent)`: „abgelehnt“, „in Klärung“, „Kontakt ungültig“.
- Server-Spaltenvorschläge (laut Mock, aus den Kopfzeilen erkannt): z. B. „Installationsdatum“→installation_termin/datum, „Install KW“→installation_kw/kw, „NE4 Site Visit“→erkundung_termin/datum.
- Standardspalten („eigene Spalten“ des Assistenten): „Terminstatus (Assistent)“ (terminstatus, text), „Termin (Assistent)“ (installation_termin, datum_uhrzeit), „Erkundung (Assistent)“ (erkundung_status, text), „Erkundungstermin (Assistent)“ (erkundung_termin, datum_uhrzeit).

**Farbregel-Abschnitt „Eigene Spalten und Zeilenfarben“ (je Blatt).**
- Badges: „färbt Zeilen“ (grün) / „färbt nicht“; „Vorschlag – mit TLI abstimmen“ (bernstein) solange nicht abgestimmt.
- Text: wenn eigene Spalten existieren „Im Original angelegt: <Köpfe>. Diese Spalten gehören dem Assistenten; Ihre Spalten fasst er nicht an.“, sonst „In „<Blatt>“ hat der Assistent noch keine eigenen Spalten angelegt. Beim Prüfen der Datei fragt er danach; eine neue Liste legt er nie an.“
- Ohne Farbregel: „Zeilen werden nicht nach Status eingefärbt.“ + Button „Zeilen nach Status einfärben“ (öffnet Editor, vorbelegt mit den Standardfarben der Legende).
- Editor: Liste Farbe (Swatch, Name, Hex) → Select „Bedeutung von <hex>“ mit „keine Statusfarbe“ + den fünf Bedeutungen; sortiert: Farben, die aktuell einem Status zugeordnet sind, zuerst, dann nach Hex. Eingabe „Weitere Farbe aus der Liste (#RRGGBB)“ (Placeholder `#A9D18E`, Validierung `^#?[0-9a-fA-F]{6}$`, normalisiert auf `#RRGGBB` Großbuchstaben, keine Dubletten) + „Farbe hinzufügen“. Checkboxen „Zeilen nach Status einfärben“ (aktiv) und „Die Bedeutung ist mit TLI abgestimmt“. Hinweise: (a) wenn die Regel Bedeutungen außerhalb der Legende enthält: „Diese Farbregel stammt von vor TLIs Legende (22.10.2026) und gilt weiter, wie sie gespeichert ist. Zum Umstellen die Bedeutungen neu wählen und speichern.“ (b) fester Satz „Neu, angeschrieben und eine angefragte oder terminierte Auskundung bleiben ohne Farbe. Nur Zeilen ohne Farbe schreibt der Assistent an.“ (c) „Je Bedeutung schreibt der Assistent die oberste Farbe. Zeilen, die jemand von Hand anders gefärbt hat, Formelzellen und ein Streifen-Design bleiben, wie sie sind; eine Zeile mit einer Statusfarbe von Hand färbt er nur bei einem Statuswechsel um.“ Button „Farben speichern“ (nur bei Änderung).
- Abgeleitete Status→Farbe-Zuordnung (`zuordnung`, laut Mock): je Bedeutung die zuerst gelistete Hex; fehlt eine Bedeutung, wird deren Standardfarbe genommen, sofern sie nicht schon anders belegt ist; `#FFFFFF` zählt als „keine Farbe“.

**Aktionen → API.**
| Aktion | Request | Response / UI |
|---|---|---|
| Panel öffnen | `GET /api/v1/m365/dateien/{id}/rueckschreiben/regeln`; parallel `GET /api/v1/m365/rueckschreiben/auftraege?status=konflikt&datei_id={id}` und `…?status=erledigt&datei_id={id}` | Regelobjekt (Felder s. Datenmodell). Von „erledigt“ werden nur `status=geschrieben` und max. 20 angezeigt. Fehler beim Laden der Aufträge → leere Listen (still). |
| Blatt wechseln | clientseitig | Regeln/Anker des Blatts laden, ungespeicherte Änderungen verworfen. |
| „Zuordnung speichern“ | `PUT …/rueckschreiben/regeln`, `Idempotency-Key`, Body `{expected_version, blatt, anker_spalte, regeln:[{spalte_kopf, feld, format, modus, statustexte, aktiv}]}` | neues Regelobjekt; Meldung „Die Zuordnung ist gespeichert. Sehen Sie sich jetzt die Vorschau an; danach lässt sich das Zurückschreiben einschalten.“ Deaktiviert, solange nichts geändert ist oder ein Spaltenkopf leer ist. Server (laut Mock): leerer Kopf → 422 „Bitte den Spaltenkopf so eintragen, wie er in Excel steht.“; Speichern schaltet das Rückschreiben **aus** und macht die Vorschau ungültig. |
| „Farben speichern“ | `PUT …/rueckschreiben/farben`, Body `{expected_version, blatt, aktiv, abgestimmt, zuordnung:[{hex, bedeutung}]}` (nur Farben mit Bedeutung) | Meldung bei aktiv: „Die Farbzuordnung ist gespeichert. Sehen Sie sich jetzt die Vorschau an; danach lässt sich das Zurückschreiben wieder einschalten.“; bei inaktiv: „Der Assistent färbt in diesem Blatt keine Zeilen mehr. Sehen Sie sich die Vorschau an und schalten Sie das Zurückschreiben wieder ein.“ Server (laut Mock): ungültige Hex → 422 „Eine Farbe ist kein Hex-Wert wie #92D050 (Weiß zählt als keine Farbe).“; schaltet Rückschreiben aus. |
| „Vorschau ansehen“ | `POST …/rueckschreiben/vorschau`, Body `{expected_version}` | `{vorschau:{zeilen:[{objekt_id, blatt, zelle, spalte, feld, ist, soll, urteil}], zaehler:{<urteil>|farbe_<urteil>: n}, hinweise:[…]}, datei:{…}}`. Button „Excel wird gelesen …“. Deaktiviert, wenn Mandanten-Schalter aus, ungespeicherte Änderungen, keine Regeln/Farbregeln. Server (laut Mock): ohne Regeln 422 „Bitte zuerst mindestens eine Spalte zuordnen.“ Die Vorschau schreibt nichts und gilt 24 Stunden („Vorschau vom <Datum> – sie gilt 24 Stunden.“). |
| „Zurückschreiben einschalten“ | `POST …/rueckschreiben/aktivieren`, Body `{expected_version, aktiv:true}` | „Das Zurückschreiben ist eingeschaltet. Der Assistent trägt neue Termine innerhalb weniger Minuten ein.“ Nur aktiv, wenn: gespeichert, Regeln/Farben vorhanden, `vorschau_frisch`, `zugriff=schreiben`, Nutzer darf verwalten. Server: ohne frische Vorschau 409 `vorschau_fehlt` „Bitte zuerst die Vorschau zu den aktuellen Regeln ansehen.“ |
| „Zurückschreiben ausschalten“ | dito mit `aktiv:false` | „Das Zurückschreiben ist ausgeschaltet. Der Assistent schreibt nichts mehr in diese Datei.“ |
| Konflikt „Excel behalten“ | `POST /api/v1/m365/rueckschreiben/auftraege/{id}/entscheiden`, Body `{expected_version, aktion:"excel_behalten"}` | Auftrag → `verworfen`; „Zelle <Z> bleibt, wie sie in Excel steht.“ bzw. „Die Farbe der Zeile <Z> bleibt, wie sie in Excel steht.“ Für alle Rollen. |
| Konflikt „Überschreiben“ | dito `aktion:"ueberschreiben"` | Auftrag → `offen` (wird beim nächsten Lauf geschrieben); „Zelle <Z> wird beim nächsten Lauf überschrieben.“ Nur mit Verwaltungsrecht. Server: kein Konflikt mehr → 409 `kein_konflikt` „Dieser Auftrag wartet auf keine Entscheidung mehr.“ |

**Vorschau-Urteile (`urteil`)** und Anzeige: `schreiben` „wird geschrieben“ (grün), `unveraendert` „steht schon so da“, `konflikt` „Konflikt: in Excel steht etwas anderes“ (bernstein), `formel` „Formel – wird nie beschrieben“ (rosé), `zeile_unklar` „Zeile nicht eindeutig“ (rosé), `spalte_fehlt` „Spalte fehlt“ (rosé), `streifen` „Streifen-Design – wird nie umgefärbt“, `farbregel` „Farbe aus einer Excel-Regel – wird nie umgefärbt“. Farbzähler mit Präfix `farbe_`: „Zeilen werden eingefärbt“, „Zeilen haben schon die Farbe“, „Zeilen von Hand anders gefärbt – bleiben“, „Zeilen im Streifen-Design – bleiben“, „Zeilen mit Farbe aus einer Excel-Regel – bleiben“. Vorschauzeile: `<Zelle|–>  <Spalte>: <ist> → <soll>  [Urteil]`; leere Werte „(leer)“, bei Zeilenfarbe „(keine Farbe)“ bzw. Swatch + Hex.

**Konfliktliste.** Je Eintrag: Adresse; bei Zellen „Zelle <Z> (<Spaltenkopf>): in Excel steht „<ist>“, der Assistent würde „<soll|(leer)>“ eintragen.“; bei Farbe „Zeile <Bereich>: von Hand <Swatch ist> gefärbt, der Assistent würde <Swatch soll> setzen.“ Buttons „Excel behalten“, „Überschreiben“. Leer: „Keine. Steht in Excel schon etwas anderes, fragt der Assistent hier nach, statt zu überschreiben.“

**„Zuletzt eingetragen“.** Max. 20 Aufträge mit Status `geschrieben`: Adresse, `<erledigt_am> · Zelle <Z> (<Spalte>): <ist> → <soll> · geschrieben`, Link „In Excel öffnen“. Leer: „Noch nichts eingetragen.“

**Regeln.**
- Bearbeiten nur, wenn Nutzer verwalten darf **und** Mandanten-Schalter `schalter=true`; sonst Warnung „Das Zurückschreiben ist für Ihr Unternehmen noch nicht eingeschaltet. Die Zuordnung lässt sich ansehen, aber nicht ändern.“
- `zugriff≠schreiben` → Warnung „Das Assistenten-Konto darf diese Datei nur lesen. Bitte die Datei mit Bearbeitungsrecht freigeben und unter „Ihre Dateien“ neu hinzufügen.“
- Keine Blätter verankert → Leerzustand „Importieren Sie die Datei zuerst einmal mit „Prüfen und importieren“. Danach weiß der Assistent, in welcher Zeile welches Objekt steht.“
- Zeilenfindung über die Ankerspalte (Default „OXG Object ID“), zusätzlich bekannte Adressspalten (Mock: Straße, Hausnummer, PLZ, Ort). Spalten werden über den **Kopftext** gefunden, nicht über den Buchstaben (beleg: in Duisburg wanderten die Assistenten-Spalten von BG–BJ auf BF–BI, das Schreiben lief weiter).
- Niemals in Formelzellen; Streifen-Design und bedingte Formatierung werden nie umgefärbt; von Hand anders gefärbte Zeilen erzeugen Farbkonflikte; einzelne von Hand gefärbte Zellen werden aus dem Färbebereich ausgespart (Beleg: Bereiche wie `A1986:K1986,M1986:AB1986,AF1986:BI1986`).
- Jede Regel-/Farbänderung schaltet das Rückschreiben aus und verlangt eine neue Vorschau.

**Zustände.** Laden „Die Zuordnung wird geladen …“; Ladefehler (rote Meldung); Busy-Texte „Wird gespeichert …“, „Excel wird gelesen …“, „Wird eingeschaltet …“, „Wird ausgeschaltet …“; Erklärtext unter Vorschau: ungespeichert → „Erst die Zuordnung speichern, dann die Vorschau ansehen.“, sonst Vorschau-Datum oder „Die Vorschau liest die Datei und zeigt, was der Assistent eintragen würde. Sie schreibt nichts.“ Kein Polling; Zähler/Listen aktualisieren nur beim Öffnen bzw. nach Entscheidung.

**Mobil.** Felder einer Regel umbrechen untereinander; Kennzahlen als 2×2; Buttons umbrechend. (Kein eigener Mobil-Screenshot des Panels im Archiv.)

---

#### C. Panel „Zeilenfarben: <Dateiname>“

**Zweck.** Festlegen, was eine Füllfarbe in der Kundenliste **beim Lesen** bedeutet (gilt für alle Blätter der Datei) und damit, ob eine gefärbte Zeile eine Kontaktsperre („bereits bearbeitet“) bzw. einen Erkundungs-/Installationsstand auslöst. Untertitel: „Was eine Farbe heißt, gilt für alle Blätter dieser Datei. Eine Zeile mit Füllung sperrt die erste Mail, außer ihre Farbe „sperrt nicht“; „keine Füllung (zählt nicht)“ liest der Import wie eine Zeile ohne Füllung.“

**Layout.** Kopf mit Titel + „Schließen“. Je Blatt mit Farben ein Abschnitt „Blatt „<Name>““ mit Farbzeilen; Abschnitt „Weitere Farben“ (Farben mit gespeicherter Bedeutung, die in keinem Blatt vorkommen, plus manuell hinzugefügte); Eingabe „Farbe aus der Liste (#RRGGBB)“ (Placeholder `#30555F`) + „Farbe hinzufügen“; Folgen-Warnungen; Button „Zeilenfarben speichern“.

**Farbzeile.** Swatch, `<Name> <HEX> · <n> Objekte[, <m> gesperrt]`, Select „Bedeutung von <hex>“ mit Optionen:
- leere Option: wenn die Farbe in TLIs Legende steht „wie TLIs Legende: <Text>“, sonst „nicht in TLIs Legende – sperrt“,
- die fünf Legenden-Bedeutungen + `keine_fuellung` „keine Füllung (zählt nicht)“,
- „Bedeutung eintippen …“ → Textfeld (max. 200 Zeichen, Placeholder „z. B. Design der Liste“, Pflicht),
- Checkbox „sperrt nicht – die Farbe bleibt, die Zeile bekommt Mails“ (nicht bei keine_fuellung).

**Farblegende TLI (verifiziert aus API-Dump und Code).**
| Bedeutung (`wert`) | Text | Standardfarbe | Excel-Name | wirkt auf Objektstatus (`status`) |
|---|---|---|---|---|
| (keine Füllung) | ohne Farbe = nicht erkundet / frei | – | – | – (nur ungefärbte Zeilen werden angeschrieben) |
| `erkundung_erkundet` | „ausgekundet“ | `#FFC000` | orange | `erkundung_erkundet` |
| `installation_terminiert` | „terminiert zur Installation“ | `#FFFF00` | gelb | `terminiert` |
| `installiert` | „installiert und abgemeldet“ | `#92D050` | grün/hellgrün | `erledigt` |
| `nicht_gebaut` | „beim Termin nicht gebaut“ | `#FF0000` | rot | `zugang_gescheitert` |
| `klaerung` | „Klärung“ | `#7030A0` | lila | `eskaliert` |
| `keine_fuellung` | „keine Füllung (zählt nicht)“ | – | – | – |
Legende gültig seit 22.10.2026. Zusätzlich im Bestand: `#30555F` und `#274E58` „dunkeltürkis“ (Datei Oberhausen, Blatt „Oberhausen“) explizit als `erkundung_erkundet` gesetzt; `#E8E8E8` „hellgrau“ (Duisburg) explizit als `keine_fuellung` gesetzt.

**Aktionen → API.**
| Aktion | Request | Response / UI |
|---|---|---|
| Öffnen | `GET /api/v1/m365/dateien/{id}/zeilenfarben` | `{datei_id, name, blaetter:[{blatt, farben:[{hex, name, objekte, gesperrt, ohne_sperre}]}], farben:[{hex, name, bedeutung, text, frei, lesbar, legende, gesetzt}], bedeutungen:[{wert, text, standard_farbe, status[]}], aufgehoben, zeilenfarben_entfernt, gesperrt, laufend, wieder_sperren_offen, satz?}` |
| Änderung (live) | `POST …/zeilenfarben/folgen`, Body `{farben:[{hex, bedeutung, text, frei?}]}` (nur geänderte) | `{sperren_sofort, sperren_import, wieder_sperren, rueckfragen, vorschlaege, links, termine, sperren_fallen, fortsetzung:{satz}}` → Warnbox: „Das Speichern sperrt <n> Objekte, an denen nichts läuft.“, „Der nächste Import sperrt <n> Objekte, an denen nichts läuft.“, „An <n> Objekten läuft schon etwas (<v> offene Vorschläge, <l> Links, <t> bestätigte Termine): dort sperrt die Farbe nicht, und der nächste Import fragt, was gilt.“, Fortsetzungssatz; Checkbox „<n> aufgehobene Sperre(n) wieder setzen“. Fehler: „Die Folgen für Vorschläge, Links und Termine ließen sich nicht rechnen.“ |
| „Zeilenfarben speichern“ | `PUT …/zeilenfarben`, `Idempotency-Key`, Body `{expected_version:1, farben:[{hex, bedeutung, text, frei?}], wieder_sperren?:true}` | neues Objekt; Meldung = `satz` (z. B. „Gespeichert. 3 Sperren aufgehoben, 12 Zeilenfarben entfernt.“) oder „Gespeichert.“; laut Mock ohne Wirkung: „Gespeichert. Der nächste Import liest die Farben so.“ |

**Clientseitige Warnungen vor dem Speichern.**
- Farbe auf „keine Füllung“: „Mit dem Speichern fallen <n> Sperren aus dieser Farbe, und <m> Zeilenfarben werden an den Objekten entfernt. Die Objekte, deren Sperre fällt, bekommen danach Mails wie jedes freie, auch die erste Mail aus dem nächsten Terminplan.“
- Farbe neu „sperrt nicht“: „Mit dem Speichern fallen <n> Sperren aus dieser Farbe; die Farbe bleibt an den Objekten. …“
- „sperrt nicht“ wieder entfernt: „Mit dem Speichern werden <n> Objekte mit dieser Farbe gesperrt: keine Mail mehr, offene Terminvorschläge pausieren.“
- Eigene Bedeutung leer: „Bitte die Bedeutung eintippen.“ (Speichern gesperrt).

**Regeln (Lesen der Farben, Wirkung auf Objekte).**
- Jede Füllung, die nicht `keine_fuellung` und nicht „sperrt nicht“ ist, setzt beim Import die Kontaktsperre `bereits_bearbeitet` (Grundtext z. B. „Farbe Orange: ausgekundet“, „Farbe Türkis (#30555F): ausgekundet“; bei nur teilweise gefüllter Zeile Zusatz „(Teilfüllung)“, z. B. 389× „Farbe Gelb: terminiert zur Installation (Teilfüllung)“). **Unbekannte Farben sperren standardmäßig** („nicht in TLIs Legende – sperrt“).
- Legendenfarben Orange/Gelb/Grün/Rot zählen zusätzlich als „ausgekundet“ (Protokoll `erkundung_laut_liste`, Grund „Erkundung laut Liste: Farbe Gelb (…)“), Lila = Klärung verhindert die erste Mail.
- Wo bereits etwas läuft (offener Vorschlag, gültiger Link, bestätigter Termin), sperrt die Farbe nicht sofort; der nächste Import stellt eine Rückfrage.
- Laut Assistent: Das Färben von mehr als 20 Zeilen durch den Assistenten braucht eine Freigabe; Bedeutungen können auch per Agent-Freigabe `zeilenfarbe_bedeuten` gesetzt werden (Beleg 24.11.2026: Grün `#92D050` in Oberhausen als „installiert und abgemeldet“).
- Ändert der Betrieb die Legende, setzt das System betroffene Objekte zurück (Beleg: 02.12.2026 03:18, 967 Duisburg-Objekte `erkundet→offen`, Grund `legende_geaendert`; 18.11.2026, 263 Objekte Grund `farbsperre_aufgehoben`).

**Zustände.** Laden „Die Farben werden geladen …“, Fehler (rot), kein Blatt mit Farben: „Noch trägt kein importiertes Blatt dieser Datei eine Zeilenfarbe.“ (Fall Boxler), Busy „Wird gespeichert …“.

**Archivstand je Datei** (aus `daten/m365/*_zeilenfarben.json`):
- Krefeld_Export Neu.xlsx / „Krefeld ( <Vorname> Tool )“: `#FFFF00` gelb 5 Objekte (0 gesperrt).
- Duisburg_Auskundung_Bot.xlsx / „Tabelle1“: `#92D050` 277 (0 gesperrt), `#FFFF00` 264 (1 gesperrt, 263 ohne Sperre), `#FFC000` 21 (21 gesperrt); `#E8E8E8` = keine Füllung.
- GesamtÜbersicht_Oberhausen_NEU.xlsx: Blatt „Oberhausen“ `#30555F` 106 (2 gesperrt/66 ohne), `#274E58` 99 (1/63); Blatt „Oberhausen(<Vorname>Tool)“ `#92D050` 165, `#FFC000` 12, `#FF0000` 6, `#7030A0` 4 (je 0 gesperrt).
- Adressen_für_Boxler Duisburg.xlsx: keine Blätter.

**Mobil.** Farbzeilen umbrechen (Select unter Swatch/Text), Buttons volle Breite bzw. umbrechend.

---

#### D. Panel „Prüfen und importieren“ (nur Excel-Bezüge)

Wird aus der Dateikarte geöffnet; Details im Import-Kapitel. Excel-spezifisch:
- `POST /api/v1/m365/dateien/{id}/pruefen` (optional Body `{blaetter:[…]}`) liefert u. a. `original` mit `zugriff`, `konto`, `schalter`, `rueckschreiben_aktiv`, `abgelehnt`, `frage` (z. B. „Soll ich in der Originalliste eigene Spalten anlegen: Terminstatus (Assistent), Termin (Assistent), Erkundung (Assistent), Erkundungstermin (Assistent)? Dort trage ich dann ein, wann terminiert oder erkundet ist. Ihre Spalten fasse ich nicht an, und eine neue Liste lege ich nie an.“), `farb_frage` („In der Liste sind Zeilen eingefärbt. Neben jeder Farbe steht ihre Bedeutung nach TLIs Legende; bitte prüfen. Danach färbe ich Zeilen bei einem Statuswechsel selbst.“), je Blatt `kopfzeile, verankert, fragen, vorhanden, fehlen, farben, streifen, tabellen, farbregel`; Hinweis bei Leserecht: „Im Original kann der Assistent nur schreiben, wenn die Datei für <Konto> mit „Bearbeiten“ freigegeben ist. Bitte so freigeben und den Link neu einfügen.“
- `POST …/eigene-spalten` Body `{expected_version, blatt, spalten:[{feld,kopf,format}], farben:{aktiv, abgestimmt, zuordnung:[{hex,bedeutung}]}|null}` → `{angelegt:[{kopf, zelle, neu}], kopfzeile, vorschau_fehler, zellen_aendern, zeilen_faerben, konflikte}`. Legt die vier Spalten rechts an die Kopfzeile an **und schaltet das Rückschreiben sofort ein** (Protokoll `m365_eigene_spalten_angelegt` + `m365_rueckschreiben_an` mit `quelle:eigene_spalten`). Validierung: eindeutige, nicht leere Köpfe ≤ 100 Zeichen; ohne Schreibrecht 409 `kein_schreibzugriff`.
- `POST …/eigene-spalten/ablehnen` `{expected_version}`; `POST …/spalten-felder` `{expected_version, …}`; `POST …/import` `{expected_version, blaetter:[positionen], farben_bestaetigt?:true, …}`.

---

#### E. Assistenten-Konto (M365-Verbindung)

**Zweck/Ort.** Einstellungen › Verbindung (`#verbindung`), Karte „Assistenten-Konto“. Text: „Der Assistent arbeitet als eigener Microsoft-365-Benutzer. Ihre Kollegen geben ihm Excel-Dateien frei wie einem Menschen; er findet sie, liest sie ein und trägt später Termine zurück.“

**Status-Badge.** `nicht_eingerichtet` „nicht verbunden“ (neutral), `verbunden` „verbunden“ (grün), `neu_anmelden` „neu anmelden“ (bernstein), `getrennt` „getrennt“.

**Elemente.** Bei verbunden/neu_anmelden: Liste „Konto“ (UPN), „Verbunden seit“, „Letzte Auffrischung“. Nicht verbunden: E-Mail-Feld „Adresse des Assistenten-Kontos“ (Placeholder `assistent@ihre-firma.de`, Hinweis „Melden Sie sich bei Microsoft genau mit diesem Konto an. Ein anderes Konto wird abgewiesen.“), Checkbox „Auch Freigabe-Mails durchsuchen (der Assistent liest dafür das Postfach des Kontos)“, Button „Mit Microsoft anmelden“ (nur bei gültiger Adresse und ohne `fehlend`). Verbunden: „Testen“, „Trennen“ (mit Bestätigung „Konto wirklich trennen?“ – „Der Assistent vergisst die Anmeldung. Er liest und schreibt danach nichts mehr, bis sich jemand neu anmeldet.“ – „Ja, trennen“/„Abbrechen“). Warnungen: „Bitte neu anmelden“ (+ `letzter_fehler` oder „Die Anmeldung ist abgelaufen oder wurde widerrufen.“ + „Bis dahin liest und schreibt der Assistent nichts in Microsoft 365.“); bei `fehlende_rechte`: „Postfach und Kalender fehlen noch“ + Button „Neu anmelden für Kalender/Mail“; bei `fehlend[]`: „Noch nicht einrichtbar“ + Liste.

**Aktionen → API.**
| Aktion | Request | Response |
|---|---|---|
| Laden | `GET /api/v1/m365/konto` | `{status, upn, verbunden_am, letzter_refresh_am, letzter_fehler, mit_mail, fehlende_rechte[], fehlend[], version}` (Archiv: verbunden seit 15.10.2026, Refresh 07.12.2026 17:52, `mit_mail:true`, version 270) |
| Anmelden | `POST /api/v1/m365/konto/anmelden`, `Idempotency-Key`, Body `{expected_version, upn, mit_mail, mit_kalender?:true}` | `{url}` → Browser-Redirect zu Microsoft; Rückkehr auf `#verbindung?m365=ok` bzw. `?m365=fehler&grund=<code>` |
| Testen | `POST /api/v1/m365/konto/test` | `{ok, upn, meldung}` → „Microsoft antwortet“ „Angemeldet als <UPN>. Das Konto kann Dateien lesen.“ bzw. „Test nicht bestanden“ |
| Trennen | `POST /api/v1/m365/konto/trennen` `{expected_version}` | `{version}`; „Das Konto ist getrennt. Der Assistent liest und schreibt nichts mehr in Microsoft 365.“ |

OAuth-Fehlercodes (`grund`): `funktion_aus`, `nicht_eingerichtet`, `unbekannt` (Anmeldung gehört nicht zur Sitzung), `abgelaufen` (> 10 Minuten), `verbraucht`, `falsches_konto`, `abgelehnt`; sonst „Die Anmeldung hat nicht geklappt. Bitte in ein paar Minuten noch einmal versuchen.“ Graph-Scopes laut Protokoll: zuerst `Files.ReadWrite.All, User.Read`, nach Neuanmeldung zusätzlich `Calendars.ReadWrite, Mail.Read`. Fehlertexte: 409 veraltet → „Das Konto wurde inzwischen an anderer Stelle geändert. Der Stand ist neu geladen; bitte noch einmal versuchen.“, Netzwerk → „Keine Verbindung zum Server. Bitte noch einmal versuchen.“

---

#### F. Karte „Aus Microsoft 365“ (Import-Bereich)

Zeigt die ersten 5 nicht ignorierten Dateien (Name, `<Quelle> · geändert <Datum>`, Badge „importiert“/„neu“, Button „Prüfen und importieren“), Leerzustand „Noch keine Datei aus Microsoft 365. Unter Experte › Excel fügen Sie den Link zu einer Excel-Datei ein.“, Fußzeile „Weitere Dateien und neue Links unter Experte › Excel.“ Gleiche Endpunkte wie A/D.

---

#### G. Excel-Aufträge im Assistenten-Chat (`/api/v1/agent/excel`)

Getrennt von den SharePoint-Dateien: Nutzer lädt im Chat eine Datei hoch, der Assistent wertet sie aus oder erstellt eine neue (Werkzeuge `excel_auswerten`, `excel_erstellen`, `excel_auftrag`).
- `GET /api/v1/agent/excel/auftraege?konversation_id=<id>` → `{eingeschaltet, max_mb (Default 25), auftraege:[{id, art (auswerten|erstellen), status (wartet|laeuft|fertig|fehler|abgebrochen), frage, fortschritt:{satz, schritte}, antwort, fehler, erstellt_am, beendet_am, chat_nachricht_id, dateien:[…]}]}`; Polling alle **3 s**, solange ein Auftrag `wartet`/`laeuft`.
- `POST /api/v1/agent/excel/dateien` (multipart: `file`, `expected_version=1`, Header `Idempotency-Key`) → `{datei:{id, name, groesse, herkunft (upload|ergebnis), blaetter:[{name, zeilen, spalten}], formeln, formelfehler, entfernt}}`. Erlaubt: `.xlsx .xlsm .xls .csv`.
- `GET /api/v1/agent/excel/dateien/{id}/inhalt` → Binärdatei (Download).
- Status-Labels: „Wartet“, „Läuft“, „Fertig“, „Nicht fertig geworden“, „Abgebrochen“. Fehler: „Excel-Aufträge sind für Ihr Unternehmen nicht eingeschaltet.“, 413 „Die Datei ist größer als <n> MB.“, 422 `invalid_upload` Servertext, „Keine Verbindung zum Server. Die Datei ist nicht hochgeladen.“, sonst „Die Datei ließ sich nicht hochladen. Bitte gleich noch einmal.“

---

#### Excel-Spaltenstruktur der Quelldateien

Alle Dateien liegen auf derselben SharePoint-Site des Kunden, freigegeben per Link durch denselben Mitarbeiter (<Disponent>), Zugriff „schreiben“. Kopfzeile ist jeweils **Zeile 1**. Die Kundenspalten landen im Cockpit als `extern_felder` (Schlüssel normalisiert: klein, Leer-/Sonderzeichen → `_`; im Gesamtexport als `ext:*`). Adress-, Kontakt- und WE-Spalten werden auf Kernfelder gemappt (nicht in `extern_felder`).

| # | Datei | Rolle (fachlich) | Größe | Blätter | Objekte | Projekt-Zuordnung | Assistenten-Spalten (bei Anlage) | Rückschreiben |
|---|---|---|---|---|---|---|---|---|
| 1 | **Krefeld_Export Neu.xlsx** | OXG-Objektliste Krefeld („<Vorname> Tool“-Export), Erkundung Krefeld | 2,3 MB | 1 beim Registrieren: „Krefeld ( <Vorname> Tool )“ | 5 544 | Datei→„Krefeld“; Zeilen auf Polygon-Projekte (z. B. Krefeld_Benrad_Sued_01) | BM Terminstatus, BN Termin, BO Erkundung, BP Erkundungstermin (01.12.2026) | an seit 01.12.2026; 1 403 Schreibvorgänge |
| 2 | **Duisburg_Auskundung_Bot.xlsx** | Auskundungs-/Bauliste Duisburg (Projekte Laar, Ruhrort, Ober-/Mittel-/Untermeiderich, Bruckhausen_Beeck) | 37,5 MB | „Tabelle1“ | 3 217 (3 340 Zeilen gelesen, 123 fehlerhaft) | Datei→„Duisburg“ | BG–BJ (10.11.2026), später um eine Spalte nach links gewandert (BF–BI) | an seit 10.11.2026; 5 462 Schreibvorgänge |
| 3 | **GesamtÜbersicht_Oberhausen_NEU.xlsx** | Gesamtübersicht Oberhausen, 8 Blätter (u. a. „Oberhausen“ mit Türkis-Markierung, „Oberhausen(<Vorname>Tool)“ als Objektblatt) | 5,8 MB | 8 | 396 | Datei→„Oberhausen-Ost“ | BL–BO auf „Oberhausen(<Vorname>Tool)“ (23.10.2026) | an seit 23.10.2026; 1 120 Schreibvorgänge |
| 4 | **Adressen_für_Boxler Duisburg.xlsx** | Adressliste für einen Dienstleister (Duisburg) | 34,5 MB | 0 gelesen (M365-Timeout) | 0 | „Duisburg“ | – | aus; Rolle `ignorieren`, nie importiert |

**Schlüsselspalte (Anker):** „OXG Object ID“ (Krefeld/Oberhausen: `oxg_object_id`; Duisburg: `OXGObjectID` → `oxgobjectid`); im Cockpit `extern_id`.

**Kundenspalten je Blatt (normalisierte Schlüssel, Anzahl gefüllter Objekte):**
- *Krefeld ( <Vorname> Tool )* (5 544): `oxg_object_id`, `polygon`, `units`, `homes_planned`, `homes_fbt_fsm`, `homes_delta`, `hp`, `contract_type`, `buildout_decision`, `has_fsm_wo_id`, `permission`, `permission_homes`, `permission_created_in_cdp`, `bundle_color`, `duct_color`, `ms_70_connection_pdp_mfg_done_date`, `ms_85_mfg_socket_package_completed`, `ne3b_site_visit` (+ `_delay_status/_reason/_notes`), `ne3b_inspection` (+ delay-Felder), `ne3b_inst_huep` (+ delay), `wo_target_date_ne3b_inst_huep`, `ne4_site_visit` (577), `ne4_inspection` (354), `wowi_startfreigabe_ne3b`, `termination_date`, `installationsdatum` (5), `gebaut` (2).
- *Tabelle1 (Duisburg)* (3 217): `oxgobjectid`, `vodafoneadsid`, `pdp_polygon_id`, `polygon`, `units`, `fehlende_we`, `permission_vorhanden`, `permission_vertragsdatum`, `permission_status`, `vertragsdatum`, `ne3b_begehung`, `ne3b_abnahme`, `ne4_begehung`, `ne4_abnahme`, `baustellenenddatum` (428), `datum_auskundung` (77), `installationsdatum` (10), `install_kw`, `kw`, `gebaut` (10).
- *Oberhausen(<Vorname>Tool)* (396): wie Krefeld-Schema plus `pdp_polygon_id`, `fehlende_we`, `ak_ausgefuehrt` (77), `ak_abgerechnet` (107), `installationsdatum` (243), `install_kw` (240), `gebaut` (228), `reklamation`.
- Weitere im Sperrgrund sichtbare Originalköpfe: „Build Out“, „Startfreigabe NE3/NE4“, „Info NE3/NE4“, „Storno“, „Vertragsoptionen“, „Jev schlägt vor“.

**Spalten-Bedeutungen beim Lesen** (`SPALTEN_BEDEUTUNGEN`): `erkundet` „belegt die Auskundung: gefüllt heißt ausgekundet“; `bearbeitet` „belegt die Bearbeitung: gefüllt heißt installiert, abgerechnet oder gebaut; sperrt als „bereits bearbeitet““; `keine` „nur Information, ändert den Stand nicht“; plus `weiss_nicht`. Real als „erkundet“ gezählt (Protokoll `erkundung_laut_liste`, 3 281×): NE3b_Begehung, NE3b_Abnahme, NE4 Site Visit, NE4_Begehung, Baustellenenddatum, NE4 Inspection, NE4_Abnahme, Installationsdatum, Install. KW, gebaut, AK abgerechnet, AK ausgeführt, Datum Auskundung sowie Farben Gelb/Grün/Orange/Rot. Als „bereits bearbeitet“ gesperrt u. a. bei NE4 Inspection (Datum), ne4_abnahme „Ja“, NE3b_Abnahme „Ja“, Baustellenenddatum, Build Out = NO_BUILD (`kein_ausbau`).

**Vom Assistenten angelegte Spalten** (rechts angehängt, Kopf in Zeile 1, gehören „dem Assistenten“): „Terminstatus (Assistent)“, „Termin (Assistent)“, „Erkundung (Assistent)“, „Erkundungstermin (Assistent)“.

---

#### Rückschreib-Matrix (Ereignis → Spalte/Zelle → Wert/Farbe)

Belegt aus 7 985 Protokolleinträgen `m365_rueckschreiben` (27.10.–07.12.2026) und 200 Aufträgen im Dump. Zellen werden je Objekt über Ankerspalte + Kopftext gefunden, z. B. Krefeld `BO<zeile>`/`BP<zeile>`, Duisburg `BH`/`BI` (früher `BI`/`BJ`), Oberhausen `BN`/`BO`.

| Auslösendes Ereignis im Cockpit | Zielspalte | geschriebener Wert / Format | Beleg (Anzahl, vorher→nachher) |
|---|---|---|---|
| Erkundungs-Vorschlag verschickt (`erkundung_angefragt`, Status `in_terminierung`; v. a. nächtlicher Terminplan-Lauf ~00:00) | Erkundung (Assistent) | `in Terminierung` | „“→„in Terminierung“ 722× |
| Vorschlag verfällt / storniert / zurückgeholt (`in_terminierung→offen`), nächtlich ~00:00 | Erkundung (Assistent) | leer | „in Terminierung“→„“ 104× |
| Eigentümer bucht / Termin bestätigt (`erkundung_terminiert`) | Erkundung (Assistent) **und** Erkundungstermin (Assistent) | `terminiert` bzw. `TT.MM.JJJJ HH:MM` | „in Terminierung“→„terminiert“ 305×; Termin „“→Datum 378× |
| Umbuchung | Erkundungstermin (Assistent) | neues `TT.MM.JJJJ HH:MM` (Modus erlaubt Überschreiben eigener Werte) | Datum→Datum 23× |
| Termin abgesagt / zurückgesetzt (auch Krankheit Erkunder) | Erkundung + Erkundungstermin | beide leer | „terminiert“→„“ 11×; Datum→„“ 12× |
| Erkundung erfasst (`erkundung_erfasst`) oder „erkundet laut Liste“/Listenabgleich | Erkundung (Assistent) | `erkundet` | „“/„terminiert“/„in Terminierung“→„erkundet“ ≈3 290× |
| dito, wenn Farbregel des Blatts aktiv | **Zeilenfarbe** (Bereich `A<z>:…<z>` ohne von Hand gefärbte Zellen) | `#FFC000` (Orange) | „“→`#FFC000` 3 029×; Massenläufe: Duisburg 19.11. (2 239), Krefeld 01.12. (582, Nachtrag nach Spaltenanlage), Oberhausen 03.12. (143) |
| Erkundung zurückgenommen | Zeilenfarbe | Füllung entfernt | `#FFC000`→„“ 2× |
| Objekt eskaliert / Klärfall | Terminstatus (Assistent) + Zeilenfarbe | `in Klärung` + `#7030A0` (Lila) | je 1× (27.11.) |
| Objekt vom Operator abgelehnt (`objekt_abgelehnt`) | Terminstatus (Assistent) | `abgelehnt` | 1× |
| Kontakt ungültig (nächtlicher Lauf) | Terminstatus (Assistent) | `Kontakt ungültig` | 3× |
| Installation terminiert / installiert / nicht gebaut | Termin (Assistent), Terminstatus, Zeilenfarbe `#FFFF00`/`#92D050`/`#FF0000` | laut Konfiguration vorgesehen | **0×** – im Archiv gab es keine Installationstermine |

**Taktung.** Aufträge entstehen minutengenau (Sekunde :21 jeder Minute) bzw. nächtlich 00:00–00:05; geschrieben werden sie im Mittel nach **≈2 min** (Min. 3 s, Max. 3,1 min). Jeder erfolgreich geschriebene Auftrag hat `version=3` (offen→laeuft→geschrieben).

**Schreibregeln.** Default `nur_leer`; eigene Spalten des Assistenten werden überschrieben (Werte wie „in Terminierung“→„terminiert“, Datum→Datum, Wert→leer). Steht in einer Kundenspalte etwas anderes, entsteht ein Konflikt-Auftrag statt Überschreiben. Nie in Formeln. Zeilenfarben: nicht über Streifen-Design/bedingte Formatierung; von Hand abweichend gefärbte Zeilen → Konflikt; einzelne abweichend gefärbte Zellen werden ausgespart.

---

---

### Korrekturliste (desktop_14, mobil_14)

Route `korrekturliste` (Navigation „Experte“-Gruppe, Titel „Korrekturliste“). Der Screen besteht aus **drei gestapelten Bausteinen**, die unabhängig laden:

1. `KorrekturlisteBereich` (Korrekturliste-*.js) – Fehlerliste des Import-Laufs.
2. `Kontaktsperren` (Kontaktsperren-*.js) – „Gesperrte Objekte“; wird nur gerendert, wenn der Client `ladeKontaktsperren` besitzt (im API-Modus immer).
3. Darin eingebettet `PausierteVorschlaege` (aus ListenFragen-*.js) – pausierte Vorschläge wegen Kontaktsperre.

Alle Mocks (`listen-fragen-mock`) werden nur im Demo-Modus geladen (siehe „Mock-Mechanik“ in Abschnitt 3); die Produktion lief gegen die echte API.

#### 1. Korrekturliste (Import-Befunde)

**Zweck:** Zeigt die Zeilen einer Quellliste, die beim Import **nicht** übernommen wurden, mit Feld, Meldung und gefundenem Wert, damit der Betrieb sie in der Quelle (SharePoint-Excel) korrigiert und den Import erneut startet.

**Layout (Desktop und Mobil identisch, max-w-5xl, mobil nur ohne Seitennavigation):**
- Kopfzeile: H2 „Korrekturliste“ + Projektsuffix („· <Projekt>“, generische Projekt-Badge-Komponente) + rechtsbündiges Status-Badge.
- Optional Rotes Banner „Datei abgelehnt: <meldung>“.
- Meta-Zeile: „Import <snapshotRef> · Quelle: <SharePoint-Snapshot | Upload (manueller Fallback)> · gestartet <TT.MM.JJJJ, HH:MM Uhr> · <gültig> von <gesamt> Zeilen gültig · <n> Fehler“ (Singular „1 Fehler“).
- Lauf-Auswahl (Select „Import-Lauf“) – **nur wenn mehr als 1 Lauf existiert**; Option-Text „<dateiname> · <Startzeit>[ · <n> zur Korrektur]“. Default = jüngster Lauf.
- Verweis „Neue Liste importieren → Import“ (Link-Button springt auf Route `import`).
- Hinweise/Zustände (s. u.), Tabelle, „Mehr“-Leiste.

**Tabelle** (Spalten): `Zeile` (Excel-Zeilennummer, tabular) · `Feld` (deutsches Label, sonst Rohname in Monospace) · `Meldung` (Servertext) · `gefundener Wert` (Monospace; fehlt der Wert → „—“ mit Tooltip: bei Code `missing_mandatory`/`missing_column` „Die Zelle ist leer — genau das ist der Befund.“, sonst „Rohwert wurde bei diesem Lauf nicht erfasst.“).
- Sortierung fest: Zeile aufsteigend, dann Feldname alphabetisch. Kein Filter, keine Suche, kein Export.
- Paginierung clientseitig: 200 Befunde je Schritt (`BEFUNDE_JE_SCHRITT = 200`); darunter „<x> von <n> Befunden angezeigt“ + Button „Weitere <min(rest,200)> anzeigen“.

**Feld-Labels** (Feldschlüssel → Anzeige): `street` Straße, `postal_code` PLZ, `city` Ort, `we`/`we_count` Wohneinheiten, `contact_name`/`contact_display_name` Ansprechpartner, `contact_channel` Kontaktweg, `contact_address` „Kontaktadresse (E-Mail/Telefon)“, `contact_phone` Telefon, `appointment_window_start/_end` Terminfenster von/bis, `appointment_window` „Terminfenster (von/bis)“, `status` Status, `address` Objektadresse, `snapshot` Datei. Normalisierung: Kleinschreibung, Trim, Aliase ohne Unterstrich (`postalcode`, `wecount`, `contactname` …).

**Befund-Codes** (in Dumps gesehen bzw. im Code behandelt): `missing_mandatory` („Pflichtfeld fehlt.“), `duplicate` („Doppelte Objektadresse (Zeile N).“ – die **erste** Zeile gewinnt, die spätere wird verworfen), `missing_column` (ganze Spalte fehlt; zählt nicht als fehlerhafte Zeile). Ein Befund mit `row = 0` und `field = "snapshot"` ist ein **Datei-Befund** → Banner „Datei abgelehnt: …“; andere Befunde mit `row = 0` werden verworfen.
- Pflichtfelder des Imports: Straße, PLZ, Ort, Wohneinheiten, Ansprechpartner, Kontaktweg, E-Mail (contact_address). Optional: Telefon, Terminfenster von/bis.

**Zahlen-Logik:** `gültig = row_count`; `gesamt = row_count + Anzahl verschiedener Zeilen mit Befund (ohne missing_column)`; `Fehler = Anzahl Befunde`. Beispiel Archiv: 3 340 Zeilen, 3 217 gültig, 123 Befunde (122 `missing_mandatory`: 95× Ansprechpartner, 27× Kontaktweg; 1 `duplicate`).

**Zustände:**
| Zustand | Anzeige |
|---|---|
| Status `running` | Badge „Läuft“ (bernstein) + Info „Import läuft noch — die Liste ist unvollständig.“ |
| `completed` | Badge „Abgeschlossen“ (grün); ohne Befunde → Leerzustand (Clipboard-Icon) „Keine Korrekturen nötig.“ |
| `failed` mit Datei-Befund | Badge „Fehlgeschlagen“ (rose) + „Datei abgelehnt: <meldung>“ |
| `failed` ohne Befund | „Der Import ist abgebrochen, und die Prüfung der Liste hat keinen Grund genannt. Bitte melden Sie dem Support den Namen der Liste (<snapshotRef>) und die Uhrzeit.“ |
| Befunde > 0 | Hinweis „Diese Zeilen sind nicht importiert worden. Korrigieren Sie die Werte in der Objektliste[ im SharePoint] und starten Sie den Import erneut.“ |
| Noch kein Lauf | Fehler `nicht_gefunden` „Noch kein Import-Lauf vorhanden.“ (generische Lade-Fehlerkomponente) |
| 401 | Redirect auf Anmeldung (`onNichtAngemeldet`) |

**Aktionen → API:**
- Laden der Laufliste: `GET /api/v1/imports` → `items[]` (`id, snapshot_ref, dateiname, source (upload|sharepoint|m365), herkunft, status, row_count, uebernommen, zur_korrektur, gelesen, started_at, finished_at, fehler_gesamt, fehler_vorschau[], projekt_id, quelle_blatt, zusammenfassung{…}`), `next_cursor`. Client cacht mit `hoechstalter`.
- Laden eines Laufs: `GET /api/v1/imports/{id}?fehler_offset=0&fehler_limit=1000`; solange `validation_errors.length < fehler_gesamt`, werden weitere Seiten à 1 000 nachgeladen (bricht ab, wenn eine Seite leer kommt). Ohne gewählte ID: jüngster Lauf (sortiert nach `started_at` desc) aus `/api/v1/imports` (mit Projektfilter-Parameter).
- Response-Felder: `id, snapshot_ref, status, source, started_at, finished_at, row_count, fehler_gesamt, validation_errors[{row, field, code, message, value?}], projekt_id, quelle_blatt, zusammenfassung`.

#### 2. Gesperrte Objekte (Kontaktsperren)

**Zweck:** Übersicht aller Objekte, die keine Mail bekommen (Kontaktsperre), gruppiert nach Projekt × Sperrgrund, mit Aufheben-Aktionen. Erklärtext fest: „Gesperrt hat der Import nach den Freigabe-Spalten des Netzbetreibers. Der Grund steht so da, wie ihn die Liste schreibt. Entwurf und Versand lassen diese Objekte aus.“

**Elemente:**
- H3 „Gesperrte Objekte“ + Zähler „<n> Objekte bekommen keine Mail“ („1 Objekt bekommt keine Mail“).
- Fehler-/Erfolgs-/Konflikt-Meldungen (Konflikt: Warnung mit Button „Neu laden“).
- Eingebettet: **Pausierte Vorschläge** (s. 3).
- Block „Stornierte Vorschläge“ (nur wenn `zurueckholbar + ausgelassen_gesamt > 0`): Text „<n> Vorschläge hat eine Kontaktsperre storniert, die nicht mehr steht. Zurückgeholt gelten sie wieder mit Termin und Link. <Erinnerungssatz>“ bzw. „Kein Vorschlag, den eine Kontaktsperre storniert hat, lässt sich zurückholen.“; „Storniert bleiben <n>: <satz> (<anzahl>); …“; Button „Vorschläge zurückholen“.
- Ohne Verwaltungsrecht (`darfVerwalten=false`): Hinweistext (Rechte-Hinweis), alle Aufheben-Buttons disabled mit Tooltip.
- Ladezustand „Die Sperren werden geladen …“; leer: Schild-Icon „Kein Objekt ist gesperrt.“
- **Filter-Chips** (role=group „Nach Sperrgrund filtern“): „Alle“ + je Sperrgrund mit Zähler > 0 (Label + Zahl), aria-pressed; zusätzlich neutrales Badge „Vorher prüfen, ob die Gestattung vorliegt: <n>“ (Tooltip „Anschreiben erlaubt, vorher die Gestattung prüfen“), wenn Hinweise `gestattung_pruefen` existieren. Filter wird serverseitig angewendet (`kontakt_sperre=`).
- **Gruppentabelle** Spalten: Projekt („Ohne Projekt“ falls leer) · Sperrgrund (+ Badge „aus Zeilenfarbe“) · Objekte (rechtsbündig) · Aktion: „Alle mit diesem Grund aufheben“ bzw. „Alle aus der Zeilenfarbe aufheben“ (nur wenn Projekt-ID vorhanden). Zeilenfarbe- und Spalten-Sperren sind getrennte Gruppen.
- **Objekttabelle** Spalten: Objekt (Adresse; darunter „<Projekt> · <Blatt>“) · Sperre und Grund (Badge Sperrgrund bernstein, Badge „aus Zeilenfarbe“, Badge Hinweis, Freitext-Grund aus der Liste, z. B. „ne4_abnahme: Ja“, „gebaut: 3“, „installationsdatum: <Datum>“, „Farbe Orange: ausgekundet“ oder manueller Grund) · Aktion „Sperre aufheben“.
- Kürzung: Server liefert max. 500 Objekte (`gekuerzt=true`) → „Gezeigt werden die ersten <n> von <gesamt>. Filtern Sie nach Sperrgrund oder wählen Sie ein Projekt.“ (Archiv: 500 von 1 769).

**Bestätigungsdialoge** (alle mit Abbrechen):
| Aktion | Titel | Knopf | Satz (sinngemäß) |
|---|---|---|---|
| Objekt | „Sperre aufheben?“ | „Sperre aufheben“ | „<Adresse> bekommt danach Mails wie jedes andere Objekt.“ + Ursache: bei Farbsperre „Die Sperre kam aus der Zeilenfarbe in der Liste. Bleibt die Farbe gleich, sperrt der nächste Import nicht wieder; färbt die Liste die Zeile neu ein, sperrt er wieder.“; bei `von_hand` „Ein Mitarbeiter hatte sie von Hand gestoppt.“; sonst „Der Netzbetreiber hatte „<Grund>“ vermerkt.“ + Satz zu pausierten Vorschlägen (aus `/kontaktsperren/pausiert?objekt_id=`) |
| Gruppe | „Alle Sperren mit diesem Grund aufheben?“ / „Alle Sperren aus der Zeilenfarbe aufheben?“ | „Alle aufheben“ | „<n> Objekte in <Projekt> bekommen danach Mails.“ + Ursache + Pausiert-Satz (`?projekt_id&kontakt_sperre&aus_farbe`) |
| Vorschläge | „Stornierte Vorschläge zurückholen?“ | „Zurückholen“ | „<n> Vorschläge kommen mit demselben Termin und demselben Link zurück. Die Eigentümer sagen über den Link aus ihrer Mail zu.“ + Erinnerungssatz |

Erinnerungssatz-Bausteine: fällige Erinnerung → „Bei … ist die nächste Erinnerung schon fällig und geht gleich hinaus, sonst sofort keine Mail.“, sonst „Sofort geht keine Mail hinaus.“; laufend → „Bei … läuft die Terminplan-Leiter weiter: Dort kommt die nächste Erinnerung zum geplanten Zeitpunkt.“; zu Ende → „Bei … kommt keine Erinnerung mehr.“
Der Bestätigen-Knopf bleibt im Ladezustand, bis der Pausiert-Satz geladen ist. Fehler beim Laden: „Die Zahlen zu pausierten Vorschlägen ließen sich nicht laden.“

**Erfolgsmeldungen:** „Sperre für <Adresse> aufgehoben.“ · „<n> Sperren „<Grund>“[ aus der Zeilenfarbe] in <Projekt> aufgehoben.“ · „<n> Vorschläge zurückgeholt. <Erinnerungssatz>[ <k> bleiben storniert; diese Termine bucht ein Mensch, etwa im Klärfall.]“.
**Konflikt** (`veraltet`/409): Dialog schließt; bei Vorschlägen Warnung mit Servertext + „Neu laden“.
**Idempotenz:** jede Mutation sendet einen `Idempotency-Key` (UUID, bei Wiederholung derselbe) und `expected_version` (Objekt: `objekt.version`; Gruppe/Vorschläge: konstant `1`).

**Aktionen → API:**
- `GET /api/v1/kontaktsperren[?projekt_id=…][&kontakt_sperre=…]` (Projektfilter des Headers wird angehängt) → `gesamt, gekuerzt, zaehler{sperre:n}, hinweise{hinweis:n}, gruppen[{projekt_id, projekt_name, kontakt_sperre, aus_farbe, anzahl}], items[{id, version, street, postal_code, city, projekt_id, projekt_name, kontakt_sperre, kontakt_sperre_grund, kontakt_hinweis, quelle_blatt, aus_farbe, lage{code,text,warum,seit,durch,von}}]`.
- `GET /api/v1/kontaktsperren/vorschlaege` → `zurueckholbar, objekte, nach_art{}, ausgelassen[{grund, satz, anzahl}], ausgelassen_gesamt, erinnerung_faellig, erinnerung_laeuft, erinnerung_zu_ende, projekt_id`.
- `POST /api/v1/kontaktsperren/vorschlaege/zurueckholen` `{expected_version, projekt_id|"alle"}` → gleiche Struktur.
- `POST /api/v1/objekte/{id}/sperre-aufheben` `{expected_version}` → `{id, version, kontakt_sperre_aufgehoben}`.
- `POST /api/v1/projekte/{id}/sperren-aufheben` `{expected_version, kontakt_sperre, aus_farbe?}` → `{projekt_id, kontakt_sperre, aufgehoben}`.

#### 3. Pausierte Vorschläge (eingebettet)

**Zweck:** Vorschläge (Terminangebote mit Link), deren Objekt nachträglich gesperrt wurde, werden nicht storniert, sondern **pausiert**: Kapazität bleibt reserviert, der Buchungslink zeigt „zurzeit nicht buchbar“. Nach `frist_tage` (Default 14) Pause, kurz vor dem Termin oder wenn sie nicht wieder gelten können, werden sie zur **Aufgabe**.

**Elemente:** Satz „<n> offene Vorschläge pausieren in diesem Projekt|in allen Projekten. Die Kapazität bleibt reserviert, und der Link sagt „zurzeit nicht buchbar“.“ + Server-Satz „Mit dem Aufheben der Sperren: …“. Bei Aufgaben: „<n> Vorschläge warten auf Ihre Entscheidung, nach <frist> Tagen Pause, kurz vor dem Termin oder weil sie nicht wieder gelten können; je Vorschlag steht unten, warum. Von selbst läuft nichts ab: Sie entscheiden, ob die Kapazität frei wird.“; Liste je Vorschlag „<Adresse>, Termin <Datum Uhrzeit>. <satz>“ mit Buttons „Wieder gelten lassen“ (nur wenn `kann_wieder_gelten`) und „Freigeben“; Sammel-Button „Kapazität aller freigeben“ (disabled ohne `aufgaben_stand`). Panel unsichtbar, wenn `pausiert = 0`.
**Dialog** „Kapazität freigeben?“ / Knopf „Kapazität freigeben“: „… wird storniert und der Termin frei. Der Link gilt danach nicht mehr, und die Erinnerungen enden. Fällt die Sperre, lässt er sich zurückholen, solange der Termin noch frei ist. Es geht keine Mail hinaus.“
**Meldungen:** „Die Kapazität von <n> Vorschlägen ist frei.“, „Es wartet kein ausgewählter Vorschlag mehr auf Freigabe.“, „Der Vorschlag für <Adresse> gilt wieder. Es geht keine Mail hinaus, und seine Erinnerungen bleiben beendet.“, Konflikt: „Die Aufgaben haben sich geändert. Bitte prüfen Sie die neue Rückfrage.“ (optimistische Sperre über `aufgaben_stand`-Hash).
**API:** `GET /api/v1/kontaktsperren/pausiert[?objekt_id|projekt_id|kontakt_sperre|aus_farbe]` → `projekt_id, pausiert, objekte, nach_art, aufgaben, aufgaben_stand, aufgaben_objekte, frist_tage, aeltester_am, aufgaben_liste[{buchung_id, adresse, termin, satz, kann_wieder_gelten}], fortsetzung{zurueck, nicht_zurueck, gruende[{grund,satz,anzahl}], erinnerungen_laufen, erinnerungen_faellig, erinnerungen_nicht, erkundung_zurueck, groesse_angepasst, satz}`; `POST /api/v1/kontaktsperren/pausiert/freigeben` `{projekt_id|"alle", buchung_id | aufgaben_stand}` → `{freigegeben}`; `POST /api/v1/kontaktsperren/pausiert/fortsetzen` `{buchung_id}`.

**Regeln (Sperrgründe, Enum `kontakt_sperre`):** `kickoff_ausstehend` „Baukickoff ausstehend“, `nur_objektbetreuer` „Nur über den Objektbetreuer“, `nur_ueber_cm` „Nur über das Customer Management“, `investorenbestand` „Investorenbestand“, `storniert` „Storniert“, `kein_ausbau` „Kein Ausbau geplant“, `bereits_bearbeitet` „Laut Liste schon bearbeitet“, `von_hand` „Von Hand gestoppt“, `unbekannt` „Unklare Freigabe“ (jeder unbekannte Serverwert wird auf `unbekannt` gemappt). Hinweis-Enum `kontakt_hinweis`: `gestattung_pruefen` („Vorher prüfen, ob die Gestattung vorliegt“ – anschreiben erlaubt). Gesperrte Objekte erscheinen im Tagesreport als „Nächster Schritt = Gesperrt: <Label>“.

**Mobil:** identischer Inhalt, einspaltig; Tabellen horizontal scrollbar (`overflow-x-auto`); keine Seitennavigation.

---

---

### Tagesreport (desktop_15, mobil_15)

**Zweck:** Tägliche Statusübersicht (Installation + Erkundung) für den Auftraggeber/Betrieb, als Bildschirmansicht und als versionierte Excel-Datei. Wird automatisch täglich um **05:00 Uhr Ortszeit** (04:00Z) erzeugt (Archiv: jeden Tag 02.10.–07.12.2026, Version 1), manuell neu erzeugbar (Version +1; z. B. 27.10.2026 Version 12).

**Layout:**
- Kopf: H2 „Tagesreport TT.MM.JJJJ“ + Projektsuffix; darunter „Stand HH:MM Uhr“ und Button „Excel vom TT.MM., HH:MM“ (Download-Icon); rechts Primärbutton „Tagesreport jetzt erzeugen“ (disabled, bis der erste Ladevorgang durch ist oder während Erzeugung).
- Veraltet-Warnung, wenn `generated_at` > 60 min alt (minütlich neu geprüft): „Stand von HH:MM Uhr — mit „Tagesreport jetzt erzeugen“ aktualisieren.“
- **„Braucht dich“** (Warnbox, Liste der `braucht_dich[].satz`; hat ein Eintrag `ziel`, folgt Link „Experte › Import › <ziel>“ auf `#import`). Archiv: immer „N Objekte am Limit beim Erneuern (Lauf vom <Datum> um <Uhrzeit> Uhr)“ (bei Projektfilter mit Suffix „(alle Projekte)“).
- **„Heute automatisch erledigt (<n>)“** (aufklappbares `details`, Liste `hinweise[]`). Beobachtete Satzmuster: „Automatisch erneuert: N Erkundung, N Installation.“; „Liste <Datei>: N Objekte übernommen (N erkundet, N installiert, N bestätigte Termine zu prüfen, N Vorschläge zurückgezogen)“; „Import „<Blatt>“: N neue Objekte gesperrt angelegt, N Vorschläge storniert.“; „Antwort auf eine Frage zu „<Datei>“: N bestehende Objekte neu gesperrt, N Vorschläge storniert.“; Kennzahlen „Straßen je Erkunder-Tag: …“, „Auslastung am Vortag: keine Datengrundlage für N von N Tourtagen“, „Zusage binnen sechs Tagen: …“, „Mails je Zusage: 2,6 (26/10)“ (bzw. „keine Datengrundlage“).
- **Erkundung-Kennzahlen** (nur wenn Schalter `erkundung_aktiv`): H3 „Erkundung“, Kacheln Angeschrieben · Zugesagt · Erkundet · Ohne Zugang · Ergebnisse fehlen (letztere nur, wenn Feld geliefert). Fehlt die Zusammenfassung: „In diesem Report-Stand steht für diese Auswahl keine Erkundung. Reports von vor dieser Funktion enthalten sie noch nicht.“
- **Status-Zähler Installation**: Badge „erzeugt <Datum, Uhrzeit>“ (Tooltip „Version N“), dann 11 Kacheln in fester Reihenfolge: Neu, In Terminierung, Erinnerung 1, Erinnerung 2, Terminiert, Eskaliert, Kontakt ungültig, Abgelehnt, Storniert, Zugang gescheitert, Erledigt (Status-Badges mit Farbcodierung: neu sky, in_terminierung blue, erinnerung_1 amber, erinnerung_2 orange, terminiert emerald, eskaliert rose, kontakt_ungueltig violet, abgelehnt stone, storniert zinc, zugang_gescheitert red, erledigt green).
- **Tabelle „Termine“** (Installations-Termine; nur Items mit `starts_at`+`ends_at` und gültigem Status): Objekt („<Adresse> (N WE)“) · Termin (Datum) · Zeitfenster (von–bis) · Terminstatus (Bestätigt / Vorgeschlagen / Abgelaufen) · Trupp (Trupp-Tag) · Status (Badge) · Nächster Schritt (Text; bei Kontaktsperre Sperr-Badge, Text unterdrückt, wenn er nur „Gesperrt: …“ wiederholt) · Klärfall · Letzte Aktivität. Leer: „Keine Termine im Report.“ (Archiv: immer leer – es gab keine Montagetermine.)
- **Tabelle „Erkundungen“** (nur bei `erkundung_aktiv`): Untertitel „Grund und Notiz stehen in der Excel und in der Objektansicht.“ (ohne Objektansicht-Recht: „… in der Excel.“). Spalten: Objekt (Link öffnet Objektansicht, Tab `erkundung`, falls verfügbar) · Erkundungsstatus (Servertext, z. B. „erkundet“, „terminiert“, „in Terminierung“, „in Terminierung, Runde 1“, „in Terminierung, Vorschlag pausiert“, „erkundet, Vorschlag pausiert“, „offen“) · Erkundungstermin · Erkunder · WE bestätigt · Aufwand (Personenstunden, max. 1 Nachkommastelle) · Zugang (ja/nein/leer). Paging serverseitig 200 je Seite: „200 von 672 Objekten. Alle stehen in der Excel.“ + „Weitere 200 anzeigen“. Fehler: „Die Erkundung konnte nicht geladen werden. Der übrige Report ist davon nicht betroffen.“
- Kein Report für den Tag: Leerzustand (Kalender-X-Icon) „Für diesen Tag wurde noch kein Tagesreport erzeugt.“

**Aktionen → API:**
- `GET /api/v1/tagesreport?umfang=termine[&date=YYYY-MM-DD][&projekt_id=…]` → `date, generated_at, version, counts{11 Status}, items[{objekt_id, address_label, we_count, starts_at, ends_at, trupp_tag, status, termin_status, naechster_schritt, klaerfall, letzte_aktivitaet, kontakt_sperre}], braucht_dich[{satz, ziel?}], hinweise[]`. 404 → Leerzustand.
- `GET /api/v1/tagesreport?umfang=erkundung&date=…&version=N&limit=200&offset=K[&projekt_id]` → `date, generated_at, version, zusammenfassung{angeschrieben, zugesagt, erkundet, ohne_zugang, erkundungsergebnisse_fehlen}, gesamt, items[{objekt_id, address_label, we_count, status, status_text, ergebnis, termin_beginn, erkunder, we_bestaetigt, aufwand_personenstunden, zugang}]`. Seiten werden nur angehängt, wenn Datum/Version/Projekt noch gleich sind.
- `POST /api/v1/tagesreport/generate[?date=…]` Body `{expected_version}` mit Idempotency-Key; `expected_version` = aktuelle Version + 1 (bzw. 1). 409 `veraltet` → „Ein anderer Operator hat den Report gerade erzeugt. Der aktuelle Stand wurde neu geladen.“
- `GET /api/v1/tagesreport/xlsx?date=…&version=N[&projekt_id]` → Datei `tagesreport-<datum>.xlsx` (Name aus Content-Disposition). Fehler: „Für diesen Tag gibt es keine Excel.“ / „Excel konnte nicht geladen werden.“ **Seiteneffekt:** schreibt Protokoll-Event `tagesreport_download`.

**Excel-Aufbau (`/tagesreport/xlsx`):**
- Blatt **„Tagesreport“**: Zeile 1 „Version | N | Report-Datum | YYYY-MM-DD“; Zeile 2 Kopf mit Autofilter, Fenster ab A3 fixiert; Spalten: `ID` (Objekt-UUID) · `Straße` · `PLZ` · `Ort` · `WE` · `Kontakt` („<Name> · <E-Mail>“) · `Status` (Label) · `Termin` · `Zeitfenster` · `Terminstatus` · `Trupp` · `Nächster Schritt` · `Klärfall` · `Letzte Aktivität` (Datum) · `Telefon`. Enthält **alle** Objekte (Archiv 07.12.: 9 157 Zeilen), nicht nur Termine. Danach Leerzeile, Block „Braucht dich“ (Sätze) und „Heute automatisch erledigt“ (Hinweise).
- „Nächster Schritt“-Werte (Archiv): „Anschreiben“, „Gesperrt: <Sperrgrund-Label>“, „Klärfall prüfen“, „Kontakt klären“, „Nichts zu tun“.
- Blatt **„Erkundung“** (ab Einführung der Erkundung): Zeile 1 Version/Datum; Zeile 2–3 Kennzahlen (Angeschrieben, Zugesagt, Erkundet, Ohne Zugang, Ergebnisse fehlen); Zeile 5 Kopf (Autofilter, Fixierung A6): `ID, Straße, PLZ, Ort, WE, Erkundungsstatus, Erkundungstermin, Erkunder, WE bestätigt, Aufwand (Personenstunden), Zugang, Grund (kein Zugang), Notiz`.

**Regeln:** Projektfilter aus dem Header (`projekt_id`) gilt für Bildschirm und Excel; „alle“ = alle Projekte. Report-Datum ist immer „heute“ (der Screen übergibt kein Datum). Die Erkundungs-Kennzahlen zählen „Erkundet“ inklusive „laut Liste“ erkundeter Objekte (deshalb Erkundet > Zugesagt möglich: 2 287 vs. 362).

**Mobil:** gleiche Inhalte, Tabellen horizontal scrollend, Texte identisch.

---

---

### Protokoll (desktop_16, mobil_16)

**Zweck:** Revisionsjournal aller fachlichen Ereignisse (Audit-Events) – wer/was/wann/an welchem Objekt.

**Layout:** H2 „Protokoll“ + Zähler „<n> Einträge“; Filterleiste mit zwei Selects: **Person** („Alle“ + `personen[]` vom Server: Mitarbeiterkonten und der Bot „TLI Terminierung (Bot)“) und **Art** („Alle“ + feste Liste von 73 Labels, alle bekannten Arten außer `outbox_dispatch`). Jede Filteränderung lädt neu. Liste (`ol`) je Eintrag: Zeit (TT.MM.JJJJ, HH:MM Uhr) · Akteur (Personenname, sonst Akteur-Label) · Art-Label[ · Detail-Zusammenfassung] · Objekt-/Kontext-Label (abgeschnitten, Tooltip). Kein Paging, keine Suche, kein Datumsfilter, kein Projektfilter, kein Export.
**Zustände:** leer „Mit dieser Auswahl steht nichts im Protokoll.“; ohne Server (Mock) „Das Protokoll steht nur mit dem Server zur Verfügung.“; Fehlerkomponente mit Neu laden/Erneut.
**API:** `GET /api/v1/protokoll[?person=<id>][&art=<art>]` → `eintraege[{id, zeit, art, akteur, person_id, person, objekt_id, objekt, vorher, nachher, details{}}], personen[{id,name}], next_cursor` (Server liefert 200 Einträge, neueste zuerst; `next_cursor` wird vom UI ignoriert).

**Akteur-Enum** (`akteur`): `operator` „Cockpit“ / „im Cockpit“, `kunde` „Eigentümer“, `system` „Automatisch“, `graph` „Postfach“, `agent` „Assistent“, `betrieb` „Betrieb“ (Wartungsskripte der Agentur). Unbekannte Werte → `system`. Im Datenbestand zusätzlich `erkunder` (99×) → wird fälschlich als „Automatisch“ gezeigt.

**Detail-Zusammenfassungen** (vom UI aus `details` gebildet): `import_lauf` „N Objekte · Farben unbekannt[, bestätigt] · N aus Farbe gesperrt · N Farbsperren aufgehoben · N Zeilen zum Teil gefüllt“; `kontakt_sperre_gesetzt` „<Sperrgrund> · N Vorschläge storniert · N pausiert · bestätigter Termin bleibt“; `kontakt_sperre_aufgehoben` „<Sperrgrund> · Zeilenfarbe entfernt | Farbe zählt als keine Füllung“; `kontakt_sperren_aufgehoben` „<Sperrgrund> · aus Zeilenfarbe · N Objekte“; `erkundung_laut_liste` Grund ohne Präfix; `zeilenfarben_bedeutung_gesetzt` „N Sperren aufgehoben · N Zeilenfarben entfernt“; `terminplan_freigegeben` „N Mails[ · eine Liste]“; `terminplan_gestoppt` „N Objekte · N Mails waren draußen“; `terminplan_dauerlauf_*` „höchstens N je Tag · N Tage“; `terminplan_nachschub_lauf` „N Vorschläge“ / „nicht gelaufen“; `terminplan_regel_geaendert` „Wegeplanung an → aus · Sendelimit X → Y“; `trupps_geaendert` „X → Y Trupps“; `buchung_umgebucht` „alt → neu · N Klärfälle erledigt (über den Link gebucht)“; `buchung_bestaetigt` Termin; `vorlage_*` Vorlagenart; `liste_frist_gesetzt` „bis <Datum>“/„ohne Frist“; `einstellungen_gespeichert` „mit Absender“; `anruf_meldung_*` „an N Konten“, „N Anrufe“, Fehlergrund (`kein_empfaenger_mehr`, `keine_faelle_mehr`, `empfaenger_nicht_erlaubt`, `probelauf`, `postfach_nicht_erreicht`, `abgelehnt`, `nicht_darstellbar`); `logo_*` links/rechts; `leiter_*`/`leitermail_*` Mailstufe (+ „Projekt <status>“); `assistent_aktion_ausgefuehrt` Aktionsart (`einstellung_setzen`, `klaerfall_vorschlag_uebernehmen`, `klaerfall_vorschlag_ablehnen`, `klaerfall_schliessen`, `vorlage_entwurf_speichern`, `playbook_entwurf_rechnen`, `playbook_freigeben`, `rueckmeldung_melden`, `vorlage_freigeben`, `bereich_oeffnen`, `automatik_schalten`, `frist_setzen`, `absender_setzen`, `liste_uebernehmen`, `liste_verwerfen`, `pdf_oeffnen`). `rueckmeldung` zeigt „Erledigt“/„Zugang gescheitert“ je nach `nachher`; alle `inbound_*` heißen „Antwort eingegangen“.

#### Protokoll-Ereignisarten im Datenbestand (`daten/merged/protokoll_alle.json`, 21 180 Einträge, 01.10.–07.12.2026, 105 Arten)

Spalte „UI-Label“: „—“ = Cockpit hat kein Label, zeigt den Rohschlüssel und bietet ihn im Art-Filter nicht an.

| art | Anzahl | Akteur(e) | UI-Label | Bedeutung (vorher → nachher; wichtige details) |
|---|---|---|---|---|
| m365_rueckschreiben | 7 985 | system | — | Zelle in Kunden-Excel geschrieben (→ `geschrieben`; datei, blatt, zelle, spalte, vorher/nachher-Wert, zeilenfarbe, auftrag, web_url) |
| erkundung_laut_liste | 3 281 | operator, betrieb | Erkundung laut Liste | Objekt gilt als erkundet, weil Liste es sagt (offen → erkundet; grund z. B. „NE4b_Begehung“, „Farbe Gelb …“; quelle import/auftraggebersystem) |
| outbox_dispatch | 1 745 | system | Mail (nicht filterbar) | Mailversand über Graph (draft_created → send_submitted / failed / superseded; operation = Mailstufe, reason, attempt) |
| kontakt_sperre_aufgehoben | 1 460 | operator, betrieb | Kontaktsperre aufgehoben | Sperre eines Objekts weg (→ frei; aus_farbe, grund legende_geaendert/zeilenfarbe_entfernt/farbe_keine_fuellung) |
| erkundung_laut_liste_zurueck | 1 230 | betrieb, operator | Erkundung wieder offen | „laut Liste erkundet“ zurückgenommen (erkundet → offen; grund legende_geaendert/farbsperre_aufgehoben) |
| listenabgleich | 1 023 | system | — | Abgleich Objekt ↔ Listenzeile (satz „Listenabgleich für Objekt … Zeilenfarbe auf #… übernommen. Erkundung erkundet.“; abschluss, termine, vorschlaege, pausiert) |
| kontakt_sperre_gesetzt | 912 | operator, betrieb | Kontaktsperre gesetzt | Sperre gesetzt (frei → bereits_bearbeitet/von_hand; quelle import/von_hand/listen_frage/auftraggebersystem; vorschlaege_storniert/pausiert, links_entwertet) |
| erkundung_angefragt | 881 | operator, system | — | Erkundungs-Vorschlag verschickt (offen → in_terminierung; runde, einzeln, wegeplanung gebiet/frei/strasse, link_gueltig_bis, slot) |
| erkundung_terminiert | 380 | kunde, graph, operator | — | Erkundungstermin gebucht (in_terminierung → terminiert) |
| buchung_bestaetigt | 380 | kunde, graph, operator | Termin bestätigt | Buchung bestätigt (Begleitevent zu erkundung_terminiert; termin, slot) |
| inbound_reply_sammel | 175 | graph | Antwort eingegangen | Antwort auf Sammelmail (mehrere Objekte eines Kontakts) |
| liste_treffer_eingetragen | 124 | system | — | Listentreffer in Excel eingetragen (z. B. „NE4_Abnahme auf Ja“) |
| liste_treffer_beauftragt | 124 | system | — | Rückschreibauftrag für Listentreffer angelegt |
| extern_feld_gesetzt | 124 | betrieb | — | externes Feld (`ne4_abnahme`/`ne4_begehung`) aus Auftraggebersystem gesetzt |
| anrufliste_kein_mailkontakt | 107 | operator | — | Objekt ohne Mailkontakt auf die Anrufliste |
| inbound_bounce | 99 | betrieb, graph | Antwort eingegangen | Unzustellbarkeit (teils neu → kontakt_ungueltig) |
| inbound_reply | 96 | graph | Antwort eingegangen | Antwortmail eingegangen (teils → eskaliert) |
| klaerfall_freigegeben | 96 | operator | Klärfall freigegeben | Klärfall-Vorschlag freigegeben (open → resolved) |
| erkundung_vorschlag_zurueckgeholt | 94 | betrieb | — | stornierter Erkundungsvorschlag per Skript zurückgeholt (Farbsperre Türkis …) |
| erkundung_erfasst | 91 | erkunder, operator | — | Erkundungsergebnis per Tageslink erfasst (→ erkundet; leitungsweg, geschosse, we_bestaetigt, eigentuemer_art, aufwand + Vorschlag/Quelle) |
| aktuelles_projekt_gewechselt | 79 | operator | — | Nutzer hat aktuelles Projekt gewechselt (vorher/nachher = Projekt-IDs) |
| lifecycle_purge | 58 | betrieb | Alte Daten gelöscht | nächtliche Aufbewahrungs-Löschung (counts je Tabelle, u. a. sessions, tokens, m365_anmeldungen; Tabelle `audit_events` ist einbezogen) |
| inbound_bounce_sammel | 58 | betrieb, graph | Antwort eingegangen | Bounce zu Sammelmail |
| klaerfaelle_nachgezogen | 49 | betrieb | Klärfälle nachgezogen | Klärfälle nachträglich verknüpft (doppelfall / antworten_angehaengt) |
| buchung_umgebucht | 44 | kunde | Termin umgebucht | Eigentümer hat über Link umgebucht (termin_alt → termin) |
| agent_freigabe_freigegeben | 30 | operator | Freigabe des Assistenten erteilt | Assistenten-Vorschlag freigegeben (offen → freigegeben) |
| vorschlaege_erneuert_lauf | 21 | system | — | nächtlicher Lauf „Vorschläge erneuern“ (satz „Automatisch erneuert: N Erkundung, N Installation; N Objekte am Limit (Mensch dran).“) |
| umbau_schalter | 21 | betrieb | — | Feature-Schalter umgelegt (hinweis_spalte, listenabgleich, m365_assistent, erkunder_abendmail) |
| einstellungen_gespeichert | 20 | operator, betrieb | Einstellungen gespeichert | Einstellungen-Version +1 (schluessel, wert_alt/neu, absender_geaendert) |
| import_alarm | 20 | system, operator | Großer Import gemeldet | großer Effekt eines Imports/Abgleichs wartet auf Freigabe (→ wartet/gemeldet; satz „Listenabgleich wartet auf Freigabe für N Objekte.“) |
| anruf_meldung_gesendet | 16 | system | Anruf-Meldung gesendet | Sammelmail Anrufliste an Mitarbeiter |
| projekt_angelegt | 16 | operator | — | Projekt angelegt (→ aktiv; name, gebiet, quelle arbeitsbuch) |
| assistent_aktion_ausgefuehrt | 16 | operator | Assistent-Aktion ausgeführt | Chat-Aktion ausgeführt (art s. o.) |
| vorlage_gespeichert | 14 | operator, betrieb | Vorlage gespeichert | Mailvorlage gespeichert (Status entwurf/freigegeben) |
| vorlage_freigegeben | 14 | operator | Vorlage freigegeben | Vorlage freigegeben (entwurf → freigegeben) |
| projekt_geordnet | 13 | betrieb | — | Projekt einem Hauptprojekt zugeordnet (ohne_hauptprojekt → Haupt-ID) |
| import_lauf | 13 | operator | Liste importiert | Import-Lauf abgeschlossen (angenommen, aktualisiert, fehler, Farbenstand, folgen …) |
| m365_datei_geaendert | 13 | operator | — | Rolle einer M365-Datei geändert (unbestimmt ↔ ignorieren) |
| erkunder_termine_neu_gerechnet | 11 | operator | — | Erkunder-Slots neu gerechnet (tage, slots, slots_entfernt) |
| chat_regel_entscheidung | 11 | operator | Regel entschieden | Regelvorschlag des Assistenten entschieden (vorgeschlagen → freigegeben/verworfen) |
| listen_frage_beantwortet | 11 | operator | Frage zu einer Liste beantwortet | Listen-Frage beantwortet (art widerspruch/spalten/farbe; antwort liste_gilt/spalten/zuruecknehmen/design) |
| proposal_reject | 11 | operator | Vorschlag verworfen | Klärfall-Vorschlag verworfen |
| erkundung_kein_zugang | 10 | erkunder, operator | — | Erkunder meldet „kein Zugang“ (terminiert → offen; grund) |
| inbound_kalender | 10 | graph | Antwort eingegangen | Kalenderantwort (Outlook-Einladung) eingegangen |
| erkundung_storniert | 10 | betrieb, kunde, operator | — | Erkundungsvorschlag/-termin storniert (→ offen) |
| buchung_storniert | 10 | betrieb, kunde, operator | Termin storniert | Buchung storniert |
| kapazitaet_erzeugt | 10 | operator, betrieb | Termine erzeugt | Slots erzeugt (von, bis, termine_neu, termine_abgeschaltet) |
| tag_ausfall_vorgemerkt | 9 | betrieb | — | Ausfall eines Tages vorgemerkt (proposed → ersatz_ausstehend; per Skript) |
| tour_rueckruf | 8 | kunde | — | Eigentümer wünscht Rückruf (über Link) |
| kontakt_sperren_aufgehoben | 8 | operator | Kontaktsperren aufgehoben | Sammel-Aufhebung je Projekt/Grund (anzahl, aus_farbe) |
| inbound_kalender_bereits_bestaetigt | 7 | graph | Antwort eingegangen | Kalenderzusage zu bereits bestätigtem Termin |
| terminart_geaendert | 6 | operator, betrieb | — | Terminart-Parameter geändert (antwortfrist, stufen_abstand, link_gueltigkeit, termin_dauer_minuten) |
| kontakt_adresse_geaendert | 6 | operator | Mail-Adresse geändert | Mailadresse eines Kontakts geändert |
| terminplan_freigegeben | 5 | operator | Terminplan freigegeben | Terminplan-Entwurf freigegeben (angelegt Mails) |
| listenabgleich_freigegeben | 5 | operator | — | Listenabgleich-Stand freigegeben |
| listen_frage_geoeffnet | 5 | operator | Frage zu einer Liste | Listen-Frage eröffnet (art widerspruch) |
| spalten_legende_gesetzt | 5 | operator, betrieb | — | Bedeutung von Spalten (Legende) gesetzt |
| verbindung_gespeichert | 5 | operator | Microsoft 365 geändert | M365-Verbindung gespeichert (consent_erteilt) |
| terminplan_nachschub_lauf | 4 | system | Terminplan laufend fortgesetzt | Dauerlauf hat neue Vorschläge angelegt |
| erkunder_geaendert | 4 | operator | — | Erkunder-Stammdaten geändert |
| support_status | 4 | betrieb, operator | — | Supportmeldung Status (→ geloest) |
| m365_datei_registriert | 4 | operator | — | Excel-Datei angebunden (→ schreiben; blaetter, zugriff) |
| support_meldung | 4 | operator | — | Supportmeldung angelegt |
| klaerfall_abgelehnt | 4 | operator | Klärfall abgelehnt | Klärfall abgelehnt |
| operator_angelegt | 4 | system | — | Benutzerkonto angelegt (operator/admin) |
| inbound_kalender_zusage | 3 | graph | Antwort eingegangen | Kalenderzusage |
| einsatzfenster_angelegt | 3 | operator, betrieb | — | Einsatzfenster für Erkunder/Projekte angelegt |
| erkunder_deaktiviert / erkunder_aktiviert / erkunder_angelegt | 3 / 2 / 3 | operator | — | Erkunder-Lebenszyklus |
| m365_rueckschreiben_an | 3 | operator | — | Rückschreiben eingeschaltet (aus → an) |
| m365_eigene_spalten_angelegt / _abgelehnt | 3 / 1 | operator | — | eigene Cockpit-Spalten in Kunden-Excel angelegt/abgelehnt |
| support_rueckmeldung | 3 | betrieb, operator | — | Rückmeldung zu Supportfall |
| schalter_gespeichert | 3 | operator | KI und Automatik geändert | Schalter-Version +1 |
| logo_gespeichert / logo_entfernt | 3 / 1 | operator | Logo hochgeladen / entfernt | Logo links/rechts |
| ersatzvorschlag_nicht_angelegt | 2 | system | Ersatzvorschlag nicht angelegt | Ersatz nicht möglich (termin_tag_entfaellt) |
| terminplan_dauerlauf_freigegeben / _geaendert | 2 / 1 | operator | Laufend fortsetzen freigegeben / geändert | Dauerlauf (max_je_tag, horizont_tage) |
| listenabgleich_uebernommen | 2 | system | — | „Listenabgleich: N freigegebene Objekte übernommen, N wegen Änderung zurückgestellt. N Objekte weichen neu ab.“ |
| spalten_felder_gesetzt | 2 | operator | — | Spalten→Feld-Zuordnung gesetzt |
| agent_freigabe_abgelehnt | 2 | operator | Freigabe des Assistenten abgelehnt | — |
| zeilenfarben_bedeutung_gesetzt | 2 | operator | Bedeutung einer Zeilenfarbe gesetzt | Farblegende gesetzt (sperren_gesetzt/aufgehoben, zeilenfarben_entfernt) |
| installation_freigegeben | 2 | operator | — | Installation für Projekt freigegeben (umfang ganz, objekte, ohne_erkundung, strassen) |
| m365_konto_verbunden | 2 | operator | — | M365-Konto verbunden (scopes) |
| erkunder_abwesenheit_angelegt | 1 | operator | — | Abwesenheit angelegt |
| sammelantwort_eingegangen | 1 | system | — | Sammelantwort zu mehreren Läufen |
| sperrlistenkontakt_gesetzt | 1 | operator | — | Kontakt auf Sperrliste |
| interne_post_eingestellt | 1 | betrieb | — | interner Posteingang eingeschaltet |
| spalten_legende_zurueckgenommen | 1 | operator | — | Spaltenlegende zurückgenommen |
| support_antwort_mail_gesendet | 1 | system | — | Antwortmail Support |
| tageslink_ausgestellt | 1 | operator | — | Tageslink für Erkunder erzeugt |
| erkundung_eingeschaltet | 1 | operator | — | Schalter Erkundung an |
| tagesreport_download | 1 | operator | — | Tagesreport-Excel heruntergeladen |
| agent_regel_geaendert / agent_regel_deaktiviert | 1 / 1 | operator | — | eigene Assistenten-Regel versioniert/deaktiviert |
| trupps_geaendert | 1 | operator | Trupps geändert | Anzahl Trupps (tage_abgeschaltet, tage_mit_terminen) |
| terminplan_regel_geaendert | 1 | operator | Regel für den Terminplan geändert | Sendelimit/Wegeplanung |
| terminplan_vorschlaege_storniert | 1 | operator | Vorschläge eines gestoppten Terminplans storniert | — |
| terminplan_gestoppt | 1 | operator | Terminplan gestoppt | — |
| leiter_gestoppt | 1 | operator | Erinnerungen gestoppt | Erinnerungsleiter gestoppt (stufe) |
| objekt_abgelehnt | 1 | operator | Objekt abgelehnt | neu → abgelehnt |
| anruf_meldung_gespeichert | 1 | operator | Anruf-Meldung geändert | Empfängerliste |
| vorlage_widerrufen | 1 | operator | Freigabe zurückgenommen | freigegeben → entwurf |

**Labels ohne Vorkommen im Datenbestand (28):** `terminplan_dauerlauf_beendet`, `objekt_zurueck_auf_neu`, `vorgang_start`, `rueckmeldung`, `objekt_freigegeben`, `objekt_eskaliert`, `kontakt_ungueltig_markiert`, `klaerfall_mit_interner_mail_geschlossen`, `klaerfall_erledigt`, `klaerfall_zurueckgestellt`, `klaerfall_wieder_geoeffnet`, `proposal_accept`, `proposal_accept_bereits_bestaetigt`, `kapazitaetsregel_gespeichert`, `liste_frist_gesetzt`, `liste_verworfen`, `anruf_nachfass_eroeffnet`, `anruf_meldung_fehlgeschlagen`, `import_lauf_entfernt`, `agent_regel_wirkung`, `erkundung_wieder_noetig`, `vorschlag_fortgesetzt`, `vorschlag_nicht_fortgesetzt`, `pausierter_vorschlag_freigegeben`, `vorschlag_zurueckgeholt`, `leiter_beendet_kontakt_sperre`, `leitermail_nicht_gesendet_kontakt_sperre`, `leitermail_nicht_gesendet_projekt_ruht` (Bedeutung jeweils aus dem Label ableitbar; müssen im Neubau trotzdem erzeugt werden).

**Mobil:** identisch; Filter-Selects volle Breite (ab sm 14 rem).

---


## 3. Datenmodell / Enums

### Übergreifend (Korrekturliste, Tagesreport, Protokoll)

- **Objektstatus Installation** (`status`, feste Reihenfolge in Zählern): `neu`, `in_terminierung`, `erinnerung_1`, `erinnerung_2`, `terminiert`, `eskaliert`, `kontakt_ungueltig`, `abgelehnt`, `storniert`, `zugang_gescheitert`, `erledigt` (Labels: Neu, In Terminierung, Erinnerung 1, Erinnerung 2, Terminiert, Eskaliert, Kontakt ungültig, Abgelehnt, Storniert, Zugang gescheitert, Erledigt).
- **Erkundungsstatus** (aus Protokoll/Report): `offen` → `in_terminierung` → `terminiert` → `erkundet`; Rückwege `terminiert → offen` (kein Zugang, Storno), `erkundet → offen` (laut Liste zurückgenommen). Anzeige-Texte im Report: „offen“, „in Terminierung“, „in Terminierung, Runde 1“, „… Vorschlag pausiert“, „terminiert“, „erkundet“.
- **Terminstatus** (Report): `bestaetigt` Bestätigt, `vorgeschlagen` Vorgeschlagen, `abgelaufen` Abgelaufen.
- **Kontaktsperre** (`kontakt_sperre`): `kickoff_ausstehend`, `nur_objektbetreuer`, `nur_ueber_cm`, `investorenbestand`, `storniert`, `kein_ausbau`, `bereits_bearbeitet`, `von_hand`, `unbekannt` (Labels in Abschnitt 2, Korrekturliste). Zusatz `aus_farbe` (Sperre stammt aus Zeilenfarbe), `kontakt_sperre_grund` (Freitext aus der Liste), `kontakt_hinweis` (`gestattung_pruefen`).
- **Import-Lauf**: `status` `running|completed|failed`; `source` `upload|sharepoint|m365`; Befund `code` `missing_mandatory|missing_column|duplicate` (+ Datei-Befund `row=0, field=snapshot`).
- **Tagesreport**: Schlüssel (`date`, `version`); `version` wächst bei jedem manuellen „jetzt erzeugen“; automatische Erzeugung täglich (Version 1).
- **Protokoll-Eintrag**: `id, zeit, art, akteur (operator|kunde|system|graph|agent|betrieb|erkunder), person_id, person, objekt_id, objekt (Anzeige-Label), vorher, nachher, details (art-spezifisch)`; vollständige Art-Liste mit Bedeutung in Abschnitt 2 › Protokoll.

### Projekte
**Projekt (Listeneintrag `GET /api/v1/projekte` → `items[]`).**
| Feld | Typ | Bedeutung / Default im Client |
|---|---|---|
| `id` | UUID | |
| `name` | string ≤ 120, mandantenweit eindeutig | |
| `gebiet` | string | „“ |
| `status` | enum `aktiv`/`abgeschlossen`/`archiviert` | unbekannt → `aktiv` |
| `version` | int | Optimistic Locking, 1 |
| `haupt_id` | UUID \| null | Hauptprojekt |
| `objekte`, `gesperrt`, `ohne_email`, `terminiert` | int | 0 |
| `anschreibbar`, `erledigt`, `warten_auf_termin`, `termine_kommend`, `klaerfaelle_offen` | int \| null | null → „–“ |
| `sperren` | Map Grund → Anzahl | {} |
| `phasen.erkundung` | `offen`, `in_terminierung`, `terminiert`, `erkundet`, `nicht_noetig` | |
| `phasen.installation` | `gesperrt`, `offen`, `in_terminierung`, `terminiert`, `erledigt`, `nicht_freigegeben` | |
| `installation_freigegeben_am` | timestamp \| null | Abzeichen „Freigegeben“ |
| `ruht_seit` | timestamp \| null | |
| `created_at`, `updated_at` | timestamp | |
Listen-Hülle: `items`, `ohne_projekt` (int), `aktuelles_projekt_id` (UUID|null, benutzerbezogen), `erkunder_angelegt` (bool).

**Status-Enum und Übergänge.**
| von \ nach | aktiv | abgeschlossen | archiviert |
|---|---|---|---|
| aktiv | – | „Abschließen“ (Rückfrage) | „Archivieren“ (Rückfrage) |
| abgeschlossen | „Wieder aktiv“ (ohne Rückfrage) | – | „Archivieren“ (Rückfrage) |
| archiviert | „Wieder aktiv“ (ohne Rückfrage) | nicht direkt möglich | – |
„Ruht“ ⇔ Status ∈ {abgeschlossen, archiviert}. Neues Projekt startet `aktiv`, `version 1`.

**Kontaktsperre-Gründe (`kontakt_sperre`, Reihenfolge der Anzeige).**
| Schlüssel | Label |
|---|---|
| `kickoff_ausstehend` | Baukickoff ausstehend |
| `nur_objektbetreuer` | Nur über den Objektbetreuer |
| `nur_ueber_cm` | Nur über das Customer Management |
| `investorenbestand` | Investorenbestand |
| `storniert` | Storniert |
| `kein_ausbau` | Kein Ausbau geplant |
| `bereits_bearbeitet` | Laut Liste schon bearbeitet |
| `von_hand` | Von Hand gestoppt |
| `unbekannt` | Unklare Freigabe |
Die ersten sechs stammen aus den Freigabe-Spalten der Netzbetreiber-Liste (Import), `bereits_bearbeitet` aus Listenstatus/Zeilenfarbe, `von_hand` aus manueller Sperre.

**Phasen-Buckets.** Erkundung: `offen` → `in_terminierung` → `terminiert` → `erkundet` | `nicht_noetig` („Ohne Erkundung“). Installation: `gesperrt`/`nicht_freigegeben` („Wartet auf Freigabe“) → `offen` → `in_terminierung` → `terminiert` → `erledigt`.

**Feature-Schalter mit Einfluss auf diese Seite.** `oberflaeche_neu` (Anlegen-Knopf, mobiler Umschalter, Neues-Projekt-Eintrag), `erkundung_aktiv` (Phasen-Kacheln vs. Freigabe-Hinweis), `terminplan_nachschub` (indirekt: Ruhe beendet laufendes Fortsetzen).

**Mock-Module.** Keine `*-mock-*`-Module auf der Projektseite selbst. Der Einsatzplan („Erkunder in diesem Projekt“, auch im Playbook) nutzt `einsatzplanung-mock-*.js`, aber nur im Mock-Modus (kein API-Ursprung konfiguriert); produktiv ist `VITE_POLICY_API_SAME_ORIGIN=1`, d. h. Mocks sind dort toter Code.

### Playbook
**Playbook (`GET /api/v1/playbook[?art=erkundung&projekt_id=]`).** `tenant_id`, `art` (`installation`|`erkundung`), `einstellungen_version` (Konfliktschutz für Freigabe), Schritte `objektliste`, `kapazitaet`, `vorlagen`, `entwurf`, `versand`, `antworten`, je mit `status` (`fertig`|`offen`|`blockiert`) und `satz` plus Kennzahlen:
- `objektliste`: `objekte`, `offen`, `offen_per_mail`, `gesperrt`, `unter_erstkontakt_ab_we`, `erkundet_laut_liste?`, `letzter_lauf{id, dateiname, quelle (m365/upload), herkunft, status, zeilen, gestartet_am}`.
- `kapazitaet`: `regeln`, `trupp_tage`, `slots`, `von`, `bis`.
- `vorlagen`: `freigegeben`, `gesamt`, `fehlend[]`.
- `entwurf`: `konfiguriert`, `hindernis` (`""`, `keine_offenen_objekte`, `keine_kapazitaet`, …), `konfiguration{vorlage_art, vorlage_id, stufen_abstand, erste_stufe_in, link_gueltigkeit, basis_url, max}`.
- `versand`: `eingereiht`, `versendet`, `gescheitert`, `gesamt`, `laufende_leitern`, `gestoppte_leitern`, `angehalten`, `laufende_leitern_andere_art`, `letzte[]{id, vorgang, zustand, versuche, aktualisiert_am}`.
- `antworten`: `zugesagt`, `offen`, `draussen`, `ungeklaert`, `gestoppt_ohne_mail`, `pausiert`, `posteingang`.

**Terminplan-Regeln (`/api/v1/playbook/regeln`).** `version`, `art`, `fruehester_vorschlagstag`, `antwortfrist{wert (Go-Dauer), vorlauf_werktage, gehalten_bis, fruehester_ohne_frist}|null`, `wegeplanung{an}`, `sendelimit{bekannt, je_tag, eigener_wert|null, standard, min, max, heute_verbraucht, mails_je_anfrage}`, `laufend{eingerichtet, aktive_freigaben, summe_je_tag}`. Archivwerte: Sendelimit 300 (eigener Wert, Standard 150, Bereich 1–300), 3 Mails je Anfrage, Wegeplanung an, 2 aktive Dauerläufe mit zusammen 200/Tag.

**Übersprung-Gründe (Entwurf/Dauerlauf).** `vorgang_laeuft_bereits` (Es läuft bereits ein Vorgang), `antwort_bereits_erhalten`, `leiter_laeuft_bereits`, `terminfenster_vergangen`, `kein_freier_slot`, `ausserhalb_horizont`, `trupp_tag_inzwischen_vergeben`, `kontakt_ist_keine_mailadresse`, `sperrkonflikt`, `max_erreicht`, `objekt_zwischenzeitlich_geaendert`, `kontakt_gesperrt` („Kontakt gesperrt (z. B. Baukickoff ausstehend)“), `installation_nicht_freigegeben` („Wartet auf Erkundung oder Freigabe“), `projekt_ruht`, `weniger_we_als_erstkontakt_ab_we`, `wartet_auf_antwort_zur_farbe`, `lauf_gestoppt`, `vorschlag_vergangen`, `erneuert_max_erreicht` („Schon zweimal ohne Antwort erneuert, ein Mensch ist dran“). Server-Erklärsätze (`uebersprungen_erklaert`) haben Vorrang vor den Client-Labels.

**Versandzustand (`zustand`).** `pending` Wartet auf Versand, `draft_created` Entwurf angelegt, `draft_unknown` Entwurf unklar, `send_submitted`/`sent` Gesendet, `delivery_unknown` Zustellung unklar, `failed` Versand fehlgeschlagen, `reconciled` Abgeglichen, `superseded` Nicht gesendet — überholt, `angehalten` Angehalten.

**Agent-Regel (Vorschlag) `/api/v1/agent/regeln`.** `id`, `nachricht_id`, `regel_text`, `bereich` (`erinnerungen`|`priorisierung`|`kommunikation`|`kapazitaet`|`sonstiges`), `parameter{}`, `status` (`vorgeschlagen` → `freigegeben` | `verworfen`), `geltung` (`mandant`|`projekt`), `projekt{id,name}|null`, `nach_fremdtext`, `fremdtext_art` (`gelesen`|`eingefuegt`), `vorgeschlagen_von`, `created_at`.

**Eigene Regel `/api/v1/agent/regeln/eigene`.** `id`, `text`, `geltung`, `projekt`, `aktiv`, `version`, `aus_freigabe`, `betrifft_kunden`, `wirkung` (`hinweis`|`einstellung`), `wirkung_text`, `umsetzbar`, `frage?`, `erstellt_am`, `geaendert_am`, `versionen[]{version, text, aktiv, anlass (angelegt|geaendert|deaktiviert|aktiviert|zurueckgeholt|freigegeben), aus_version, erstellt_von (agent|…), person, erstellt_am}`; Hülle `agent_v2` (= änderbar).

**Agent-Playbook.** `id`, `name`, `beschreibung`, `markdown`, `aktiv`, `version`, `geaendert_am`, `versionen[]`.

**Mock-Module.** `terminplan-laufend-mock-*.js`, `terminplan-regeln-mock-*.js`, `terminplan-stopp-mock-*.js`, `terminarten-mock-*.js`, `agent-lernen-mock-*.js`, `einsatzplanung-mock-*.js` – werden nur geladen, wenn kein API-Ursprung konfiguriert ist (Entwickler-/Demo-Modus, `?api=` nur für Loopback erlaubt). Produktiv wirkungslos; für den Nachbau nur als Hinweis auf Default-Grenzen (max je Tag 1–500/Std. 50, Horizont 7–90/Std. 21, Antwortfrist 0–14 Tage) relevant.

### Import
**ImportLauf (`/imports`)**: `id` (UUID), `dateiname`, `snapshot_ref` („{Datei} · {Blatt}“), `source` (`upload`|`m365`|`sharepoint`), `herkunft` (Freitext, z. B. „Upload“), `quelle_blatt`, `projekt_id`, `started_at`, `finished_at`, `status` (`running`|`completed`|`failed`), `row_count`, `gelesen`, `uebernommen`, `zur_korrektur`, `fehler_gesamt`, `fehler_vorschau[]`, `validation_errors[]`, `zusammenfassung`.

**zusammenfassung** (Arbeitsbuch): `art` (`arbeitsbuch`), `dateiname`, `blatt`, `position`, `zeilen`, `mappbar`, `neu`, `aktualisiert`, `unveraendert`, `fehlerhaft`, `ohne_email`, `ohne_kontakt`, `befunde{code: n}`, `gesperrt{grund: n}`, `gesperrt_stand{}`, `gesperrt_neu`, `gesperrt_farbe`, `gesperrt_uebernommen`, `gesperrt_ueber_abgelehnte`, `gesperrt_mit_termin`, `gesperrt_mit_termin_ids[]`, `farbsperren_aufgehoben`, `vorschlaege_pausiert`, `vorschlaege_storniert`, `links_entwertet`, `erkundet_laut_liste`, `extern_id_belegt`, `eigentuemer_arten{}`, `projekte{name: n}`, `projekte_angelegt[]`, `hinweise{}`, `dauer_ms`, `farben{stand, gelesen, unbekannt, teilgefuellt, sperren_neu, sperren_aufgehoben, zuletzt_mit_farben, bestaetigung_noetig}`, `folgen{sperren_neu, vorschlaege, vorschlaege_nach_art{}, links, termine, vorschlaege_fortgesetzt, vorschlaege_nicht_fortgesetzt, erinnerungen_laufen, erinnerungen_nicht, erinnerungen_bis_antwort, widerspruch, ungeklaert, wieder_sperren, erkundet_laut_liste, fragen}`.

**ValidationError**: `row` (1-basiert, 0 = Datei), `field`, `code`, `message`, `value?`. Belegte Codes: `missing_mandatory` („Pflichtfeld fehlt.“), `duplicate` („Doppelte Objektadresse (Zeile n).“), `missing_column` (Client-Sonderbehandlung), Feld `snapshot` (Dateibefund).

**Weitere Enums**
- Liste.status: `wartet`, `uebernommen`, `verworfen`, `ersetzt`.
- Farben.stand: `gelesen`, `ohne_markierung`, `lesefehler`, `gekuerzt`.
- Blatt.typ: `objektliste`, `uebersicht`.
- Listen-Frage.art: `farbe`, `widerspruch`, `spalten`; Spalten-Bedeutung: `erkundet`, `bearbeitet`, `keine` (+ Client `weiss_nicht`); Antwort siehe Sub-View 4.
- Farb-Legende: `erkundung_erkundet`, `installation_terminiert`, `installiert`, `nicht_gebaut`, `klaerung` (+ `keine_fuellung`).
- Kontakt-Sperre: `kickoff_ausstehend`, `nur_objektbetreuer`, `nur_ueber_cm`, `investorenbestand`, `storniert`, `kein_ausbau`, `bereits_bearbeitet`, `von_hand`, `unbekannt` (unbekannte Werte → `unbekannt`).
- Kontakt-Hinweis: `gestattung_pruefen`.
- Eigentümer-Art: `privat`, `weg`, `hausverwaltung`, `unternehmen`, `unbekannt`.
- M365-Datei: `quelle` (`link`, `suche`, `freigabe_mail`, `teams`, `sharepoint_ordner`), `rolle` (`unbestimmt`, `objektliste`, `arbeitsbuch`, `ignorieren`), `zugriff` (`lesen`, `schreiben`, `kein_zugriff`, `unbekannt`).
- KI-Urteil: `ok`, `korrekturvorschlag`, `warnung`.
- Arbeitsbuch-Zielfelder (Labels): `extern_id` OXG-Kennung, `polygon` Projekt (Polygon), `cluster` Projekt (Cluster), `pdp_polygon_id` Projekt (PDP-Polygon), `strasse`, `hausnummer`, `zusatz`, `plz`, `ort`, `adresse` (kombiniert), `units`/`wohneinheiten`, `wes_mit_vertrag`, `permission_homes`, `planned_homes`, `eigentuemer_{firma,anrede,vorname,nachname,email,telefon}`, `vertreter_{…}`, `bevollmaechtigter_{funktion,firma,anrede,vorname,nachname,email,telefon}`, `storno`, `build_out` Ausbauentscheidung, `freigabe_ne3`, `info_ne3`, `freigabe_ne4`, `info_ne4`, `contract_options`, `vertragsdatum`.
- Eigene Spalten im Original: `terminstatus`, `installation_termin`, `erkundung_status`, `erkundung_termin` (je mit `kopf`, `format` Default `text`).
- Fehler-Arten (Client, aus HTTP): `nicht_angemeldet` (401/403), `keine_berechtigung` (403 `forbidden_role`), `nicht_gefunden` (404), `veraltet` (409 `stale_*`/`plan_veraltet`/`proposal_mismatch`/`invalid_transition`), `konflikt` (übrige 409), `manuell_entscheiden` (422 `requires_manual_decision`), `ungueltige_eingabe` (400/422), `netzwerk`, `server`. Fachcodes im Import: `liste_braucht_pruefung`, `farben_im_arbeitsbuch`, `farben_bestaetigen`, `folgen_geaendert`, `m365_*`, `funktion_aus`, `vorschau_fehlt`, `kein_schreibzugriff`, `kein_konflikt`, `formel`, `kopf_belegt`.
- Schalter mit Einfluss: `oberflaeche_neu` (Projektwahl), `m365_assistent` (M365-Karte), `excel_im_original`, `m365_rueckschreiben`, `listenabgleich`, `hinweis_spalte`, `ki.importpruefung`.

**Allgemeine Schreib-Konventionen:** Jede schreibende Anfrage trägt `Idempotency-Key` (UUID, Fallback `k-<timestamp>`) und `expected_version` (optimistisches Locking; beim Upload fest `1`). CSRF-Token wird vom Basis-Client ergänzt.

### Excel
- **M365Konto**: `status ∈ {nicht_eingerichtet, verbunden, neu_anmelden, getrennt}`, `upn`, `verbunden_am`, `letzter_refresh_am`, `letzter_fehler`, `mit_mail`, `fehlende_rechte[]`, `fehlend[]`, `version`.
- **M365Datei**: `id`, `name`, `web_url`, `quelle ∈ {link, suche, freigabe_mail, teams, sharepoint_ordner}`, `geteilt_von`, `geaendert_am`, `groesse`, `projekt_id`, `projekt_name`, `rolle ∈ {unbestimmt, objektliste, arbeitsbuch, ignorieren}`, `zugriff ∈ {lesen, schreiben, kein_zugriff, unbekannt}`, `zuletzt_geprueft_am`, `letzter_fehler`, `importiert`, `zuletzt_importiert_am`, `rueckschreiben_aktiv`, `version`.
- **Vorschlag**: `quelle`, `name`, `web_url`, `geteilt_von`, `geaendert_am`, `drive_id`, `item_id`.
- **RückschreibKonfiguration** (je Datei): `datei_id`, `name`, `web_url`, `zugriff`, `version`, `regeln_stand`, `rueckschreiben_aktiv`, `vorschau_am`, `vorschau_frisch`, `schalter`, `blaetter[{name, anker_spalte (Default „OXG Object ID“), adress_spalten[], verankert}]`, `regeln[]`, `vorschlaege[{spalte_kopf, feld, format}]`, `statustexte{feld:{status:text}}`, `zaehler{offen, laeuft, geschrieben, unveraendert, konflikt, fehler, verworfen}`, `farben[{blatt, aktiv, vorschlag, zuordnung{status→hex}, farben[{hex, name, zeilen, bedeutung}]}]`, `eigene_spalten[{blatt, kopf, feld}]`, `standard_spalten[{feld, kopf, format}]`, `bedeutungen[]`.
- **Regel**: `id`, `blatt`, `spalte_kopf`, `feld` (10 Werte s. B), `format ∈ {datum, datum_uhrzeit, kw, text, ja_nein}`, `modus ∈ {nur_leer, eigene_ueberschreiben, immer}`, `statustexte{}`, `aktiv`.
- **Vorschauzeile**: `objekt_id`, `blatt`, `zelle`, `spalte`, `feld`, `ist`, `soll`, `urteil ∈ {schreiben, unveraendert, konflikt, formel, zeile_unklar, spalte_fehlt, streifen, farbregel}`.
- **RückschreibAuftrag**: `id`, `datei_id`, `datei_name`, `web_url`, `objekt_id`, `adresse`, `blatt`, `spalte_kopf` (inkl. Pseudo-Spalte „Zeilenfarbe“), `feld` (inkl. `zeilenfarbe`), `zelle` (Einzelzelle oder Mehrfachbereich), `soll`, `ist`, `status`, `fehler`, `erstellt_am`, `erledigt_am`, `version`.
  - `status`: `offen` „wartet“, `laeuft` „wird geschrieben“, `geschrieben` „geschrieben“, `unveraendert` „stand schon da“, `konflikt` „Konflikt“, `fehler` „Fehler“, `verworfen` „Excel behalten“.
  - Filter `status=` (Query): `konflikt` → {konflikt}; `offen` → {offen, laeuft, fehler}; `erledigt` → {geschrieben, unveraendert, verworfen}; `alle`. Zusätzlich `datei_id`.
  - Entscheidung `aktion ∈ {excel_behalten → verworfen, ueberschreiben → offen}`.
- **Zeilenfarben (Lesart)**: `farben[{hex, name, bedeutung, text (eigene Bedeutung ≤200), frei (sperrt nicht), lesbar, legende (Legenden-Bedeutung der Hex), gesetzt}]`, `bedeutungen[{wert, text, standard_farbe, status[]}]`, Zähler `aufgehoben`, `zeilenfarben_entfernt`, `gesperrt`, `laufend`, `wieder_sperren_offen`, `satz`.
  - Bedeutungen: `erkundung_erkundet`, `installation_terminiert`, `installiert`, `nicht_gebaut`, `klaerung`, `keine_fuellung`.
- **Farb-Lesestand beim Import** (`FARB_STAENDE`): `gelesen`, `ohne_markierung`, `lesefehler`, `gekuerzt`; Felder `zuletzt_mit_farben`, `bestaetigung_noetig`, `bestaetigt`, `sperren_neu`, `sperren_aufgehoben`, `teilgefuellt`.
- **Kontaktsperre-Gründe (Bezug Excel)**: `bereits_bearbeitet` (Farbe/Spalte), `kein_ausbau`, `investorenbestand`, `storniert`, `kickoff_ausstehend`, `von_hand`, …; Objektfeld `aus_farbe` markiert Sperren aus Farbe.
- **Klärfall-Code**: `m365_zeile_unklar` „Excel-Liste: keine oder mehrere Zeilen für dieses Objekt – Termin dort von Hand eintragen“.
- **Protokoll-Arten**: `m365_konto_verbunden`, `m365_datei_registriert`, `m365_datei_geaendert`, `m365_eigene_spalten_angelegt`, `m365_eigene_spalten_abgelehnt`, `m365_rueckschreiben_an`, `m365_rueckschreiben` (Details: `auftrag, blatt, datei, datei_id, spalte, zelle, vorher, nachher, web_url, zeilenfarbe?`), `zeilenfarben_bedeutung_gesetzt` (Details: `farben[], sperren_gesetzt, sperren_aufgehoben, zeilenfarben_entfernt, rueckfragen, wieder_sperren_offen, quelle?, agent_freigabe_id?`), `spalten_legende_gesetzt/_zurueckgenommen`, `erkundung_laut_liste`, `erkundung_laut_liste_zurueck` (Gründe `legende_geaendert`, `farbsperre_aufgehoben`), `listenabgleich`, `listenabgleich_freigegeben/_uebernommen`, `kontakt_sperre_gesetzt/_aufgehoben`.
- **Agent-Freigabe-Art**: `zeilenfarbe_bedeuten` (Titel „Zeilenfarbe: <Name> <Hex>“).

---


## 4. Endpunkte

### Projekte
| Methode | Pfad | Zweck | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/projekte` | Projektliste mit Kennzahlen | – | `items[]` (Projekt), `ohne_projekt`, `aktuelles_projekt_id`, `erkunder_angelegt` |
| POST | `/api/v1/projekte` | Projekt anlegen (Admin) | `expected_version:1`, `name`, `gebiet?`, `kopie_von?`; Header `Idempotency-Key` | Projekt; Fehlercode `projekt_existiert` |
| PUT | `/api/v1/projekte/{id}` | Umbenennen / Status / Hauptprojekt | `expected_version`, `name?`, `status?`, `haupt_id?`, `folgen_stand?` | Projekt; Fehler `veraltet`, `projekt_existiert`, `folgen_geaendert` |
| POST | `/api/v1/projekte/{id}/folgen` | Folgen einer Hauptprojekt-Änderung vorab prüfen | `expected_version`, `haupt_id` | `folgen{stand, vorschlaege_ersetzen, termine_umbuchen}` |
| POST | `/api/v1/projekte/{id}/installation-freigeben` | Installation freigeben (ganz/Straßen/Objekte) | `expected_version`, `ganz?`, `strassen?[]`, `objekt_ids?[]`, `ohne_erkundung` | `freigegeben`, `auf_nicht_noetig_gesetzt`; Fehler `auswahl_leer`, `veraltet` |
| GET | `/api/v1/projekte/{id}/strassen` | Straßen für Teilfreigabe | – | `items[]{strasse, objekte, erkundet, offen, freigegeben}` |
| POST | `/api/v1/projekte/{id}/sperren-aufheben` | Alle Sperren eines Grundes im Projekt aufheben | `expected_version:1`, `kontakt_sperre`, `aus_farbe?` | `projekt_id`, `kontakt_sperre`, `aufgehoben` |
| GET | `/api/v1/projekte/{id}/tourtage` | Tourtage-Status (nur Hauptprojekt) | – | `projekt_id`, `aktiv`, `betriebsfreigabe`, `version`, `vorschlaege`, `termine`, `folgen` |
| PUT | `/api/v1/projekte/{id}/tourtage` | Tourtage schalten | `aktiv`, `expected_version`, `vorschlaege`, `termine` | – (Client lädt neu) |
| GET | `/api/v1/projekte/{id}/auftritt` | Absender/Auftritt je Projekt | – | `name`, `haupt_id`, `projekt_id`, `version`, `werte{…{wert, herkunft}}` |
| PUT | `/api/v1/projekte/{id}/auftritt` | Einen Auftrittswert setzen | `expected_version`, `schluessel`, `wert` | – |
| PUT | `/api/v1/me/projekt` | Aktuelles Projekt des Benutzers setzen | `expected_version:1`, `projekt_id` \| null | `aktuelles_projekt_id` |
| POST | `/api/v1/objekte/{id}/sperre-aufheben` | Einzelsperre aufheben (Querverweis) | `expected_version` | `id`, `version`, `kontakt_sperre_aufgehoben` |

### Playbook
| Methode | Pfad | Zweck | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/playbook` | Playbook Installation (mandantenweit) | – | Playbook (s. o.) |
| GET | `/api/v1/playbook?art=erkundung[&projekt_id=]` | Playbook Erkundung je Projekt | Query | Playbook |
| GET | `/api/v1/playbook/regeln?art=` | Terminplan-Regeln | Query `art` | Regeln |
| PUT | `/api/v1/playbook/regeln` | Wegeplanung oder Sendelimit setzen | `expected_version`, `art`, `wegeplanung` \| `sendelimit_je_tag` (null = Standard) | Regeln; Fehler `stale_object`, `sendelimit_ausserhalb`, `sendelimit_unbekannt` |
| GET | `/api/v1/terminarten` | Terminarten (für Antwortfrist) | – | `items[]{art, version, antwortfrist, …}` |
| PUT | `/api/v1/terminarten/{art}` | Antwortfrist speichern | `expected_version`, `termin_dauer_minuten`, `erste_stufe_in`, `stufen_abstand`, `link_gueltigkeit`, `antwortfrist` (`P<n>D`\|null) | Terminart |
| POST | `/api/v1/vorgang/entwurf` | Terminplan-Trockenlauf | `import_run_id?`, `projekt_id?`, `art?`, `vergangene_erneuern?` | `dry_run`, `plan_hash`, `kandidaten`, `angelegt`, `mails`, `gebuendelt`, `repariert`, `uebersprungen{}`, `uebersprungen_erklaert[]`, `erneuert`, `warnungen[]`, `fehler[]`, `erste_stufe_faellig_am`, `stufen_abstand`, `link_gueltig_bis`, `plan[]{objekt_id, adresse, we_count, status_vorher, buchung_id, slot_start, trupp_tag, vorschlag_ausserhalb_terminfenster}`, `empfaenger_spitze`, `wegeplanung_satz` |
| POST | `/api/v1/vorgang/start` | Terminplan freigeben/senden | `expected_version` (= `einstellungen_version`), `plan_hash`, + Entwurfsfelder | wie Entwurf, `dry_run=false` |
| GET | `/api/v1/vorgang/laeufe` | Laufende/gestoppte Terminpläne | – | `laeufe[]{lauf, art, objekte, seit, projekte[], listen[], einzeln?, adresse?}`, `gestoppte[]{… gestoppt_am, mails_draussen, offene_vorschlaege}`, `verwaltung[]` |
| POST | `/api/v1/vorgang/stopp` | Lauf stoppen | `expected_version:1`, `lauf` | `gestoppt`, `neu_gestoppt`, `mails_draussen`, `mails_angehalten`, `mails_ungeklaert`, `mails_weiter`, `dauerlauf_beendet[]` |
| POST | `/api/v1/vorgang/stopp/vorschlaege` | Offene Vorschläge eines gestoppten Laufs stornieren | `expected_version:1`, `lauf`, `erwartet` | `storniert`, `links_entwertet`, `zurueck_auf_neu`, `nicht_storniert` |
| GET | `/api/v1/vorgang/dauerlauf?projekt_id=&art=` | Dauerlauf-Stand je Projekt/Art | Query | Dauerlauf |
| GET | `/api/v1/vorgang/dauerlaeufe?art=` | Alle aktiven Dauerläufe | Query | `items[]` |
| PUT | `/api/v1/vorgang/dauerlauf` | Dauerlauf freigeben/ändern/beenden | `expected_version`, `projekt_id`, `art`, `aktiv`, `max_je_tag?`, `horizont_tage?` | Dauerlauf; Fehler `funktion_aus`, `projekt_ruht`, `leiter_vorlagen_fehlen`, `horizont_zu_kurz`, `stale_object` |
| GET | `/api/v1/einsatzplan?projekt_id=` | „Erkunder in diesem Projekt“ | Query | `bis`, `projekte[]{projekt_id, name, haupt_id, haupt_name, hat_fenster, offene_objekte, freie_slots_gesamt, wochen[]{woche, von, bis, freie_slots, belegte_slots, erkunder[]}}` |
| GET | `/api/v1/imports` | Importläufe (Listenauswahl) | – | Läufe (`status`, `dateiname`, `started_at` …) |
| GET | `/api/v1/imports/sharepoint/hinweis` | Neue Liste im SharePoint? | – | `konfiguriert`, `neu`, `name` |
| GET | `/api/v1/agent/regeln[?status=vorgeschlagen]` | Regelvorschläge | Query | `offen`, `regeln[]` |
| POST | `/api/v1/agent/regeln` | Vorschlag freigeben/verwerfen | `regel_id`, `aktion`, `geltung?` | `regel` |
| GET | `/api/v1/agent/regeln/eigene` | Arbeitsregeln | – | `agent_v2`, `items[]` |
| GET | `/api/v1/agent/regeln/eigene/{id}` | Regel mit Versionen | – | `regel` |
| PUT | `/api/v1/agent/regeln/eigene/{id}` | (De)aktivieren | `expected_version`, `aktiv` | `regel` |
| POST | `/api/v1/agent/regeln/eigene/{id}/wirkung` | Zurück auf „Nur Hinweis“ | `expected_version`, `wirkung:"hinweis"` | `regel` |
| POST | `/api/v1/agent/regeln/eigene/{id}/zurueckholen` | Frühere Version zurückholen | `expected_version`, `version` | `regel` |
| GET | `/api/v1/agent/playbooks` | Agent-Abläufe | – | `items[]` |
| GET | `/api/v1/agent/playbooks/{id}` | Ablauf mit Versionen | – | `playbook` |
| PUT | `/api/v1/agent/playbooks/{id}` | (De)aktivieren | `expected_version`, `aktiv` | `playbook` |
| POST | `/api/v1/agent/playbooks/{id}/zurueckholen` | Version zurückholen | `expected_version`, `version` | `playbook` |
Alle schreibenden Aufrufe mit `Idempotency-Key` (außer `POST /agent/regeln` – dort ohne Key).

### Import
| Methode | Pfad | Zweck | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/imports` | Historie „Bisher importiert“ | – | `{items[ImportLauf-Kurz]}` |
| GET | `/api/v1/imports/{id}?fehler_offset&fehler_limit` | Lauf-Details inkl. aller Fehler (seitenweise, Limit 1000) | Query | ImportLauf + `validation_errors[]`, `fehler_gesamt`, `zusammenfassung` |
| POST | `/api/v1/imports/analyse` | Objektliste (Upload) lesen, Zuordnung vorschlagen | multipart `file` | Analyse (`sha256`, `blatt*`, `kopfzeile`, `spalten{}`, `ungeklaerte_spalten`, `spaltenkatalog`, `ki_pruefung`, `jev_spalten`, …) |
| POST | `/api/v1/imports/bestaetigt` | Upload-Import ausführen | multipart `file`, `expected_version`, `mapping` (JSON), `projekt_id`/`projekt_neu`; Header `Idempotency-Key` | ImportLauf |
| POST | `/api/v1/imports/arbeitsbuch/pruefen` | Arbeitsbuch prüfen (Blätter, Folgen, Fragen) | multipart `file`, opt. `blaetter` (JSON) | Arbeitsbuch-Prüfung |
| POST | `/api/v1/imports/arbeitsbuch` | Arbeitsbuch importieren | multipart `file`, `expected_version`, `blaetter`, opt. `farben_bestaetigt`, `vorschlaege_stornieren`, `folgen_fingerabdruck`, `aufgehobene_wieder_sperren` | `{dateiname, laeufe[], jev_sperren}` |
| GET | `/api/v1/imports/sharepoint` | Dateien im SharePoint-Ordner | – | `{konfiguriert, hinweis, dateien[]}` |
| GET | `/api/v1/imports/sharepoint/hinweis` | Kurzinfo neue Datei (Heute) | – | `{konfiguriert, neu, anzahl_neu, name, item_id, geaendert_am}` |
| POST | `/api/v1/imports/sharepoint/analyse` | SharePoint-Datei analysieren | `{item_id}` | Analyse |
| POST | `/api/v1/imports/sharepoint/bestaetigt` | SharePoint-Datei importieren | `{item_id, mapping, expected_version, projekt_id?/projekt_neu?}` | ImportLauf |
| GET | `/api/v1/listen` | Neue Listen (Ordner-Beobachtung) | – | `{beobachtung, listen[]}` |
| POST | `/api/v1/listen/{id}/uebernehmen` | Liste übernehmen (= Import) | `{expected_version, frist?, projekt_id?/projekt_neu?}` | ImportLauf |
| POST | `/api/v1/listen/{id}/verwerfen` | Liste verwerfen | `{expected_version}` | Liste |
| PUT | `/api/v1/listen/{id}/frist` | Frist „Terminiert bis“ setzen | `{expected_version, frist|null}` | Liste |
| GET | `/api/v1/listen-fragen` | offene + entschiedene Rückfragen | – | `{items[], entschieden[]}` |
| POST | `/api/v1/listen-fragen/antwort` | Frage beantworten / zurücknehmen | farbe/widerspruch: `{expected_version, datei, datei_name, blatt, grund, objekte, neue_zeilen, schluessel, farben[], antwort, bedeutung?}`; spalten: `{expected_version, datei, datei_name, blatt, schluessel, antwort:"spalten", folgenstand, zuordnung[]}` oder `antwort:"zuruecknehmen"` | `{satz, angewendet?{zurueck_auf_offen, sperren_aufgehoben, erkundet, gesperrt, nicht_gesperrt_weil_laeuft, naechster_import[]}}` |
| POST | `/api/v1/listen-fragen/spalten-vorschau` | Wirkung einer Spalten-Legende vorab | `{expected_version, datei, schluessel, antwort:"spalten", zuordnung[]}` | `{satz, folgenstand}` |
| POST | `/api/v1/listen-fragen/spalte-verstehen` | Freitext → Regel (Sprachmodell) | `{datei, schluessel, spalte, text}` | `{verstanden, hinweis, regel{bedeutung, werte[], satz, zeilen, wirkung}}` |
| GET | `/api/v1/listenabgleich` | wartende Abgleiche | – | `{items[{datei_id, name, stand, objekte, erkundet, offen, sperren, vorschlaege, pausen, termine, fortsetzungen, erinnerungen, aenderungen[], freigegeben}]}` |
| POST | `/api/v1/listenabgleich` | Abgleich freigeben | `{expected_version:1, datei_id, stand}` | `{satz}` |
| GET | `/api/v1/kontakt-sperrliste` | gesperrte Kontakte | – | `{items[string]}` |
| GET | `/api/v1/kontakt-sperrliste?kontakt&aufheben` | betroffene Objekte zählen | Query | `{objekte}` |
| POST | `/api/v1/kontakt-sperrliste` | Kontakt sperren/entsperren | `{expected_version:1, kontakt, erwartet, aufheben}` | `{satz}` |
| GET | `/api/v1/kontaktsperren/pausiert` | pausierte Vorschläge | Query `objekt_id, projekt_id, kontakt_sperre, aus_farbe` | `{projekt_id, pausiert, objekte, aufgaben, aufgaben_objekte, frist_tage, fortsetzung{satz}, aufgaben_stand, aufgaben_liste[]}` |
| POST | `/api/v1/kontaktsperren/pausiert/freigeben` | Kapazität freigeben (stornieren) | `{expected_version:1, projekt_id|"alle", buchung_id | aufgaben_stand}` | `{freigegeben}` |
| POST | `/api/v1/kontaktsperren/pausiert/fortsetzen` | Vorschlag wieder gelten lassen | `{expected_version:1, buchung_id}` | – |
| GET | `/api/v1/m365/dateien` | verbundene M365-Dateien | opt. `?vorschlaege=1` | `{items[], vorschlaege[], vorschlaege_hinweis}` |
| POST | `/api/v1/m365/dateien/link` | Original-Link verbinden | `{expected_version:1, url, quelle:"link"}` | `{datei, blaetter[]}` |
| POST | `/api/v1/m365/dateien/{id}/pruefen` | M365-Mappe prüfen | opt. `{blaetter[]}` | Arbeitsbuch-Prüfung |
| POST | `/api/v1/m365/dateien/{id}/import` | M365-Mappe importieren | `{expected_version, blaetter[], farben_bestaetigt?, vorschlaege_stornieren?, folgen_fingerabdruck?, aufgehobene_wieder_sperren?}` | `{dateiname, laeufe[], jev_sperren}` |
| POST | `/api/v1/m365/dateien/{id}/spalten-felder` | unbekannte Spalten Feldern zuordnen / zurücknehmen | `{expected_version, blatt, zuordnung[{schluessel, feld}] | zuruecknehmen[]}` | M365-Datei |
| POST | `/api/v1/m365/dateien/{id}/eigene-spalten` | Status-Spalten + Farben im Original anlegen | `{expected_version, blatt, spalten[{feld, kopf, format}], farben{aktiv, abgestimmt, zuordnung[]}|null}` | `{angelegt[], kopfzeile, vorschau_fehler, zellen_aendern, zeilen_faerben, konflikte}` |
| POST | `/api/v1/m365/dateien/{id}/eigene-spalten/ablehnen` | „Nein, nicht fragen“ | `{expected_version}` | M365-Datei |

### Excel
| Methode | Pfad | Zweck | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/m365/konto` | Kontostatus | – | `{status, upn, verbunden_am, letzter_refresh_am, letzter_fehler, mit_mail, fehlende_rechte[], fehlend[], version}` |
| POST | `/api/v1/m365/konto/anmelden` | OAuth-Start | `{expected_version, upn, mit_mail, mit_kalender?}` + `Idempotency-Key` | `{url}` |
| POST | `/api/v1/m365/konto/test` | Verbindung testen | – (+ `Idempotency-Key`) | `{ok, upn, meldung}` |
| POST | `/api/v1/m365/konto/trennen` | Konto trennen | `{expected_version}` | `{version}` |
| GET | `/api/v1/m365/dateien` | Dateiliste | `?vorschlaege=1` optional | `{items[], vorschlaege[], vorschlaege_hinweis}` |
| POST | `/api/v1/m365/dateien/link` | Datei registrieren/auffrischen | `{expected_version:1, url, quelle, drive_id?, item_id?}` | `{datei, blaetter[]}` |
| PUT | `/api/v1/m365/dateien/{id}` | Projekt/Rolle ändern | `{expected_version, projekt_id?, rolle?}` | Datei |
| POST | `/api/v1/m365/dateien/{id}/pruefen` | Datei prüfen (Import-Vorschau) | optional `{blaetter[]}` | Prüfergebnis inkl. `original` |
| POST | `/api/v1/m365/dateien/{id}/import` | Import ausführen | `{expected_version, blaetter[], farben_bestaetigt?, …}` | Import-Läufe |
| POST | `/api/v1/m365/dateien/{id}/eigene-spalten` | Assistenten-Spalten im Original anlegen (+ Farbregel) | `{expected_version, blatt, spalten[{feld,kopf,format}], farben|null}` | `{angelegt[], kopfzeile, vorschau_fehler, zellen_aendern, zeilen_faerben, konflikte}` |
| POST | `/api/v1/m365/dateien/{id}/eigene-spalten/ablehnen` | Spalten-Frage ablehnen | `{expected_version}` | Datei |
| POST | `/api/v1/m365/dateien/{id}/spalten-felder` | Spalten→Feld-Zuordnung speichern | `{expected_version, …}` | Datei |
| GET | `/api/v1/m365/dateien/{id}/rueckschreiben/regeln` | Rückschreib-Konfiguration | – | Konfiguration |
| PUT | `/api/v1/m365/dateien/{id}/rueckschreiben/regeln` | Zuordnung je Blatt speichern | `{expected_version, blatt, anker_spalte, regeln[]}` | Konfiguration |
| PUT | `/api/v1/m365/dateien/{id}/rueckschreiben/farben` | Farbregel je Blatt | `{expected_version, blatt, aktiv, abgestimmt, zuordnung[{hex,bedeutung}]}` | Konfiguration |
| POST | `/api/v1/m365/dateien/{id}/rueckschreiben/vorschau` | Trockenlauf | `{expected_version}` | `{vorschau, datei}` |
| POST | `/api/v1/m365/dateien/{id}/rueckschreiben/aktivieren` | Ein/Aus | `{expected_version, aktiv}` | Konfiguration |
| GET | `/api/v1/m365/rueckschreiben/auftraege` | Auftragsliste | `?status=konflikt|offen|erledigt|alle&datei_id=` | `{items[]}` (ohne Filter: 200 neueste) |
| POST | `/api/v1/m365/rueckschreiben/auftraege/{id}/entscheiden` | Konflikt entscheiden | `{expected_version, aktion}` | Auftrag |
| GET | `/api/v1/m365/dateien/{id}/zeilenfarben` | Farb-Lesart | – | Zeilenfarben-Objekt |
| PUT | `/api/v1/m365/dateien/{id}/zeilenfarben` | Farb-Lesart speichern | `{expected_version:1, farben[], wieder_sperren?}` | Zeilenfarben-Objekt + `satz` |
| POST | `/api/v1/m365/dateien/{id}/zeilenfarben/folgen` | Folgen berechnen (ohne Speichern) | `{farben[]}` | `{sperren_sofort, sperren_import, wieder_sperren, rueckfragen, vorschlaege, links, termine, sperren_fallen, fortsetzung{satz}}` |
| GET | `/api/v1/agent/excel/auftraege` | Excel-Aufträge im Chat | `?konversation_id=` | `{eingeschaltet, max_mb, auftraege[]}` |
| POST | `/api/v1/agent/excel/dateien` | Upload in Chat | multipart `file`, `expected_version=1` | `{datei}` |
| GET | `/api/v1/agent/excel/dateien/{id}/inhalt` | Download | – | Binär |
| GET | `/api/v1/einstellungen/schalter` | Feature-Schalter (`umbau.m365_*`, `agent_excel`, `excel_*`) | – | Schalterobjekt |
| GET | `/api/v1/heute` | `m365_hinweise[]` | – | `{…, m365_hinweise[{code, satz, ziel}]}` |

Alle schreibenden Aufrufe: Cookie-Session, `X-CSRF-Token`, meist `Idempotency-Key` und `expected_version` (409 `stale_object` bei Versionskonflikt).

---

### Korrekturliste, Tagesreport, Protokoll
| Methode | Pfad | Zweck | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/imports` | Import-Läufe (Auswahl, jüngster Lauf) | `projekt_id` (Headerfilter) | `items[]{id, snapshot_ref, dateiname, source, herkunft, status, row_count, uebernommen, zur_korrektur, gelesen, fehler_gesamt, fehler_vorschau, started_at, finished_at, projekt_id, quelle_blatt, zusammenfassung}`, `next_cursor` |
| GET | `/api/v1/imports/{id}` | Befunde eines Laufs (seitenweise) | `fehler_offset`, `fehler_limit=1000` | `id, snapshot_ref, status, source, row_count, fehler_gesamt, validation_errors[{row, field, code, message, value?}], zusammenfassung` |
| GET | `/api/v1/kontaktsperren` | Gesperrte Objekte | `projekt_id?`, `kontakt_sperre?` | `gesamt, gekuerzt, zaehler, hinweise, gruppen[], items[]` (max. 500) |
| GET | `/api/v1/kontaktsperren/vorschlaege` | durch Sperre stornierte Vorschläge | `projekt_id` (Headerfilter) | `zurueckholbar, objekte, nach_art, ausgelassen[], ausgelassen_gesamt, erinnerung_*` |
| POST | `/api/v1/kontaktsperren/vorschlaege/zurueckholen` | stornierte Vorschläge zurückholen | `{expected_version, projekt_id}` + Idempotency-Key | wie GET |
| GET | `/api/v1/kontaktsperren/pausiert` | pausierte Vorschläge/Aufgaben | `objekt_id?`, `projekt_id?`, `kontakt_sperre?`, `aus_farbe?` | `pausiert, objekte, aufgaben, aufgaben_stand, frist_tage, aufgaben_liste[], fortsetzung{…, satz}` |
| POST | `/api/v1/kontaktsperren/pausiert/freigeben` | Kapazität pausierter Vorschläge freigeben (= stornieren) | `{projekt_id, buchung_id \| aufgaben_stand}` | `{freigegeben}` |
| POST | `/api/v1/kontaktsperren/pausiert/fortsetzen` | pausierten Vorschlag wieder gelten lassen | `{buchung_id}` | – |
| POST | `/api/v1/objekte/{id}/sperre-aufheben` | Einzelsperre aufheben | `{expected_version}` | `{id, version, kontakt_sperre_aufgehoben}` |
| POST | `/api/v1/projekte/{id}/sperren-aufheben` | Sammelaufhebung je Grund | `{expected_version, kontakt_sperre, aus_farbe?}` | `{projekt_id, kontakt_sperre, aufgehoben}` |
| GET | `/api/v1/tagesreport` | Report-Kopf, Zähler, Installations-Termine | `umfang=termine`, `date?`, `projekt_id?` | `date, generated_at, version, counts, items[], braucht_dich[], hinweise[]` |
| GET | `/api/v1/tagesreport` | Erkundungsteil (seitenweise) | `umfang=erkundung, date, version, limit=200, offset, projekt_id?` | `zusammenfassung, gesamt, items[]` |
| POST | `/api/v1/tagesreport/generate` | Report neu erzeugen | `date?` (Query), `{expected_version}` + Idempotency-Key | wie GET termine |
| GET | `/api/v1/tagesreport/xlsx` | Excel herunterladen | `date, version, projekt_id?` | XLSX-Datei (protokolliert `tagesreport_download`) |
| GET | `/api/v1/protokoll` | Journal | `person?`, `art?` | `eintraege[]{id, zeit, art, akteur, person_id, person, objekt_id, objekt, vorher, nachher, details}`, `personen[]`, `next_cursor` |


## 5. Schwächen / Fehler

### Projekte
1. **„Terminiert“ auf der Karte widerspricht der Erkundungs-Kachel.** Krefeld_Benrad_Sued_01 zeigt „Terminiert 0“, die Erkundungs-Kachel aber „Terminiert 59“; Mittelmeiderich 0 vs. 135 (Screenshot + `api_v1_projekte.json`). Der Kartenzähler bezieht sich offenbar nur auf Installation, ist aber nicht so beschriftet.
2. **Phasen-Summen gehen nicht auf.** Installation Mittelmeiderich: 1 254 (wartet) + 1 (in Terminierung) = 1 255 ≠ 1 258 Objekte; Oberhausen-Ost: 3 + 339 = 342 ≠ 396. Zudem `gesperrt` (1 254) ≠ `nicht_freigegeben` (1 254) + `in_terminierung` – ein Objekt ist „in Terminierung“, obwohl alle als „nicht freigegeben“ zählen. Prozentwerte rechnen auf der verkürzten Summe.
3. **Kennzahlen ohne Definition.** `Anschreibbar + Gesperrt + Ohne E-Mail` ≠ `Objekte` (z. B. 212 + 230 + 149 = 591 > 523). Nutzer können Zähler nicht nachvollziehen; keine Tooltips.
4. **Hauptprojekte zeigen nur Nullen.** Karten „Duisburg“ und „Krefeld“ zeigen 0 Objekte / 0 % in allen Kacheln, obwohl der Header-Umschalter für dieselben Projekte die Summe der Unterprojekte anzeigt (3 217 / 5 544) und das Playbook aggregiert. Inkonsistente Aggregation.
5. **Keine Optimistic-Locking-Sicherheit bei mehreren Aktionen.** `PUT /me/projekt`, `POST …/sperren-aufheben` und `POST /projekte` senden fest `expected_version: 1` – die Versionsprüfung ist dort wirkungslos.
6. **Umbenennen ohne Längenlimit** (Anlegen hat `maxLength 120`), keine clientseitige Eindeutigkeitsprüfung; Fehler erst nach Request.
7. **Hauptprojekt-Auswahl bietet archivierte/abgeschlossene Projekte an** (kein Statusfilter); ein Hauptprojekt erkennt man in der Karte nicht (kein Abzeichen „Hauptprojekt“ / „n Unterprojekte“); für Hauptprojekte fehlt das Select kommentarlos.
8. **Freigabe-Dialog zeigt nicht, was schon freigegeben ist.** Die Straßen-API liefert `freigegeben`, die Liste zeigt nur Objekte/erkundet; Straßen mit bereits voll freigegebenen Objekten sind nicht markiert. Keine Vorschau „wie viele Objekte werden freigegeben“.
9. **Zahl-Abkürzung im Mobil-Header** („Mi…“) macht das gewählte Projekt unkenntlich; Projektnamen werden auf Karten abgeschnitten (`Krefeld_Diessem_Lehmheide…` – zwei Projekte unterscheiden sich nur im abgeschnittenen Suffix `_01`/`_02`).
10. **Auswählen springt ungefragt auf „Heute“**, Header-Umschalter dagegen nicht – inkonsistentes Navigationsverhalten.
11. **Kein Undo/Protokollhinweis für „Wieder aktiv“** (keine Rückfrage, obwohl es Anfragen/Erinnerungen wieder in Gang setzt).
12. **Lange, ungefilterte Seite**: 16 Karten mit je ~30 Zahlen, keine Suche, kein Kompaktmodus; mobil ~14 000 px.
13. **Kein Löschen** von Projekten (auch nicht leerer, z. B. versehentlich angelegter) – nur Archivieren.

### Playbook
1. **Installations-Playbook ignoriert das gewählte Projekt.** Der Client hängt den Projektfilter nur bei `art=erkundung` an; der Server liefert auch mit `projekt_id` identische Daten: alle 16 `daten/projekte/*/api_v1_playbook_projekt_id=*.json` zeigen 9 157 Objekte / 9 152 offen / 1 769 gesperrt. Der Screenshot „Playbook · Mittelmeiderich“ zeigt in derselben Karte „9157 Objekte sind importiert“ und „Projekt: Mittelmeiderich · 1258 Objekte“. Ein „Entwurf erzeugen“ mit Projekt sendet aber `projekt_id` – Anzeige und Aktion haben unterschiedlichen Umfang.
2. **„7 von 5“ Vorlagen freigegeben (Erkundung).** In allen Erkundungs-Playbooks `vorlagen.freigegeben = 7`, `gesamt = 5` (es gibt 7 Erkundungsvorlagen inkl. `erkundung_zweite_runde`, als nötig gelten 5 – siehe `vorlagenNoetig ?? 5`). Die UI zeigt „Freigegeben 7 von 5“.
3. **Irreführende Blockade-Meldung.** Für alle Krefeld-Unterprojekte außer Benrad_Sued meldet Schritt 2 „Kein aktiver Erkunder — legen Sie … einen Erkunder an.“, obwohl Erkunder existieren; Ursache ist ein fehlendes Einsatzfenster (`hat_fenster: false` im Einsatzplan). Der Nutzer wird zur falschen Stelle geschickt.
4. **Installations-Ansicht widerspricht den Projektphasen.** Schritt 4 nennt „3352 Objekte warten auf einen Terminvorschlag per E-Mail“, gleichzeitig steht bei fast allen Projekten die Installation auf „Wartet auf Freigabe“ (z. B. Mittelmeiderich 1 254 von 1 258). Der Dauerlauf überspringt prompt 697 Objekte als „Wartet auf Erkundung oder Freigabe“. Die „Bereit“-Zahl rechnet die Freigabe nicht ein.
5. **Terminart-Mischung.** Im Tab „Installation“ listet Schritt 5 ausschließlich Erkundungs-Mails („Erkundung: Terminbestätigung“) und nur Erkundungs-Läufe; `/vorgang/laeufe` ist weder nach Art noch nach Projekt gefiltert (Mittelmeiderich-Ansicht zeigt Läufe von Krefeld_Benrad_Sued_01).
6. **Schritt-Status „Blockiert“ wegen 2 von 1 758 gescheiterten Mails** – der ganze Schritt wirkt gesperrt, ohne Link zu den betroffenen Mails/Objekten und ohne „erneut senden“.
7. **„Eigene Regeln“ wirken nicht.** Alle 10 aktiven Regeln haben `wirkung=hinweis` („Import, Terminplan und Versand nicht“), darunter Kontaktverbote und die 1-WE-Regel. Das System kann also Eigentümer anschreiben, die laut freigegebener Regel nicht kontaktiert werden dürfen – Durchsetzung hängt an separat gepflegten Kontaktsperren/Einstellungen. Doppelte, überlappende Regeln (1-WE mandantenweit + projektweit) werden nicht erkannt.
8. **Optimistic Locking teils wirkungslos**: `vorgang/stopp` und `stopp/vorschlaege` senden fest `expected_version: 1`; `POST /agent/regeln` ohne Idempotency-Key.
9. **Label-Fehler**: Wert „Trupp-Tage“ auch bei Erkundung (Satz sagt „Erkunder-Tage“); Kapazität „buchbare Termine“ vs. „freie Termine“.
10. **Sendelimit-Konfiguration verstreut**: Vorlagen-Timing (Erinnerung, Erste Mail, Link) wird hier nur angezeigt, aber unter Einstellungen › Terminarten geändert; die Antwortfrist dagegen hier – zwei Orte für dieselbe Terminart.
11. **Lauf-Kennung nur 6 Zeichen** („Nr. 0b8bac“) – nicht eindeutig garantiert, nicht verlinkt.
12. **Informationsdichte**: Die Seite ist ein sehr langer Text-Leitstand (Desktop ~3 300 px, mobil ~4 800 px) mit vielen Server-Sätzen; keine Zusammenfassung, keine Kennzahl-Grafik; Admin-Namen werden in Hinweistexten offengelegt.
13. **Ladeverhalten**: Während das Playbook lädt, werden Stopp-Liste und Dauerlauf bereits ohne Schritt-Kontext gerendert; Fehler beim Laden von Importläufen/SharePoint-Hinweis werden stumm verschluckt.

### Import
1. **Historie unvollständig.** `GET /api/v1/imports` (`dump/api_v1_imports.json`, `merged/imports_alle.json`, `pages/imports/api_v1_imports_limit=100.json`) liefert genau **1** Lauf, das Protokoll kennt aber **13** `import_lauf`-Ereignisse (Krefeld 01.12., Duisburg 18.11., Oberhausen 11× im Oktober). Die über M365 importierten Läufe erscheinen nicht unter „Bisher importiert“ — gerade der Krefeld-Lauf mit 3 261 Fehlern fehlt.
2. **Hohe, unsichtbare Fehlerquote.** Krefeld-Lauf: 8 805 Zeilen, `angenommen` 5 544, `fehler` 3 261 (37 %) — laut Protokoll `import_lauf`; ohne Eintrag in der Historie ist die Korrekturliste für diesen Lauf nicht erreichbar.
3. **Quelle falsch beschriftet.** Client-Mapper `p2`/`du` (`index-Cc33NtZE.js`) macht aus jedem `source ≠ "upload"` „SharePoint“. Der Duisburg-Lauf hat `source: "m365"` und `herkunft: "Upload"`, angezeigt wird „SharePoint“, obwohl die SharePoint-Quelle nicht konfiguriert ist.
4. **Tabellen abgeschnitten.** Screenshot desktop: „Bisher importiert“ endet bei „3340 geles…“, Spalten „Zur Korrektur“/„Status“ unsichtbar; mobil nur „Datei“. Die Zuordnungstabelle nutzt sogar `overflow-hidden` (ImportBereich, Klasse `import-mapping__tabelle` im Container) → Inhalte werden abgeschnitten statt scrollbar.
5. **Mobiles Layout der M365-Karte kaputt:** Dateinamen brechen zeichenweise, Badge „importiert“ überdeckt Text (`mobil_12_import.png`).
6. **Pflicht-E-Mail widerspricht Telefon-Kontakten.** Im Upload-Pfad ist `contact_address` („E-Mail“) Pflicht (`qi` in `index-Cc33NtZE.js`), gleichzeitig existieren 1 196 Objekte mit Kanal `telefon` und das Arbeitsbuch zählt „nur per Telefon“. Ein reiner Telefon-Kontakt ist per Einzel-Upload nicht importierbar.
7. **Spalten-Legende flip-flop mit Massenwirkung.** Duisburg: zunächst „NE3b_Begehung = erkundet“ (655 Objekte erkundet laut Liste), dann Legende auf `keine` geändert → am 02.12. 967 Objekte zurück auf „offen“, 424 Sperren aufgehoben (`erkundung_laut_liste_zurueck`, `kontakt_sperre_aufgehoben` mit `grund: legende_geaendert`). Krefeld: KI schlug „NE3b Site Visit = erkundet“, „NE3b Inspection = bearbeitet“ vor, Nutzer wählte `keine` (`listen-fragen.json` → `zuordnung`). Kein Vier-Augen-Prinzip, keine Wirkungsgrenze trotz Tausender betroffener Objekte.
8. **Sperrgrund ohne Sperre.** 388 + 3 Objekte haben `kontakt_sperre_grund` „Farbe Gelb/Grün … (Teilfüllung)“, aber `kontakt_sperre = null` (`objekte_details.json`); weitere ~130 mit „Oberhausen · Farbe Türkis …: ausgekundet“ ohne Sperre → Grund wird beim Aufheben nicht bereinigt, Datenbild irreführend.
9. **Zeilenfarben-Legende weicht vom Kundenauftrag ab.** Kundendokument „Bot Standart Version 1.pdf“: Grün = Termin vereinbart, Gelb = ungültige Kontaktdaten, Rot = storniert. Umgesetzt: Grün = installiert, Gelb = terminiert zur Installation, Rot = nicht gebaut, dazu Orange/Lila und kundenspezifisches Türkis (#30555F/#274E58).
10. **Ungetypte Fremdfelder.** `extern_felder` sind Strings; Excel-Seriennummern bleiben roh (`hp: "46106.72…"`), Spalten werden semantisch falsch belegt (`install_kw: "09-18 Uhr"`, `ak_abgerechnet: "KW30"`). Datumsauswertung „gefüllt = erledigt“ ist damit fehleranfällig.
11. **Eigentümer-Art nicht erkannt.** Duisburg-Lauf: `eigentuemer_arten: {unbekannt: 3217}`; insgesamt 3 520 `unbekannt`.
12. **1-WE-Regel nur indirekt.** 3 653 1-WE-Objekte (40 %) werden importiert und zählen als „ohne Erkundung“ (Assistenten-Dialog im Screenshot: 1 043 statt 214 offene Objekte) — Statistiken und Nutzererwartung laufen auseinander.
13. **Dateigröße / Laufzeit.** Keine Größenprüfung im Client; Mappen bis 37 MB (`api_v1_m365_dateien.json` Duisburg 37 493 396 Byte); Import synchron im Request („bis zu einer Minute — bitte die Seite offen lassen“). M365-Dateien zeigen `letzter_fehler` „Microsoft 365 antwortet gerade nicht …“.
14. **Spalte mehrfach zuordenbar.** Im Zuordnungs-Select kann dieselbe Quellspalte mehreren Feldern zugewiesen werden; nur die KI-Vorbelegung prüft Doppelbelegung (`gN`).
15. **Zwei parallele Import-Wege mit unterschiedlichen Regeln.** Einzel-Upload (10 feste Felder, Pflicht-E-Mail, keine Farben, `farben_im_arbeitsbuch` als Abbruch) vs. Arbeitsbuch/M365 (40+ Felder, Farben, Fragen, Auto-Projekte). Nutzer muss vorab wissen, welcher Weg passt.
16. **Kontaktsperre per Namens-String.** Sperrliste speichert Freitext-Namen (`{"items":["…"]}`); Assistenten-Dialog dokumentiert Verwirrung („0 Objekte“ vs. „alle 377 gesperrt“).
17. **Seite überladen.** Pausierte Vorschläge und Kontaktsperrliste (fachlich „Kontaktsperren“) stehen ganz oben auf der Import-Seite, der eigentliche Upload erst nach vier Karten.
18. **Projekte werden ohne Rückfrage angelegt** (Arbeitsbuch, `projekte_angelegt`, 16 `projekt_angelegt`-Ereignisse mit `quelle: arbeitsbuch`), Namen direkt aus Polygon-Spalte (z. B. „…_modOxG“, „…_ext“).

### Excel
1. **Rückschreiben zerstört Installationsinformation.** Am 03.12.2026 wurden in Oberhausen 28 Zeilen von Grün `#92D050` („installiert und abgemeldet“, alle mit `gebaut` + `installationsdatum` gefüllt) und 3 Zeilen von Rot `#FF0000` auf Orange `#FFC000` umgefärbt, in Krefeld 5 Zeilen von Gelb auf Orange. Ursache: Listenabgleich setzt den Cockpit-Status auf „erkundet“ (das Cockpit kennt dort keinen höheren Stand), der Writer färbt dann auf die Farbe dieses Status – ein „Downgrade“ der Kundenlegende (Protokoll `listenabgleich` 16:04 → `m365_rueckschreiben` 16:09).
2. **Unbekannte Farben sperren standardmäßig.** Jede Füllung außerhalb der Legende wird als „bereits bearbeitet“ gelesen („nicht in TLIs Legende – sperrt“). Beleg: Türkis-Markierungen und hellgrau mussten nachträglich umgedeutet werden; 263 Farbsperren am 18.11. aufgehoben, 967 Objekte am 02.12. per Betrieb `legende_geaendert` zurückgesetzt – hohe Fehlsperr-Gefahr bei Design-Farben.
3. **Zwei getrennte Farbkonfigurationen** (Lesart je Datei unter „Zeilenfarben“, Schreibfarben je Blatt unter „Zurückschreiben“) mit eigener Versionierung – inkonsistent konfigurierbar; `PUT …/zeilenfarben` sendet zudem immer `expected_version:1` (kein echtes Optimistic Locking).
4. **Veraltete Status in der Dateiliste.** Duisburg zeigt am 07.12. noch den Fehler vom 09.11. („Microsoft 365 antwortet gerade nicht …“) und „geändert 09.11.2026“, obwohl seitdem importiert (18.11.) und täglich geschrieben wurde; `zuletzt_geprueft_am`/`letzter_fehler`/`geaendert_am` werden durch Import/Writer nicht aufgefrischt. Kein Polling auf der Seite.
5. **Konflikte nicht abgearbeitet / schlecht sichtbar.** „Heute“ meldet 98 Excel-Konflikte, aber die Konfliktliste steckt im Panel je Datei; es gibt keine dateiübergreifende Queue-Ansicht, keine Liste für `offen`/`fehler` (nur Zähler), keinen Retry-Button, keine Massenentscheidung.
6. **Auftrags-API ohne Paging:** `GET /m365/rueckschreiben/auftraege` ohne Filter liefert hart die 200 neuesten (Dump endet am 04.12.); UI zeigt maximal 20 „zuletzt eingetragen“.
7. **Rollen-Enum ungenutzt:** Alle Dateien stehen auf `rolle=unbestimmt`; `objektliste`/`arbeitsbuch` lassen sich auf der Seite nicht setzen, „Heute“ fordert aber „3 geteilte Listen warten darauf, dass Sie sagen, was sie sind“ – Sackgasse.
8. **Ignorieren-Ping-Pong:** Protokoll zeigt mehrfaches ignorieren/zurück innerhalb von Minuten (z. B. 09.11. 00:14–00:26, 4 Wechsel) – Button ohne Bestätigung direkt neben „Zeilenfarben“.
9. **Große Dateien scheitern:** Boxler (34,5 MB) und Duisburg (37,5 MB) liefen in M365-Timeouts („Microsoft 365 antwortet gerade nicht“); Boxler wurde nie gelesen (0 Blätter).
10. **Rechteprüfung uneinheitlich im Client:** Dateikarte reicht `darfVerwalten` nicht an die Buttons durch – Projekt ändern/Ignorieren/Import-Start sind für jede Rolle klickbar (nur Server kann schützen); „Excel behalten“ darf jeder, „Überschreiben“ nur Verwalter.
11. **Eigene Spalten schalten Rückschreiben ohne Vorschau ein** (Protokoll `m365_rueckschreiben_an` mit `quelle:eigene_spalten` in derselben Sekunde), während der manuelle Weg eine frische Vorschau erzwingt; direkt danach massenhaftes Färben (Krefeld 582 Zeilen am 01.12., Duisburg 2 239 Zeilen am 19.11.).
12. **Statustexte uneinheitlich:** Mock-/Standardtexte („offen“, „angeschrieben“) weichen von den real geschriebenen („in Terminierung“) ab; geleerte Zellen statt eines Status „offen“ – für Kunden nicht unterscheidbar von „nie angefasst“.
13. **Datei↔Projekt-Zuordnung ist grob:** Datei „Krefeld“ ↔ Zeilen in 7 Krefeld-Polygonprojekten; das Select suggeriert eine 1:1-Zuordnung.
14. **Zahlenwidersprüche:** Kunde zählt in seiner Excel 214 offene Objekte, Cockpit 1 043 (1-WE-Objekte zählen als „ohne Erkundung“); Agent nannte zuerst falsch, NE4 Site Visit werde nicht gelesen (Chat-Verlauf im Screenshot).

---

### Korrekturliste, Tagesreport, Protokoll
**Korrekturliste**
1. **Quelle falsch beschriftet:** Der einzige Lauf hat `source = "m365"`, die Korrekturliste kennt nur `upload` und mappt alles andere auf „SharePoint-Snapshot“; die Laufliste meldet gleichzeitig `herkunft = "Upload"`. Drei verschiedene Aussagen für denselben Lauf (`daten/dump/api_v1_imports.json`, Korrekturliste-*.js Quelle-Map).
2. **Nicht projektbezogen:** Der Screen steht unter „Korrekturliste · Mittelmeiderich“, zeigt aber den Gesamtimport `Duisburg_Auskundung_Bot.xlsx` (3 340 Zeilen, 6 Projekte, `projekt_id = null`). Ein Projekt-Kontext wird suggeriert, der nicht existiert.
3. **Nur ein Lauf sichtbar:** `/api/v1/imports` liefert 1 Lauf, im Protokoll stehen aber 13 `import_lauf`-Events. Ältere Läufe (und ihre Fehler) sind in der UI nicht erreichbar; die Lauf-Auswahl erscheint erst ab 2 Läufen.
4. **Zeilen-Gesamtzahl ist geschätzt:** „gesamt“ wird im Client aus `row_count` + fehlerhaften Zeilen berechnet statt vom Server geliefert (`zusammenfassung.zeilen` wäre vorhanden). Abweichung, sobald eine Zeile mehrere Befunde oder `missing_column` hat.
5. **Datei-Befunde mit `row = 0` außer `snapshot` werden still verworfen** (Filter `row > 0`).
6. **Kein Weg zur Korrektur im System:** Nur Hinweis „im SharePoint korrigieren und erneut importieren“; kein Direktlink zur Excel-Zeile (obwohl `web_url` bei M365-Dateien existiert), kein Export der Fehlerliste, kein Filter nach Feld/Code (122 von 123 Befunden sind „Pflichtfeld fehlt“).
7. **„Ansprechpartner fehlt“ als Pflichtfehler** verwirft ganze Objekte (95 Zeilen), obwohl eine E-Mail vorhanden sein kann – fachlich hart; Objekte fehlen dann komplett statt als „Kontakt klären“ zu erscheinen.
8. **Pausiert-Satz widersprüchlich** (Server-Text im Screenshot): „1 pausierter Vorschlag … gilt wieder … Bei 0 laufen die Erinnerungen weiter …, bei 1 nicht. 1 pausierter Vorschlag gilt nicht wieder … Storniert wird nichts“ – Zahlen-Stakkato mit „Bei 0 …“ ist unverständlich.
9. **Gesperrte Objekte gekürzt auf 500** (von 1 769) ohne Paging; nur Filter als Ausweg.
10. **Gruppen-/Vorschlags-Mutationen senden `expected_version: 1` konstant** – faktisch keine optimistische Sperre.
11. **Vermischung:** Import-Fehler und Kontaktsperren auf einem Screen namens „Korrekturliste“; Sperren haben mit Korrektur der Quellliste nur indirekt zu tun.

**Tagesreport**
12. **Kein Datumswähler:** Der Screen übergibt nie ein Datum → nur „heute“ sichtbar, obwohl die API historische Reports und Versionen liefert (Archiv 67 Tage). Alte Excel-Stände sind in der UI nicht abrufbar.
13. **„Termine“ zeigt nur Installationstermine**, Erkundungstermine nur in der separaten Erkundungstabelle; Status-Kacheln („Terminiert 0“) beziehen sich nur auf Installation, während daneben „Zugesagt 200“ steht – verwirrend ohne Überschrift „Installation“.
14. **„Erkundet“ > „Zugesagt“** (2 287 vs. 362), weil „erkundet laut Liste“ mitgezählt wird – ohne Erklärung oder Aufschlüsselung.
15. **„Braucht dich“-Hinweis veraltet:** „2 Objekte am Limit beim Erneuern (Lauf vom 04.12.2026 …)“ erscheint unverändert in jedem Report bis 07.12., ohne Link auf die betroffenen Objekte (`ziel` wird nie geliefert).
16. **Excel-Datentypen:** Spalte `WE` als Text („4“), `WE bestätigt` gemischt Text/Zahl; Telefonnummern als Text ohne Format; Spalte „Kontakt“ vermischt Name und E-Mail in einer Zelle.
17. **Excel enthält alle 9 157 Objekte inkl. personenbezogener Daten** auch bei reiner Statusfrage; keine Zugriffs-/Weitergabehinweise.
18. **Download erzeugt Protokolleintrag**, aber ohne Personenname (Anzeige „Cockpit“ statt Nutzer); GET mit Seiteneffekt.
19. **„Heute automatisch erledigt“ enthält Kennzahlen** („Mails je Zusage“, „keine Datengrundlage“), die keine erledigten Aufgaben sind; drei der vier Kennzahlen waren über den gesamten Zeitraum „keine Datengrundlage“.
20. **Regenerieren ohne Diff:** Version 12 am 27.10. – man sieht nicht, was sich zwischen Versionen geändert hat.

**Protokoll**
21. **52 von 105 Ereignisarten ohne Label** (53 % aller Einträge, 11 220 von 21 180), darunter die häufigste `m365_rueckschreiben` (7 985) sowie `erkundung_angefragt`, `erkundung_terminiert`, `erkundung_erfasst`, `listenabgleich`, `projekt_angelegt`: Anzeige des Rohschlüssels (Screenshot: „tagesreport_download“) und **nicht im Art-Filter wählbar**.
22. **28 Labels für Arten, die nie vorkommen** – tote Filteroptionen.
23. **Nur 200 Einträge**, `next_cursor` ignoriert; kein Datums-, Objekt-, Projektfilter, keine Suche, kein Export. Ältere Ereignisse sind im UI unerreichbar.
24. **Akteur `erkunder`** (99 Einträge) wird zu „Automatisch“ umgemappt – Erkunder-Eingaben sehen wie Systemaktionen aus.
25. **Alle `inbound_*` heißen „Antwort eingegangen“**, auch Bounces und Kalenderantworten.
26. **`lifecycle_purge` umfasst die Tabelle `audit_events`** – das Revisionsprotokoll selbst unterliegt der Löschroutine (bisher 0 gelöscht, Regel unbekannt).
27. **Protokoll ignoriert die Projektauswahl** im Header (kein `projekt_id`-Parameter), während alle Nachbar-Screens projektgefiltert sind.


## 6. Verbesserungsvorschläge

### Projekte
- Kennzahlen eindeutig definieren und als Zerlegung darstellen (z. B. Objekte = anschreibbar + gesperrt + ohne Kontakt + unter WE-Schwelle + in Bearbeitung + erledigt) mit Tooltip-Definition je Zähler; „Terminiert“ nach Phase trennen.
- Hauptprojekte als eigene Gruppen-Karte mit aggregierten Zahlen und eingeklappten Unterprojekten; Abzeichen „Hauptprojekt“/„Unterprojekt von …“.
- Konsistenzprüfung serverseitig: Phasen-Buckets müssen `objekte` (abzüglich dokumentierter Ausschlüsse) ergeben; Abweichung als Warnung.
- Echte Versionen auch für `me/projekt` und Sperren-Aufheben (oder Endpunkte ohne Versionsfeld, wenn nicht nötig).
- Freigabe-Dialog: Spalte „bereits freigegeben“, Vorschau-Zahl, Filter „nur vollständig erkundete Straßen“.
- Listenansicht/Tabelle mit Suche, Sortierung (nach Fortschritt, offen, gesperrt) und Statusfilter; Karten optional kompakt.
- „Wieder aktiv“ mit Rückfrage inkl. Wirkung (wie viele Objekte wieder angeschrieben würden).
- Einheitliches Verhalten bei Projektwahl (bleiben oder springen – konfigurierbar).
- Vollständige Namen per Tooltip/Umbruch; mobil Projektwahl als Vollbild-Liste.

### Playbook
- Projektfilter konsistent für beide Terminarten (Server + Client) und für Läufe/Versandliste; Terminart-Filter auf allen Listen.
- Vorlagen-Soll aus der tatsächlichen Vorlagenliste je Terminart ableiten; „x von y“ nie > 100 %.
- Kapazitätsfehler differenzieren: „kein Erkunder“, „kein Einsatzfenster für dieses Projekt“, „Fenster ohne freie Slots“ – mit Direktlink zur richtigen Einstellung.
- „Bereit“-Zahlen nach denselben Regeln wie der Entwurf berechnen (Freigabe, Sperren, WE-Schwelle) und als Trichter darstellen.
- Gescheiterte Mails verlinken (Liste + Retry), Status „Achtung“ statt „Blockiert“, solange Versand weiterläuft.
- Regel-Engine: Kontaktverbote und WE-Schwellen als strukturierte, erzwungene Regeln (Typ, Parameter, Geltung) statt Freitext; Freitextregeln nur als Assistenten-Kontext, klar getrennt und mit Hinweis „nicht erzwungen“ in der UI; Dublettenprüfung.
- Echte Versionen für Stopp/Storno; Idempotency überall.
- Alle Terminart-Parameter (Timing, Antwortfrist, Sendelimit, Wegeplanung, Dauerlauf) an einem Ort, mit Vorschau der Auswirkungen.
- Kompakte Fortschrittsleiste über den 6 Schritten; Details aufklappbar.

### Import
1. **Ein einziger Import-Assistent** (Wizard) für alle Quellen (Upload, M365, SharePoint-Ordner): Quelle wählen → Blätter → Spalten-Zuordnung (eine gemeinsame Feldliste) → Legende/Farben → Folgen-Vorschau → Bestätigen → Ergebnis. Arbeitsbuch- und Einzel-Upload-Pfad zusammenführen.
2. **Jeder Import-Lauf in der Historie**, unabhängig von der Quelle; Spalte „Quelle“ korrekt (`upload`/`m365`/`sharepoint`), Link je Lauf auf seine Korrektur-Zeilen; Filter nach Datei/Projekt.
3. **Kontaktdaten-Pflicht fachlich:** Pflicht = mindestens ein Kanal (E-Mail *oder* Telefon), nicht E-Mail fix.
4. **Legenden-Änderungen absichern:** Vorschau mit Grenzwert (z. B. > 100 betroffene Objekte → Freigabe durch zweite Person), Versionierung der Legende mit „Zurück zu Version n“.
5. **Typisierte Fremdfelder:** Spaltenformat (Datum/Ja-Nein/Zahl/Text) beim Mapping festlegen; Excel-Seriennummern in Datum wandeln; Rohwert zusätzlich speichern.
6. **1-WE-Regel als Projekt-/Mandanten-Regel sichtbar** im Import-Ergebnis („{n} Objekte mit < 2 WE: importiert, werden nicht angeschrieben“) und in Statistiken getrennt ausweisen; optional „nicht importieren“.
7. **Asynchrone Import-Jobs** mit Fortschritt (Status `running` existiert bereits), Größenlimit und klarer Meldung im Client.
8. **Kontaktsperre über Kontakt-Entität** (normalisierter Firmen-/Personen-Schlüssel, E-Mail-Domain), nicht über Freitext.
9. **Sperrgrund-Konsistenz:** Grund nur bei aktiver Sperre speichern; Historie der Sperren im Objektprotokoll.
10. **Responsives Layout** nach CLAUDE.md §XI: Tabellen als Karten unter 640 px, Dateinamen mit `break-words`/Ellipsis, Badges nicht absolut überlagernd.
11. **Seitenstruktur:** Upload/Quellen oben, Rückfragen als eigener Bereich „Klärungen aus Listen“ mit Zähler-Badge; Pausierte Vorschläge auf „Kontaktsperren“ verschieben, hier nur verlinken.
12. **Projektanlage im Arbeitsbuch bestätigen lassen** (Liste neuer Projektnamen mit Umbenennen/Zusammenführen vor Import).
13. **Farblegende je Kunde konfigurierbar** und mit dem Kundenauftrag abgleichen; Legende in der Original-Datei als Blatt dokumentieren.
14. **Doppelbelegung einer Quellspalte im Mapping verhindern** oder explizit warnen.

### Excel
1. **Statusrang statt Statusfarbe:** Beim Färben nie auf eine „niedrigere“ Legendenfarbe zurückgehen (Rangfolge keine < orange < gelb < grün; rot/lila als Seitenzweige); Konflikt statt Downgrade.
2. **Unbekannte Farben = „ungeklärt“ statt Sperre**, mit Pflicht-Rückfrage beim ersten Import und Vorschau der Folgen (Anzahl Sperren/aufgehobene Vorschläge) vor Wirksamwerden.
3. **Eine Farbkonfiguration je Datei** (Lesen und Schreiben in einer Tabelle, optional Blatt-Overrides), echte Versionierung.
4. **Globale Rückschreib-Queue** als eigene Sub-View: Filter Datei/Blatt/Status/Spalte/Zeitraum, Paging, Massenaktionen („Excel behalten“/„Überschreiben“), Retry für `fehler`, Fehlermeldungstext, Export.
5. **Datei-Gesundheit live:** Status-Badges aus letztem Lesen/Schreiben (z. B. „zuletzt geschrieben vor 3 min“, „Fehler seit …“), automatische Fehler-Rücksetzung, Polling/Server-Sent-Events.
6. **Rolle einer Datei setzbar** (Objektliste / Arbeitsbuch / Ignorieren) inkl. Erklärung; „Heute“-Hinweise verlinken auf genau diese Aktion.
7. **Große Dateien**: Lesen per Graph-Range/Workbook-Session in Blöcken, Retry mit Backoff, Fortschrittsanzeige.
8. **Gleiche Sicherheitskette für alle Einschaltwege**: Auch „eigene Spalten anlegen“ erst nach Vorschau aktivieren; Schwelle (z. B. > 20 Zeilen) mit Freigabe wie beim Agent.
9. **Konfigurierbare, dokumentierte Statustexte** mit Kunden-Default („offen“, „angefragt“, „terminiert“, „erkundet“, „abgesagt“) statt Leeren.
10. **Projektzuordnung je Zeile transparent machen** (Datei → n Projekte, Verteilung anzeigen).
11. **Bestätigung bzw. Undo für „Ignorieren“**.
12. **Rollenbasierte UI** konsistent (Buttons ausblenden/deaktivieren mit Tooltip).

---

### Korrekturliste, Tagesreport, Protokoll
- Korrekturliste: Lauf-Historie mit allen Läufen (Datei, Blatt, Quelle korrekt, Zeitpunkt, Kennzahlen aus `zusammenfassung`), Filter nach Feld/Code, CSV/Excel-Export, Deep-Link zur Zeile in der Excel (Graph `web_url` + Zellbezug), Server-seitige Zeilenzahlen. Fehlenden Ansprechpartner als **Warnung** (Objekt anlegen, „Kontakt klären“) statt Ausschluss, konfigurierbar je Datei.
- Sperren als eigener Screen „Sperren & Pausen“ mit echtem Paging, Suche, Mehrfachauswahl, Sperrhistorie je Objekt; echte Versionsprüfung bei Sammelaktionen (Stand-Hash wie bei `aufgaben_stand`).
- Pausiert-/Fortsetzungs-Texte im Client aus strukturierten Zahlen bilden, mit sauberer Pluralisierung, ohne „Bei 0 …“-Sätze.
- Tagesreport: Datumswähler + Versionsliste, Diff zur Vorversion, klare Gliederung „Erkundung“ / „Installation“, Aufschlüsselung „erkundet (Termin) / erkundet (laut Liste)“, „Braucht dich“ mit Objektlinks und Ablauf (nur aktuelle Läufe), Kennzahlen getrennt von „automatisch erledigt“. Excel mit typisierten Zahlen, getrennten Spalten Kontaktname/E-Mail, optional ohne Personendaten; Download-Logging mit Nutzer.
- Protokoll: vollständiger Label-Katalog aus einer gemeinsamen Enum-Quelle (Server liefert Labels oder Katalog-Endpunkt), Cursor-Paging/Endlos-Scroll, Filter Zeitraum/Projekt/Objekt/Akteur-Typ, Volltextsuche, Export, Gruppierung massenhafter System-Events (z. B. 7 985 Rückschreibungen pro Lauf zusammenfassen), Akteur `erkunder` korrekt; Audit-Events von der Löschroutine ausnehmen oder Aufbewahrungsfrist dokumentieren.


## 7. Offene Fragen

### Projekte
- Exakte serverseitige Definition von `anschreibbar`, `terminiert`, `erledigt`, `ohne_email` (Phase? Kontaktart? WE-Schwelle?).
- Welche Wirkung hat `kopie_von` genau (Auftritt + Vorlagen kopieren oder verknüpfen/erben?).
- Setzt der Server bei `status`-Wechsel zusätzlich Läufe/Dauerläufe zurück (das Playbook deutet „Lauf lässt es aus“ an), und wird `ruht_seit` beim Reaktivieren gelöscht?
- Was genau „ersetzen“ bzw. „umbuchen“ die Folgen eines Hauptprojektwechsels (neue Mails an Eigentümer?).
- Kann ein Hauptprojekt eigene Objekte haben (im Archiv immer 0)?
- `GET /api/v1/me/projekt` existiert? (im Archiv nur PUT genutzt; Wert kommt über `GET /projekte`).
- Wann ist `erkunder_angelegt` false und welche Rolle spielt `betriebsfreigabe` bei Tourtagen?

### Playbook
- Ist das mandantenweite Installations-Playbook Absicht (eine Installations-Pipeline für alle) oder Bug?
- Wie berechnet der Server `offen_per_mail` vs. Anrufliste (520 „telefonisch“) und `unter_erstkontakt_ab_we` – wo wird „Erstkontakt ab WE“ eingestellt (Einstellungen?) und mit welchem Wert?
- Welche Regeln können `wirkung=einstellung` werden (welche Einstellungen sind „umsetzbar“), und wie sieht die Umsetzungskarte aus?
- Werden Agent-Playbooks (Markdown-Abläufe) vom Assistenten automatisch befolgt oder nur als Kontext gelesen? (Archiv: keine vorhanden.)
- Bedeutung von `repariert`, `gebuendelt` (Sammelmails) und `laufende_leitern_andere_art` im Detail.
- Exakte Uhrzeit/Frequenz des Dauerlaufs (Archiv: 08:00 an Werktagen) und ob Feiertage berücksichtigt werden.
- Wie verhält sich `expected_version = einstellungen_version` beim Start, wenn ein anderer Admin parallel eine Regel ändert (wird jeder Start dann abgewiesen)?

### Import
1. Nach welchem Schlüssel erkennt der Server ein bestehendes Objekt beim Re-Import genau: `extern_id`, normalisierte Adresse, oder beides (Priorität)? Wie wird die Adresse normalisiert (Str./Straße, Hausnummer-Zusätze, Groß/Klein, Leerzeichen)? (Serverseite nicht im Archiv.)
2. Warum liefert `/api/v1/imports` nur einen Lauf — Filter auf `source`/Art, Aufbewahrung (`lifecycle_purge` zählt `import_mapping_entscheidungen`, nicht Läufe) oder Bug?
3. Welche Fehler machten 3 261 Krefeld-Zeilen ungültig (nur `fehler`-Zahl im Protokoll)?
4. Wie wird `eigentuemer_art` abgeleitet (Firmenname-Heuristik, KI)? Warum bei Duisburg komplett „unbekannt“?
5. Woran gleicht die Kontakt-Sperrliste Objekte ab (exakter Name in Kontakt, Zusatzkontakt, Firma)?
6. Was genau bewertet die KI in `jev_spalten`/`jev_sperren` (Modell, Prompt, Schwellwert 80 % fest)? Soll das übernommen werden?
7. Gilt das Rückschreiben in die Originaldatei (Statusspalten, Farben) als Pflicht-Feature der Neuentwicklung oder genügt Export?
8. Sollen Server-Skripte (`liste-abgleichen.sh`, `bereits-bearbeitet.sh`, Quelle „Auftraggebersystem“) als geplante Jobs mit UI-Sichtbarkeit nachgebaut werden? Welche Datenquelle nutzt „Auftraggebersystem“?
9. Ist die SharePoint-Ordner-Beobachtung („Neue Listen“) produktiv je genutzt worden (im Archiv nicht konfiguriert, `listen` leer)?
10. Sollen 1-WE-Objekte überhaupt importiert werden (Kunde: „gehören nicht zu unserem Ausbau“) oder nur zur Vollständigkeit?
11. Welche Rolle darf importieren? Im Code sind Arbeitsbuch-„Original“-Einrichtung und Terminplan-Freigabe an `darfVerwalten` (Admin) gebunden, der Import selbst nicht explizit.
12. Ist die abweichende Farblegende (vs. „Bot Standart Version 1.pdf“) mit dem Kunden abgestimmt (Checkbox „Die Bedeutung ist mit TLI abgestimmt“ existiert)?

### Excel
1. Welche Rechte hat die Rolle des Nutzers konkret (`darfVerwalten`)? Server-seitige Durchsetzung für Projekt/Ignorieren/Import ist aus dem Archiv nicht ersichtlich.
2. Retry-Strategie des Writers bei `fehler` (Anzahl Versuche, Backoff, Auflösung durch Nutzer?) – im Archiv kein einziger Fehler-Auftrag.
3. Was genau löst `Terminstatus (Assistent) = „Kontakt ungültig“` aus (Mail-Bounce? fehlende Adresse?) und welche weiteren Terminstatus-Texte sind serverseitig vorgesehen (Installation)?
4. Welche Zellen werden beim Färben ausgespart (z. B. Spalte L oder AC–AE in Duisburg)? Vermutung: Zellen mit eigener abweichender Füllung – Bestätigung nötig.
5. Wie wird `vorschlaege` (Suche nach Dateien / Freigabe-Mails) befüllt, wenn `excel_neue_dateien=false` ist? Im Archiv immer leer.
6. Soll der Writer jemals Installationsfelder schreiben (Termin (Assistent), gelb/grün/rot) – Format und Trigger für Installation sind nur konfiguriert, nie beobachtet.
7. Gilt die Farb-Lesart für alle Blätter einer Datei auch dann, wenn ein Blatt (Oberhausen „Oberhausen“) nur als Markierungsquelle für Objekte eines anderen Blatts dient? (Sperrgründe „Oberhausen · Farbe Türkis …“ an Objekten aus „Oberhausen(<Vorname>Tool)“.)
8. Sollen Kundenspalten wie „NE4_Begehung = ja“ künftig ebenfalls als „erkundet“ zählen (Kundenwunsch im Chat), und wer pflegt die Spalten-Legende (`spalten_legende_gesetzt`)?
9. Wie lange bleibt eine Vorschau gültig nach Dateiänderungen durch den Kunden (nur 24 h oder auch bei Änderung der Excel-Version)?
10. Datenschutz: Darf das Assistenten-Konto weiterhin `Mail.Read` und `Calendars.ReadWrite` haben, wenn nur Excel benötigt wird?

### Korrekturliste, Tagesreport, Protokoll
- Warum liefert `/api/v1/imports` nur einen Lauf? (Löschung über `import_lauf_entfernt`, Filter nach Fehlern oder nur jüngster je Datei?)
- Uhrzeit/Trigger der automatischen Report-Erzeugung ist nur aus `generated_at` ableitbar: immer 04:00 UTC, also 06:00 Uhr bis 24.10. (Sommerzeit) und 05:00 Uhr ab 25.10. Ob „UTC fest“ gewollt war oder ein Zeitzonen-Fehler ist, bleibt offen; im Neubau fest auf Ortszeit Europe/Berlin planen.
- Wer bekommt den Tagesreport (Mailversand an Auftraggeber?) – im Archiv kein Versand-Event sichtbar.
- Aufbewahrungsregeln von `lifecycle_purge` je Tabelle (insbesondere `audit_events`) sind serverseitig, nicht im Archiv.
- Ob der Server `?art=` auch für ungelabelte Arten filtert, ist nicht prüfbar.

