# 03 – Kalender, Planung & Ressourcen (Funktionsspezifikation, Parität mit TLI Cockpit)

Stand: Auswertung des Read-only-Archivs vom 07.12.2026 (Screenshots + Bildschirmtexte, lesbares Frontend-Bundle, API-Dumps, Kalender-Exporte, Protokoll, Kundenanforderungs-PDFs).
Bereich: Kalender (Erkundung/Installation), Kalender-Exporte (CSV/ICS/PDF), Aushang, Erkunder (inkl. Einsatzfenster, Abwesenheiten, Tageslinks), Trupps & Kapazität (WE- und Stundenmodell), Terminarten, Aufwand, automatische Terminplanung (Entwurf/Freigabe, laufend fortsetzen, Regeln, Stopp), Installation freigeben.

Konventionen dieses Dokuments
- Personen werden nur als Rolle genannt: „Erkunder A“ (aktiv, Legacy-Arbeitszeit), „Erkunder B“ (aktiv, Tageszeitplan), „Erkunder C“ (deaktiviert), „Disponent“, „Admin“. Adressen: `<Straße 1>`, Eigentümer: `<Eigentümer>`.
- UI-Labels stehen in „…“, Feldnamen/Enum-Werte/Endpunkte in `code`.
- „Mock“: Jede `*-mock-*.js`-Datei wird **nur** geladen, wenn das Frontend im Modus `mock` läuft (keine API-URL konfiguriert, Entwicklungs-/Demomodus). Der Produktionsbuild läuft mit `VITE_POLICY_API_SAME_ORIGIN=1` im Modus `api` – **alle hier beschriebenen Screens nutzten im Live-Betrieb die echte API**. Die Mocks sind trotzdem wertvoll, weil sie serverseitige Validierungen und Fehlercodes nachbilden (siehe jeweils „Hinweis aus Mock“).
- Alle Schreibaufrufe senden `Idempotency-Key` (UUID, bei Netzwerk-/Serverfehler für den Wiederholversuch beibehalten, sonst verworfen) und in der Regel `expected_version` (optimistisches Sperren; Fehler `stale_object`/Art `veraltet` → neu laden + Meldung).
- Zeitzone überall `Europe/Berlin`; Datumswerte `YYYY-MM-DD`, Zeitpunkte ISO-8601 mit Offset, Dauern ISO-8601 (`P30D`, `PT15M`) bzw. Go-Format in manchen Antworten (`48h0m0s`).

---

## 1) Übersicht der Screens

| # | Screen / Teilansicht | Ort in der Navigation | Archiv-Belege |
|---|---|---|---|
| S1 | **Kalender** – Terminart „Erkundung“/„Installation“ × Ansicht „Monat“/„Woche“/„Tag“, Filterleiste, „Weitere Filter“, Exporte | Objekte › „Kalender“ (Tab neben „Liste“) | desktop_05, desktop_50_* (4 Varianten), mobil_05; `Kalender-*.js`; dumps `api_v1_kalender_*`, `daten/kalender*` |
| S1a | Dialog „Termin“ (Termin-Details) | Klick auf Termin im Kalender (alte Oberfläche) | `Kalender-*.js` |
| S1b | Dialog „Termin umbuchen“ | aus S1a „Umbuchen …“ | `UmbuchenDialog-*.js` |
| S2 | Button „Kalenderdatei (ICS)“ je Objekt | Objektansicht (Terminbereich) | `Kalenderdatei-*.js`, `klient-*.js` |
| S3 | **Aushang-Liste** | Objekte › „Aushang“ (Tab) | desktop_06, mobil_06; `AushangListe-*.js`, `aushang-*.js`, `aushang-mock` |
| S4 | **Einstellungen › „Termine & Trupps“** (Zeitfenster, Trupps, WE-Regel, Kapazität in Stunden + Umstellung, Frühester Termin, Vorschläge erneuern, Erstkontakt, Anrufliste, Dokumente, Wellen, Sperrzeiten, Feiertage, Kapazität erzeugen) | Einstellungen | desktop_18, mobil_18; `CockpitApp-*.js`, `einstellungen-*.js`, `Trupps-*.js`, `KapazitaetStunden-*.js`; dumps `api_v1_einstellungen.json`, `api_v1_kapazitaet_trupps.json` |
| S5 | **Einstellungen › „Terminarten“** (Installation, Erkundung, Schalter „Erkundung terminieren“) | Einstellungen | desktop_21, mobil_21; `Terminarten-*.js`, `terminarten-*.js`; dump `api_v1_terminarten.json` |
| S6 | **Einstellungen › „Erkunder“** (Liste, Formular, „Einsatzplanung“ mit Einsatzfenstern/Abwesenheiten, „Tageslinks“) | Einstellungen | desktop_22, mobil_22; `Erkunder-*.js`, `erkundung-*.js`, `erkunder-mock`, `einsatzplanung-mock`; dumps `api_v1_erkunder*.json`, `api_v1_einsatzfenster.json`, `daten/erkunder/*` |
| S7 | **Einstellungen › „Aufwand“** (Faustformel, Erfahrungstabellen, Vergleich) | Einstellungen | desktop_23, mobil_23; `Aufwand-*.js`, `aufwand-*.js`, `aufwand-mock`; dumps `api_v1_aufwand_*` |
| S8 | **Projekt-Phasen + „Installation freigeben“** (Fortschritt Erkundung/Installation je Projekt) | Projekte (Karte je Projekt) | `ErkundungTerminierenPhasen-*.js` |
| S8a | „Tourtage“ je Hauptprojekt (Schalter) | Einstellungen › Absender je Projekt | `EinstellungenBereich-*.js` |
| S9 | **Terminplan** im Playbook: Entwurf/Freigabe, „Regeln für den Terminplan“, „Terminplan laufend fortsetzen“, „Terminplan stoppen“, „Erkunder in diesem Projekt“ (Einsatzplan) | Playbook (Art Installation/Erkundung) | `Playbook-*.js`, `useTerminplanFreigabe-*.js`, `terminplanEntwurf-*.js`, `playbook-*.js`, `terminplan-*-mock`; dumps `api_v1_playbook*.json`, `api_v1_playbook_regeln.json`, `api_v1_vorgang_laeufe.json`, `api_v1_einsatzplan_*.json` |
| S10 | Dialog „… als erledigt melden?“ mit Stunden (Rückmeldung Installation) | Objektansicht / Kalender | `EinsatzStunden-*.js`, `index` (`uy`) |
| – | Nicht im Archiv: öffentliche **Buchungsseite** für Eigentümer (`basis_url` = eigene Termin-Domain), **Erkunder-Tageslink-Seite** (Handy), PDF-Layouts Info-Blatt/Aushang | – | nur indirekt (Texte, Protokoll) |

Zähler: 10 Screens + 4 Dialoge/Teilansichten, 55 Endpunkte (Abschnitt 4), 92 Regeln (Abschnitt 3.3, R1–R92).

---

## 2) Screens im Detail

### S1 Kalender

**Zweck.** Übersicht aller Buchungen (Vorschläge, bestätigte, abgesagte, erledigte Termine) je Terminart, je Trupp bzw. Erkunder; Freikapazität je Tag; Absprung ins Objekt; Umbuchen; Exporte für externe Kalender und Aushänge.

**Layout (Desktop ≥ 768 px).**
1. Titel „Kalender“ (entfällt, wenn eingebettet in Objekte-Tabs).
2. Zeile 1: Umschalter „Erkundung“ | „Installation“ (nur sichtbar, wenn Schalter `erkundung_aktiv` an; sonst immer Installation). Umschalter „Monat“ | „Woche“ | „Tag“. Rechts Exportgruppe: „CSV“, „Kalenderdatei (ICS)“, „Aushänge (PDF)“.
3. Zeile 2: Navigation „‹“ (Zurück), „Heute“, „›“ (Vor); Titel des Zeitraums (Monat: „Dezember 2026“; Woche: „07.12. – 13.12.2026“; Tag: „Montag, 07. Dezember 2026“, mobil kurz „Mo., 07.12.2026“); Auswahl „Trupp“ bzw. „Erkunder“ (Select); Zähler „N Termine“; Button „Weitere Filter“; Ladeindikator „Wird geladen …“.
4. Optional Filterpanel (S1 „Weitere Filter“).
5. Meldungen (Erfolg: „<Datei> wurde heruntergeladen.“, „Der Termin wurde umgebucht.“; Warnung: „1 Aushang fehlt darin.“/„N Aushänge fehlen darin.“; Fehler mit „Neu laden“/„Erneut“).
6. Kalenderfläche (Monat/Woche/Tag).

**Standardansicht.** Desktop: „Monat“; Bildschirm < 768 px: „Tag“. Start-Anker = heute (Berlin). Standardart: „Installation“ (auch wenn Erkundung aktiv).

**Zeiträume.** Monat = 1. bis Monatsletzter (Raster ab Montag der ersten Woche, max. 6 Wochenzeilen; Tage außerhalb des Monats grau „fremd“, gedämpft). Woche = Montag–Sonntag der Ankerwoche. Tag = Ankertag. „‹/›“ springt je Ansicht um 1 Monat/7 Tage/1 Tag. „Heute“ setzt Anker auf heute.

**Personen-/Trupp-Auswahl („Trupp“ bzw. „Erkunder“).**
- Monat und Tag (Desktop): Option „Alle Trupps“/„Alle Erkunder“ + alle Personen; Auswahl filtert die Abfrage (`trupp=` bzw. `erkunder_id=`).
- Woche (immer) und Tag (mobil): **genau eine** Person ist Pflicht; Leeroption heißt „Person wählen“. Ist noch keine gewählt, lädt der Client zuerst nur die Personenliste (`nur_personen=true`) und wählt automatisch die alphabetisch erste.
- Namen: aus `filter.personen` (ID → Name), sonst aus den Einträgen; Trupp-IDs werden lesbar gemacht (`trupp-standard-1` → „Trupp Standard 1“). Doppelte Namen erhalten „(1)“, „(2)“. Sortierung deutsch, numerisch.
- Wechsel der Terminart setzt Personwahl und Daten zurück.

**Terminkarte (alle Ansichten).** Button mit linkem Farbbalken nach Status: Vorgeschlagen = bernstein, Bestätigt = blau, Abgesagt/Abgelehnt = rot (Karte 60 % Deckkraft), Erledigt = grün. Inhalt: Adresse (im Tagesplan mit „PLZ Ort“) · „N WE“; Zeitfenster „09:00–09:30“; Status-Badge („Vorgeschlagen“, „Bestätigt“, „Abgesagt“, „Abgelehnt“, „Erledigt“); bei Mehrtagesterminen „Tag 2/3“ (Tagesplan: „Tag 2 von 3“) und Kettendarstellung über Tagesgrenzen; im Tagesplan im Stundenmodus „x h“; Zusatzzeile: Projektname(n) (nur wenn im Zeitraum mehrere Projekte vorkommen; ohne aktuelles Projekt und ohne Straßennamen-Dopplung; „Ohne Projekt“) und – in Monat ohne Personfilter – Person/Trupp. Tooltip: „Adresse, PLZ Ort · Zeitfenster · Stadtteil · Tag x/y“.
- „Erledigt“ gilt, wenn Server `erledigt=true` liefert, sonst wenn Buchung bestätigt und Objektstatus `erledigt`.

**Monatsansicht.** 7 Spalten „Mo … So“, Zellen min. 7 rem hoch, Tageszahl + Kapazitätstext je Tag: WE-Modell „x/y WE frei“, Stundenmodell „x h frei“. Alle Termine des Tages untereinander. Horizontal scrollbar (Mindestbreite), auch mobil.

**Wochenansicht.** 7 Spalten; Kopf: Wochentagkürzel, Tageszahl, bei Installation zusätzlich „x/y WE frei“ (bei Erkundung nicht). Zeigt nur Termine der gewählten Person.

**Tagesansicht („Tagesplan nach Person und Uhrzeit“).** Tabelle: Spalte „Zeit“ + eine Spalte je Person (Desktop ohne Auswahl: alle Personen des Tages; sonst eine). Zeilen: volle Stunden von 08:00 bis 17:00, erweitert um früheste/späteste Terminzeit, plus jede abweichende Startzeit (z. B. 09:30). Installation: Tabellenüberschrift „x von y WE belegt“ bzw. „x von y h belegt“; bei Erkundung ausgeblendet. Mindestbreite 72 px + 180 px je Person.

**Leerzustand.** Woche/Tag ohne Termine: „In diesem Zeitraum ist mit dieser Auswahl kein Termin gebucht.“ (Monat zeigt nur das leere Raster.)

**Zähler.** „1 Termin“/„N Termine“ = Anzahl **eindeutiger Buchungs-IDs** im Zeitraum – inklusive abgesagter (siehe Schwächen F5).

**„Weitere Filter“ (Panel).**
- „Adresse, PLZ oder Ort“ (Suchfeld, Platzhalter „z. B. Bergiusstraße“) → `q`.
- Facetten als Toggle-Buttons (nur sichtbar, wenn Werte vorhanden): „Stadtteil“ (Werte aus `filter.stadtteile`, z. B. „(ohne Stadtteil)“), „PLZ“ (aus `filter.plz`), „Trupp“ (im Kalender **immer leer → nie sichtbar**), „Status“ (Bestätigt, Vorgeschlagen, Abgesagt, Abgelehnt).
- „Filter zurücksetzen“ erscheint, sobald ein Filter gesetzt ist.

**Klick auf Termin.**
- Neue Oberfläche (Schalter `oberflaeche_neu`) oder Erkundungstermin: Sprung in die Objektansicht (Abschnitt „termine“ bzw. „kalender“, Buchung vorausgewählt).
- Sonst: Dialog S1a.

**Exporte.**
- „CSV“ / „Kalenderdatei (ICS)“: lädt aktuellen Zeitraum + Filter + Art + Person als Datei `kalender-<von>-bis-<bis>.csv|.ics` (Name aus `Content-Disposition`, falls gesetzt). In Woche/Tag gesperrt, solange noch keine Person gewählt und Laden läuft.
- „Aushänge (PDF)“ (Tooltip „Ein Blatt je bestätigtem Termin in 10 Tagen“): lädt Sammel-PDF `aushaenge.pdf` ohne Zeitraumparameter (Server-Default). Antwort-Header `X-Aushaenge-Fehlend` → Warnung „N Aushänge fehlen darin.“ Fehlercodes → Meldung (siehe S3).
- Mobil: Exporte in einem Aufklappmenü „Exporte“ (schließt nach Klick).

**Mobil (< 768 px).** Default „Tag“; Personwahl Pflicht („Person wählen“); Tagesplan mit einer Spalte; Exporte im Menü „Exporte“; Umschalter mit kompaktem Padding; Monatsraster horizontal scrollbar. Beleg mobil_05: Installation, „Trupp Standard 1“, „0 von 12 WE belegt“, Zeilen 08:00–17:00.

**Daten (Antwort `GET /api/v1/kalender`).**
```
{ art: "installation"|"erkundung", von, bis,
  filter: { personen: {id: name}, plz: [], stadtteile: [], trupps: [spur-ids] },
  zaehler: { proposed, confirmed, cancelled, rejected },
  tage: [ { datum, personen?, kapazitaet_we, belegt_we, frei_we, trupps: [],
            kapazitaet_minuten?, belegt_minuten?, frei_minuten?,
            eintraege: [ { buchung_id, status, version, reserviert_we, slot_id,
               beginnt, endet, trupp_tag, wave_id, art?, tage?: [datum], ende?, minuten?,
               person_id?, person_name?, erkunder_id?, erkunder?, projekt_id?, projekt_name?, erledigt?,
               objekt: { id, adresse, plz, ort, stadtteil, wohneinheiten, status, version, termin_von, termin_bis } } ] } ] }
```
Belege: Installation 12/2026: 22 Tage (Werktage ohne 25.12.), je Tag `kapazitaet_we` 24 (2 Trupps × 12), 0 Einträge. Erkundung 12/2026: 575 Einträge (`confirmed` 220, `proposed` 257, `cancelled` 98), `kapazitaet_we` 0 an jedem Tag, Dauer immer 30 min, Startzeiten 09:00–17:30, `trupp_tag` = `erkunder-<8 Zeichen ID>-<datum>`, `wave_id` = `erkundung`, `reserviert_we` 0.

**Zustände.** Laden (Spinner, alte Daten 60 % deckend), Fehler (Neu laden/Erneut), „nicht angemeldet“ → Login. Parallelität: Antworten älterer Anfragen werden verworfen (Anfragezähler).

#### S1a Dialog „Termin“
Modal (mobil unten angedockt, Escape schließt, Fokusfalle). Kopf „Termin“, Adresse, „Stadtteil · N WE“, Status-Badge; Kontaktlage-Zusatz des Objekts (Kontaktsperre/Eigentümerart, nachgeladen). Liste: „Datum“ (bzw. „Zeitraum“ „dd.mm. – dd.mm.yyyy (N Tage)“ bei Mehrtages-Termin), „Zeitfenster“, „Aufwand x Personenstunden“ (nur Stundenmodell), „Trupp“/„Erkunder“ (Name bzw. Trupp-Tag). Buttons: „Umbuchen …“ (nur wenn Objektstatus nicht `abgelehnt`, `kontakt_ungueltig`, `erledigt`, `zugang_gescheitert`), „Info-Blatt (PDF)“ (nur bei Status bestätigt; lädt `GET /api/v1/buchungen/{id}/info-blatt`), „Schließen“.

#### S1b Dialog „Termin umbuchen“
- Kopf „Termin umbuchen“, „Adresse, PLZ Ort · N WE“, „Aktuell: <Datum, Zeit> · <Trupp/Erkunder> [· x h]“, „Schließen“.
- Lädt `GET /api/v1/kalender/slots?buchung_id&von&bis`. Fenster: Start = früheres von (heute, Termindatum), aber nicht früher als Termindatum − 45 Tage; Ende = Start + 91 Tage.
- Liste rangsortierter Slots: Datum + Zeitfenster (Mehrtages: „dd.mm.–dd.mm., ab HH:MM Uhr“), Person/Trupp-Tag, „x von y WE frei“ bzw. „x von y h frei“, „N Tage“, Begründungstext (`reason`), Tooltip „Rang n“. Aktueller Slot markiert „Aktueller Termin“ und nicht wählbar.
- Leer: „In diesem Zeitraum ist kein Trupp-Tag frei, der N WE aufnehmen kann.“ Laden: „Freie Termine werden geladen …“.
- Fuß: „Bitte einen Termin wählen.“ / „Der Trupp-Tag wird sofort umgebucht.“, Button „Umbuchen“ („Wird umgebucht …“).
- `POST /api/v1/kalender/umbuchen {buchung_id, slot_id, expected_version}`. Fehlertexte: `invalid_transition` → „Dieser Vorgang ist abgeschlossen (…) und nimmt keinen Termin mehr an. Wenn er doch noch einen Trupp braucht, muss er zuerst wieder in die Terminierung …“; `stale_object` → „Diese Buchung hat sich inzwischen geändert …“; `slot_unavailable` → „Der gewählte Termin ist nicht mehr frei — der Trupp-Tag hat nicht genug Kapazität oder ist inzwischen exklusiv belegt …“; `booking_rejected` → „Diese Buchung lässt sich nicht verschieben. Sie ist abgesagt oder gehört zu keinem laufenden Vorgang mehr.“; keine Berechtigung → „Umbuchen ist für dieses Konto nicht freigegeben.“ Erfolg → Meldung „Der Termin wurde umgebucht.“ + Neuladen. Protokoll: `buchung_umgebucht` (Felder `slot_alt`, `slot_id`, `termin_alt`, `termin`, ggf. `klaerfaelle_erledigt`).

### S2 „Kalenderdatei (ICS)“ je Objekt
Button in der Objektansicht → `GET /api/v1/objekte/{id}/termin.ics?buchung_id=…&projekt_id=…`; Download; Statuszeile „<Datei> wurde heruntergeladen.“; 404 → „Für dieses Objekt ist kein Termin bestätigt.“; sonst „Die Kalenderdatei konnte nicht geladen werden. Bitte noch einmal versuchen.“

**ICS-Format (Beleg Export).** `PRODID:-//TLI Terminierungsassistent//ICS//DE`, `METHOD:PUBLISH`, VTIMEZONE Europe/Berlin; je **bestätigtem** Termin ein VEVENT: `UID:<buchung_id>@<domain>`, `DTSTART/DTEND;TZID=Europe/Berlin`, `SUMMARY:Glasfaser-Erkundung <Straße 1>` (Installation analog), `LOCATION:<Straße>, <PLZ Ort>`, `DESCRIPTION: Terminart … Erkunder … Projekt … Stand … N WE · Stadtteil`, `ORGANIZER;CN="TLI Terminierung":mailto:<Postfach>`, `SEQUENCE:<Buchungsversion>`, `STATUS:CONFIRMED`, `TRANSP:OPAQUE`. Vorschläge/Absagen erscheinen **nicht** im ICS (Dez.: 220 VEVENTs = 220 bestätigte).

**CSV-Format (Beleg Export).** UTF-8 mit BOM, Trennzeichen `;`. Spalten: `Datum;Von;Bis;Trupp;Welle;Status;Adresse;PLZ;Ort;Stadtteil;Wohneinheiten;Objektstatus;Buchung;Projekt;Erkunder;Terminart;Stand`. `Status` = Rohwert (`proposed|confirmed|cancelled`), `Stand` = deutsch („Vorschlag“, „Bestätigt“, „Erledigt“, „Abgesagt“). Bei Erkundung ist `Trupp` leer. CSV enthält **alle** Status.

### S3 Aushang-Liste
**Zweck.** Aushänge (Hausaushang für Bewohner) für bestätigte Installationstermine drucken und – bei Unternehmen/Hausverwaltungen – das physische Aushängen abhaken.

**Layout.**
- Einleitung: „Termine vom <von> bis <bis>. Private Eigentümer bekommen den Aushang als PDF mit der Bestätigung. Bei Unternehmen und Hausverwaltungen hängen Sie ihn selbst aus und setzen den Haken.“ (Beleg: 07.12.–21.12.2026 = 14 Tage).
- Info, wenn Schalter `aushang_nach_eigentuemer` aus (Live: aus): „Die Aushang-Liste ist noch nicht eingeschaltet. Sie können sie lesen und drucken; Haken setzen geht erst danach.“
- Warnung bei fälligen Aushängen: Titel „1 Aushang fehlt“/„N Aushänge fehlen“, Text „Der Termin ist in 10 Tagen oder früher. Bitte drucken, aushängen und abhaken.“
- Fieldset „Zeigen“ (Radio): „Selbst aushängen“ – „Unternehmen und Hausverwaltungen“ (Default, `weg=liste`) | „Alle Termine“ – „auch mit PDF an der Bestätigung“.
- Button „Diese Aushänge drucken“ / „Alle Aushänge drucken“ (deaktiviert ohne Zeilen) → Sammel-PDF.
- Liste je Termin: links Datum + Zeitfenster (mehrtägig: „Mo 07.12. bis Mi 09.12.“ + „N Arbeitstage“); Mitte Adresse, „Zugang: Keller, Treppenhaus, Wohnungen“ / „Zugang: nur Hauseingang“ / „Zugang: noch nicht erkundet“, Badge „fehlt, Termin in N Tagen“/„fehlt, Termin heute“; rechts Eigentümerart („Privat“, „WEG“, „Hausverwaltung“, „Unternehmen“, „Unbekannt“) + Quelle („laut Erkundung“, „laut Objektliste“, „angenommen nach WE-Zahl“, „keine Angabe“); Aktion: bei `weg=liste` Checkbox „ausgehängt“ (+ Zeitstempel; „Speichert …“), sonst Text „PDF an der Bestätigung“; Button „PDF“ (Einzel-Aushang).
- Leer: „Keine Aushänge in den nächsten 14 Tagen.“

**Aktionen → API.** Liste `GET /api/v1/aushang-liste[?von&bis]` → `{von, bis, items:[{buchung_id, objekt_id, adresse, we_count, beginn, ende, eigentuemer_art, eigentuemer_quelle, weg: "pdf"|"liste", zugang:{keller,treppenhaus,wohnung}|null, ausgehaengt_am, version, faellig, tage[]}]}`. Haken `POST /api/v1/aushang-liste/{buchung_id}/haken {expected_version, ausgehaengt: bool}` → `{ausgehaengt_am, version}`; lokal: fällig = nicht ausgehängt ∧ `weg=liste` ∧ Termin in ≤ 10 Tagen. Sammel-PDF `GET /api/v1/aushaenge?von&bis[&weg=liste]`; Einzel-PDF `GET /api/v1/buchungen/{id}/aushang`.

**Fehlertexte.** `funktion_aus` → Servertext; `keine_termine` → „In diesem Zeitraum gibt es keinen Aushang zu drucken.“; `pdf_unavailable` → „PDFs gehen auf diesem Server noch nicht.“; `pdf_timeout` → „Das PDF hat zu lange gedauert …“; veraltet → „Der Haken wurde inzwischen von jemand anderem geändert. Die Liste ist neu geladen.“; 404 (Mock) „Zu diesem Termin gibt es keine bestätigte Installation.“

**Mobil.** Gleicher Inhalt einspaltig (mobil_06).

**Daten-Beleg.** `aushang-liste` für 09/2026–06/2027: alle leer (keine bestätigten Installationstermine).

### S4 Einstellungen › „Termine & Trupps“
Gemeinsamer Speicherknopf „Einstellungen speichern“ (Status „Gespeichert am <Datum, Uhrzeit>“) für alle Felder außer Trupps, Stundenumstellung und Kapazität erzeugen (eigene Aktionen). Kopf-Badges „Version N“, „Stand …“, „Zeitzone Europe/Berlin“. Speichern = `PUT /api/v1/einstellungen {expected_version, settings}`; Konflikt `stale_rule` → „Die Einstellungen wurden inzwischen von jemand anderem geändert. Bitte neu laden …“. Antwort enthält `wirkung` → Erfolgsbox „Gespeichert. Ab <KW> erzeugen die neuen Regeln im Zeitraum <von> bis <bis> <N> Trupp-Tage, davon <M> neue.“ + ggf. „<K> bereits erzeugte Trupp-Tage entsprechen der neuen Regel nicht mehr. Sie bleiben im Kalender. Änderungen wirken nach vorne. Feiertage und Sperrzeiten gelten sofort, darunter <B> mit bestätigter Buchung.“ Serverhinweise (`hinweise[]`) als Warnliste. Speichern ist gesperrt, solange Validierungsfehler bestehen oder (bei geänderten Feiertagen/Sperrzeiten) die Folgen noch nicht gezählt sind.

**Zeitfenster.** Text „Aus diesen Fenstern entstehen die Trupp-Tage.“ Liste je Fenster: Checkbox (aktiv) + „<Wochentag> HH:MM–HH:MM“, Button „… entfernen“. Leer: Hinweis „Noch keine Kapazitätsregeln — ohne Zeitfenster entsteht kein Trupp-Tag …“ + Schnellbutton „Montag bis Freitag 08:00–16:00 anlegen“. Neu: „Wochentag“ (Select Montag…Sonntag, Werte 1–7), „Beginn“, „Ende“ (Text `HH:MM`, Default 08:00/16:00), „Zeitfenster hinzufügen“. Validierung: mind. ein aktives Fenster; `HH:MM`; Beginn < Ende. Keine Prüfung auf Überlappung. Live: Mo–Fr 08:00–16:00 (inaktiv) und Mo–Fr 09:00–18:00 (aktiv).

**Trupps.** Text „Jeder Trupp arbeitet in den Zeitfenstern oben und hat im Kalender seine eigene Ansicht.“ Liste „Trupp Standard N – Tage bis dd.mm.yyyy“ (bzw. „noch keine Tage“); „Entfernen“ nur beim letzten Trupp und nur, wenn > 1; „Trupp hinzufügen“ (gesperrt bei `anzahl ≥ max`). Zweistufig: Vorschau `GET /api/v1/kapazitaet/trupps?anzahl=N` → Bestätigungsdialog „Trupp Standard N hinzufügen?“ („Der Trupp bekommt N Tage vom … bis …, mit denselben Zeitfenstern, Feiertagen und Sperrzeiten wie die anderen.“ bzw. „Es gibt noch keine erzeugte Kapazität …“) oder „… entfernen?“ („N freie Tage ab heute werden nicht mehr angeboten. K Tage mit Terminen bleiben bestehen, bis die Termine umgebucht sind:“ + bis zu 5 Tage „dd.mm.yyyy · N Termine“, „und N weitere“) → `POST /api/v1/kapazitaet/trupps {expected_version, anzahl}`. Auslaufende Trupps: „Trupp Standard N ist entfernt. Auf ihm liegen noch Termine bis …; sie bleiben bestehen.“ Gesperrt mit Text, solange Seite ungespeicherte Änderungen hat („Speichern oder verwerfen Sie erst Ihre Änderungen …“), ohne Zeitfenster („Legen Sie erst ein Zeitfenster an …“), ohne Adminrecht („Trupps ändert ein Admin.“), Warnung `uneinheitlich` („Die Zeitfenster haben unterschiedlich viele Trupps …“). Fehler: `keine_zeitfenster`, `trupps_ausserhalb` („Erlaubt sind <min> bis <max> Trupps.“), `trupps_tage_fehlen`, veraltet. Live: 2 Trupps, min 1, max 12, Horizont 30.06.2027.

**WE-Regel.** Felder „Minimum WE je Trupp-Tag“ (Live 6), „Maximum WE je Trupp-Tag“ (12), „Exklusiv ab WE“ (13) – Zahl, ganzzahlig. Hinweis „Ab 13 WE belegt ein Objekt den ganzen Trupp-Tag allein.“ Validierung: Min ≥ 1; Max ≥ 6 („darunter erzeugt die Planung keinen Trupp-Tag“); Min ≤ Max; Exklusiv ≥ 1.

**Kapazität in Stunden.** Felder „Personen je Trupp“ (Live 2), „Stunden je Tag“ (0,5er-Schritte, min 0,5; Live 9), „Höchstens Objekte je Einsatztag“ (Live 3). Hinweis „Ein Trupp schafft 18 Personenstunden am Tag, höchstens 3 Objekte je Einsatztag. Was nicht in einen Tag passt, bekommt die folgenden Werktage dazu. Das gilt ab der Umstellung auf Stunden.“ Unterbereich **„Umstellung“** mit Badge „Rechnet in Wohneinheiten“/„Rechnet in Stunden“:
- Text „Heute zählt ein Trupp-Tag in Wohneinheiten … Prüfen Sie zuerst, was sich an den gebuchten Tagen ändert. Die Vorschau rechnet mit den gespeicherten Werten: 2 Personen × 9 Stunden = 18 Personenstunden je Trupp-Tag.“
- „Vorschau ansehen“ (gesperrt bei ungespeicherten Änderungen: Warnung „Personen oder Stunden sind geändert, aber noch nicht gespeichert …“) → `POST /api/v1/kapazitaet/umstellen {expected_version:1, ausfuehren:false}` → Liste gebuchter Tage ab heute (max. 500, „die ersten 500“): „Wochentag, Datum · Trupp · N Objekte · Badge Konflikt“, „heute x von y WE belegt → danach a von b h belegt“, Hinweis. Konfliktgründe: `ohne_minuten` „Tag ohne Stunden“, `ohne_belegung` „Buchung ohne Stunden“, `zu_wenig_stunden` „Zu wenig Stunden“, `zu_viele_objekte` „Zu viele Objekte“ (letzterer blockiert nicht: „sie bleiben gebucht, es kommt keines dazu“).
- „Auf Stunden umstellen“ (gesperrt bei blockierenden Konflikten) → Dialog „Kapazität jetzt in Stunden rechnen?“ („Ab sofort zählen neue Termine nach Arbeitsstunden statt nach Wohneinheiten. … Zurück stellt nur der Betrieb um.“) → `ausfuehren:true`. Danach „Seite neu laden“.
- Fester Hinweis: „Zurück auf Wohneinheiten stellt nur der Betrieb um (Runbook „Umbau einschalten“, Schritt 6) …“. Live: nicht umgestellt (`kapazitaet_in_stunden: false`).

**Frühester Termin.** „Frühester Termin in Werktagen“ (0–20; Live 1; Default 2). Hinweis „Heute zählt nicht mit.“

**Vorschläge erneuern.** „Erneuerungen je Objekt“ (1–10; Live 1). Hinweis „Nach einer Erneuerung ohne Antwort bekommt ein Objekt keinen neuen Vorschlag mehr; dann ist ein Mensch dran. Werktags um 20:00 erneuert das System von selbst (Schalter unter Automatik).“ (bzw. „Von selbst erneuert das System nicht …“).

**Erstkontakt.** „Erstkontakt ab WE“ (0–99; 0 = aus; Live 2). Hinweis „Objekte mit weniger als 2 WE bekommen keine erste Mail und keinen Anruf und kommen nicht in den Terminplan. Was schon in Terminierung ist, läuft weiter.“

**Anrufliste.** „Anrufen ab … Tagen vor dem Termin“ (1–30; Live 2; Default 7). „Unbestätigte Termine kommen so viele Tage vorher auf die Anrufliste.“

**Dokumente (Checkboxen).** „Info-Blatt an jede Bestätigung hängen“, „Aushang an jede Bestätigung hängen (auch nach Umbuchung)“, „Aushänge 10 Tage vorher in den SharePoint legen“ (Live: alle an). Im Absender-Tab (nur bei Schalter `aushang_nach_eigentuemer`): „Aushang nach Eigentümer“ mit Selects „Eigentümergemeinschaft (WEG)“ und „Eigentümer unbekannt“ (je „PDF an der Bestätigung“/„Selbst aushängen (Aushang-Liste)“) und „Unternehmen ab (Wohneinheiten)“ (0–999, 0 = aus; Live 13; „Gilt nur, wenn weder Objektliste noch Erkundung den Eigentümer nennen.“).

**Wellen** (eingeklappt, Badge Anzahl; Live 0). Liste „<Bezeichnung>: <von> bis <bis>“ + entfernen; Neu: „Bezeichnung“, „Von“, „Bis“ (`JJJJ-MM-TT`), „Welle hinzufügen“. Validierung Datum gültig, Ende ≥ Beginn.

**Sperrzeiten** (Live 0). „<Grund>: von bis bis“; Neu „Von“, „Bis“, „Grund“; „Sperrzeit hinzufügen“.

**Feiertage** (Live 23). „<Datum> <Bezeichnung>“; Neu „Datum“, „Bezeichnung“; „Feiertag hinzufügen“. Warnung, wenn alle entfernt: „Sie entfernen alle N Feiertage. Nach dem Speichern erzeugt die Planung auch an Feiertagen Trupp-Tage — auch an Weihnachten.“ Bei jeder Änderung an Feiertagen/Sperrzeiten zählt der Client die Folgen: `POST /api/v1/einstellungen/tagfolgen {zeitraeume:[{von,bis}]}` → Warnbox „Offene Vorschläge ersetzen: N. Bestätigte Termine umbuchen: M.“ („Die betroffenen Termine werden gezählt.“ / Fehler „Die Folgen konnten nicht geladen werden. Erneut laden“).
Live-Liste (NRW 2026–2027): Neujahr, Karfreitag, Ostermontag, Tag der Arbeit, Christi Himmelfahrt, Pfingstmontag, Fronleichnam, Tag der Deutschen Einheit, Allerheiligen, **Heiligabend 24.12.2026**, 1./2. Weihnachtstag; 2027 ohne Heiligabend.

**Kapazität erzeugen.** Text „Macht aus den Regeln buchbare Termine. Die Vorschau schreibt nichts.“ Felder „Von“/„Bis“ (Default heute bis heute + 56 Tage). Buttons „Vorschau“ (`ausfuehren:false`) und „Kapazität erzeugen“ → `POST /api/v1/kapazitaet/erzeugen {expected_version, von, bis, ausfuehren}`. Ergebnisbox: „Vorschau|Lauf <von> bis <bis>: N Trupp-Tage würden entstehen|angelegt, M Termine, U unverändert, R mit Buchung unberührt gelassen.“; ggf. „x freie Termine und y freie Tage würden abgeschaltet|sind abgeschaltet, weil es das Zeitfenster dafür nicht mehr gibt. Was einen Vorschlag oder Termin trägt, bleibt.“; „Erkunder-Tage (N Erkunder): a würden entstehen|angelegt, b Termine, c schon da.“; je Welle „<Bezeichnung> (von bis bis): N Trupp-Tage, davon R mit Buchung unberührt (behält k× <andere Welle>).“; Warnungen.

**Mobil.** Alle Abschnitte untereinander (mobil_18).

### S5 Einstellungen › „Terminarten“
Einleitung „Wie lange ein Termin dauert und wann die Erinnerungen kommen – je Terminart. Ein leeres Feld übernimmt den Wert aus dem Betrieb; was Sie hier eintragen, gilt für jedes neue Anschreiben.“ Nicht-Admins: Info-Text, Felder gesperrt.

Je Terminart eine Karte:
- **Installation** („Der Trupp kommt und schließt das Haus an.“): „Erste Erinnerung nach dem Start“, „Abstand zwischen den Erinnerungen“, „Gültigkeit des Buchungslinks“ – je Zahl + Einheit (Minuten/Stunden/Tage). Unter jedem Feld „Standard aus dem Betrieb: <Wert>“ oder „Eigener Wert. Leer lassen für den Standard (<Wert>).“ Live wirksam: 15 Minuten / 3 Tage / 30 Tage (Quelle `umgebung`). Keine Dauer (Trupp-Tag).
- **Erkundung** (Badge „eingeschaltet“/„aus“; „Ein Erkunder sieht sich das Haus an: Leitungsweg, Geschosse, Zugang zu Keller und Treppenhaus.“): zusätzlich „Dauer eines Termins“ („Minuten, mit Fahrt“; Live 30, Standard 60) und „Antwortfrist für Vorschläge“ (Platzhalter „aus“; „So lange bleibt ein vorgeschlagener Termin für den Eigentümer reserviert und bestätigbar. Vorschläge liegen entsprechend später. 0 schaltet es aus.“; Live 4 Tage). Live: Abstand 2 Tage (eigener Wert), erste 15 Min., Link 30 Tage.
- „Speichern“ → `PUT /api/v1/terminarten/{art} {expected_version, termin_dauer_minuten, erste_stufe_in, stufen_abstand, link_gueltigkeit, antwortfrist?, aktiv?}`. Validierung „Bitte in jedes Feld eine ganze Zahl eintragen oder es leer lassen.“ (≥ 0). Erfolg „Gespeichert. Die Werte gelten für jedes neue Anschreiben.“
- Schalter **„Erkundung terminieren“** („Eingeschaltet bekommen neue Objekte zuerst einen Erkundungstermin, bevor der Trupp kommt. Die Erkunder erhalten am Vorabend ihre Tagesliste per E-Mail und tragen vor Ort ein, was sie sehen. Ausgeschaltet läuft alles wie bisher.“). Einschalten nur, wenn `erkundung_bereit.bereit`; sonst „Was noch fehlt“: `aktiver_erkunder` („Mindestens ein aktiver Erkunder …“), `erkundung_vorlagen` („Die fünf Erkundungs-Vorlagen freigeben (x von y freigegeben) …“), `erkundung_terminierung` („… kommt mit dem nächsten Ausbau …“). Fehler `erkundung_nicht_bereit`. Erfolg „Die Erkundung ist eingeschaltet.“ / „Die Erkundung ist ausgeschaltet. Neue Objekte gehen wieder direkt in die Installation.“ Ständige Warnung „Laufende Projekte vorher ohne Erkundung freigeben (Projekte › Installation freigeben). Sonst warten ihre neuen Objekte auf eine Erkundung.“

### S6 Einstellungen › „Erkunder“
Einleitung „Wer vor Ort die Erkundung macht. An ihre E-Mail-Adresse geht am Vorabend die Tagesliste mit einem Link fürs Handy. Ein Erkunder wird nie gelöscht, nur deaktiviert – seine Termine und Ergebnisse bleiben.“

**Liste.** Je Erkunder: Name, Badge „aktiv“/„deaktiviert“, E-Mail, Arbeitszeit-Text (Legacy: „Mo–Fr · ab 09:00 Uhr · 9 Stunden“; Zeitplan: „Mo–Fr 09:00–18:00“ ggf. „· Pause 12:00–13:00“ bzw. je Tag abweichend „(Pause …)“), Buttons „Bearbeiten“, „Deaktivieren“/„Aktivieren“ (Admin), „Einsatzplanung“ (Admin, aufklappbar). „Erkunder anlegen“. Leer: „Noch kein Erkunder. Ohne aktiven Erkunder lässt sich die Erkundung nicht einschalten.“ Deaktivieren → `PUT /api/v1/erkunder/{id}` mit `aktiv:false` → „<Name> ist deaktiviert und bekommt keine neuen Termine. Bestehende Termine bleiben.“ (+ evtl. Warnung `termine_hinweis` vom Server).

**Formular „Neuer Erkunder“/„<Name> bearbeiten“.** „Name“ (Pflicht, ≤ 120 Z.), „E-Mail-Adresse“ („Dorthin geht am Vorabend die Tagesliste.“, gültig, eindeutig, wird klein geschrieben), „Mobilnummer (freiwillig)“; „Arbeitstage“ (Toggle Mo…So, mind. einer; Default Mo–Fr); „Arbeitszeit und Pausen je Tag“ je gewähltem Tag: „von“, „bis“ (`time`, 15-Minuten-Raster; Default neu 08:00–16:00), bis zu 4 Pausen („Pause hinzufügen“, Default 12:00–13:00, „Entfernen“), Button „Zeiten von <erster Tag> auf alle Tage übertragen“. Hinweis „In einer Pause gibt es keine Termine. Freie Termine folgen gleich nach dem Speichern; ein schon vergebener Termin bleibt stehen.“ Validierung (Mock = Server): Ende > Beginn, Pausen innerhalb der Arbeitszeit, Stunden 0,5–12. Gespeichert werden `zeitplan[]` **und** abgeleitete Legacy-Felder `arbeitstage`, `start_minute` (= frühester Beginn), `stunden_je_tag` (Ø Nettostunden). Buttons „Anlegen“/„Speichern“, „Abbrechen“. Erfolg „<Name> ist angelegt.“ / „Die Angaben zu <Name> sind gespeichert.“ Server berechnet danach die Erkunder-Slots neu (Protokoll `erkunder_termine_neu_gerechnet`).

**„Einsatzplanung“ (je Erkunder, aufklappbar).** Zwei Abschnitte:
- „Einsatzfenster“: Zeile „<gültig von> – <gültig bis> | · Ende offen · Mo, Di … · HH:MM–HH:MM Uhr · <Projekte> · Inaktiv“, Buttons „Ändern“, „Löschen“; „Einsatzfenster anlegen“. Leer „Keine Einsatzfenster eingetragen.“
- „Abwesenheiten“: „<von> – <bis> · <Grund>“, „Ändern“, „Löschen“, „Abwesenheit anlegen“.
- Dialog (Titel „Einsatzfenster|Abwesenheit anlegen|ändern|löschen“): Fenster: „Gültig von“ (Pflicht, Default heute), „Gültig bis (freiwillig)“, „Wochentage“ (Checkboxen So=0…Sa=6, Default Mo–Fr), „Beginn“/„Ende“ (Select 15-Min.-Raster 00:00–23:45 / 00:15–24:00; Default 08:00–17:00), „Projekte“ (Checkboxen; „Ein Hauptprojekt schließt alle seine Teilprojekte ein.“), „Aktiv“. Abwesenheit: „Gültig von“, „Gültig bis“ (Pflicht), „Grund“ (Pflicht). Gültig nur mit ≥ 1 Projekt, ≥ 1 Wochentag, Ende > Beginn.
- **Zweistufig:** „Folgen prüfen“ → `POST /api/v1/einsatzfenster/folgen` bzw. `/api/v1/erkunder-abwesenheiten/folgen` → Box „Offene Vorschläge ersetzen: N. Bestätigte Termine umbuchen: M.“ (Warnung wenn > 0) → „Speichern“/„Löschen“ (mit `folgen_stand`), „Zurück“, „Abbrechen“. Fehler `folgen_geaendert` → „Die betroffenen Buchungen haben sich geändert. Bitte die Folgen erneut prüfen.“

**„Tageslinks“.** Text „Je Erkunder und Tag ein Link fürs Handy, gültig vom Vorabend 18 Uhr bis zum Folgetag 12 Uhr. Er geht am Vorabend von selbst per E-Mail raus. Kommt die Mail nicht an, stellen Sie ihn hier aus und kopieren ihn; gerät er in falsche Hände, sperren Sie ihn.“ Info, wenn Erkundung aus. Felder „Erkunder“ (nur aktive), „Tag“ (Default morgen), „Link ausstellen“ (`POST …/tageslinks {expected_version:1, tag, ersetzen:false}`). Existiert schon einer (`tageslink_vorhanden`): Warnung „Für diesen Tag gibt es schon einen Link – Neu ausstellen sperrt den alten – auch den aus der Vorabendmail …“ + „Sperren und neu ausstellen“ (`ersetzen:true`). Erfolg: „Link für <Name> am <Datum>“ – „Gilt von … bis …. Den Link sehen Sie nur jetzt.“, Feld + „Link kopieren“ („Link kopiert. Bitte nur an den Erkunder selbst weitergeben.“). Liste des Tages: „<Datum> · N Termine“, Badge „aktiv“/„gesperrt“, „Per E-Mail verschickt am …, N× Änderung gemeldet.“ / „Noch nicht per E-Mail verschickt.“ / „Gesperrt am … von …“, Button „Sperren“ (`POST /api/v1/tageslinks/{id}/sperren`) → „Der Link ist gesperrt. Wer ihn öffnet, sieht nur noch „gesperrt“.“ Leer: „Für diesen Tag gibt es noch keinen Link. Die Vorabendmail stellt ihn um 18 Uhr aus, wenn Termine anstehen.“ Fehler `funktion_aus`, `tageslink_nicht_konfiguriert`.
Beleg: Links für 07.12. (gültig 06.12. 18:00 – 08.12. 12:00, 2 Änderungen gemeldet) und 08.12. (12 bzw. 10 Termine), versendet jeweils 18:00:21.

### S7 Einstellungen › „Aufwand“
Einleitung „Wie viele Personenstunden ein Objekt braucht. Es gilt die erste Quelle, die einen Wert hat: die Erkundung vor Ort, dann die Erfahrung aus einer freigegebenen Tabelle, dann die Faustformel. Ohne Erkundung ist der Wert vorläufig.“
- **Faustformel** (Badge „Startwerte“, solange Quelle `standard`): „Sockel + Stunden je Wohneinheit × Wohneinheiten × Faktor des Leitungswegs …“. Felder „Faktor je Leitungsweg“ ×: Schacht 1, Leerrohr 1, Treppenhaus 2,5, Wohnungssteiger 3, Fassade 3, Sonstiges 2,5; „Sockel je Objekt“ 2 h; „Stunden je Wohneinheit“ 1 h; „Ohne Erkundung je Wohneinheit“ 2,5 h; „Erfahrung gilt ab“ 5 „Vergleichsobjekten“. Dezimal mit Komma. Validierung „Bitte in jedes Feld eine Zahl eintragen.“ Speichern → `PUT /api/v1/aufwand/einstellungen` → „Gespeichert. Neue Werte gelten für jede Berechnung ab jetzt.“
  Verifizierte Formel (Protokoll): Stunden = Sockel + je_WE × WE × Faktor (z. B. Schacht, 9 WE → 11 h; Treppenhaus, 4 WE → 12 h).
- **Erfahrungstabellen**: „Median der Personenstunden je Leitungsweg, Wohneinheiten und Geschossen. Eine Zelle gilt ab 5 Vergleichsobjekten. Ein Vorschlag wirkt erst nach der Freigabe.“ Leer (Live): „Noch keine Tabelle. Ein Vorschlag entsteht aus TLIs Altdaten oder einmal im Monat aus den Rückmeldungen mit Stunden …“. Liste „Tabelle N“ + Status (Vorschlag/Freigegeben/Abgelöst/Verworfen) + „Aus Altdaten|Aus Rückmeldungen · geschätzte|tatsächliche Stunden|Art unbekannt · x von y Zeilen · z Zellen · Datum“. Detail: Vergleichstabelle „Leitungsweg | WE | Geschosse | Objekte | Median | Streuung (p25–p75) | Abweichung (± % ggü. Vergleichstabelle, „neu“)“, Zellen unter Mindestanzahl „(zu wenige, gilt nicht)*“; Button „Tabelle N freigeben“ → „Tabelle N ist freigegeben. Die bisherige gilt nicht mehr.“ Mobil als Liste statt Tabelle.

### S8 Projekt-Phasen + „Installation freigeben“
In der Projektkarte (wenn Erkundung aktiv, oder wenn nicht freigegebene Objekte existieren und Erkunder angelegt sind): zwei Fortschrittsbalken mit %:
- „Erkundung“: Offen, In Terminierung, Terminiert, Erkundet, Ohne Erkundung (fertig = Erkundet + Ohne).
- „Installation“ (Badge „Freigegeben“ wenn Projekt freigegeben): Wartet auf Freigabe, Offen, In Terminierung, Terminiert, Erledigt.
- Ist Erkundung aus: Text „Vor dem Einschalten der Erkundung freigeben: N Objekte sind noch nicht für die Installation freigegeben.“
- Button „Installation freigeben“ (Admin) → Dialog „Installation freigeben · <Projekt>“: „Was wird freigegeben?“ Radio „Das ganze Projekt“ | „Einzelne Straßen“ (lädt Straßenliste: „<Straße> – N Objekte · M erkundet“, Checkboxen); Checkbox „Ohne Erkundung: offene Objekte brauchen keine.“ (Default an, wenn Erkundung aus). „Freigeben“ → `POST /api/v1/projekte/{id}/installation-freigeben {expected_version, ganz|strassen|objekt_ids, ohne_erkundung}` → „Installation freigegeben: N Objekte, davon M ohne Erkundung.“ Fehler `auswahl_leer`, veraltet, Berechtigung („Nur die Verwaltung gibt die Installation frei.“).

**S8a Tourtage.** Je Hauptprojekt: „Tourtage eingeschaltet|ausgeschaltet“, „Die Betriebsfreigabe steht noch aus.“, „N offene Vorschläge, M bestätigte Termine.“, Folgentext, Button „Tourtage ein-/ausschalten“ → `PUT /api/v1/projekte/{id}/tourtage {aktiv, expected_version, vorschlaege, termine}`. Semantik nicht im Archiv (Offene Frage Q7).

### S9 Automatische Terminplanung (Playbook-Teile dieses Bereichs)
Playbook-Kopf zeigt je Art Schritte: „Objektliste“, „Kapazität“ („Trupp-Tage“, „Buchbare Termine“, „Zeitraum“; Belege: Installation 278 Trupp-Tage = 278 Termine; Erkundung „137 Erkunder-Tage mit 2371 freien Terminen von 08.12.2026 bis 30.06.2027“), „Vorlagen“, „Terminplan-Entwurf“, „Freigeben & Senden“, „Antworten & Zusagen“. Für diesen Bereich relevant:

**Terminplan-Entwurf.** Konfiguration angezeigt: „Vorlage“ (`erstanschreiben` bzw. `erkundung_anfrage`), „Erinnerung nach“ (Installation 72 h, Erkundung 48 h), „Erste Mail in“ (15 min), „Link gültig“ (720 h), „Höchstens 500 Objekte auf einmal“. Auswahl „Objekte“: „Alle offenen“ oder ein Importlauf („<Datei> vom <Datum>“). „Entwurf erzeugen“ („Entwurf wird gerechnet …“; „Bei 500 Objekten kann das eine Minute dauern.“) → `POST /api/v1/vorgang/entwurf {projekt_id?, import_run_id?, art?:"erkundung", vergangene_erneuern?}` (Trockenlauf). Ergebnis: Kennzahlen „Kandidaten“, „Geplant“/„Angelegt“, „Übersprungen“, „Erste Mail fällig“; „Plan je Tag: Do 10.12.: 12 · Fr 11.12.: 9 …“; „Empfänger mit den meisten Objekten“; Wegeplanungssatz; Tabelle „Vorgeschlagener Terminplan“ (Adresse, WE, Vorgeschlagener Termin, Trupp-Tag, Hinweis-Badge „Außerhalb des Terminfensters“) – erst 60 Zeilen, „Weitere 120 anzeigen“; Erklärung „Außerhalb des Terminfensters: Im gewünschten Zeitraum war kein Termin frei — der Vorschlag liegt auf dem nächstmöglichen …“; „Übersprungen“ mit Anzahl und Grundtext (Liste unten); Warnungen; „N Objekte konnten nicht angelegt werden“. Checkbox „Vergangene Vorschläge erneuern (N): alter Link wird ungültig, der Eigentümer bekommt eine neue Anfrage“ (nur im Trockenlauf, wenn relevant; rechnet neu). Kurzfassung für Assistent/Protokoll max. 500 Zeichen („Entwurf Erkundung für „X“: a von b Objekten bekämen einen Termin, frühester Do, 10.12. Übersprungen: … Es wurde nichts versendet.“).

**Freigabe.** Button „Terminplan freigeben“ (nur wenn Trockenlauf mit ≥ 1 Objekt, Entwurfsstatus nicht `blockiert`, Einstellungsversion unverändert) → Dialog „N Anfragen zur Erkundung jetzt senden?“/„N Terminmails jetzt senden?“ bzw. bei 0 neuen Mails (Bündelung) „Vorschläge in laufende Sammelmails aufnehmen?“; Text „Jeder Eigentümer bekommt einen (konkreten) Termin … vorgeschlagen und kann ihn bestätigen oder einen anderen wählen. Das lässt sich nicht zurückholen.“ + „Darunter N erneuerte Vorschläge: ihr alter Link wird ungültig.“; Buttons „Abbrechen“, „N Mails senden“/„Terminplan freigeben“ → `POST /api/v1/vorgang/start {expected_version (Einstellungsversion), plan_hash, …wie Entwurf}`. Ergebnis „N Mails gehen raus.“ / „Die Vorschläge sind in den nächsten Sammelmails enthalten.“ + Warnungen/Fehler. Bei Versionskonflikt: „Seit dem Entwurf hat sich etwas geändert – bitte den Terminplan neu ansehen.“ Antwortfelder: `dry_run, plan_hash, kandidaten, angelegt, mails, gebuendelt, repariert, uebersprungen{grund:anzahl}, uebersprungen_erklaert[{grund,anzahl,satz}], erneuert, warnungen, fehler, erste_stufe_faellig_am, stufen_abstand, link_gueltig_bis, plan[{objekt_id, adresse, we_count, status_vorher, buchung_id, slot_start, trupp_tag, vorschlag_ausserhalb_terminfenster}], empfaenger_spitze, wegeplanung_satz`.

**Übersprungen-Gründe (Enum `uebersprungen`).** `vorgang_laeuft_bereits` Es läuft bereits ein Vorgang · `antwort_bereits_erhalten` Der Kunde hat schon geantwortet · `leiter_laeuft_bereits` Die Erinnerungen laufen schon oder sind beendet · `terminfenster_vergangen` Das Terminfenster ist abgelaufen · `kein_freier_slot` Kein freier Termin · `ausserhalb_horizont` Der nächste passende Termin liegt hinter den Tagen der Freigabe · `trupp_tag_inzwischen_vergeben` · `kontakt_ist_keine_mailadresse` · `sperrkonflikt` (beim nächsten Lauf erneut) · `max_erreicht` Obergrenze des Laufs erreicht · `objekt_zwischenzeitlich_geaendert` · `kontakt_gesperrt` · `installation_nicht_freigegeben` Wartet auf Erkundung oder Freigabe · `projekt_ruht` · `weniger_we_als_erstkontakt_ab_we` · `wartet_auf_antwort_zur_farbe` · `lauf_gestoppt` · `vorschlag_vergangen` Der vorgeschlagene Termin ist vergangen, ohne Buchung · `erneuert_max_erreicht` „Schon zweimal ohne Antwort erneuert, ein Mensch ist dran“ · (Protokoll zusätzlich) `zusaetzliche_kontaktmail`.

**„Regeln für den Terminplan“** (`GET/PUT /api/v1/playbook/regeln?art=`):
- „Antwortfrist für Vorschläge“ (nur Erkundung; Eingabe in Tagen 0–14; speichert über `PUT /api/v1/terminarten/erkundung` `antwortfrist: P<n>D` oder null). Wirkungstext z. B. „Ein Vorschlag von heute liegt frühestens am <Tag> und bleibt bis <Tag> für den Eigentümer reserviert und bestätigbar. Ohne Frist läge er frühestens am <Tag>.“; ohne Frist: „… lässt sich nur bis heute Mitternacht online bestätigen und ist nicht reserviert.“ Hinweis „Die N Werktage bis zum frühesten Termin zählen ab dem Ende der Frist.“
- „Wegeplanung“ an/aus (Dialog „Wegeplanung einschalten?“). Wirkung an, Erkundung: „Die Objekte kommen nach Gebiet und Straße dran. Eine Erkundung liegt möglichst auf einem Tag, an dem der Erkunder schon in der Straße oder im Gebiet ist, dafür bis zu 7 Tage später.“ (Buchungsseite zeigt solche Termine zuerst); Installation: „Die Objekte kommen nach Gebiet und Straße dran. Der Termin bleibt der erste freie.“; aus: „Jedes Objekt bekommt den ersten freien Termin, gleich wo es liegt.“ Live: an.
- „Sendelimit“: „N Mails je Tag (eigener Wert, Standard 150) · heute M verschickt“; „Anfragen und Erinnerungen zählen mit. Bestätigungen und Absagen zählen nicht und gehen immer sofort hinaus. Was darüber liegt, geht am nächsten Tag hinaus. Grobe Faustregel: … etwa N/3 neue Anfragen je Tag, denn zu einer Anfrage gehören bis zu 3 Mails.“ Eingabe min–max (Live 1–300), „Zurück auf Standard“, „Mehr als N Mails je Tag schaltet der Betrieb frei.“ Live: 300 (eigener Wert = Maximum), heute 33 verschickt. Fehler `sendelimit_ausserhalb`, `sendelimit_unbekannt`.

**„Terminplan laufend fortsetzen“** (Dauerlauf, Schalter `terminplan_nachschub`): je Projekt × Art. Felder „Höchstens je Tag“ (1–500, Std. 50), „Termine in den nächsten Tagen“ (7–90, Std. 21). Buttons „Laufend fortsetzen“, „Zahlen ändern“, „Freigabe neu bestätigen“, „Beenden“ (nur Admin). Dialog-Text: „Ab jetzt schreibt das System an Werktagen von selbst die nächsten Eigentümer an, höchstens N je Tag und nur für Termine in den nächsten T Tagen. Jede Mail geht ohne weiteren Klick hinaus. Beenden geht jederzeit.“ Status: „Aktiv seit … · freigegeben von <Rolle> · höchstens N je Tag · Termine in den nächsten T Tagen“, „Letzter Lauf <Zeit>: N neue Terminvorschläge · K auf die Anrufliste · X übersprungen · F mit Fehler“ + Gründe; Rückstau „N Objekte warten noch, weil je Tag höchstens M drankommen. Das sind etwa K Werktage.“; Warnung bei ungültiger Freigabe („… ist nicht mehr als Admin aktiv. Das System schreibt erst wieder an, wenn ein Admin die Freigabe neu bestätigt.“), Projekt ruht. Warnung, wenn Summe aller Dauerläufe > Sendelimit. Endpunkte `GET /api/v1/vorgang/dauerlauf?projekt_id&art`, `GET /api/v1/vorgang/dauerlaeufe?art`, `PUT /api/v1/vorgang/dauerlauf`. Fehlercodes: `stale_object`, `funktion_aus`, `projekt_ruht`, `leiter_vorlagen_fehlen`, `horizont_zu_kurz`. Protokollbeleg: Läufe 08:00 werktags; Installation Projekt X max 50/Horizont 30; Erkundung max 150/Horizont 21, `spaetestens_bis` = heute + Horizont 23:59.

**„Terminplan stoppen“** (`GET /api/v1/vorgang/laeufe`): Liste laufender Läufe („Erkundung · Projekt … · Liste …“, „Freigabe vom …“/„Einzelner Vorschlag · <Adresse>“, „N Objekte“, „Nr. abc123“) mit „Terminplan stoppen“ → Dialog „Terminplan für N Objekte stoppen?“ („Diese Objekte bekommen keine Anfrage und keine Erinnerung mehr. Mails, die schon draußen sind, holt das nicht zurück.“ + Dauerlauf-Ende + Hinweise) → `POST /api/v1/vorgang/stopp {expected_version:1, lauf}` → `{gestoppt, neu_gestoppt, mails_draussen, mails_angehalten, mails_ungeklaert, mails_weiter, dauerlauf_beendet[]}`. Gestoppte Läufe: „Gestoppt: … · am … · N Objekte · M Mails waren draußen · K offene Vorschläge“ + „Offene Vorschläge dieses Laufs stornieren“ → Dialog („Die Termine werden wieder frei. Die Links dieser Vorschläge gelten nicht mehr: Der Eigentümer sieht „Dieser Link ist ungültig“. Es geht keine Mail raus … Bestätigte Termine bleiben … Das Storno ist endgültig.“) → `POST /api/v1/vorgang/stopp/vorschlaege {expected_version:1, lauf, erwartet}` → `{storniert, links_entwertet, zurueck_auf_neu, nicht_storniert}`. Nur Admins („Das dürfen nur Admins. Bitten Sie <Admin-Liste>.“).

**„Erkunder in diesem Projekt“ (Einsatzplan).** `GET /api/v1/einsatzplan?projekt_id=` → je (Teil-)Projekt `hat_fenster`, `offene_objekte`, `freie_slots_gesamt`, `wochen[{woche "2026-KW50", von, bis, freie_slots, belegte_slots, erkunder[]}]` (6 Wochen ab heute). UI zeigt nur „<von> – <bis> · <Erkunder>“ je Woche mit Einsatz; „Im Planungszeitraum sind keine Einsätze eingetragen.“; Warnung „Kein Einsatzfenster deckt dieses Projekt. Es gehen keine Erkundungseinladungen hinaus.“

### S10 „<Adresse> als erledigt melden?“
Text „Danach ist der Termin abgeschlossen und lässt sich nicht mehr umbuchen, absagen oder zurücknehmen.“ (liegt der Termin in der Zukunft: „Der Termin ist erst am <Datum>. …“). Im Stundenmodus mit Feldern „Personenstunden (freiwillig)“ (> 0 bis 1000, eine Nachkommastelle, Komma erlaubt, Platzhalter „z. B. 14,5“) und „Personen vor Ort (freiwillig)“ (1–20) + „Aus diesen Zahlen lernt die Aufwandsschätzung. Leer lassen geht auch.“ → `POST /api/v1/objekte/{id}/rueckmeldung {ergebnis:"erledigt", tatsaechliche_personenstunden?, personen_vor_ort?, expected_version}` (andere Ergebnisse: `zugang_gescheitert` mit `begruendung`). Objektansicht zeigt danach „Beim Einsatz am … gemeldet: x h mit N Personen.“

---

## 3) Datenmodell, Enums, Engine-Regeln

### 3.1 Entitäten

| Entität | Felder (Wire-Namen) | Anmerkungen |
|---|---|---|
| Einstellungen (Mandant) | `version, geaendert_am, zeitzone, zeitfenster[{id, wochentag 1–7, beginn, ende, aktiv}], we_regel{min_pro_trupp_tag, max_pro_trupp_tag, exklusiv_ab_we}, wellen[{id?, bezeichnung, von, bis}], sperrzeiten[{von, bis, grund}], feiertage[{datum, bezeichnung}], anruf_vorlauf_tage, fruehester_termin_werktage, erstkontakt_ab_we, vorschlag_erneuern_max, tour_horizont_tage (14), buchungsseite_horizont_tage (42), listen_wartezeit_minuten, listen_freigabe_ab, dokumente{…}, absender{…}, eigentuemer{unternehmen_ab_we}, kapazitaet{max_objekte_je_einsatztag, personen_je_trupp, stunden_je_tag}` | Antwort zusätzlich `wirkung{horizont_von, horizont_bis, wirksam_ab, trupp_tage_geplant, trupp_tage_neu, bestehende_trupp_tage(_unberuehrt), gebuchte_trupp_tage_unberuehrt}`, `hinweise[]`, `standardwerte[]` |
| Trupp (Spur) | `spur` (`trupp-standard-N`), `tage_bis` | Trupps sind austauschbare „Spuren“ ohne Personen/Qualifikation |
| Trupp-Tag | ID `<spur>-<YYYY-MM-DD>` bzw. `erkunder-<id8>-<datum>`; Kapazität WE oder Minuten; Welle | Installation: 1 Slot je Trupp-Tag |
| Slot | `id, rank, person_name?, starts_at, ends_at, capacity_we, capacity_remaining_we, trupp_tag, wave_id, reason, frei_minuten?, kapazitaet_minuten?, bedarf_minuten?, zeitraum{tage[], bis}` | Slot-IDs deterministisch (UUIDv5-artig) |
| Buchung | `buchung_id, status, version, reserviert_we, slot_id, beginnt, endet, trupp_tag, wave_id, art, tage[], minuten, erledigt` | Status s. u. |
| Erkunder | `id, name, email, mobil, arbeitstage[0–6], start_minute, stunden_je_tag, zeitplan[{tag, start_minute, ende_minute, pausen[{von_minute, bis_minute}]}]|null, aktiv, version` | nie löschbar |
| Einsatzfenster | `id, art:"erkundung", erkunder_id, gueltig_von, gueltig_bis|null, wochentage[0–6], beginn_minute, ende_minute, aktiv, version, projekte[{id, name, haupt_id}]` | Hauptprojekt schließt Teilprojekte ein |
| Abwesenheit | `id, erkunder_id, von, bis, grund, version` | |
| Tageslink | `id, erkunder_id, tag, gueltig_ab, gueltig_bis, gesperrt_am, gesperrt_von, gesendet_am, aenderungen, aenderung_gesendet_am, termine, aktiv, version, link (nur bei Ausstellung)` | |
| Terminart | `art, termin_dauer_minuten, erste_stufe_in, stufen_abstand, link_gueltigkeit, antwortfrist, version, wirksam{feld:{wert, quelle: standard|umgebung|mandant}}, standard{…}`; Kopf `erkundung_aktiv, erkundung_bereit{bereit, fehlt[], aktive_erkunder, vorlagen_freigegeben, vorlagen_noetig}` | |
| Aufwand-Einstellungen | `faktoren{schacht, leerrohr, treppenhaus, wohnungssteiger, fassade, sonstiges}, sockel_stunden, je_we_stunden, ohne_erkundung_je_we_stunden, mindest_vergleichsobjekte, version, quelle` | |
| Aufwandstabelle | `nummer, version, status, quelle (altdaten|rueckmeldungen), quelle_detail, werte_art (geschaetzt|tatsaechlich|unbekannt), zeilen_gelesen, zeilen_verwendet, zellen, erstellt_am, freigegeben_am, freigegeben_von`; Zelle `leitungsweg, we_klasse (3-6, 7-12, 13+), geschoss_klasse (1-2, 3-4, 5+), neu{median,p25,p75,anzahl}, alt{…}` | |
| Objekt-Aufwand | `personenstunden, quelle (erkundung|erfahrung|faustformel|vorlaeufig), vergleichsobjekte, tabelle_nummer, tatsaechlich{personenstunden, personen_vor_ort, am}` | |
| Erkundungsergebnis | `status/ergebnis, leitungsweg, geschosse, we_bestaetigt, zugang_keller/treppenhaus/wohnung, eigentuemer_art, aufwand_personenstunden, aufwand_vorschlag(_quelle), notiz, kein_zugang_grund, erfasst_ueber (tageslink|cockpit), erfasst_von, erfasst_am` | Erfassung selbst: Objekt-Bereich |
| Dauerlauf | `projekt_id, projekt, projekt_ruht, art, aktiv, version, max_je_tag, horizont_tage, aktiv_seit, freigegeben_von, freigabe_gueltig, grenzen, letzter_lauf{am, gelaufen, satz, angelegt, auf_anrufliste, fehler, uebersprungen_erklaert[]}` | |
| Terminplan-Regeln | `version, art, fruehester_vorschlagstag, antwortfrist{wert, vorlauf_werktage, gehalten_bis, fruehester_ohne_frist}, wegeplanung{an}, sendelimit{bekannt, je_tag, eigener_wert, standard, min, max, heute_verbraucht, mails_je_anfrage}, laufend{eingerichtet, aktive_freigaben, summe_je_tag}` | |
| Aushang-Zeile | s. S3 | |

### 3.2 Enums

- Buchungsstatus: `proposed` „Vorgeschlagen“ (CSV „Vorschlag“), `confirmed` „Bestätigt“, `cancelled` „Abgesagt“, `rejected` „Abgelehnt“; abgeleitet „Erledigt“. Unbekannte Werte → `proposed`.
- Terminart: `installation`, `erkundung`.
- Erkundungsstatus Objekt: `offen` („fehlt“), `in_terminierung` („Termin in Klärung“), `terminiert` („Termin steht“), `erkundet`, `nicht_noetig`. Ergebnis: `offen`, `erfasst`, `kein_zugang`, `nicht_noetig`.
- Installationsphase (Projektzähler): gesperrt/nicht_freigegeben („Wartet auf Freigabe“), offen, in_terminierung, terminiert, erledigt.
- Objektstatus, die Umbuchen sperren: `abgelehnt`, `kontakt_ungueltig`, `erledigt`, `zugang_gescheitert` (Umbuchen-Fehlertext kennt zusätzlich `storniert`).
- Leitungsweg: `schacht`, `leerrohr`, `treppenhaus`, `wohnungssteiger`, `fassade`, `sonstiges`.
- Eigentümerart: `privat`, `weg`, `hausverwaltung`, `unternehmen`, `unbekannt`; Quelle: `erkundung`, `liste`, `regel`, `unbekannt`.
- Aushangweg: `pdf`, `liste`.
- Aufwandquelle: `erkundung`, `erfahrung` („aus N ähnlichen Objekten“), `faustformel`, `vorlaeufig` („vorläufig, Erkundung fehlt“). Tabellenstatus: `vorschlag`, `freigegeben`, `abgeloest`, `verworfen`.
- Kapazitätskonflikt: `ohne_minuten`, `ohne_belegung`, `zu_wenig_stunden`, `zu_viele_objekte`.
- Wellenquelle (Kapazität erzeugen): `welle`, `regel`, `ohne`.
- Wegeplanung im Protokoll: `gebiet`.
- Wertquelle Terminart: `standard`, `umgebung` (Betrieb), `mandant`.
- Wochentage: Zeitfenster `1=Mo … 7=So`; Erkunder/Einsatzfenster `0=So, 1=Mo … 6=Sa` (Inkonsistenz, F10).
- Mailvorgänge (Leiter): Installation `erstanschreiben`, `erinnerung_1`, `erinnerung_2`, `bestaetigung`, `ersatz`, `storno`; Erkundung `erkundung_anfrage`, `erkundung_erinnerung_1`, `erkundung_erinnerung_2`, `erkundung_bestaetigung`, `erkundung_ersatz`, `erkundung_storno`, `erkundung_zweite_runde`. Platzhalter: `{{adresse}}, {{anrede}}, {{kontaktname}}, {{termin}}, {{terminvorschlag}}, {{buchungslink}}, {{bestaetigungslink}}, {{frist}}, {{objektliste}}`.
- Protokollarten dieses Bereichs: `erkundung_angefragt`, `erkundung_terminiert`, `buchung_bestaetigt`, `buchung_umgebucht`, `buchung_storniert`, `erkundung_storniert`, `erkundung_erfasst`, `erkundung_kein_zugang`, `ersatzvorschlag_nicht_angelegt`, `erkunder_angelegt/_geaendert/_aktiviert/_deaktiviert`, `erkunder_abwesenheit_angelegt`, `erkunder_termine_neu_gerechnet`, `tageslink_ausgestellt`, `terminplan_freigegeben`, `terminplan_nachschub_lauf`, `terminplan_dauerlauf_freigegeben/_geaendert`, `terminplan_regel_geaendert`, `terminplan_gestoppt`, `terminplan_vorschlaege_storniert`, `terminart_geaendert`, `trupps_geaendert`, `kapazitaet_erzeugt`, `erkundung_eingeschaltet`, `erkundung_laut_liste(_zurueck)`, `erkundung_vorschlag_zurueckgeholt`.

### 3.3 Regelkatalog (Engine & Fachregeln)

**Kapazität Installation (WE-Modell, live aktiv)**
- R1 Trupp-Tage entstehen nur durch „Kapazität erzeugen“ (manuell, Zeitraum) bzw. bei Trupp-/Regeländerungen für den Horizont; je aktivem Zeitfenster × Trupp × Kalendertag mit passendem Wochentag.
- R2 Ausgenommen: Feiertage, Sperrzeiten; mit Wellen nur in Wellenzeiträumen (Wellen-ID am Slot `wave_id`).
- R3 Je Trupp-Tag genau ein buchbarer Slot über das ganze Zeitfenster (Beleg: 278 Trupp-Tage = 278 Termine; Live 09:00–18:00).
- R4 Kapazität je Trupp-Tag = `max_pro_trupp_tag` WE (12); Tagesanzeige summiert über Trupps (2 × 12 = 24).
- R5 Eine Buchung reserviert `reserviert_we` = WE des Objekts; buchbar nur, wenn `capacity_remaining_we` ≥ WE.
- R6 Objekte mit WE ≥ `exklusiv_ab_we` (13) belegen den Trupp-Tag exklusiv (nur auf leerem Tag, danach kein weiteres Objekt).
- R7 `max_pro_trupp_tag` < 6 ist unzulässig (es entstünde kein Trupp-Tag); Min ≥ 1; Min ≤ Max.
- R8 Bedeutung „Minimum WE je Trupp-Tag“ ist serverseitig (Offene Frage Q2).
- R9 Bereits erzeugte Trupp-Tage bleiben bei Regeländerung bestehen („Änderungen wirken nach vorne“); freie Slots ohne passendes Zeitfenster werden abgeschaltet, Slots mit Vorschlag/Termin bleiben.
- R10 Feiertage/Sperrzeiten sollen „sofort“ gelten; vor dem Speichern werden betroffene Vorschläge/Termine gezählt (Tagfolgen).
- R11 Trupps: Anzahl 1–12 (min/max serverseitig), gilt für alle Zeitfenster gleich; neuer Trupp erhält Tage bis zum vorhandenen Horizont; Entfernen nur des letzten Trupps; seine freien Tage ab heute werden abgeschaltet, Tage mit Terminen laufen aus („auslaufend“).
- R12 Trupp-Änderungen sind gesperrt bei ungespeicherten Einstellungen und ohne aktives Zeitfenster.

**Kapazität Installation (Stundenmodell, vorbereitet, live aus)**
- R13 Trupp-Tag-Kapazität = Personen je Trupp × Stunden je Tag × 60 Minuten.
- R14 Bedarf je Objekt = Aufwand (Personenstunden) aus Erkundung > Erfahrungstabelle > Faustformel (sonst „vorläufig“).
- R15 Höchstens `max_objekte_je_einsatztag` Objekte je Einsatztag.
- R16 Passt der Bedarf nicht in einen Tag, werden die folgenden Werktage desselben Trupps angehängt (Mehrtagestermin, `tage[]`, Anzeige „Tag x/y“).
- R17 Umstellung WE → Stunden einmalig per Vorschau + Bestätigung; blockiert durch Konflikte außer `zu_viele_objekte`; Rückweg nur durch Betrieb.
- R18 Bestehende Buchungen behalten ihre Zeiten bei der Umstellung.

**Kapazität Erkundung**
- R19 Erkunder-Tage je aktivem Erkunder × Arbeitstag (Zeitplan bzw. Legacy Start + Stunden) innerhalb aktiver Einsatzfenster (Gültigkeit, Wochentage, Uhrzeit, Projekte), abzüglich Abwesenheiten, Feiertage, Pausen.
- R20 Slots = Terminart-Dauer (Live 30 min) lückenlos aneinander (Beleg 09:00…17:30; 18 Slots/Tag), Kapazität 1 Termin je Slot, `capacity_we` 0.
- R21 Projekte ohne Einsatzfenster erhalten keine Erkundungseinladungen.
- R22 Ein Hauptprojekt im Einsatzfenster schließt alle Teilprojekte ein.
- R23 Änderungen an Erkunder/Einsatzfenster/Abwesenheit rechnen Slots neu; freie Slots werden entfernt/angelegt, reservierte bleiben (Protokoll: `reserviert_belassen`).
- R24 Vor dem Speichern von Einsatzfenstern/Abwesenheiten werden Folgen gezählt („Offene Vorschläge ersetzen“, „Bestätigte Termine umbuchen“); Speichern nur mit aktuellem `folgen_stand`.
- R25 Deaktivierter Erkunder bekommt keine neuen Termine; bestehende bleiben.
- R26 Erkunder werden nie gelöscht.

**Terminplanung (Entwurf → Freigabe)**
- R27 Entwurf ist ein Trockenlauf ohne Schreibwirkung; liefert `plan_hash`.
- R28 Freigabe nur mit identischem `plan_hash` und unveränderter Einstellungsversion; sonst neu entwerfen.
- R29 Höchstens 500 Objekte je Lauf.
- R30 Kandidaten: Objekte des Projekts/Importlaufs ohne laufenden Vorgang; ausgeschlossen bei Kontaktsperre, WE < Erstkontakt ab WE, fehlender Mailadresse, Projekt ruht, Farbklärung offen, (Installation) nicht freigegeben/nicht erkundet, u. a. (Gründe-Enum).
- R31 Mehrere Objekte desselben Kontakts werden gebündelt (eine Sammelmail; Beleg 31 Objekte → 25 erste Mails); Vorschläge können in laufende Sammelmails aufgenommen werden.
- R32 Frühester Vorschlagstag = heute + `fruehester_termin_werktage` Werktage (heute zählt nicht); bei Antwortfrist zählen diese Werktage ab Fristende.
- R33 Antwortfrist (Erkundung, Live 4 Tage): vorgeschlagener Slot bleibt bis Fristende für den Eigentümer reserviert und bestätigbar; ohne Frist ist er nicht reserviert und nur bis Mitternacht online bestätigbar.
- R34 Wegeplanung an: Reihenfolge nach Gebiet und Straße; Erkundung bevorzugt Tage, an denen der Erkunder bereits im Gebiet/der Straße ist (bis 7 Tage später); Installation weiterhin erster freier Termin.
- R35 Findet sich im gewünschten Fenster kein Slot, wird der nächstmögliche vorgeschlagen und als „Außerhalb des Terminfensters“ markiert.
- R36 „Vergangene Vorschläge erneuern“: alter Link wird ungültig, neue Anfrage.
- R37 Freigegebene Vorschläge sind nicht zurückholbar (nur Stopp/Storno).

**Mail-Leiter, Links, Erinnerungen**
- R38 Erste Mail `erste_stufe_in` nach Freigabe (Live 15 min).
- R39 Erinnerung 1 und 2 jeweils nach `stufen_abstand` (Installation 3 Tage, Erkundung 2 Tage).
- R40 Buchungslink gültig `link_gueltigkeit` (30 Tage); Buchungsseite zeigt Termine bis `buchungsseite_horizont_tage` (42).
- R41 Eine Antwort/Unzustellbarkeit hält die Leiter des Objekts an; dann kein automatischer Ersatzvorschlag („ersatzvorschlag_nicht_angelegt“, Grund `antwort_bereits_erhalten`).
- R42 Erneuerung: werktags 20:00 erneuert das System vergangene Vorschläge ohne Buchung (Schalter `vorschlag_erneuern_automatisch`), max. `vorschlag_erneuern_max` Mal je Objekt (Live 1); danach „ein Mensch ist dran“ (Template `erkundung_zweite_runde` „Wir sind wieder in Ihrem Gebiet …“).
- R43 Unbestätigte Termine kommen `anruf_vorlauf_tage` (Live 2) vor dem Termin auf die Anrufliste.
- R44 Sendelimit je Tag (Std. 150, Live 300): Anfragen + Erinnerungen zählen, Bestätigungen/Absagen nicht; Überhang am nächsten Werktag.
- R45 Erstkontakt ab WE (Live 2): kleinere Objekte bekommen weder Mail noch Anruf; laufende Vorgänge laufen weiter.
- R46 Kontakt-Sperre pausiert offene Vorschläge; Link zeigt „zurzeit nicht buchbar“.

**Laufend fortsetzen (Dauerlauf)**
- R47 Freigabe je Projekt × Art, nur durch Admin; protokolliert mit Freigeber.
- R48 Lauf werktags morgens (Beleg 08:00), höchstens `max_je_tag` neue Vorschläge, nur Slots innerhalb `horizont_tage`.
- R49 Freigabe wird ungültig, wenn der Freigeber kein aktiver Admin mehr ist → kein Lauf bis Neubestätigung.
- R50 Ruhendes Projekt (abgeschlossen/archiviert) wird ausgelassen.
- R51 „Terminplan stoppen“ beendet zugehörige Dauerläufe mit.
- R52 Rückstau-Anzeige = ⌈wartende / max_je_tag⌉ Werktage.

**Stopp & Storno**
- R53 Stopp: keine neuen Anfragen/Erinnerungen für die Objekte des Laufs; eingereihte Mails werden angehalten; offene Vorschläge und Links bleiben gültig, Termine bleiben belegt; keine Anruf-Erinnerung mehr.
- R54 Einzeln ausgelöste Vorschläge („Neuer Terminvorschlag“) sind eigene Läufe („vorgang-einzeln-…“).
- R55 Storno der offenen Vorschläge eines gestoppten Laufs: Slots frei, Links ungültig, keine Mail; Objekte ohne je gesendete Mail zurück auf „neu“; bestätigte Termine bleiben; endgültig.
- R56 Neuer Terminplan für gestoppte Objekte erst nach Storno ihrer offenen Vorschläge.

**Buchung, Umbuchen, Absage**
- R57 Eigentümer bestätigt per Klick oder wählt über die Buchungsseite einen anderen Slot (`buchung_bestaetigt` mit `slot_alt`); Erkundung → Objekt `terminiert`.
- R58 Eigentümer kann umbuchen (`buchung_umgebucht`, Akteur kunde).
- R59 Disponent kann umbuchen (Kalender) innerhalb ~91 Tagen; nur auf Slots mit genug Restkapazität; nicht bei abgeschlossenen Vorgängen.
- R60 „Der Trupp-Tag wird sofort umgebucht“ – Benachrichtigung des Eigentümers ist nicht dokumentiert (Q5).
- R61 Absage/Storno → Buchung `cancelled`, Erkundungsstatus zurück auf `offen`.
- R62 Fällt ein Termin-Tag weg, versucht das System einen Ersatzvorschlag (`ersatz`/`erkundung_ersatz`), außer bei Gründen wie `antwort_bereits_erhalten`.
- R63 „Erledigt melden“ schließt den Termin endgültig (kein Umbuchen/Absagen/Zurücknehmen); erlaubt auch vor dem Termindatum (nur Hinweis).

**Erkundung → Installation**
- R64 Mit Schalter „Erkundung terminieren“ bekommen neue Objekte zuerst einen Erkundungstermin; Installation erst nach Freigabe.
- R65 Einschalten nur, wenn ≥ 1 aktiver Erkunder und alle (5) Erkundungsvorlagen freigegeben.
- R66 Installation freigeben: ganzes Projekt, einzelne Straßen oder Objekt-IDs; Option „Ohne Erkundung“ setzt offene Objekte auf `nicht_noetig`.
- R67 „Kein Zugang“ bei Erkundung setzt Status zurück auf `offen` (mit Grund).
- R68 Erkundungsergebnis kann per Tageslink (Erkunder) oder im Cockpit („erfasseImBuero“) erfasst werden; „nicht nötig“ mit Aufwandswert; „wieder nötig“ setzt auf offen.

**Tageslinks**
- R69 Ein Link je Erkunder und Tag; automatische Ausstellung + Mail am Vorabend 18:00, wenn Termine anstehen (Schalter `erkunder_abendmail`).
- R70 Gültig von Vortag 18:00 bis Tag+1 12:00.
- R71 Terminänderungen nach Versand werden dem Erkunder nachgemeldet (`aenderungen`, `aenderung_gesendet_am`).
- R72 Manuelles Ausstellen zeigt den Link genau einmal; erneutes Ausstellen sperrt den alten (`ersetzen:true`).
- R73 Gesperrter Link zeigt nur „gesperrt“.

**Aufwand**
- R74 Faustformel = Sockel + Stunden je WE × WE × Faktor(Leitungsweg); ohne Erkundung: Sockel + `ohne_erkundung_je_we_stunden` × WE (vermutlich ohne Faktor; Q9).
- R75 Erfahrungszelle gilt erst ab `mindest_vergleichsobjekte` (5); sonst Faustformel.
- R76 Tabellen wirken erst nach Freigabe; Freigabe löst die bisherige ab.
- R77 Tabellenvorschläge entstehen aus Altdaten oder monatlich aus Rückmeldungen mit Stunden.
- R78 Rückmeldung „erledigt“ kann tatsächliche Personenstunden und Personen vor Ort liefern (Lerndaten).

**Aushang / Dokumente**
- R79 Aushang-Weg je Eigentümerart: privat → PDF an Bestätigung; Unternehmen/Hausverwaltung → Aushang-Liste (selbst aushängen); WEG/unbekannt konfigurierbar; „Unternehmen ab N WE“, wenn Eigentümer unbekannt (13).
- R80 Aushang „fällig“, wenn Termin ≤ 10 Tage entfernt und nicht abgehakt.
- R81 Haken setzen nur bei eingeschalteter Aushang-Liste.
- R82 Optional: Info-Blatt und Aushang an jede Bestätigung (auch nach Umbuchung), Aushänge 10 Tage vorher nach SharePoint.
- R83 Sammel-PDF meldet fehlende Aushänge per Header.

**Kalender / Exporte**
- R84 ICS enthält nur bestätigte Termine; UID stabil je Buchung, SEQUENCE = Buchungsversion.
- R85 CSV enthält alle Status.
- R86 Zeitraumparameter und Filter des Kalenders gelten 1:1 für Exporte.
- R87 Kalender zeigt Kapazität nur für Installation sinnvoll (WE/h); Erkundung nur Termine.

**Allgemein**
- R88 Alle Admin-Aktionen (Trupps, Umstellung, Erkunder, Terminarten, Dauerlauf, Stopp) nur für Admin; Leser sehen Hinweis.
- R89 Optimistisches Sperren mit `expected_version` + Idempotency-Key.
- R90 Mehrere Projekte: Abfragen tragen `projekt_id` (oder `alle`).
- R91 Kontakt-/Projektbezogene Pausen („projekt_ruht“) gelten für alle Läufe.
- R92 Assistent kann Abwesenheiten anlegen – nur über Freigabe-Karte (Protokoll `quelle: agent_freigabe`).

### 3.4 Kundenanforderungen (PDFs) – umgesetzt in Cockpit?

| Anforderung | Quelle | Cockpit | Beleg/Kommentar |
|---|---|---|---|
| Termine bis 8 Wochen im Voraus | Std. V1 §1 | teilweise | Buchungsseite 42 Tage, Dauerlauf 21/30 Tage, Kapazität erzeugen Default 56 Tage |
| Mail mit konkretem Vorschlag + Kalender zur Eigenwahl, Übernahme | Std. V1 §2 | ja | Erstanschreiben mit `{{terminvorschlag}}`, `{{bestaetigungslink}}`, `{{buchungslink}}` |
| 2. und 3. automatische Anfrage, danach Status + Vorlage zur Kontrolle | Std. V1 §3 | ja | Erinnerung 1/2, Erneuerung, Anrufliste, Klärfälle |
| 6–12 WE je Trupp/Tag | Std. V1 §6 | ja (WE-Modell) | WE-Regel 6/12 |
| Zwei Objekte/Tag in Fenstern 09–14 und 14–19 | Std. V1 §6 | **nein** | ein Slot je Trupp-Tag 09–18; Eigentümer erfährt keine Halbtagszeit („etwa einen halben Tag“) |
| > 12 WE nur ein Objekt/Tag | Std. V1 §6 | ja | Exklusiv ab 13 WE |
| Tageskapazität nie überschreiten | Std. V1 §6 | ja (Installation) / **nein** (Erkundung, F2) | Doppelbelegungen in Erkundungsslots |
| Aushang 10 Tage vorher, Adresse/Datum/Zeit, nach Adresse sortiert, druckfertig | Std. V1 §7, Opt. §12 | teilweise | PDF je Buchung/Sammel-PDF, SharePoint 10 Tage; Sortierung nach Adresse nicht belegt; Firmenvorlage wird nicht verwendet (Cockpit-Layout mit Logos) |
| Trupp = 2 Techniker, 2–10 Trupps | Opt. §2 | ja | Personen je Trupp 2; Trupps 1–12 |
| Zeitbedarf nicht nur nach WE; Keller-/Leitungsaufwand | Opt. §3, §7, §18 | vorbereitet, **live nein** | Stundenmodell + Aufwand existieren, `kapazitaet_in_stunden` aus |
| Installationsarten Schacht/Steiger/Treppenhaus | Opt. §4 | ja (Erfassung) | Leitungsweg + Faktoren |
| Anwesenheitsprüfung Mieter bei Steiger; Zugangsprüfung vor finaler Bestätigung | Opt. §4B, §15 | **nein** | nur Zugang Keller/Treppenhaus/Wohnung als Ja/Nein; keine Sperre der Bestätigung |
| Objekt = Gesamtaufgabe (100 %) | Opt. §5 | ja | Buchung je Objekt |
| 1–2 Objekte je Trupp/Tag | Opt. §6 | teilweise | nur im Stundenmodell (max 3, Live); WE-Modell erlaubt viele Kleinobjekte |
| Große Objekte 2-Tage-Strategie (Vorbau/Wohnungen) | Opt. §8 | teilweise | Mehrtagesketten im Stundenmodell, ohne fachliche Phasen |
| Vorlauf 2–3 Wochen, bei Bedarf 4–8 | Opt. §9 | teilweise | frühester Termin 1 WT; kein Ziel-Vorlauf je Objektklasse |
| Eigentümer-Terminierung, Eigentümer informiert Mieter, Firma hängt Aushang | Opt. §10 | ja | Aushang-Wege |
| Mieter-Terminierung / Nachinstallation einzelner WE | Opt. §11 | **nein** | – |
| Kalenderlogik inkl. Trupp-Auswahl | Opt. §13 | teilweise | Trupps austauschbar, keine Qualifikation/Region |
| Statusmodell (offen … nicht zugänglich) | Opt. §14 | ja (abweichende Namen) | `zugang_gescheitert`, `erledigt`, `abgelehnt` … |
| Standard-Datensatz je Objekt (installierte/offene WE, Schacht frei, Metallkanal, Mieterkontakte, Wunschzeitraum …) | Opt. §16 | teilweise | viele Felder fehlen |
| Parameter je Projekt (Trupps, Arbeitszeiten, Ziel-WE, Vorlauf, Fahrzeit …) | Opt. §17 | **nein** (mandantenweit) | nur Einsatzfenster/Erkunder je Projekt |
| Geografische Bündelung, Fahrzeit, Wochenplanung nach Gebiet | Opt. §19 | teilweise | Wegeplanung (Gebiet/Straße) v. a. Erkundung; keine Distanz/Fahrzeit, keine Wochen-Gebietsplanung; Installation nur Reihenfolge |

---

## 4) Endpunkte

| # | Methode | Pfad | Zweck | Request | Response (Kern) |
|---|---|---|---|---|---|
| 1 | GET | `/api/v1/kalender` | Kalenderdaten | `von, bis, q?, plz*, stadtteil*, trupp*, status*, nur_personen?, erkunder_id?, art=erkundung?, projekt_id?` | s. S1 |
| 2 | GET | `/api/v1/kalender/export` | CSV/ICS | wie 1 + `format=csv|ics` | Datei |
| 3 | GET | `/api/v1/kalender/slots` | Umbuch-Slots | `buchung_id, von, bis` | `buchung{id,status,version,slot_id}, items[slot]` |
| 4 | POST | `/api/v1/kalender/umbuchen` | Umbuchen | `buchung_id, slot_id, expected_version` | 2xx; Fehler `invalid_transition, stale_object, slot_unavailable, booking_rejected` |
| 5 | GET | `/api/v1/slots` | Slot-Vorschläge je Objekt (Klärfälle/Objekt) | `objekt_id, from, to, limit?` (Client: heute + 60 Tage) | `items[slot]` |
| 6 | GET | `/api/v1/objekte/{id}/termin.ics` | ICS je Objekt | `buchung_id?, projekt_id?` | Datei / 404 |
| 7 | GET | `/api/v1/buchungen/{id}/info-blatt` | Info-Blatt PDF | – | PDF |
| 8 | GET | `/api/v1/buchungen/{id}/aushang` | Einzel-Aushang | – | PDF |
| 9 | GET | `/api/v1/aushaenge` | Sammel-Aushänge | `von?, bis?, weg?` | PDF + Header `X-Aushaenge-Fehlend` |
| 10 | GET | `/api/v1/aushang-liste` | Aushang-Liste | `von?, bis?, projekt_id?` | `{von,bis,items[]}` |
| 11 | POST | `/api/v1/aushang-liste/{buchung}/haken` | Abhaken | `expected_version, ausgehaengt` | `{ausgehaengt_am, version}` |
| 12 | GET | `/api/v1/einstellungen` | Einstellungen | – | `{settings, version, wirkung?, hinweise[]}` |
| 13 | PUT | `/api/v1/einstellungen` | speichern | `expected_version, settings` | wie 12; Konflikt `stale_rule` |
| 14 | POST | `/api/v1/einstellungen/tagfolgen` | Folgen Feiertage/Sperrzeiten | `zeitraeume[{von,bis}]` | `{vorschlaege_ersetzen, termine_umbuchen}` |
| 15 | POST | `/api/v1/kapazitaet/erzeugen` | Kapazität (Vorschau/Lauf) | `expected_version, von, bis, ausfuehren` | `dry_run, von, bis, trupp_tage{angelegt, unveraendert, reserviert_belassen, deaktiviert}, slots{angelegt, deaktiviert}, arbeitstage, wellen_zuordnung[], warnungen[], erkunder{erkunder, tage{…}, slots{…}}` |
| 16 | GET | `/api/v1/kapazitaet/trupps` | Trupps / Vorschau | `anzahl?` | `version, anzahl, uneinheitlich, min, max, zeitfenster, trupps[{spur,tage_bis}], auslaufend[], horizont_bis, aenderung?` |
| 17 | POST | `/api/v1/kapazitaet/trupps` | Trupps ändern | `expected_version, anzahl` | wie 16 |
| 18 | POST | `/api/v1/kapazitaet/umstellen` | WE→Stunden | `expected_version, ausfuehren` | `tage[{datum, spur, vorher_we, kapazitaet_we, nachher_minuten, kapazitaet_minuten, objekte, konflikt, grund, hinweis}], umgestellt, version, konflikte, max_objekte_je_einsatztag, gekuerzt` |
| 19 | GET | `/api/v1/terminarten` | Terminarten | – | s. 3.1 |
| 20 | PUT | `/api/v1/terminarten/{art}` | speichern/Schalter | `expected_version, termin_dauer_minuten, erste_stufe_in, stufen_abstand, link_gueltigkeit, antwortfrist?, aktiv?` | wie 19; `erkundung_nicht_bereit` |
| 21 | GET | `/api/v1/erkunder` | Liste | – | `items[erkunder]` |
| 22 | POST | `/api/v1/erkunder` | anlegen | Erkunderfelder + `expected_version:1` | Erkunder (+`termine_hinweis`) |
| 23 | PUT | `/api/v1/erkunder/{id}` | ändern/(de)aktivieren | dto. | dto. |
| 24 | GET | `/api/v1/einsatzfenster` | Fenster | `erkunder_id?, art=erkundung` | `items[]` |
| 25 | POST/PUT/DELETE | `/api/v1/einsatzfenster[/{id}]` | Fenster pflegen | `expected_version, erkunder_id, gueltig_von, gueltig_bis, aktiv, wochentage, beginn_minute, ende_minute, projekt_ids, folgen_stand` | – |
| 26 | POST | `/api/v1/einsatzfenster/folgen` | Folgen | wie 25 + `einsatzfenster_id, loeschen` | `folgen{stand, vorschlaege_ersetzen, termine_umbuchen}` |
| 27 | GET | `/api/v1/erkunder-abwesenheiten` | Abwesenheiten | `erkunder_id?` | `items[]` |
| 28 | POST/PUT/DELETE | `/api/v1/erkunder-abwesenheiten[/{id}]` | pflegen | `expected_version, erkunder_id, von, bis, grund, folgen_stand` | – |
| 29 | POST | `/api/v1/erkunder-abwesenheiten/folgen` | Folgen | + `abwesenheit_id, loeschen` | wie 26 |
| 30 | GET | `/api/v1/einsatzplan` | Wochenplan Erkunder je Projekt | `projekt_id` (leer = alle) | `{von, bis, wochen, projekte[]}` |
| 31 | GET | `/api/v1/erkunder/{id}/tageslinks` | Links | `tag?` | `items[tageslink]` |
| 32 | POST | `/api/v1/erkunder/{id}/tageslinks` | ausstellen | `expected_version:1, tag, ersetzen` | Tageslink inkl. `link`; `tageslink_vorhanden` |
| 33 | POST | `/api/v1/tageslinks/{id}/sperren` | sperren | `expected_version` | Tageslink |
| 34 | GET | `/api/v1/aufwand/einstellungen` | Faustformel | – | s. 3.1 |
| 35 | PUT | `/api/v1/aufwand/einstellungen` | speichern | Felder + `expected_version` | dto. |
| 36 | GET | `/api/v1/aufwand/tabellen` | Tabellen | – | `items[]` |
| 37 | GET | `/api/v1/aufwand/tabellen/{n}/vergleich` | Vergleich | `gegen?` | `{nummer, gegen, zellen[]}` |
| 38 | POST | `/api/v1/aufwand/tabellen/{n}/freigabe` | freigeben | `expected_version` | Tabelle |
| 39 | POST | `/api/v1/vorgang/entwurf` | Terminplan-Entwurf | `projekt_id?, import_run_id?, art?, vergangene_erneuern?` | s. S9 |
| 40 | POST | `/api/v1/vorgang/start` | Terminplan freigeben | + `expected_version, plan_hash` | dto. (`dry_run:false`) |
| 41 | GET | `/api/v1/vorgang/dauerlauf` | Dauerlauf | `projekt_id, art` | Dauerlauf |
| 42 | GET | `/api/v1/vorgang/dauerlaeufe` | aktive Dauerläufe | `art` | `items[]` |
| 43 | PUT | `/api/v1/vorgang/dauerlauf` | setzen | `expected_version, projekt_id, art, aktiv, max_je_tag?, horizont_tage?` | Dauerlauf |
| 44 | GET | `/api/v1/playbook/regeln` | Regeln | `art` | s. 3.1 |
| 45 | PUT | `/api/v1/playbook/regeln` | Regel ändern | `expected_version, art, wegeplanung | sendelimit_je_tag` | dto. |
| 46 | GET | `/api/v1/vorgang/laeufe` | Läufe | – | `laeufe[], gestoppte[], verwaltung[]` |
| 47 | POST | `/api/v1/vorgang/stopp` | stoppen | `expected_version:1, lauf` | s. S9 |
| 48 | POST | `/api/v1/vorgang/stopp/vorschlaege` | Vorschläge stornieren | `expected_version:1, lauf, erwartet` | s. S9 |
| 49 | POST | `/api/v1/projekte/{id}/installation-freigeben` | Freigabe | `expected_version, ganz?|strassen?|objekt_ids?, ohne_erkundung` | `{freigegeben, auf_nicht_noetig_gesetzt}` |
| 50 | GET/PUT | `/api/v1/projekte/{id}/tourtage` | Tourtage | PUT: `aktiv, expected_version, vorschlaege, termine` | `{projekt_id, aktiv, version, betriebsfreigabe, vorschlaege, termine, folgen}` |
| 51 | GET | `/api/v1/projekte/{id}/strassen` | Straßen für Freigabe | – | `[{strasse, objekte, erkundet}]` |
| 52 | GET | `/api/v1/playbook` | Playbook-Status (Kapazität, Entwurf, Versand) | `art?, projekt_id?` | s. Dumps |
| 53 | POST | `/api/v1/objekte/{id}/rueckmeldung` | Erledigt/Zugang gescheitert | `ergebnis, expected_version, begruendung?, tatsaechliche_personenstunden?, personen_vor_ort?` | – |
| 54 | PUT | `/api/v1/objekte/{id}/erkundung?projekt_id=alle` | Erkundung erfassen/nicht nötig/wieder nötig | Ergebnisfelder bzw. `erkundung_status` | `{erkundung}` |
| 55 | GET | `/api/v1/einstellungen/schalter` | Feature-Schalter (`erkundung_aktiv`, `kapazitaet_in_stunden`, `aushang_nach_eigentuemer`, `terminplan_nachschub`, `wegeplanung`, `vorschlag_erneuern_automatisch`, `erkunder_abendmail`, `oberflaeche_neu` …) | – | `{version, ki, automatik, umbau{…}}` |

---

## 5) Schwächen / Fehler (mit Belegen)

- **F1 Abwesenheit/Deaktivierung verschiebt keine Termine.** Erkunder B: Abwesenheit „Krankheit“ 07.–11.12.2026 (angelegt 07.12. 08:48 über Assistenten-Freigabe). Kalender 12/2026 zeigt für Erkunder B an diesen Tagen weiterhin **36 bestätigte + 2 vorgeschlagene Termine**; Tageslink für 08.12. mit 10 Terminen wurde am 07.12. 18:00 verschickt. Protokoll `erkunder_termine_neu_gerechnet`: `slots_entfernt 90`, aber `reserviert_belassen 34`. Die Vorschau sagt nur „Bestätigte Termine umbuchen: N“ – niemand tut es. Gleiches bei „Deaktivieren“ („Bestehende Termine bleiben“).
- **F2 Doppelbelegung von Erkunder-Slots.** In 11/2026–01/2027: 21× zwei offene Vorschläge im selben Slot desselben Erkunders, 38× bestätigter Termin + offener Vorschlag im selben Slot (Kalender Tag/Woche zeigt zwei Karten zur selben Zeit, z. B. 11:30 „Vorgeschlagen“ neben „Erledigt“). Ein Eigentümer kann so einen bereits belegten Slot bestätigen oder bekommt ihn vorgeschlagen.
- **F3 Feiertag wirkt nicht.** Heiligabend 24.12.2026 steht in der Feiertagsliste, trotzdem: Installationskalender „24/24 WE frei“ am 24.12. und 10 Erkundungstermine am 24.12. – im Widerspruch zum UI-Text „Feiertage und Sperrzeiten gelten sofort“. Zudem Liste uneinheitlich (Heiligabend 2026 ja, 2027 nein; Silvester nie) und manuell gepflegt, endet 2027.
- **F4 „0/0 WE frei“ in der Erkundungs-Monatsansicht.** Erkundung hat keine WE-Kapazität (`kapazitaet_we` 0), die Monatszelle zeigt trotzdem „0/0 WE frei“ (Beleg desktop_50_monat). Die Woche blendet es aus → inkonsistent; freie Erkunder-Slots werden nirgends angezeigt.
- **F5 Terminzähler zählt Abgesagte mit.** „422 Termine“ (Erkunder A, 12/2026) = 206 vorgeschlagen + 158 bestätigt + 58 abgesagt.
- **F6 Erkundungsdauer unrealistisch/irreführend.** Feld „Dauer eines Termins – Minuten, mit Fahrt“: 30 min (Standard 60). Slots liegen lückenlos 09:00–18:00 (18 Termine/Tag, keine Pufferzeit, keine Fahrzeit zwischen Adressen), obwohl Wegeplanung Termine bis 7 Tage verschieben darf. Gleichzeitig Erkunder-Aufwandsschätzung vs. Faustformel: Erkunder setzen im Median **55 %** des Faustformelwerts (91 Erfassungen, alle Quelle Faustformel) → Faustformel überschätzt etwa um Faktor 2.
- **F7 Feldbezeichnung falsch.** „Erste Erinnerung nach dem Start“ ist tatsächlich die Verzögerung der **ersten Mail** (Playbook: „Erste Mail in 15m“).
- **F8 Textwiderspruch Erneuerung.** Grundtext `erneuert_max_erreicht` sagt fest „Schon zweimal ohne Antwort erneuert“, Einstellung `vorschlag_erneuern_max` = 1.
- **F9 Kapazität im WE-Modell ignoriert Aufwand.** `kapazitaet_in_stunden: false`: live wird nur nach WE geplant – genau das, was die Kundenanforderung („WE-Anzahl allein darf niemals das einzige Kriterium sein“) ausschließt. Defaults widersprüchlich: Code-Default „höchstens 2 Objekte“, gespeichert 3, Kunde wünscht 1–2.
- **F10 Uneinheitliche Wochentagscodierung.** Zeitfenster 1=Mo…7=So; Erkunder/Einsatzfenster 0=So…6=Sa.
- **F11 Überlappende Zeitfenster nicht validiert.** Je Wochentag zwei Fenster (08–16 inaktiv, 09–18 aktiv); bei beiden aktiv entstünden doppelte Trupp-Tage. Inaktive Fenster stehen ununterscheidbar in der Liste (Screenshot-Text zeigt beide ohne Status).
- **F12 Unsinnige Einsatzfenster möglich / drei verschiedene Defaults.** Erkunder A: Fenster 7 Tage, 00:00–24:00, Ende offen (wirkt wie „keine Einschränkung“, inkl. Wochenende, obwohl Mo–Fr gearbeitet wird). Defaults: Erkunder 08:00–16:00, Einsatzfenster 08:00–17:00, Zeitfenster 08:00–16:00, Live 09:00–18:00.
- **F13 Arbeitszeit-Anzeige uneinheitlich.** „Mo–Fr · ab 09:00 Uhr · 9 Stunden“ (Legacy) vs. „Mo–Fr 09:00–18:00“ (Zeitplan) für identische Zeiten.
- **F14 Aushang-Horizonte widersprüchlich.** Kalender-Tooltip „in 10 Tagen“, Aushang-Liste „nächsten 14 Tagen“, fällig ≤ 10 Tage, Mock 11 Tage (264 h). Aushang-Liste ist live ausgeschaltet, während „Aushang an jede Bestätigung“ an ist. Button „Aushänge (PDF)“ erscheint auch in der Erkundungsansicht, ohne Bezug zu Erkundung.
- **F15 Toter Filter.** „Weitere Filter › Trupp“ wird im Kalender mit leerer Werteliste aufgerufen und erscheint nie.
- **F16 Export-Inkonsistenzen.** CSV mischt Rohstatus (`confirmed`) und deutsches „Stand“ („Vorschlag“ ≠ UI „Vorgeschlagen“); Erkundungs-CSV-Spalte „Trupp“ leer. ICS-ORGANIZER ist eine Adresse aus dem M365-Tenant der Agentur, nicht das Kundenpostfach (Antworten auf Kalendereinladungen gehen ins Leere).
- **F17 Umbuchen-Dialog nur für Trupp-Logik formuliert.** Leertext „kein Trupp-Tag frei, der N WE aufnehmen kann“ und „Der Trupp-Tag wird sofort umgebucht“ auch bei Erkundung; Suchfenster kann in der Vergangenheit beginnen (bis Termin − 45 Tage); keine Info, ob der Eigentümer benachrichtigt wird.
- **F18 Scheinbares optimistisches Sperren.** `expected_version: 1` fest verdrahtet bei Stopp, Storno, Umstellungs-Vorschau und Tageslink-Ausstellung.
- **F19 Zählerfehler.** Playbook Erkundung „Vorlagen: freigegeben 7 von 5“.
- **F20 „Erledigt melden“ vor dem Termin möglich** (nur Hinweis), danach unumkehrbar.
- **F21 „Installation freigeben“ ohne Vorschau.** Ein Klick gibt das ganze Projekt frei und setzt mit „Ohne Erkundung“ (Default je nach Schalter) offene Objekte auf `nicht_noetig`; keine Anzeige der betroffenen Anzahl vorab.
- **F22 Sendelimit am Anschlag.** Eigener Wert 300 = Maximum; Faustregel „3 Mails je Anfrage“ → ~100 neue Anfragen/Tag, Dauerläufe zusammen 200/Tag → strukturell Rückstau; nur Warnung.
- **F23 Installationszeit wird nicht kommuniziert.** Erstanschreiben „Der Termin dauert etwa einen halben Tag“, Slot ist aber der ganze Trupp-Tag 09–18 ohne Vor-/Nachmittagsfenster.
- **F24 Einsatzplan irreführend.** Alle Duisburger Teilprojekte zeigen identisch `freie_slots_gesamt` 337 (Slots je Fenster, nicht je Projekt); UI zeigt freie/belegte Slots gar nicht, nur Erkundernamen.
- **F25 Regeländerungen wirken nur nach vorne / Betriebsskripte nötig.** Protokoll `kapazitaet_erzeugt` vom Betrieb: „Zeitfenster seit 18.11.2026 nur noch 09:00–18:00; die freien Termine des alten Fensters … sind aus dem Angebot“ (153 abgeschaltet) – Bereinigung per Skript statt durch die Anwendung.
- **F26 Antwortfrist-Änderungen per Betriebsskript** (Protokoll `terminart_geaendert` Quelle `einstellung.sh`, 6 → 4 Tage) – an der UI vorbei.
- **F27 Kalender-Monatsansicht mit 400+ Karten** ohne Verdichtung (Beleg 26 Karten an einem Tag) – auf Desktop kaum lesbar, mobil nur horizontal scrollbar.
- **F28 Schalter „Erkundung terminieren“ speichert die Formularfelder mit** (gleicher Request), unbeabsichtigte Wertänderungen möglich.

## 6) Verbesserungsvorschläge

1. **Ressourcenausfall als Workflow:** Abwesenheit/Deaktivierung erzeugt automatisch Umbuchungsvorschläge (gleiche Gegend, gleicher/anderer Erkunder) + Freigabekarte + Eigentümer-Mail; Tageslink/Abendmail für abwesende Personen unterdrücken.
2. **Harte Slot-Exklusivität:** Ein Slot hat höchstens eine aktive Buchung (Vorschlag oder bestätigt); Vorschläge halten den Slot bis Fristende (DB-Constraint), Konflikt beim Bestätigen → automatischer Ersatz.
3. **Kalender als Datenquelle für Feiertage** (gesetzliche Feiertage je Bundesland automatisch, Zusatztage wie 24./31.12. optional) und Feiertage/Sperrzeiten wirken sofort auf bestehende Kapazität mit Folgen-Workflow.
4. **Ein Kapazitätsmodell je Terminart:** Installation in Personenstunden mit Halbtagsfenstern (09–14/14–19) und Objektlimit 1–2, Aufwand aus Erkundung; Erkundung in Minuten mit Fahrzeitpuffer zwischen Adressen.
5. **Parameter je Projekt** (Trupps, Zeitfenster, Ziel-WE, Vorlauf, Fahrzeitgrenze) mit Mandanten-Default (Kundenanforderung §17).
6. **Geoplanung:** Geokodierung, Cluster je Gebiet, Tages-/Wochen-Gebietsplan für Trupps und Erkunder, Fahrzeit als Kostenfaktor statt nur Straßen-Sortierung.
7. **Zugangsprüfung als Gate** vor finaler Bestätigung bei Steiger durch Wohnungen (Mieteranwesenheit), Mieter-Terminierung/Nachinstallation als eigene Terminart.
8. **Einheitliche Enums & Defaults:** Wochentage ISO (1–7), ein Default-Arbeitsfenster, ein Statusvokabular in UI/CSV/ICS.
9. **Kalender verbessern:** Freie Slots auch bei Erkundung zeigen, Zähler ohne Abgesagte (Filter „Abgesagte ausblenden“), Verdichtung („+18 weitere“), Ressourcen-Zeitstrahl (Personen als Zeilen), Drag-&-Drop-Umbuchen mit Regelprüfung.
10. **Echtes optimistisches Sperren überall**, keine fest verdrahteten Versionen.
11. **Vorschau vor jeder Massenaktion** (Installation freigeben, Stopp, Kapazität erzeugen) mit betroffenen Objekten.
12. **ICS/Kalender-Sync** mit dem Kundenpostfach als Organizer; optional Abo-Feed je Erkunder/Trupp statt Datei-Download.
13. **Aufwandsmodell kalibrieren:** Faustformel-Startwerte anhand der vorhandenen Erkunderwerte (Faktor ~0,55) korrigieren; Lernschleife aus Rückmeldungen automatisch vorschlagen.
14. **Aushang:** ein Horizont (10 Tage), Kundenvorlage (PDF-Template) befüllen, Sortierung nach Adresse, Aushang-Liste und PDF-Weg konsistent schalten.
15. **Betriebsskript-Änderungen in die UI holen** (Antwortfrist, Kapazitätsbereinigung) inkl. Protokoll.

## 7) Offene Fragen (aus dem Archiv nicht bestimmbar)

- Q1 Slot-Ranking (`rank`, `reason`) und Auswahlalgorithmus des Entwurfs (Server); nur Begründungstexte aus Mocks („Passend zur Objektgröße und zur aktiven Welle“, „Ab 13 WE: ganzer Trupp-Tag nur für dieses Objekt“).
- Q2 Wirkung von „Minimum WE je Trupp-Tag“ (6): Untergrenze für Tagesauslastung, für Vorschläge oder nur Plausibilität?
- Q3 Semantik und Priorisierung von „Wellen“ (keine aktiv) inkl. `behalten`.
- Q4 Öffentliche Buchungsseite: Darstellung, Regeln (Horizont 42 Tage, Sortierung bei Wegeplanung, Bündelung mehrerer Objekte, Umbuchen/Absagen durch Eigentümer, Fristen) – nicht im Archiv.
- Q5 Benachrichtigt ein Umbuchen durch den Disponenten den Eigentümer und den Erkunder (Änderungsmeldung Tageslink)?
- Q6 Erkunder-Tageslink-Seite (Handy): Felder, Offline-Verhalten, Änderungsmeldungen – nur Ergebnisfelder bekannt.
- Q7 „Tourtage“ je Hauptprojekt (`tour_horizont_tage` 14): Bedeutung, Betriebsfreigabe, Folgen.
- Q8 Antwortfrist-Mechanik im Detail (Slot-Reservierung, Verhalten nach Ablauf, Verhältnis zu Erinnerungen und 30-Tage-Link).
- Q9 Formel „Ohne Erkundung je Wohneinheit“ (mit oder ohne Leitungsweg-Faktor, mit Sockel?).
- Q10 Ersatzvorschlag-Logik bei entfallendem Termin-Tag (wann wird automatisch ersetzt).
- Q11 Layout/Inhalt Info-Blatt- und Aushang-PDF (keine PDFs erzeugt, keine Installationstermine bestätigt).
- Q12 Ob Einsatzfenster mit der Erkunder-Arbeitszeit geschnitten oder addiert werden (Erkunder A: Fenster 0–24 Uhr, Slots trotzdem 9–18 Uhr → vermutlich Schnittmenge).
- Q13 Herkunft der Doppelbelegungen (F2): bewusste Überbuchung von Vorschlägen vor Einführung der Antwortfrist (02.12.) oder Fehler?
- Q14 Verlängerung des Kapazitätshorizonts über 30.06.2027 (automatisch oder nur manuell).
