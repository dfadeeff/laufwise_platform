# Parität 01 – Shell, Heute, Assistent, Klärfälle, Anrufliste, Posteingang

Quelle: Read-only-Archiv `TLI_Cockpit_Export_2026-12-07` (Screenshots + Texte, prettified Frontend-Bundle, API-Dumps).
Stand des Archivs: 07.12.2026. Alle personenbezogenen Daten sind durch Platzhalter ersetzt (`<Eigentümer>`, `<Straße 1>`, `<Wohnungsgesellschaft X>`, Rollen wie „Admin A“, „Erkunder A“).
Cockpit-Code wird hier **nicht** zitiert; beschrieben sind Verhalten, Daten und Regeln. Feldnamen, Pfade, Enum-Werte und UI-Texte sind wörtlich übernommen.

Sprache: Deutsch. Terminologie: **Objekt** = Gebäude/Adresse aus der OXG-Liste; **Vorgang** = Objekt im Terminierungsprozess; **Klärfall** = Eskalation (`/api/v1/eskalationen`), die eine menschliche Entscheidung braucht; **Freigabe** = vom Assistenten vorbereitete, wartende Aktion (`/api/v1/agent/freigaben`); **WE** = Wohneinheiten.

Hinweis zu „Mock“-Modulen: Alle `*-mock-*.js` (u. a. `agent-freigaben-mock`, `agent-lernen-mock`, `einzelfall-mock`) werden **nur** im Entwicklungsmodus geladen. Die Laufzeit-Konfiguration des Live-Systems setzt `VITE_POLICY_API_SAME_ORIGIN=1` → Modus `api`; dann wird immer der echte HTTP-Client benutzt. Alle in diesem Dokument beschriebenen Screens liefen im Live-System gegen die echte API. Die Mocks sind nur nützlich als Beispiel-Shapes (sie stimmen mit den Dumps überein).

---

## 1. Übersicht der Screens

| # | Screen / Baustein | Route (Hash) | Modul(e) | Screenshot |
|---|---|---|---|---|
| S0 | Globale Shell: Seitenleiste, Kopfzeile, Projektwähler, Profilmenü, Sitzungs-Hinweis, Fehlergrenze | – | `index` (App-Wurzel), `ProjektWaehler` | alle |
| S1 | Suchpalette „Objekt suchen“ (Strg/⌘+K) | Overlay | `Suchpalette`, `klient` | – |
| S2 | Assistent-Dock (rechte Seitenleiste, auf allen Seiten) | Overlay/Spalte | `index` (Dock), `ChatBereich` (kompakt) | desktop_00 rechts |
| S3 | Heute (Dashboard) | `#heute` (Start) | `index` (Heute), `HeuteUmbau`, `HeuteFreigaben`, `HeuteKlaerfallDetail`, `NeueListeKarte`, `VorschlagKarte`, `EinsatzStunden`, `Kalenderdatei` | desktop_00, mobil_00 |
| S4 | Assistent (Vollbild-Chat) | `#assistent` | `ChatBereich`, `AgentFreigaben`, `ListenFragen` | desktop_01, mobil_01 |
| S5 | Assistent › „Was der Assistent gelernt hat“ | `#assistent?ansicht=gelernt[&abschnitt=warten]` | `AssistentGelernt` | desktop_02, mobil_02 |
| S6 | Klärfälle (Queue + Detail) | `#klaerfaelle` | `CockpitApp` (Ansicht `klaerfaelle`), `VorschlagKarte`, `Antworttext`, `Kommunikationsverlauf` | desktop_07, mobil_07 |
| S7 | Anrufliste | `#anrufliste` | `Anrufliste` | desktop_08, mobil_08 |
| S8 | Posteingang | `#posteingang` | `Posteingang`, `Antworttext`, `Suchpalette` (als Auswahl) | desktop_09, mobil_09 |
| S9 | Einstellung „Neue Anrufe per E-Mail“ (Anruf-Meldung) | in `#einstellungen` | `EinstellungenBereich` | desktop_18 |
| S10 | Assistenten-Konto (Microsoft-365-Benutzer des Assistenten) | in `#verbindung` | `AssistentenKonto`, `m365` | desktop_25 (Detail: Bereich „Verbindung“, andere Spec) |

Gesamt: 11 Screens/Bausteine (S0–S10), dazu ~25 Karten/Dialoge.

---

## 2. Screens im Detail

### S0 – Globale Shell & Navigation

**Zweck:** Rahmen für alle Bereiche: Navigation, Projektkontext, Suche, Hilfe, Assistent, Konto.

**Routing:** Hash-basiert (`#<adresse>`; Objekt: `#objekt/<uuid>[/<abschnitt>][?buchung_id=…]`). Ungültige Hashes werden verworfen. Erlaubte Query nur `[A-Za-z0-9_.=&-]{0,200}`; Abschnittsnamen `^[a-z][a-z0-9-]{0,39}$`; Buchungs-ID `^[a-zA-Z0-9-]{1,64}$`. Startroute = `heute`. Browser-Zurück funktioniert (hashchange). Beim Wechsel zu `#support` merkt sich die App die vorherige Route (für den Support-Kontext).

**Seitenleiste** (Breite 18rem, Titel „TLI Cockpit“):
- Hauptpunkte: **Projekte** (nur wenn Projekte-API verfügbar), **Heute**, **Objekte**, **Einstellungen**.
- Trenner, dann Klappknopf **„Experte“** (Zustand in `localStorage["cockpit.experte"]` = `offen|zu`; öffnet sich automatisch, wenn die aktuelle Seite ein Experte-Punkt ist). Experte-Punkte (eingerückt, kleiner): **Klärfälle, Anrufliste, Posteingang, Import, Korrekturliste, Tagesreport, Playbook, Assistent, Protokoll, Excel** (nur mit Schalter `m365_assistent`), **Support** (Schalter `support_eingang`).
- Unter-Reiter (nicht in der Leiste, aber eigene Routen): Objekte → `liste`/`kalender`/`aushang` (Aushang nur mit `aushang_nach_eigentuemer`); Einstellungen → `absender`, `automatik`, `termine` („Termine & Trupps“), `terminarten`, `erkunder`, `aufwand` (diese drei mit `oberflaeche_neu`), `vorlagen`, `verbindung` („Microsoft 365“). Routen `zusagen/kalender/aushang` markieren „Objekte“ aktiv, Einstellungs-Unterseiten markieren „Einstellungen“.
- **Badge an „Heute“**: Summe = offene Klärfälle + neue Listen + „weitere“ (= fällige Erkundungen + fehlende Erkundungsergebnisse + Aushänge ohne Haken + offene Support-Meldungen + Anzahl M365-Hinweise). Farbe rosa, wenn Klärfälle > 0, sonst neutral. Wird außerhalb von Heute per `GET /api/v1/heute` geladen (bei Login, Projektwechsel, Tab-Rückkehr). Beispiel im Archiv: 245 = 194 + 0 + 51.
- **Einklappen** (Desktop ≥ lg): Knopf „Seitenleiste einklappen/ausklappen“, Zustand `localStorage["cockpit.seitenleiste"]=schmal|breit`; eingeklappt nur Icons mit Tooltip.
- **Mobil** (< lg): Leiste ist ausgeblendet, Hamburger „Navigation öffnen“ blendet sie als Overlay ein (dunkler Hintergrund, Esc/Klick schließt, Fokusfalle). Auf < sm steht der Projektwähler oben in der ausgeklappten Leiste.

**Kopfzeile** (sticky, 3.5rem):
1. Hamburger (nur mobil).
2. **Projektwähler** (Select „Projekt wählen“; Einträge: „Alle Projekte“ + Projekte; Admin + `oberflaeche_neu`: „Neues Projekt …“). Auf Desktop ab sm sichtbar; mit `oberflaeche_neu` auch mobil (kompakt). Wahl → `PUT`-artiger Aufruf „aktuelles Projekt setzen“ (`/api/v1/me/projekt`, mit `expectedVersion`, Idempotency-Key), danach wird ein globaler Projektfilter gesetzt: viele GETs bekommen `projekt_id=<id|alle>` angehängt. Fehlertext: „Das Projekt konnte nicht gewechselt werden. Bitte noch einmal versuchen.“ Ungültige gespeicherte Auswahl fällt auf „Alle Projekte“ zurück.
3. **Sitzungs-Hinweis** (erscheint ≤ 5 Min. vor Ablauf, aktualisiert alle 15 s und bei Tab-Wechsel): „Ohne Aktivität endet die Sitzung um HH:MM Uhr.“ + Link „Angemeldet bleiben“ (ruft aktuelle Sitzung ab). Wenn das harte Ende erreicht ist: „Die Sitzung endet um HH:MM Uhr. Danach bitte neu anmelden.“ Bei Ablauf automatischer Verlängerungsversuch, sonst Abmeldung.
4. **„Suchen“** (nur mit Objekt-Schicht = Schalter `oberflaeche_neu`), Tastenkürzel **Strg+K / ⌘+K** (Capture-Phase, toggelt die Suchpalette).
5. **„Hilfe“** (Link auf `#support`, nur mit `support_eingang`).
6. **„Assistent“** (toggelt das Dock; deaktiviert auf `#assistent`). Tastenkürzel Strg+K nur, wenn die Suche nicht aktiv ist (sonst gehört Strg+K der Suche).
7. **Profilmenü** „Angemeldet als <Anzeigename>“: Einträge „Sitzungen“ (Liste: Gerät/„Unbekanntes Gerät“, Badge „Dieses Gerät“, „Zuletzt aktiv“, „Angemeldet am“; Text „Eine Sitzung endet nach 8 Stunden ohne Aktivität, spätestens nach 7 Tagen.“), „Überall abmelden“ (Bestätigungsdialog „Überall abmelden?“ – „Alle Sitzungen dieses Kontos enden, auch diese hier. …“), „Gemerkte Geräte“ und „Mobilnummer“ (nur wenn 2. Faktor Pflicht/SMS aktiv), „Abmelden“. Admin-Warnung im Menü, wenn 2FA Pflicht aber kein Kanal: „Der zweite Faktor ist Pflicht, wirkt aber nicht: …“. Esc/Außenklick schließt.

**Hauptbereich:** Inhalt mittig (max-w ca. 5xl), Ladeskelett je Bereich, **Fehlergrenze** je Bereich: „Der Bereich „<Name>“ ist abgestürzt“ + Fehlertext + „. Die übrige Bedienung bleibt nutzbar.“ + „Erneut versuchen“. Für Screenreader gibt es eine unsichtbare h1 „TLI Cockpit – <Bereich>“.

**Globale Fehlerbox** (für alle API-Fehler, Feld `art`):
| art | Text | Ton | Knöpfe |
|---|---|---|---|
| nicht_angemeldet | Anmeldung abgelaufen. Bitte neu anmelden; nichts wurde gespeichert. | Warnung | → Login |
| nicht_gefunden | Dieser Vorgang ist nicht mehr vorhanden. Die Liste wird beim Neuladen aktualisiert. | Info | Neu laden |
| veraltet | Der Vorgang wurde inzwischen geändert. Bitte neu laden und die Entscheidung prüfen — nichts wurde überschrieben. | Warnung | Neu laden |
| ungueltige_eingabe | Die Eingabe wurde abgelehnt. Bitte die markierten Felder prüfen. (+ Feldfehler-Liste) | Fehler | – |
| konflikt | Der Termin oder die Anfrage kollidiert mit einer anderen. Bitte neu laden. | Warnung | Neu laden |
| netzwerk | Keine Verbindung zum Server. Der Befehl kann gefahrlos erneut gesendet werden. | Warnung | Erneut senden |
| server | Serverfehler. Bitte später erneut versuchen und die Referenz melden. | Fehler | Erneut senden |
| manuell_entscheiden | Manuelle Entscheidung erforderlich: Bitte Nachricht lesen und selbst entscheiden. | Warnung | – |
| keine_berechtigung | Diese Aktion ist Admins vorbehalten. Ihre Anmeldung ist gültig — … Es wurde nichts geändert. | Info | – |
Plus „Referenz: <correlation_id>“ in Mono-Schrift. Status-Mapping HTTP→art: 401 nicht_angemeldet, 403 keine_berechtigung, 404 nicht_gefunden, 409 konflikt (bzw. veraltet bei `stale_*`), 400/422 ungueltige_eingabe, 5xx server, Fetch-Fehler netzwerk.

**Querschnittsregeln:**
- Jede schreibende Anfrage trägt `X-CSRF-Token` (aus `GET /api/v1/me`), `Idempotency-Key` (UUID) und `expected_version` (optimistische Sperre). Cookies `credentials: include`. Ziel-URL muss gleiche Origin haben.
- Rollen: `admin` (darf verwalten) vs. `operator`. Nicht-Admins sehen alles, Änderungen in Verwaltungsbereichen werden mit „Ändern dürfen hier nur Admins. …“ gesperrt.
- Feature-Schalter (`umbau_schalter` aus `/api/v1/me`): `erkunder_abendmail, anrufquellen, zweiter_faktor_pflicht, support_eingang, oberflaeche_neu, aushang_nach_eigentuemer, erkundung_aktiv, kapazitaet_in_stunden, m365_assistent, m365_rueckschreiben, assistent_projektbezug, agent_v2, agent_excel, sprache_eingabe, excel_im_original, excel_neue_dateien, buendelung_aus, vorschlag_erneuern_automatisch, terminplan_nachschub, wegeplanung, hinweis_spalte, listenabgleich`. Im Live-Stand an: alle außer `zweiter_faktor_pflicht, aushang_nach_eigentuemer, kapazitaet_in_stunden, excel_neue_dateien, buendelung_aus`.
- Zeitzone überall `Europe/Berlin`, Datumsformat de-DE.
- Ein `GET`-Cache mit „Höchstalter“ verhindert Doppel-Ladungen beim Seitenwechsel.
- Bei Tab-Rückkehr (visibilitychange) werden Heute-Zähler und Seite aktualisiert.
- Mit `oberflaeche_neu` öffnet ein Klick auf ein Objekt (aus Heute, Klärfälle, Anrufliste, Posteingang) die **Objekt-Schicht** (Overlay `#objekt/<id>`) statt der Inline-Ansicht. Spec der Objekt-Schicht: Bereich Objekte.

**Mobil:** Leiste als Drawer; Kopfzeilen-Labels („Suchen“, „Hilfe“, „Angemeldet als …“) werden auf kleinen Breiten zu Icons (sr-only); Knöpfe in Karten werden volle Breite, min. 44px hoch.

---

### S1 – Suchpalette „Objekt suchen“

- Modal-Dialog (Overlay; Klick auf Hintergrund oder **Esc** schließt; Fokusfalle). Titel „Objekt suchen“, Suchfeld (Combobox) Placeholder „Adresse, Name, Telefon oder OXG-ID“, Hinweis-Kbd „Esc“.
- Normalisierung: Eingabe getrimmt; sieht sie wie eine Telefonnummer aus (nur Ziffern/Leer/()/.-/, ≥ 4 Ziffern) → nur Ziffern und `+`; sonst Kleinbuchstaben.
- Mindestens **2 Zeichen**; Debounce **200 ms**; veraltete Antworten werden verworfen.
- `GET /api/v1/objekte?limit=8&q=<…>&projekt_id=<aktuelles Projekt|alle>` (als Auswahl-Werkzeug im Posteingang immer `alle`).
- Treffer-Zeile: Icon, Straße; darunter „PLZ Ort · Name · N WE“; rechts Status-Badge.
- Tastatur: ↑/↓ wählt (zyklisch), Enter öffnet; Maus-Hover setzt Auswahl.
- Zustände: <2 Zeichen „Mindestens zwei Zeichen: Straße, Name, Mail, Telefonnummer oder OXG-ID.“; lädt „Suche läuft …“; leer „Kein Objekt gefunden. Prüfen Sie die Schreibweise oder suchen Sie nach der Telefonnummer.“; Fehler „Die Suche hat nicht geklappt. …“.
- Auswahl → Objekt-Schicht öffnen (bzw. Callback im Posteingang).

---

### S2 – Assistent-Dock (rechte Spalte)

- `aside#assistent-dock`. **≥ 1280px (xl)**: feste rechte Spalte (26rem), offen/zu in `localStorage["cockpit.chat"]` (`auf|zu`), Strg/⌘+K toggelt. **< 1280px**: Overlay von rechts (mobil volle Breite) mit halbtransparentem Hintergrund; Esc und Hash-Wechsel schließen; Klick auf internen Link schließt.
- Auf `#assistent` ruht das Dock (der Vollbild-Chat übernimmt).
- Inhalt = `ChatBereich` im Kompaktmodus (siehe S4, Unterschiede dort).
- **Vorschlags-Chips** je Seite (füllen das Eingabefeld, senden nicht):
  - heute: „Was steht heute an?“, „Welcher Klärfall wartet am längsten?“
  - objekte: „Wer hat noch nicht geantwortet?“, „Info-Blatt für “
  - einstellungen: „Schalte die automatischen Zusagen ein“, „Trag als Kontaktperson ein: “
  - sonst: „Was steht heute an?“, „Kannst du den Versand stoppen?“
- **„?“-Knöpfe** auf Heute-Karten („Assistent fragen: <Thema>“) öffnen das Dock und füllen eine Frage vor (siehe S3, Fragenkatalog).
- Projektstand-Wechsel (Projektwähler) lädt das Standardprojekt des Chats neu.

---

### S3 – Heute (Dashboard)

**Zweck:** Tagesübersicht „Was muss ich heute tun?“ für den aktuellen Projektkontext; jede Karte erscheint nur, wenn es etwas zu tun gibt.

**Datenquellen beim Laden (parallel):**
- `GET /api/v1/heute[?projekt_id]` → Kopf-/Zählerdaten (siehe Datenmodell `Heute`).
- `GET /api/v1/eskalationen[?projekt_id]` → Klärfälle (Liste für „Antworten entscheiden“, „Anrufen“).
- `GET /api/v1/imports` (letzte Läufe) → „Liste … vom …“ im Kopf, Onboarding-Status.
- `GET /api/v1/posteingang?ansicht=kennzahlen` → „Antworten ohne Objekt“ (**nicht** projektgefiltert).
- `GET /api/v1/einstellungen/schalter` → Badge „Automatik an“.
- Bedingt: `GET /api/v1/listen` (wenn neue Listen/zu sendende Listen; Fallback `GET /api/v1/imports/sharepoint/hinweis`), `GET /api/v1/kalender?von=heute&bis=heute` (wenn `termine_heute>0`; nur `status=confirmed` heute, nach Beginn sortiert), `GET /api/v1/kalender?…&art=erkundung` (wenn `erkundungen_faellig>0`), `GET /api/v1/playbook` (nur wenn `/heute` fehlschlägt → Fallback-Onboarding), `GET /api/v1/tagesreport?umfang=termine` (für Excel-Knopf), `GET /api/v1/agent/freigaben?status=offen` (Schalter `agent_v2`), `GET /api/v1/me/zweiter-faktor` (nur Admin bei 2FA-Pflicht), Einsatzplan der Erkunder je Projekt (`GET /api/v1/einsatzplan?projekt_id=` o. ä.).
- Für bis zu 5 sichtbare Klärfälle: Antworttexte `GET /api/v1/nachrichten/{id}/text` und – bei Vorschlag „slot_bestaetigen“ ohne Slots – `GET /api/v1/slots?objekt_id&from=jetzt&to=+60 Tage`.

**Layout (Reihenfolge von oben):**

1. **Kopf:** h1 „Heute“ + „· <Projektname>“; daneben grau „<Wochentag TT.MM.> · Liste <Dateiname ohne Endung> vom <TT.MM.>“ (letzter erfolgreicher Importlauf). Rechts: Badge **„Automatik an“** (grün, nur wenn `automatik.eindeutige_zusagen`; Tooltip „Eindeutige Zusagen werden automatisch bestätigt“), Knopf **„Tagesreport“** (→ `#tagesreport`), „?“ (Frage `kopf`).
2. **„Erkunder in diesem Projekt“** (Einsatzplan): je Woche „TT.MM.JJJJ – TT.MM.JJJJ · <Erkunder-Namen>“; mehrere Pläne → Unterüberschrift je Name. Zustände: „Der Einsatzplan wird geladen …“, „Für dieses Projekt liegt kein Einsatzplan vor.“, „Im Planungszeitraum sind keine Einsätze eingetragen.“, Warnung „Kein Einsatzfenster deckt dieses Projekt. Es gehen keine Erkundungseinladungen hinaus.“, Fehler „Der Einsatzplan konnte nicht geladen werden.“
3. Fehlerbox (global) / Erfolgsbanner nach Bestätigung: „Bestätigt: <Straße Nr>, <Datum>, <HH:MM–HH:MM>. Bitte in Outlook eintragen.“ + „Details kopieren“ (kopiert 3 Zeilen: „Objekt: …, PLZ Ort (N WE)“, „Termin: …“, „Trupp-Tag: …“; Rückmeldung „In die Zwischenablage kopiert.“ / „Kopieren nicht möglich. Bitte die Angaben abschreiben.“) + Kalenderdatei-Download (ICS).
4. Ladeskelett (2 Karten), solange Klärfälle nicht geladen.
5. **„Einmal einrichten“** (Onboarding) – nur wenn: geladen UND noch nie ein Import UND keine Trupp-Tage UND keine Klärfälle. Nummerierte Schritte mit Haken: „Microsoft 365 verbinden“ (→ `#verbindung`, „Verbinden“), „Termine und Trupps eintragen“ (→ `#einstellungen`, „Eintragen“), „Vorlagen freigeben“ (→ `#vorlagen`, „Öffnen“), „Objektliste einlesen“ (→ `#import`, „Einlesen“) + „Einstellungen öffnen“. Ist dieses Onboarding sichtbar, werden alle anderen Karten ausgeblendet.
6. Warnung, wenn Postfach nicht aktiv (`postfach.aktiv=false`): „Antworten werden noch nicht automatisch gelesen – bitte das TLI-Postfach prüfen.“
7. **„Antworten entscheiden“** (Zahl rosa = Anzahl Klärfälle; Frage `antworten`). Inhalt: Klärfälle **ohne** die anrufbaren „Keine E-Mail-Adresse“-Fälle (die stehen bei „Anrufen“). Sortierung: überfällig (≥ 24 h) zuerst, innerhalb jeweils **kürzeste Wartezeit zuerst**. Maximal **5** Zeilen; darunter „Alle N Klärfälle anzeigen“ (→ `#klaerfaelle`). Zeile:
   - fett „<Straße Nr>“, „N WE“, ggf. Pille „Gesperrt: <Sperrgrund>“ (rosa, Tooltip), ggf. Pille „Projekt ruht“ (grau, Tooltip „Das Projekt ist abgeschlossen oder archiviert: …“), Grundtext (siehe Grund-Labels, gekürzt mit Tooltip), rechts „Überfällig · N h“ (rosa) oder „seit N h“.
   - Antworttext des Kunden (kursiv, einzeilig; Klick klappt ganz auf; Tooltip „Ganze Antwort lesen“) – Quelle Antwort-, Quell- oder Nachrichten-ID der Eskalation.
   - Bei Kontaktsperre und buchbarem Slot: „Buchen geht trotzdem; die Bestätigung geht dann an den Eigentümer.“
   - Vorschlag: Badge „KI-Vorschlag“ (blau, wenn Quelle `jev`/`agent`) oder „Vorschlag“ + Satz (Tooltip „Konfidenz N %“). Satz/Knopf je Art: `slot_bestaetigen` → „Termin <Wt TT.MM.>, <HH:MM–HH:MM> bestätigen“ / Knopf „<TT.MM.>, <Zeit> bestätigen“ (bei Sperre „Trotzdem bestätigen“; fehlt der Slot: „Terminvorschlag – bitte öffnen“ ohne Knopf); `eskalation_freigeben` → „Fall freigeben“/„Freigeben“; `kontakt_ungueltig` → „Kontakt als ungültig markieren“/„Als ungültig markieren“; `zurueckstellen` → „Vorgang zurückstellen“/„Zurückstellen“.
   - Ist der Vorschlag **unsicher** (`mehrdeutig` ODER `sensibel` ODER `eskaliert` ODER Konfidenz < 0,5), gibt es keinen Übernehmen-Knopf, stattdessen bernsteinfarben „Sensibel – bitte selbst entscheiden.“ / „Unklar – bitte selbst lesen.“ / „Eskaliert – bitte selbst entscheiden.“
   - Übernehmen → `POST /api/v1/eskalationen/{id}/vorschlag` `{decision:"accept", vorschlag_id, expected_version}`; danach Neuladen; bei Slot-Bestätigung Erfolgsbanner.
   - **„Öffnen“/„Schließen“**: klappt das Klärfall-Detail inline auf (bzw. Objekt-Schicht bei `oberflaeche_neu`). Detail = Kontakt-Pillen, Vorschlagskarte, Eskalationskarte, Entscheidungskarte (Slots), Verlauf „Verlauf (N)“ (aufklappbar), Rückmeldekarte (bei Status `terminiert`). Siehe S6.
8. **„Anrufen“** (Zahl neutral; Frage `anrufe`). Liste = anrufbare Klärfälle (siehe Anrufliste-Regeln S7), abzüglich heute als „nicht erreicht“ markierter; max. 5. Zeile:
   - fett Ansprechpartnername (wenn leer: Aufgabentext), ggf. Badge „Termin steht bevor“ (bernstein, nur Grund `anruf_nachfass`).
   - grau „<Straße Nr> · <Aufgabentext> · Termin am <Datum>“.
   - Knopf mit Telefonnummer (`tel:`-Link, Mono-Schrift), **„Nicht erreicht“** (nur wenn Aktion `snooze` erlaubt → `POST /api/v1/eskalationen/{id}/resolve {action:"snooze", tage:1}`; danach Zeile ersetzt durch „<Straße Nr> – morgen wieder auf der Liste.“), **„Erreicht – Termin wählen“** (öffnet Klärfall-Detail).
   - Fuß: „Alle N Anrufe anzeigen“, „N ohne Telefonnummer“ (beides → `#anrufliste`).
9. **„Neue Liste“** (`NeueListeKarte`, eine Liste – die erste wartende oder eine übernommene mit noch nicht angeschriebenen Objekten): Name, „· vor X im SharePoint“, „N Objekte eingelesen“, „N zur Korrektur“, „N übersprungen“, Frist („Terminiert bis TT.MM.“, „Frist fehlt“, „Erst die Frist setzen.“, „Setzen“), „Spalten prüfen“, „Tabelle zeigen/schließen“, „Liste übernehmen“, „Terminplan ansehen“ → Entwurf (Zähler „Kandidaten / Geplant / Übersprungen / Erste Mail fällig“, „Plan je Tag: Mo TT.MM.: n · …“, „Empfänger mit den meisten Objekten“, Tabelle Adresse/WE/Vorgeschlagener Termin/Trupp-Tag/Hinweis, Badge „Außerhalb des Terminfensters“, Checkbox „Vergangene Vorschläge erneuern (N): alter Link wird ungültig, …“) → „Terminplan freigeben“ → Bestätigungsdialog „N Anfragen zur Erkundung jetzt senden?“ / „N Terminmails jetzt senden?“ / (0 neue Mails) „Vorschläge in laufende Sammelmails aufnehmen?“, Knopf „N Mails senden“; Ergebnis „N Mails gehen raus.“ bzw. „Die Vorschläge sind in den nächsten Sammelmails enthalten“; „Übernommen · N noch ohne Mail“; „Alle N Listen anzeigen“; „Senden gibt die Verwaltung frei.“ (Nicht-Admin). Plan veraltet → „Seit dem Entwurf hat sich etwas geändert – bitte den Terminplan neu ansehen.“ Aushänge (PDF): „In 10 Tagen ist kein Termin bestätigt.“ / „PDFs gehen auf diesem Server noch nicht.“ Detailspezifikation: Bereich Import/Playbook. Ohne Listen-API: `NeueListeHinweis` aus SharePoint-Hinweis.
10. **„Fehlt noch“** (bernstein; Frage `fehlt`): Zeilen aus `fehlende_angaben[]` (max. 5) mit Satz + Knopf → `#<ziel>`. Knopftext je Code: `trupp_tage` „Eintragen“, `frist_fehlt`/`frist_vorbei` „Setzen“, `vorlagen` „Öffnen“, `postfach` „Verbinden“, `postfach_ungetestet` „Testen“, `sendebudget` „Ansehen“, `sharepoint` „Verbinden“, sonst „Öffnen“. Erlaubte Ziele: einstellungen, import, vorlagen, verbindung, absender, playbook (sonst einstellungen). Beispiel: Code `pausierte_vorschlaege` „2 von Sperren pausierte Vorschläge warten auf eine Entscheidung.“ → import.
11. **Umbau-Karten** (`HeuteUmbau.UmbauKarten`):
    - **„Erkundungen“** (violett, Zahl = fällig + fehlend; Frage „Welche Erkundungen stehen heute und morgen an, und wo fehlt ein Ergebnis?“): „N Erkundungen heute und morgen haben noch kein Ergebnis.“ → „Im Kalender ansehen“ (`#kalender`); „Bei N vergangenen Erkundungen fehlt das Ergebnis.“ → „Nachtragen“ (`#objekte?erkundung=terminiert`).
    - **„Aushänge“** (bernstein): „N Aushänge über Hausverwaltung oder Firma sind noch nicht abgehakt; die Termine sind in höchstens zehn Tagen.“ → „Abhaken“ (`#aushang`).
    - **„Support“** (blau): „N Meldungen an den Support sind noch nicht gelöst.“ → „Ansehen“.
    - **„Microsoft 365“** (bernstein, Zahl = Anzahl Hinweise): je Hinweis Satz + Knopf (`m365_neu_anmelden` „Anmelden“, `m365_konflikte` „Entscheiden“, `m365_neue_liste` „Zuordnen“).
12. **„Wartet auf Freigabe“** (`HeuteFreigaben`, nur `agent_v2`, nur wenn offene Freigaben): Zahl blau; „Ein Schritt des Assistenten wartet auf Ihre Freigabe.“ / „N Schritte …“ / „Alles entschieden.“; „Ansehen“/„Zuklappen“ klappt die Freigabe-Karten (siehe S4 Freigabekarte) auf.
13. **„Anmeldung“** (2FA-Warnung, nur Admin, wenn Pflicht aber nicht wirksam): Satz + „Support informieren“ oder „Bitte ADAS Bescheid geben.“
14. **„Antworten ohne Objekt“** (blau; Frage `unzugeordnet`): „N Antworten ohne Objekt · älteste Nachricht N Tage alt (bzw. unter einem Tag) · N älter als drei Tage · N in Quarantäne“ → „Zuordnen“ (`#posteingang`). Zahl = unzugeordnet + Quarantäne.
15. Leerzustand **„Alles erledigt – nichts wartet auf Sie.“** + „Assistent fragen“ (wenn keine Karte etwas enthält).
16. **„Heute im Einsatz“** (Installations-Termine heute, bestätigt; Frage `einsatz`): „HH:MM–HH:MM · **<Adresse>** · N WE“, Statusbadge; solange Objekt `terminiert` und noch nicht gemeldet: **„Erledigt“** (Dialog) und **„Zugang gescheitert“** (klappt Textfeld „Was ist passiert?“ + „Melden“ auf; Pflichttext). Erledigt-Dialog: Titel „<Adresse> als erledigt melden?“, Text „Danach ist der Termin abgeschlossen und lässt sich nicht mehr umbuchen, absagen oder zurücknehmen.“ (liegt der Termin in der Zukunft, vorangestellt „Der Termin ist erst am TT.MM.JJJJ.“), Knopf „Erledigt melden“. Mit Objekt-Schicht zusätzlich optionale Felder „Personenstunden (freiwillig)“ (>0 … ≤1000) und „Personen vor Ort (freiwillig)“ (1–20), Hinweis „Aus diesen Zahlen lernt die Aufwandsschätzung. Leer lassen geht auch.“ → `POST /api/v1/objekte/{id}/rueckmeldung`.
17. **„Heute Erkundungen“** (violett): Liste bestätigter Erkundungen heute „HH:MM–HH:MM Uhr · **<Adresse>** · N WE“ + Badge „Erkundung“; Link „Tageslink öffnen oder senden“ (`#erkunder`).
18. **Fuß:** „Diese Woche: N zugesagt ·“, „Objekte →“, rechts Download-Knopf „Excel vom TT.MM., HH:MM“ (Tagesreport-XLSX `GET /api/v1/tagesreport/xlsx?date&version`; Fehler „Für diesen Tag gibt es keine Excel.“ / „Excel konnte nicht geladen werden.“).

**Fragenkatalog der „?“-Knöpfe:** kopf „Was steht heute an und womit fange ich an?“; antworten „Welche Antworten muss ich heute entscheiden, und warum?“; anrufe „Wen rufe ich heute zuerst an, und warum?“; liste „Was passiert, wenn ich die neue Liste übernehme und sende?“; fehlt „Was fehlt noch, und wie richte ich es ein?“; unzugeordnet „Wie ordne ich eine Antwort einem Objekt zu?“; einsatz „Was melde ich, wenn der Trupp nicht ins Haus kam?“; erkundung/aushang s. o.

**Regeln:** Überfällig = Wartezeit ≥ 24 h. Wartezeit = jetzt − `created_at` der Eskalation (gerundete Stunden). Nach jeder Mutation werden Klärfälle neu geladen. Pro Mutation nur eine gleichzeitig (Knöpfe gesperrt). Zähler an die Shell zurückgemeldet.

**Mobil:** gleiche Kartenfolge einspaltig; Knöpfe volle Breite; Assistent als Overlay (nicht neben dem Inhalt).

---

### S4 – Assistent (Chat)

**Zweck:** Natürlichsprachlicher Zugang zu Lesen und – über Freigaben/Aktionskarten – Ändern. Server-seitiger LLM-Agent mit Werkzeugen; die UI rendert Nachrichten, Karten und Status.

**Layout Vollbild (`#assistent`):**
- Kopf: h2 „Assistent“; Knopf „Was der Assistent gelernt hat“ (nur `agent_v2`, → S5); Badge „N Regeln warten auf Freigabe“ (bernstein, Klick → `#assistent?ansicht=gelernt&abschnitt=warten`); Select „Frühere Unterhaltungen“ (Option „Neue Unterhaltung“ + je Konversation „<Titel> · [<Projekt> ·] <letzte Aktivität>“); Knopf „Neue Unterhaltung“.
- Projekt-Chip (nur wenn `projektbezug`): Badge „Projekt: <Name>“ bzw. „Alle Projekte“; „Projekt wechseln“ → Select „Projekt dieser Unterhaltung“ (Alle Projekte + nicht archivierte Projekte; lädt `GET /api/v1/projekte`); Hinweis „Gilt ab der nächsten Frage.“; Fehler „Die Projekte konnten nicht geladen werden. …“.
- Statusmeldungen: ohne Server „Der Assistent braucht eine Verbindung zum Server; in dieser Vorschau ist er nicht verfügbar.“; `chat_bereit=false` → Warnung „Sprachdienst nicht eingerichtet – Der bisherige Verlauf bleibt lesbar; neue Fragen sind bis dahin nicht möglich.“; Erfolgsmeldungen (Feedback/Regel).
- Leer: „Noch keine Unterhaltung — stellen Sie die erste Frage.“
- Offene Listen-Fragen (`ListenFragen.OffeneListenFragen`, aus `/api/v1/listen-fragen`) werden oberhalb des Verlaufs eingeblendet (Spec: Import).
- Verlauf (geordnete Liste), Auto-Scroll ans Ende.
- Arbeitsanzeige während Anfrage: Spinner + aktueller Schritttext (Polling `GET /api/v1/chat/schritt?lauf=<uuid>` alle 1,5 s) bzw. „Der Assistent schlägt nach …“; ab 5 s Sekundenzähler; ab 45 s „Gründliche Antworten brauchen bis zu zwei Minuten. Die Frage ist gespeichert.“
- Eingabe: Label „Frage an den Assistenten“, Textarea 3 Zeilen, **max. 4000 Zeichen**, Placeholder „Zum Beispiel: Wie viele Objekte in Lechhausen sind noch offen?“; Knopf „Frage senden“ (während Lauf: „Der Assistent schlägt nach …“), Sprach-Knopf, „Excel anhängen“, Hinweis „Strg + Enter sendet.“ (**Strg/⌘+Enter** sendet; Enter = Zeilenumbruch).

**Kompaktmodus (Dock):** Kopfzeile mit Icon, „Assistent“, Regel-Badge („N Regel(n) wartet/warten auf Freigabe“), Menü (`…`) mit „Neue Unterhaltung“, „Frühere Unterhaltungen“-Select, Link „Ganzer Verlauf“ (→ `#assistent`), Schließen-X; Operator-Nachrichten ohne Kopfzeile; keine Bewertungsknöpfe; Vorschlags-Chips über dem Eingabefeld; Placeholder „Fragen oder beauftragen – z. B. ‚Setz die Frist für Lechhausen auf 15.10.‘“; Knopf „Senden“; Leer: „Fragen Sie – oder sagen Sie, was ich tun soll.“ Beim Öffnen wird das Textfeld fokussiert.

**Nachrichtentypen (rolle):**
- `operator`: „Sie · <Zeit>“ + Text.
- `agent`: „Assistent · <Zeit>“ + Markdown-light-Text (Absätze, Aufzählungen `-*•`, **fett**, *kursiv*, `code`), darunter in dieser Reihenfolge:
  1. **„Erledigt“-Box** (grün; vom Assistenten direkt ausgeführte, rückgängig-fähige Änderungen aus `GET /api/v1/agent/aenderungen?konversation_id=`): je Eintrag Satz · Zeit, Knopf **„Rückgängig“** (wenn `rueckgaengig_moeglich`) → `POST /api/v1/agent/aenderungen/{id}/rueckgaengig {expected_version: version_nachher}`; danach durchgestrichen + „Zurückgenommen · Zeit“. Fehler: `inzwischen_geaendert` „Der Wert wurde inzwischen geändert. Bitte dort prüfen, wo er steht.“, `bereits_rueckgaengig` „Schon zurückgenommen.“, `funktion_aus` „Rückgängig ist gerade ausgeschaltet. …“, 403 „Der Server hat das Zurücknehmen abgewiesen. Es wurde nichts geändert.“ Antwortet der Server mit einer neuen Freigabe, wird deren Satz angezeigt.
  2. **Freigabe-Karten** zu dieser Antwort (siehe unten).
  3. **Excel-Aufträge** zu dieser Antwort (siehe unten).
  4. Hinweis „Keine Karte, weil die Prüfung sie nicht zugelassen hat: <Grund>“ (wenn das Werkzeug `aktionsvorschlag` mit Fehler „Der Aktionsvorschlag wurde verworfen: …“ endete).
  5. **Regel-Karte** (`regel_vorschlag`): „Als Regel gemerkt — aktiv nach Freigabe“, Bereich-Badge (Erinnerungen/Priorisierung/Kommunikation/Kapazität/Sonstiges), Regeltext, ggf. Fremdtext-Warnung, Geltung („Gilt für alle Projekte.“ / „Gilt nur für das Projekt X.“), Knöpfe „Regel freigeben“, „Für alle Projekte freigeben“ (nur bei Projektgeltung), „Verwerfen“ → `POST /api/v1/agent/regeln {regel_id, aktion: freigeben|verwerfen[, geltung:"mandant"]}`; danach „Freigegeben.“/„Verworfen.“; 409 → „Diese Regel wurde bereits entschieden. …“.
  6. **Aktionskarte** (`aktions_vorschlag`, siehe Aktionskatalog).
  7. **Bewertung** (nur Vollbild, nur Antworten mit Inhalt): „Hilfreich“ / „Nicht hilfreich“ → Textarea „Was wäre richtig gewesen? (hilft dem Assistenten beim nächsten Mal)“ (max. 2000) + „Korrektur speichern“/„Abbrechen“ → `POST /api/v1/chat/feedback {nachricht_id, bewertung, korrektur}`; danach „Als (nicht) hilfreich bewertet.“ und Banner „Danke — die Rückmeldung/Korrektur ist gespeichert und fließt in die nächsten Antworten ein.“
- `fehler`: „Assistent nicht verfügbar · <Zeit>“ + Text (+ Erledigt/Freigaben/Excel wie oben).

**Senden:** `POST /api/v1/chat?lauf=<uuid>` `{nachricht, konversation_id ("" = neu), neu?:true, projekt_id?: <id|"alle">}` → `{konversation_id, nachricht, offene_regeln}`; danach Verlauf + Konversationsliste neu laden (`GET /api/v1/chat/verlauf?konversation_id=`, `GET /api/v1/chat/konversationen`). Bei Netzwerkfehler bleibt der Text im Feld, sonst wird er geleert. 503 mit `betreiber_gemeldet` und Fehler-Nachricht im Verlauf → keine zusätzliche Fehlerbox. „Nein“ auf einer Aktionskarte sendet die Nachricht `abgebrochen`.

**Freigabe-Karte (`AgentFreigaben`, auch in Heute):**
- Titel „Wartet auf Freigabe“ (offen) bzw. „Freigabe“; Titelzeile; Fremdtext-Warnung („Vorschlag nach dem Lesen einer Mail/Datei – Inhalt prüfen“ bzw. „Die Nachricht kann eingefügten Text enthalten – Inhalt vor dem Freigeben prüfen.“); Kontaktsperre-Hinweis (+ „Buchen geht trotzdem; …“ wenn `bucht_termin`).
- Definitionsliste `zeilen[]` (Feld/Wert).
- Bei Mail: „An: <Empfänger>“, „Antwort auf „<Betreff>“ vom <Datum>“, **Betreff** (editierbar, max. 200) und **„Text (vor dem Freigeben änderbar)“** (Textarea 8 Zeilen, max. 4000), wenn `*_editierbar`; leer → Freigeben gesperrt.
- Bei Vorlagen-Änderung: „Neuer Text – aus der Nachricht im Chat / vom Assistenten formuliert“, „Vorschau mit Beispielwerten“, „Kennt der Versand nicht: {X} – das ginge wörtlich so hinaus.“, aufklappbar „Bisheriger Text“.
- `wirkung`-Satz; „Gilt bis TT.MM.JJJJ, HH:MM Uhr.“; Knöpfe **„Freigeben“** (bei Sperre + Buchung: „Trotzdem übernehmen“/„Trotzdem bestätigen“) und **„Ablehnen“**.
- `POST /api/v1/agent/freigaben/{id}/freigeben {expected_version[, text][, betreff]}` (nur geänderte Felder) bzw. `/ablehnen {expected_version}`.
- Endzustände: „Freigegeben · HH:MM – <ergebnis.satz>“ (bzw. „Nur zum Teil ausgeführt“ bei `teilweise`), „Abgelehnt · HH:MM – es ist nichts passiert.“, „Abgelaufen – nicht ausgeführt. Bitte den Assistenten neu fragen.“ (Ablauf = 24 h nach Erstellung; Client prüft auch lokal).
- Fehlertexte: `bereits_entschieden` „Darüber ist schon entschieden.“, `abgelaufen` „Diese Freigabe ist abgelaufen …“, `inhalt_veraltet`/`stale_object` „Seit dem Vorschlag hat sich etwas geändert. Bitte den Assistenten neu fragen.“, `funktion_aus` …, 403 „Der Server hat diese Freigabe abgewiesen. Es wurde nichts ausgeführt.“, Netzwerk „… Es wurde nichts ausgeführt.“; Server-Meldung wörtlich bei: `empfaenger_nicht_erlaubt, kontaktsperre, objekt_fehlt, invalid_freigabe, freigabe_abgelehnt, kein_ausfuehrer, mail_unterwegs, gerade_gesendet, kontakt_gesperrt, projekt_ruht, keine_mailadresse, termin_bestaetigt, objekt_abgeschlossen, objekt_abgelehnt, installation_nicht_freigegeben, kein_freier_slot, termin_vergeben, terminfenster_vergangen, schon_gesperrt, schon_so, nicht_umgesetzt, nicht_moeglich, zu_viele_vorschlaege, bestaetigung_noetig, klaerfall_nicht_genannt, adresse_kam_zurueck, mail_ungeklaert, lauf_gestoppt, leiter_vorlagen_fehlen, vorlage_nicht_freigegeben`. Bei `bereits_entschieden`/`abgelaufen` lädt die Liste neu.
- Freigeben darf jede angemeldete Person ab `mindestrolle` (im Archiv immer `operator`).

**Freigabe-Arten (`art`, aus Dumps):** `einzelmail_senden` (Mail an Eigentümer aus Terminpostfach), `kundenmail_beantworten` (Antwort im Thread einer Kundenmail), `kontaktsperre_setzen` (Objekt sperren, mit Grund; Zeilen „Offene Vorschläge, die pausieren“, „Bestätigte Termine, die bleiben“), `kontakt_auf_sperrliste` (Sammelsperre eines Kontakts für alle Projekte und künftige Importe), `mail_adresse_aendern` (alt → neu; alte bleibt als früherer Kontakt), `playbook_freigeben` (Terminplan freigeben; Zeilen Terminart, Projekt, Plan-Hash, „Empfänger mit den meisten Objekten“, „Vergangene Vorschläge: werden erneuert“), `klaerfall_termin_buchen` (Termin buchen + Klärfall schließen + Bestätigung an Kunden), `erkunder_abwesenheit_anlegen` (Urlaub/Krankheit/Schulung; Zeilen „Offene Vorschläge ersetzen“, „Bestätigte Termine umbuchen“), `feiertag_eintragen` (rückgängig über Chat), `support_melden` (Art/Bereich/Beschreibung/Beispiel), `liste_importieren` (wie Experte › Excel „Prüfen und importieren“; umfangreiche Wirkungszeilen), `zeilenfarbe_bedeuten` (Datei/Blatt/Farbe/Bedeutung/Sperrt), `erkundung_schalten` (aus → an). Die vollständigen `wirkung`-Texte stehen in `dump/api_v1_agent_freigaben.json` und sind als Produkttexte übernehmbar.

**Aktionskatalog (Aktionskarten im Chat, client-seitig ausgeführt):**
Karte „Soll ich das tun?“ mit Beschriftung, Fremdtext-Warnung, ggf. Werte-Vorschau („alt → neu“), Kontaktsperre-Hinweis, Wirkung, Knöpfe `<knopfText>` und „Nein“ (sendet „abgebrochen“, Karte zeigt „Abgebrochen.“). Ergebnis „Erledigt: <Satz> · Zeit · Ansehen →“ (Link in den zuständigen Bereich); Zustand wird mit `POST /api/v1/chat/aktion-ausgefuehrt {nachricht_id, ergebnis}` persistiert (200/409 liefern `aktions_zustand`). Fehlt die Admin-Rolle bei Verwaltungsaktionen: „Diesen Schritt führt die Karte mit dieser Anmeldung nicht aus; weiter geht es im zuständigen Bereich.“ Unbekannte Art: Info „<Beschriftung> — der Assistent führt nichts selbst aus. Bitte im zuständigen Bereich bestätigen.“
| art | Stufe | Admin | Knopf | Wirkung (UI-Text) | Ausführung |
|---|---|---|---|---|---|
| einstellung_setzen | direkt | ja | „Ja, Einstellung setzen“ | „Gilt sofort. Lässt sich auf demselben Weg zurücksetzen.“ | Einstellungen laden, Feld setzen (`anruf_vorlauf_tage`, `we_regel.min_pro_trupp_tag`, `we_regel.max_pro_trupp_tag`, `we_regel.exklusiv_ab_we`), validieren, `PUT /api/v1/einstellungen` |
| klaerfall_vorschlag_uebernehmen | knopf | nein | „Ja, Vorschlag übernehmen“ / „Trotzdem übernehmen“ | „Entscheidet den Klärfall wie vorgeschlagen. Lässt sich nicht zurückholen.“ | Klärfall suchen, `POST …/vorschlag accept` |
| klaerfall_vorschlag_ablehnen | knopf | nein | „Ja, Vorschlag ablehnen“ | „Verwirft den KI-Vorschlag. Der Klärfall bleibt offen.“ | `POST …/vorschlag reject` |
| klaerfall_schliessen | knopf | nein | „Ja, Klärfall schließen“ | mit interner Mail: „Schließt den Klärfall mit der ausgewählten internen Mail und gibt das Objekt frei.“; sonst „Lehnt die Eskalation ab. Der Grund wird nicht gespeichert.“ | `POST …/resolve` `mit_interner_mail` bzw. `reject` |
| vorlage_entwurf_speichern | knopf | ja | „Ja, Entwurf speichern“ | „Die Freigabe fällt weg. Bis zur neuen Freigabe geht mit dieser Vorlage keine Mail raus.“ | Vorlage speichern |
| vorlage_freigeben | knopf | ja | „Ja, Vorlage freigeben“ | „Ab jetzt gehen Mails mit dieser Vorlage raus.“ | Vorlagen-Freigabe |
| playbook_entwurf_rechnen | knopf | nein | „Ja, Entwurf rechnen“ | „Rechnet den Terminplan <Erkundung/Installation> … nur als Entwurf … Es wird nichts gespeichert und nichts verschickt.“ | `POST /api/v1/vorgang/entwurf` |
| playbook_freigeben | knopf | ja | „Ja, Terminplan freigeben“ | „Gibt den Terminplan … frei[ und erneuert die vergangenen Vorschläge: ihr alter Link wird ungültig]. Geht sofort per Mail an die Eig…“ | `POST /api/v1/vorgang/start {plan_hash, …}` |
| rueckmeldung_melden | knopf | nein | „Ja, melden“ | „Hält das Ergebnis des Einsatzes fest. Der Status des Objekts ändert sich sofort.“ | `POST /api/v1/objekte/{id}/rueckmeldung` |
| bereich_oeffnen | direkt | nein | „Ja, öffnen“ | „Öffnet nur die Seite. Es wird nichts geändert.“ | Hash setzen; nicht sichtbare Seite → „Diese Ansicht kommt mit dem nächsten Ausbau.“ |
| automatik_schalten | knopf | ja | „Ja, umschalten“ | „Gilt ab sofort. Lässt sich in den Einstellungen zurückschalten.“ | `PUT /api/v1/einstellungen/schalter` (Schlüssel `ki.antwortauswertung` „Antworten auswerten“, `ki.importpruefung` „Importe prüfen“, `automatik.eindeutige_zusagen` „Klare Zusagen buchen“, `automatik.erkunder_abendmail` „Abendmail an Erkunder“, `automatik.kalenderzusagen` „Kalenderzusagen buchen“; Ergebnis „…: an. Im Betrieb nicht eingerichtet — wirkt erst danach.“) |
| frist_setzen | knopf | ja | „Ja, Frist setzen“ | „Nach der Frist bietet die Buchungsseite für diese Liste keinen Termin mehr an.“ | Listen-Frist (Datum JJJJ-MM-TT) |
| absender_setzen | knopf | ja | „Ja, eintragen“ | „Steht ab der nächsten Mail in jeder Mail.“ | Absendername/Kontaktperson/„Hinweis unter der Mail“ (max. 160 Zeichen, einzeilig; Kontaktperson braucht Telefon) |
| liste_uebernehmen | knopf | nein | „Ja, Liste übernehmen“ | „Legt die Objekte der Liste an. Mails gehen erst mit der Freigabe raus.“ | `POST /api/v1/listen/{id}/uebernehmen`; Ausweg „Die Liste braucht den Spalten-Dialog.“ |
| liste_verwerfen | knopf | nein | „Ja, Liste verwerfen“ | „Die Liste wird nicht importiert. Es wird nichts angelegt.“ | `POST /api/v1/listen/{id}/verwerfen` |
| pdf_oeffnen | direkt | nein | „Ja, PDF laden“ | „Lädt nur das PDF herunter. Es wird nichts geändert.“ | Info-Blatt oder Aushänge-PDF |
**Auto-Ausführung:** Aktionen der Stufe `direkt` werden **ohne Klick sofort ausgeführt**, wenn (a) die Nachricht die jüngste direkte Aktion im Verlauf ist, (b) sie < 5 Minuten alt ist, (c) der Server nicht `stufe:"knopf"` gesetzt hat, (d) die Rolle passt und (e) sie noch nicht ausgeführt wurde. Betrifft `einstellung_setzen`, `bereich_oeffnen`, `pdf_oeffnen`.

**Spracheingabe** (Schalter `sprache_eingabe`): `GET /api/v1/chat/sprache` → `{verfuegbar, grund (schalter_aus|nicht_eingerichtet|dienst_aus), max_sekunden (120), max_bytes (10 MiB)}`. Knopf „Sprechen“/„Spracheingabe starten“ → Aufnahme (MediaRecorder: webm/opus, mp4, webm, ogg/opus) mit Zeitanzeige M:SS, „Aufnahme verwerfen“ → `POST /api/v1/chat/sprache` (multipart `audio`) → Text wird an das Eingabefeld angehängt (max. 4000), „Text eingefügt – bitte prüfen, dann senden.“, „Noch einmal erkennen“, „Wird erkannt …“. Fehlertexte: Mikrofon nicht freigegeben / belegt / nicht gefunden / „Dieser Browser kann hier nicht aufnehmen.“; Server-Codes `sprache_kein_ton` „Es war nichts zu verstehen. …“, `sprache_zu_lang|zu_gross` „Die Aufnahme ist zu lang – höchstens 2 Minuten am Stück.“, `sprache_unlesbar|format`, `sprache_zeitueberschreitung`, `sprache_ausgelastet`, `sprache_zu_viele`, `funktion_aus`, `sprache_dienst_aus|nicht_eingerichtet` „Die Spracherkennung ist gerade nicht erreichbar. Bitte tippen Sie den Text.“

**Excel im Chat** (Schalter `agent_v2` + `agent_excel`): „Excel anhängen“ (nur .xlsx/.xlsm/.xls/.csv; Größe ≤ `max_mb`, Default 25) → `POST /api/v1/agent/excel/dateien` (multipart `file`, `expected_version=1`) → Platzhalter „[Datei: <Name> · datei_id <id>]“ wird in die Nachricht eingefügt. Aufträge `GET /api/v1/agent/excel/auftraege?konversation_id=` (`eingeschaltet`, `max_mb`, `auftraege[]`), Polling alle 3 s solange `wartet|laeuft`. Karte „Excel-Auftrag/Excel-Auswertung“: Status-Badge (Wartet, Läuft, Fertig, „Nicht fertig geworden“, Abgebrochen), Fortschritt „Der Excel-Arbeiter rechnet … · N Schritte“, Antwort, „Aus den Dateien gelesen“, Dateien (Größe · N Blätter · N Formelfehler) mit Download `GET /api/v1/agent/excel/dateien/{id}/inhalt`. Fehler: „Die Datei ist größer als N MB.“, „Nur Excel- und CSV-Dateien …“, „Excel-Aufträge sind für Ihr Unternehmen nicht eingeschaltet.“, „Die Datei gibt es nicht mehr.“

**Server-Werkzeuge des Agenten** (aus `werkzeug_spuren`, nur zur Parität der Fähigkeiten): lesen – `objekt_suche, objekt_details, objekt_stand, buchungen_zeitraum, kontakt_sperrliste_lesen, terminplan_entwurf, terminplan_laeufe, listen_fragen_lesen, stand_uebersicht, liste_suchen, liste_kennzahlen, einstellungen_lesen, erkundungsstand, warum_kein_termin, klaerfaelle, vorlagen_status, einsatzplan, erkunder_lesen, projektkalender_lesen, projekte, support_meldungen`; schreiben (erzeugen Freigaben) – `einzelmail_senden, kontaktsperre_setzen, kontakt_auf_sperrliste, playbook_freigeben, termin_umbuchen, erkunder_abwesenheit_anlegen, mail_adresse_aendern, feiertag_eintragen, support_melden`; Meta – `aktionsvorschlag`. Server-Guards (Fehlertexte im Archiv): Schreibschritte nur bei ausdrücklichem Auftrag des Mitarbeiters „mit allen Werten“ (Text in Anführungszeichen oder mit „wenn“ zählt nicht), keine Freigabe bei Rücknahme/Bedingung, Objekt-IDs nur aus vorherigen Suchtreffern, Rollenprüfung pro Werkzeug.

**Mobil:** Vollbild-Chat einspaltig; Konversations-Select als Liste; Eingabe unten.

---

### S5 – „Was der Assistent über TLI gelernt hat“

- Kopf: h2 + „Zurück zum Gespräch“ (→ `#assistent`). Intro: „Hier steht, was sich der Assistent für TLI gemerkt hat. Jede Änderung ist eine neue Version; … Was Kunden betrifft, ändert der Assistent nie selbst.“ Ohne `agent_v2`: Info „… noch nicht eingeschaltet. Sie können alles ansehen; …“.
- Laden: parallel `GET /api/v1/agent/regeln?status=vorgeschlagen`, `GET /api/v1/agent/regeln/eigene`, `GET /api/v1/agent/playbooks`, `GET /api/v1/agent/lektionen`, `GET /api/v1/agent/planung`. Zustände „Das Gelernte wird geladen …“, Fehler „Das Gelernte konnte nicht geladen werden. Bitte neu laden.“ + „Neu laden“. Mit `abschnitt=warten` wird zu „Warten auf Freigabe“ gescrollt und fokussiert.
- Fünf Abschnitte mit Zähler-Badge und Leerzustand:
  1. **Warten auf Freigabe** – Regelvorschläge: Text, Geltung („Alle Projekte“/„Projekt: X“), „<Datum> · vom Assistenten im Gespräch mit <Person>“, „Regel freigeben“ / „Verwerfen“ (`POST /api/v1/agent/regeln`). Leer: „Kein Regelvorschlag wartet auf Freigabe.“
  2. **Arbeitsregeln** – je Regel: Text; Pillen „Alle Projekte/Projekt: X“, „Betrifft Kunden“, „Von der Verwaltung freigegeben“ (`aus_freigabe`), „Aus“ (inaktiv), Wirkung „Nur Hinweis“ oder „Wirkt“ (`wirkung` = `hinweis|einstellung`), „Version N · zuletzt <Datum>“, `wirkung_text` (z. B. „Nur Hinweis: Der Assistent liest sie; Import, Terminplan und Versand nicht.“); Knöpfe „Versionen ansehen“ (Versionsliste „Version N · angelegt/geändert/deaktiviert/wieder aktiviert/zurückgeholt/als Vorschlag freigegeben [aus Version M] [· aus] [· gilt jetzt]“, Wort-Diff alt/neu „neu:“/„entfernt:“, „Diese Version zurückholen“), „Deaktivieren“/„Wieder aktivieren“ (`PUT /api/v1/agent/regeln/eigene/{id} {expected_version, aktiv}`), „Wieder nur Hinweis“ (`POST …/{id}/wirkung {wirkung:"hinweis"}`), Zurückholen (`POST …/{id}/zurueckholen {expected_version, version}`). Regeln mit „Betrifft Kunden“ ändert nur die Verwaltung („Eine Regel über Kunden ändert nur die Verwaltung.“). Leer: „Noch keine Regel. Sagen Sie dem Assistenten zum Beispiel: „Merk dir als Regel: …““.
  3. **Abläufe (Playbooks)** – Name, Beschreibung, Markdown, „Aus“, Version; „Ablauf und Versionen ansehen“, (de)aktivieren (`PUT /api/v1/agent/playbooks/{id}`), zurückholen (`POST …/{id}/zurueckholen`). Leer: „Noch kein Ablauf. …“
  4. **Lektionen** – Text, „Wird beachtet“/„Abgelegt“, „<Datum> · im Gespräch mit <Person>“, „Nicht mehr beachten“/„Wieder beachten“ (`POST /api/v1/agent/lektionen/{id}/status {expected_version:1, vorher, status: active|retired}`). Leer: „Noch keine Lektion. Sagen Sie „Merk dir für die Zukunft: …““.
  5. **Planungsstand** – festgehaltene Entscheidungen: Text, Geltung, Person, „Aufgehoben“, „Aufheben“/„Wieder gültig“ (`POST /api/v1/agent/planung/{id}/aufheben {expected_version, aufgehoben}`). Leer: „Noch keine Entscheidung festgehalten. …“
- Fehler: `funktion_aus` „Der Assistent als Agent ist ausgeschaltet. Ansehen geht, ändern gerade nicht.“, veraltet „Das wurde inzwischen geändert. …“, 403 „Das darf nur die Verwaltung.“; Zurückholen: „Zurückholen darf nur die Verwaltung.“ / „Zurückholen geht, sobald der Assistent als Agent eingeschaltet ist.“

---

### S6 – Klärfälle

**Zweck:** Abarbeitungs-Queue aller offenen Eskalationen des Projektkontexts.

**Laden:** `GET /api/v1/eskalationen[?projekt_id]` (Antwort `{items, gesamt, ausgeblendet_ruhend, next_cursor}`), `GET /api/v1/einstellungen`, `GET /api/v1/imports`. Fokus-Objekt (aus Posteingang/Anrufliste): Liste scrollt zum Treffer und hebt ihn 2,4 s hervor; sonst Info „Zu diesem Objekt steht kein Klärfall offen — die Nachricht braucht hier keine Entscheidung.“

**Layout:** h1 „Klärfälle“ + Projekt; Zeile „Objekte aus <Datei> (SharePoint|Upload), importiert am <Datum> [· +N weitere Läufe]“; Info, wenn Fälle ruhender Projekte ausgeblendet sind („N Klärfälle aus abgeschlossenen oder archivierten Projekten sind ausgeblendet. Um sie zu sehen, wählen Sie das Projekt im Projektwähler; archivierte Projekte wählen Sie unter Projekte.“). Onboarding „Erste Schritte“ (1. Zeitfenster und WE-Regel prüfen, 2. Vorlagen freigeben — ohne Freigabe wird nichts versendet, 3. Ersten Import starten; die Korrekturliste zeigt, was zu prüfen ist), wenn keine Fälle und keine Zeitfenster. Leer: „Keine Klärfälle — alle Vorgänge laufen automatisch.“

**Queue-Tabelle** (Desktop-Spalten **Objekt | WE | Grund | Wartezeit | Status**; mobil gestapelt): Zeile = Straße Nr, „N WE“, Grund-Label (Tooltip), „Überfällig · N h“ (rosa) bzw. „N h“, Status-Badge; Zusatzzeilen „N Antwort(en) · Zuletzt am <Datum>“, Sperr-Pille, „Projekt ruht“. Sortierung wie Heute. Klick wählt den Fall (oder öffnet Objekt-Schicht).
**Sammel-Erledigen:** Checkbox je Fall (nur wenn Aktion `approve` erlaubt, kein Sammelfall, nicht `termin_tag_entfaellt`, Version vorhanden). Bei Auswahl erscheint Formular „Abschlussgrund“ (Pflicht, max. 500) + „Auswahl aufheben“ + „N Fall/Fälle erledigen“ → `POST /api/v1/eskalationen/erledigen {expected_version: {eskalationId: version}, grund}`.

**Detail des gewählten Falls** (unter der Queue):
1. Kontaktlage-Pillen (Sperre mit Grund, „Gestattung prüfen“ = „Vorher prüfen, ob die Gestattung vorliegt“, Eigentümerart Privat/Eigentümergemeinschaft/Hausverwaltung/Unternehmen).
2. **Vorschlagskarte** (wenn `vorschlag`): Badge KI-Vorschlag/Vorschlag, Satz (Tooltip „Konfidenz N % (hoch ≥0,8 | mittel ≥0,5 | niedrig)“), Begründung übersetzt („confidence below decision threshold“ → „Die Automatik ist sich zu unsicher.“, „contradictory intent markers“ → „Die Antwort sagt zweierlei.“, „sensitive reply“ → „Sensibler Inhalt in der Antwort.“, „intent requires operator review“ → „Unklar, was die Antwort will.“, „clear confirm/rebook/cancel intent“ → „Die Antwort sagt den Termin zu / bittet um einen anderen Termin / sagt den Termin ab.“, „clear confirm intent without a proposed slot to confirm“ → „Die Antwort sagt zu, aber es steht kein Termin zum Bestätigen bereit.“), Warnhinweise, Knöpfe „Vorschlag übernehmen“ (gesperrt wenn unsicher) / „Vorschlag verwerfen“.
3. **Antworttext** (`GET /api/v1/nachrichten/{id}/text` → `{verfuegbar, text, zitat, hinweis}`): Titel „Antwort des Kunden“ / „Auslösende Nachricht“ / „Angehängte Antwort“; „(kein eigener Text)“; aufklappbar „Ursprüngliche Nachricht“; Fehler „Der Text konnte nicht geladen werden. Bitte im Postfach lesen.“
4. **Eskalationskarte** „Eskalation“: Grundtext „(seit <Datum>)“, Ersatz-Hinweis; bei interner Mail: „Dieser Fall entstand aus einer internen Mail.“ / „Das Team hat an den Kontakt geschrieben.“ + „Mit dieser Mail schließen“ (`mit_interner_mail`); „Freigeben“ (`approve`, nicht bei `termin_tag_entfaellt`); aufklappbar „Weitere Optionen“: „Begründung: Eskalation ablehnen“ (Pflicht) + „Eskalation ablehnen“ (`reject`), „Zurückstellen um“ 1/3/7 Tage + „Zurückstellen“ (`snooze`). Sammelfall (`zuordnen`): Fieldset „Für welche Objekte gilt die Antwort?“, „Gilt für alle“, Checkbox je Objekt, „Antwort zuordnen“ bzw. „Fall schließen“ (wenn alle Objekte schon bestätigt: „Alle Objekte haben inzwischen einen bestätigten Termin.“).
5. **Entscheidungskarte** „Terminvorschläge“ (Slots `GET /api/v1/slots?objekt_id&from&to(+60 T)`, sortiert nach `rang`): Radio je Slot „<Wt TT.MM.> · HH:MM–HH:MM · N WE frei“ (oder „X h frei · N Tage“ bei Stundenkapazität; Tooltip `rangBegruendung`); Sperrhinweis; „Termin bestätigen“ (bei `termin_tag_entfaellt`: „Termin wählen“; bei Sperre: „Trotzdem bestätigen“) → `POST /api/v1/eskalationen/{id}/resolve {action:"approve", slot_id}`; „Begründung: Vorgang ablehnen“ (Pflicht) + „Vorgang ablehnen“ → `POST /api/v1/objekte/{id}/decision {action:"reject", reason, expected_version}`.
6. Kommunikationsverlauf (`GET /api/v1/objekte/{id}/messages` → eingehend/ausgehend/Protokoll chronologisch).
7. **Rückmeldung zum Einsatz** (Status `terminiert`): „Erledigt“ (Dialog wie Heute) / „Was ist passiert?“ + „Zugang gescheitert“.
8. Erfolgsbanner nach Bestätigung wie Heute.

**Grund-Labels** (Feld `reason`; Codes und Freitext gemischt):
| reason | Anzeige |
|---|---|
| anruf_nachfass | Termin unbestätigt — anrufen |
| zustellung_fehlgeschlagen | Mail kam zurück – Adresse am Telefon klären |
| kein_mailkontakt | Keine E-Mail-Adresse – bitte anrufen |
| erkundung_kein_zugang | Kein Zugang bei der Erkundung – neuen Termin klären |
| absage_nachfass | Abgesagt am <Datum> — neuen Termin klären |
| versandkontakt_pruefen | Versandkontakt prüfen – Auftrag passt nicht zur aktuellen Adresse |
| zusaetzliche_kontaktmail | Zusätzliche Einladung an denselben Kontakt prüfen |
| termin_tag_entfaellt | Termin fällt aus – bitte umbuchen |
| m365_zeile_unklar | Excel-Liste: keine oder mehrere Zeilen für dieses Objekt – Termin dort von Hand eintragen |
| open_review | Objekt bitte prüfen |
| kontakt_sperre | Zusage trotz Kontaktsperre – nicht gebucht, bitte prüfen |
| `Prüfen: <intent>[ für Slot X]` | Mögliche Zusage / Möglicher Terminwunsch / Mögliche Absage / Rückfrage / Beschwerde / Antwort eingegangen – bitte lesen [(genannt: X)] |
| Basis-`grund` | antwort_unklar „Antwort unklar“, terminkonflikt „Terminkonflikt“, kontakt_ungueltig „Kontakt ungültig“, zustellung_unbestaetigt „Zustellung unbestätigt“, ablehnung_pruefen „Ablehnung prüfen“ |
| Freitext (Server) | wörtlich, z. B. „Antwort auf Sammelmail – Objekt unklar, bitte zuordnen: …“, „Kein Tourtermin passt. Bitte zurückrufen.“, „Termin im Kalender abgelehnt“ |
| liste_termin_pruefen | **kein Label** – Code wird roh angezeigt (Bug) |
Bei Kontaktsperre: „<Kurzlabel>[ am Datum] – Kontaktsperre, nicht anrufen“.

**Verteilung im Archiv** (439 Eskalationen gesamt, 293 offen im Dump): kein_mailkontakt 105, liste_termin_pruefen 60, zustellung_fehlgeschlagen 56, termin_tag_entfaellt 41, Sammelmail-unklar-Varianten 99, zusaetzliche_kontaktmail 17, „… – bitte lesen“-Varianten 37, erkundung_kein_zugang 9, „Kein Tourtermin passt“ 8, „Termin im Kalender abgelehnt“ 6, absage_nachfass 1. Erlaubte Aktionen: `approve,reject,snooze` (389), `approve` (41, termin_tag_entfaellt), `confirm,snooze` (8), `zuordnen` (1).

**Mobil:** Tabelle wird zu Karten; Checkboxen links; Detail unter der Liste.

---

### S7 – Anrufliste

**Zweck:** Alle Fälle, die telefonisch zu klären sind, nach Dringlichkeit.

**Daten:** `GET /api/v1/eskalationen` (gleiche Quelle wie Klärfälle). **Anrufbar**, wenn das Objekt **keine** Kontaktsperre hat, das Projekt **nicht** ruht und einer dieser Fälle vorliegt (Priorität): 0 `anruf_nachfass` (Termin unbestätigt), 1 `zustellung_fehlgeschlagen`, 2 `erkundung_kein_zugang`, 4 `kein_mailkontakt`; sonst nach Objektstatus 1 `kontakt_ungueltig`, 2 `eskaliert`, 3 `erinnerung_2`. Sortierung: Priorität ↑; bei Priorität 0 nach Termin am ↑; dann längste Wartezeit zuerst; dann ID. **Je Objekt nur ein Eintrag.** Aufteilung nach vorhandener Telefonnummer (`contact_phone`).

**Aufgabentexte:** anruf_nachfass „Termin unbestätigt — anrufen“, zustellung_fehlgeschlagen „Mail kam zurück – Adresse am Telefon klären“, kein_mailkontakt „Keine E-Mail-Adresse – bitte anrufen“, erkundung_kein_zugang „Kein Zugang bei der Erkundung – neuen Termin klären“, Status kontakt_ungueltig „Kontaktdaten klären“, eskaliert „Termin telefonisch bestätigen“, erinnerung_2 „Rückruf: zweite Erinnerung unbeantwortet“, sonst „Rückruf“.

**Layout:** h1 „Anrufliste“ + Projekt. Abschnitt **„Anrufbar“**: Karte je Eintrag (Button → Klärfall bzw. Objekt-Schicht): „<Straße Nr>, <PLZ Ort> (N WE)“, Badge „Termin steht bevor“, Status-Badge rechts, Aufgabentext, „Termin am <Datum>“; darunter Telefonknopf (`tel:`; Nummer normalisiert auf Ziffern und führendes +). Abschnitt **„Ohne Telefonnummer — nur per E-Mail erreichbar“** + „Der Weg führt hier über den Klärfall.“ und „kein Telefon hinterlegt“. Leer: „Niemand anzurufen. Objekte mit Kontaktsperre und Objekte abgeschlossener oder archivierter Projekte stehen nie auf dieser Liste.“ Keine Filter, keine Paginierung, keine Aktionen außer Anruf/Öffnen (Aktionen „Nicht erreicht“ nur in Heute).

**S9 – Anruf-Meldung (Einstellungen):** Abschnitt „Neue Anrufe per E-Mail“: „Angehakte Konten bekommen neue Fälle der Anrufliste gesammelt per E-Mail – höchstens alle {intervall_minuten} Minuten, Mo–Fr {ab_stunde}–{bis_stunde} Uhr.“ (Live: 30 Min., 7–18 Uhr). Checkbox je aktivem Konto (Name, Mail), max. `max_empfaenger` (20; „Höchstens 20 Konten.“), „Auswahl speichern“. `GET/PUT /api/v1/einstellungen/anruf-meldung` (`{expected_version, empfaenger:[ids]}`). Meldungen: „Gespeichert. Gemeldet wird, was ab jetzt neu auf die Anrufliste kommt.“ (erste Aktivierung; Server setzt `melden_ab`), „Gespeichert. Niemand bekommt mehr eine E-Mail.“, veraltet/Ladefehler/Speicherfehler, nur Admin.

**Mobil:** identisch, einspaltig, Telefonknopf volle Breite.

---

### S8 – Posteingang

**Zweck:** Alle eingehenden Mails des Terminpostfachs mit ihrer automatischen Klassifikation und Zuordnung; manuelles Zuordnen nicht erkannter Post.

**Daten:** `GET /api/v1/posteingang[?klassifikation=<k>]` → `{items[], zaehler{gesamt, reply, intern, auto_reply, bounce, calendar_reply, quarantined, unzugeordnet, ohne_zuordnung, aelter_als_drei_tage, aelteste_tage}, next_cursor}`. **Nicht** projektgefiltert.

**Layout:**
- h2 „Posteingang“, „N Nachricht(en)“ (= `zaehler.gesamt`).
- Warnung, wenn Quarantäne/Unzugeordnet > 0: „N Nachrichten in Quarantäne. N Nachrichten ohne Zuordnung. Diese Post hat die Automatik nicht verarbeiten können — sie steht unter „Quarantäne“ und „Unzugeordnet“ und muss von Hand angesehen werden.“
- Filter-Knopfgruppe „Nach Art filtern“ (aria-pressed): **Alles, Antwort (n), Intern (n), Automatische Antwort (n), Unzustellbar (n), Kalender (n), Quarantäne (n), Unzugeordnet (n)**. Wechsel lädt serverseitig neu.
- Tabelle **Eingegangen | Art | Betreff und Absender | Objekt**: Datum „TT.MM.JJJJ, HH:MM Uhr“; Art-Badge (Farbe je Gruppe: Antwort/Kalender grün, Intern/Automatische Antwort/„Gehört zu keinem Objekt“ neutral, Unzustellbar bernstein, Quarantäne rosa, Unzugeordnet blau); Betreff („(ohne Betreff)“), Absender, ggf. „Grund: <Quarantänegrund>“, Knopf **„Text“** (klappt Zeile „Text der Nachricht“ mit Antworttext auf); Objekt: Adresse, „PLZ Ort · Stadtteil“, Zuordnungsweg (in_reply_to „über In-Reply-To“, references „über References“, booking_token „über Buchungslink“, calendar_uid „über den Kalendereintrag“, dsn „über die Unzustellbar-Meldung“, none „nichts gefunden“, von_hand „von Hand zugeordnet“). Klick auf Zeile/Objekt → Klärfall zu diesem Objekt (bzw. Objekt-Schicht); aria „Klärfall zu <Adresse> öffnen“.
- Unzugeordnete Zeile: „Keinem Objekt zugeordnet“ + **„Objekt suchen“** (öffnet Suchpalette als Auswahl, alle Projekte) + **„Gehört zu keinem Objekt“**. Nach Auswahl: „<Straße>, <PLZ Ort>“ + Hinweis („Die Zuordnung öffnet einen Klärfall und stoppt die Erinnerungen.“ bzw. bei Abwesenheitsnotiz „Die Abwesenheitsantwort erscheint am Objekt.“) + „Zuordnen“ / „Abbrechen“ → `POST /api/v1/posteingang/{id}/sichtung {aktion:"zuordnen"|"kein_objekt", objekt_id?, expected_version:1}`; danach Neuladen.
- Leer: „Mit dieser Auswahl ist nichts eingegangen.“

**Taxonomie der Eingangsklassifikation und Systemreaktion:**
| klassifikation (Anzeige) | Erkennung | Was das System tut (aus UI-Texten, Eskalationen und Protokoll abgeleitet) |
|---|---|---|
| `reply` „Antwort“ | Kundenantwort; Zuordnung über In-Reply-To, References oder Buchungslink-Token | KI-Antwortauswertung (Schalter `ki.antwortauswertung`) bestimmt Intent `confirm / rebook / cancel / question / complaint / other` mit Konfidenz, `ambiguous`, `sensitive`. Eindeutige Zusage + Schalter „Klare Zusagen buchen“ → Termin wird automatisch bestätigt. Sonst Klärfall „Prüfen: <intent>…“/„<Intent> – bitte lesen“ mit Vorschlag `eskalation_freigeben`; Erinnerungsleiter stoppt. Antwort auf Sammelmail (mehrere Objekte) → Klärfall „Antwort auf Sammelmail – Objekt unklar, bitte zuordnen: …“ (Aktion `zuordnen`). |
| `calendar_reply` „Kalender“ | Antwort auf Kalendereinladung (iCal UID) | Annahme → Termin bestätigen (Schalter „Kalenderzusagen buchen“); Ablehnung → Klärfall „Termin im Kalender abgelehnt“. |
| `auto_reply` „Automatische Antwort“ | Abwesenheitsnotiz | keine Entscheidung; erscheint am Objekt (Verlauf); Erinnerungen laufen weiter. |
| `bounce` „Unzustellbar“ | DSN/Unzustellbar-Meldung | Kontakt gilt als nicht per Mail erreichbar → Klärfall `zustellung_fehlgeschlagen` („Mail kam zurück – Adresse am Telefon klären“) → Anrufliste. |
| `intern` „Intern“ | Mail aus der eigenen Domäne/Team | Kann einen Klärfall schließen („Mit dieser Mail schließen“) oder als Quelle eines Klärfalls dienen („Dieser Fall entstand aus einer internen Mail.“); erscheint im Verlauf. |
| `quarantined` „Quarantäne“ | nicht verarbeitbar/verdächtig (Feld `quarantaene_grund`); Fallback für unbekannte Werte | nichts automatisch; manuelle Sichtung. |
| Gruppe `unzugeordnet` | kein Objekt gefunden (`zuordnung=none`) | nichts automatisch; Zähler in Heute; manuelle Zuordnung → Klärfall + Erinnerungsstopp. |
| Gruppe `kein_objekt` „Gehört zu keinem Objekt“ | manuell markiert | abgelegt, keine Wirkung. |
Archiv-Verteilung (340 Mails): reply 188 (davon 38 unzugeordnet), bounce 127, calendar_reply 20, auto_reply 5, intern 0, quarantined 0; Zuordnungswege in_reply_to 208, references 63, none 38, calendar_uid 19, booking_token 12.

**Mobil:** Tabelle horizontal scrollbar/gestapelt; Filter umbrechend.

---

### S10 – Assistenten-Konto (Kurzfassung; Detail im Bereich „Verbindung“)

„Der Assistent arbeitet als eigener Microsoft-365-Benutzer. Ihre Kollegen geben ihm Excel-Dateien frei wie einem Menschen; er findet sie, liest sie ein und trägt später Termine zurück.“ Felder: Adresse des Assistenten-Kontos (UPN), Checkbox „Auch Freigabe-Mails durchsuchen (der Assistent liest dafür das Postfach des Kontos)“, „Mit Microsoft anmelden“ („Melden Sie sich bei Microsoft genau mit diesem Konto an. Ein anderes Konto wird abgewiesen.“), Status „Verbunden seit“, „Letzte Auffrischung“, „Testen“ („Angemeldet als <upn>. Das Konto kann Dateien lesen.“ / „Test nicht bestanden“), „Neu anmelden für Kalender/Mail“, Warnung „Postfach und Kalender fehlen noch“, „Trennen“ (Dialog „Konto wirklich trennen?“ / „Ja, trennen“). Endpunkte `GET /api/v1/m365/konto`, `POST …/anmelden {expected_version, upn, mit_mail[, mit_kalender]}` → `{url}`, `POST …/test`, `POST …/trennen`.

---

## 3. Datenmodell / Enums

**Heute (`GET /api/v1/heute`)**: `datum, stand, klaerfaelle_offen, anrufe_faellig, neue_listen, listen_zu_senden, termine_heute, zusagen_diese_woche, wochen_mit_trupp_tagen (null = unbekannt), postfach{aktiv}, fehlende_angaben[{code, satz, ziel}], erkundungen_faellig, erkundungsergebnisse_fehlen, aushaenge_ohne_haken, support_offen, m365_hinweise[{code, satz, ziel: excel|verbindung}]`.

**Eskalation (Klärfall)**: `id, objekt_id, reason, created_at, version, allowed_actions[approve|reject|snooze|zuordnen|confirm], resolved, termin_am?, ersatz_hinweis?, nachricht_id?, antworten?, letzte_antwort_am?, sammel_objekte?[{id, adresse}], antwortnachricht_id?, quellnachricht_id?, interne_mail_id?, intern_geschrieben_am?, interne_quelle?, vorschlag?{id, kind, slot_id?, reason, confidence, ambiguous, sensitive, escalated, intent, proposal, reply_id, received_at, source: jev|agent|deterministic, created_at}, objekt{address_label, we_count, status, contact_display_name, contact_channel: email|telefon, contact_phone?, version, projekt_id, projekt_ruht?, kontakt_sperre?}`. Liste: `{items, gesamt, ausgeblendet_ruhend, next_cursor}`.
Vorschlagsarten `kind`: `slot_bestaetigen, eskalation_freigeben, kontakt_ungueltig, zurueckstellen`. Resolve-Aktionen: `approve(+slot_id), reject(+reason), snooze(+tage 1|3|7), zuordnen(+objekt_ids), mit_interner_mail(+nachricht_id)`.

**Objektstatus (Vorgang)**: `neu, in_terminierung, erinnerung_1, erinnerung_2, terminiert, eskaliert, kontakt_ungueltig, abgelehnt, storniert, zugang_gescheitert, erledigt` (Labels: Neu, In Terminierung, Erinnerung 1, Erinnerung 2, Terminiert, Eskaliert, Kontakt ungültig, Abgelehnt, Storniert, Zugang gescheitert, Erledigt). Endstatus: abgelehnt, kontakt_ungueltig, erledigt, zugang_gescheitert. Übergänge in diesem Bereich: terminiert → erledigt | zugang_gescheitert (Rückmeldung; endgültig); beliebig offen → abgelehnt (Vorgang ablehnen); Klärfall-Approve mit Slot → terminiert.
Status-Lagen (Badges): `vom_system_pausiert, vorschlag_pausiert, vorschlag_nicht_fortsetzbar` (bernstein), `von_hand_gestoppt` (violett), `gesperrt_laut_liste` (grau), Tooltip „warum · seit · durch“.

**Kontaktsperre-Gründe**: `kickoff_ausstehend` Baukickoff ausstehend, `nur_objektbetreuer` Nur über den Objektbetreuer, `nur_ueber_cm` Nur über das Customer Management, `investorenbestand` Investorenbestand, `storniert`, `kein_ausbau` Kein Ausbau geplant, `bereits_bearbeitet` Laut Liste schon bearbeitet, `von_hand` Von Hand gestoppt, `unbekannt` Unklare Freigabe. Eigentümerart: `privat, weg, hausverwaltung, unternehmen, unbekannt`. Kontakthinweis: `gestattung_pruefen`.

**Slot**: `id, beginnt, endet, rang, rangBegruendung, weFrei | minuten{frei, tage[]}, truppTag`.

**Posteingang-Nachricht**: `id, empfangen_am, betreff, absender, klassifikation (reply|auto_reply|bounce|quarantined|calendar_reply|intern), gruppe (+unzugeordnet|kein_objekt), zuordnung (in_reply_to|references|booking_token|calendar_uid|dsn|none|von_hand), quarantaene_grund, verarbeitet, objekt{id, adresse, plz, ort, stadtteil, status}|null`. Nachrichtentext: `{verfuegbar, text, zitat, hinweis}`.

**Chat**: Verlauf `{konversation_id, nachrichten[], offene_regeln, chat_bereit, projektbezug, projekt, standard_projekt}`; Nachricht `{id, rolle: operator|agent|werkzeug|fehler, inhalt, werkzeug_spuren[{werkzeug, argumente(JSON-String), ergebnis, fehler}], folge, created_at, regel_vorschlag, aktions_vorschlag{art, beschriftung, parameter, stufe: direkt|knopf, nach_fremdtext, fremdtext_art: gelesen|eingefuegt, ausgefuehrt_am, ergebnis}, bewertung: hilfreich|nicht_hilfreich|null, agent_aenderungen?}`; Konversation `{id, titel (leer → „Ohne Titel“), anzahl_nachrichten, begonnen, letzte_aktivitaet, projekt?}`.

**Freigabe**: `id, art, titel, begruendung, status (offen|freigegeben|abgelehnt|abgelaufen), zeilen[{feld, wert}], mail{empfaenger, betreff, text, text_editierbar, betreff_editierbar, antwort_auf{betreff, von, eingegangen_am}}|null, wirkung, objekt_id, chat_nachricht_id, erstellt_von, erstellt_am, ablauf (=+24 h), entschieden_von, entschieden_am, ergebnis{satz, outbox_attempt_id?, agent_aenderung_id?, teilweise?}, version, mindestrolle, kontakt_sperre, bucht_termin, nach_fremdtext, fremdtext_art, vorlage{art, name, betreff_alt/neu, text_alt/neu, vorschau_betreff/text, umgesetzt[{von, nach}], unbekannt[], herkunft: nachricht|assistent}`. Liste `{items, offen}`.

**Agent-Änderung**: `id, werkzeug, satz, ziel_art, ziel_id, vorher{felder}, nachher, version_nachher, chat_nachricht_id, operator_id, ausgefuehrt_am, rueckgaengig_am, rueckgaengig_von, rueckgaengig_moeglich, mindestrolle`.

**Regel (Vorschlag)**: `id, nachricht_id, regel_text, bereich (erinnerungen|priorisierung|kommunikation|kapazitaet|sonstiges), parameter, status (vorgeschlagen|freigegeben|verworfen), created_at, geltung (mandant|projekt), projekt, nach_fremdtext, fremdtext_art, vorgeschlagen_von`. **Eigene Regel**: `id, text, geltung, projekt, aktiv, version, aus_freigabe, betrifft_kunden, wirkung (hinweis|einstellung), wirkung_text, umsetzbar, frage?, erstellt_am, geaendert_am, versionen[{version, text, aktiv, anlass (angelegt|geaendert|deaktiviert|aktiviert|zurueckgeholt|freigegeben), aus_version, erstellt_von (agent|…), person, erstellt_am}]`. **Lektion**: `id, text, status (active|retired), projekt, person, erstellt_am, geaendert_am`. **Planung**: `id, entscheidung, projekt, person, erstellt_am, aufgehoben_am, version`. **Playbook (Agent)**: `id, name, beschreibung, markdown, aktiv, version, geaendert_am, versionen[]`.

**Excel-Auftrag**: `id, art (auswerten|erstellen), status (wartet|laeuft|fertig|fehler|abgebrochen), frage, fortschritt{satz, schritte}, antwort, fehler, erstellt_am, beendet_am, chat_nachricht_id, dateien[{id, name, groesse, herkunft (upload|ergebnis), blaetter[{name, zeilen, spalten}], formeln, formelfehler, entfernt}]`.

**Anruf-Meldung**: `version, empfaenger[], konten[{id, name, email}], melden_ab, intervall_minuten, ab_stunde, bis_stunde, max_empfaenger`.

---

## 4. Endpunkte

| Methode | Pfad | Zweck | Request | Response (relevant) |
|---|---|---|---|---|
| GET | /api/v1/me | Sitzung, CSRF, Rolle, Schalter | – | csrf_token, expires_at, operator{id, display_name, role, aktuelles_projekt_id, tenant_id}, umbau_schalter |
| PUT/POST | /api/v1/me/projekt | aktuelles Projekt setzen | expected_version, projekt_id | – |
| GET | /api/v1/me/sitzungen | Sitzungsliste | – | geraet, aktuelle, zuletzt_aktiv, angemeldet_am |
| POST | /api/v1/me/abmelden-ueberall | alle Sitzungen beenden | – | – |
| POST | /api/v1/logout | Abmelden | – | – |
| GET | /api/v1/heute | Dashboard-Zähler | ?projekt_id | s. Datenmodell |
| GET | /api/v1/eskalationen | Klärfälle | ?projekt_id, ?objekt_id, ?eskalation_id | items, gesamt, ausgeblendet_ruhend, next_cursor |
| POST | /api/v1/eskalationen/{id}/resolve | Klärfall entscheiden | action, expected_version, slot_id/reason/tage/objekt_ids/nachricht_id | – |
| POST | /api/v1/eskalationen/{id}/vorschlag | KI-Vorschlag annehmen/verwerfen | decision accept\|reject, vorschlag_id, expected_version | – |
| POST | /api/v1/eskalationen/erledigen | Sammel-Erledigen | expected_version{id: version}, grund | – |
| POST | /api/v1/objekte/{id}/decision | Vorgang ablehnen | action:"reject", reason, expected_version | – |
| POST | /api/v1/objekte/{id}/rueckmeldung | Einsatz-Rückmeldung | ergebnis erledigt\|zugang_gescheitert, begruendung?, tatsaechliche_personenstunden?, personen_vor_ort?, expected_version | – |
| GET | /api/v1/objekte/{id}/messages | Kommunikationsverlauf | – | inbound[], outbox[], protokoll[] |
| GET | /api/v1/slots | Terminvorschläge eines Objekts | objekt_id, from, to, limit? | items[] |
| GET | /api/v1/nachrichten/{id}/text | Mailtext | – | verfuegbar, text, zitat, hinweis |
| GET | /api/v1/objekte | Suche | q, limit=8, projekt_id | items[] |
| GET | /api/v1/kalender | Termine heute (Einsatz/Erkundung) | von, bis, art?, projekt_id | tage[{eintraege[]}] |
| GET | /api/v1/tagesreport | Stand für Excel-Knopf | umfang=termine, date? | date, generated_at, version, … |
| GET | /api/v1/tagesreport/xlsx | Excel-Download | date, version | Datei |
| GET | /api/v1/imports | Importläufe | – | dateiname, quelle, gestartet_am, status |
| GET | /api/v1/listen | neue Listen (Heute-Karte) | – | listen[] |
| GET | /api/v1/imports/sharepoint/hinweis | Fallback „neue Liste“ | – | konfiguriert, neu, anzahl_neu |
| GET | /api/v1/einstellungen/schalter | Automatik-Badge | – | automatik{eindeutige_zusagen,…}, ki{…}, verfuegbar{…} |
| PUT | /api/v1/einstellungen/schalter | Schalter (Chat-Aktion) | expected_version, ki, automatik | – |
| GET/PUT | /api/v1/einstellungen | Einstellungen (Chat-Aktion) | expected_version, settings | settings, wirkung, hinweise |
| GET/PUT | /api/v1/einstellungen/anruf-meldung | Anruf-Meldung | expected_version, empfaenger[] | s. Modell |
| GET | /api/v1/posteingang | Posteingang | klassifikation? | items, zaehler, next_cursor |
| GET | /api/v1/posteingang?ansicht=kennzahlen | Kennzahlen für Heute | – | unzugeordnet, quarantined, aelteste_tage, aelter_als_drei_tage |
| POST | /api/v1/posteingang/{id}/sichtung | manuell zuordnen | aktion zuordnen\|kein_objekt, objekt_id?, expected_version:1 | – |
| GET | /api/v1/chat/verlauf | Verlauf (aktuelle/angegebene Konversation) | konversation_id? | s. Modell |
| GET | /api/v1/chat/konversationen | Konversationsliste | – | konversationen[], projektbezug |
| POST | /api/v1/chat?lauf={uuid} | Nachricht senden | nachricht, konversation_id, neu?, projekt_id? | konversation_id, nachricht, offene_regeln |
| GET | /api/v1/chat/schritt?lauf={uuid} | Fortschritt (Polling 1,5 s) | – | schritt |
| POST | /api/v1/chat/feedback | Bewertung | nachricht_id, bewertung, korrektur | – |
| POST | /api/v1/chat/aktion-ausgefuehrt | Aktionskarte als ausgeführt markieren | nachricht_id, ergebnis | aktions_zustand{ausgefuehrt_am, ergebnis} (200/409) |
| GET/POST | /api/v1/chat/sprache | Sprachstatus / Erkennung | multipart audio | verfuegbar, grund, max_sekunden, max_bytes / text |
| GET | /api/v1/agent/freigaben | Freigaben | status=offen \| konversation_id | items, offen |
| POST | /api/v1/agent/freigaben/{id}/freigeben | Freigeben | expected_version, text?, betreff? | freigabe |
| POST | /api/v1/agent/freigaben/{id}/ablehnen | Ablehnen | expected_version | freigabe |
| GET | /api/v1/agent/aenderungen | direkt ausgeführte Änderungen | konversation_id | items |
| POST | /api/v1/agent/aenderungen/{id}/rueckgaengig | Rückgängig | expected_version | aenderung, freigabe?, satz? |
| GET/POST | /api/v1/agent/regeln | Regelvorschläge / entscheiden | ?status=vorgeschlagen / regel_id, aktion, geltung? | regeln, offen / regel |
| GET | /api/v1/agent/regeln/eigene[/{id}] | Arbeitsregeln | – | items, agent_v2 / regel |
| PUT | /api/v1/agent/regeln/eigene/{id} | (de)aktivieren | expected_version, aktiv | regel |
| POST | /api/v1/agent/regeln/eigene/{id}/wirkung | auf „Nur Hinweis“ | expected_version, wirkung | regel |
| POST | /api/v1/agent/regeln/eigene/{id}/zurueckholen | Version zurückholen | expected_version, version | regel |
| GET/PUT | /api/v1/agent/playbooks[/{id}] | Agent-Abläufe | expected_version, aktiv | items / playbook |
| POST | /api/v1/agent/playbooks/{id}/zurueckholen | Version zurückholen | expected_version, version | playbook |
| GET | /api/v1/agent/lektionen | Lektionen | – | items |
| POST | /api/v1/agent/lektionen/{id}/status | (de)aktivieren | expected_version, vorher, status | lektion |
| GET | /api/v1/agent/planung | Planungsstand | – | items |
| POST | /api/v1/agent/planung/{id}/aufheben | aufheben | expected_version, aufgehoben | entscheidung |
| GET | /api/v1/agent/excel/auftraege | Excel-Aufträge | konversation_id | eingeschaltet, max_mb, auftraege |
| POST | /api/v1/agent/excel/dateien | Upload | multipart file, expected_version | datei |
| GET | /api/v1/agent/excel/dateien/{id}/inhalt | Download | – | Datei |
| POST | /api/v1/vorgang/entwurf | Terminplan-Entwurf (Chat/Heute) | art?, projekt_id?, import_lauf_id?, vergangene_erneuern? | lauf |
| POST | /api/v1/vorgang/start | Terminplan freigeben | plan_hash, …, expected_version | lauf (angelegt, erste_mails, erneuert) |
| GET | /api/v1/projekte | Projekte (Chat-Projektwahl, Wähler) | – | projekte[] |
| GET | /api/v1/m365/konto (+/anmelden, /test, /trennen) | Assistenten-Konto | s. S10 | status, upn, verbunden_am, letzter_refresh_am, mit_mail, fehlende_rechte |
Hinweis: `code/api_endpunkte.txt` listet u. a. `/api/v1/agent/excel` und `/api/v1/agent/regeln/eigene` nur als Basispfade; die Unterpfade (`/rueckgaengig`, `/freigeben`, `/ablehnen`, `/wirkung`, `/zurueckholen`, `/status`, `/aufheben`, `/dateien`, `/auftraege`, `/inhalt`, `/anmelden`, `/test`, `/trennen`) stehen nur im Bundle. Gesamt in diesem Bereich: **~70 Endpunkte/Varianten**.

---

## 5. Schwächen / Fehler (mit Belegen)

1. **Arbeitsregeln wirken nicht.** Alle 10 freigegebenen Regeln (u. a. „<Wohnungsgesellschaft X> nicht kontaktieren“, „Objekte mit 1 WE bekommen keine E-Mail“, Farblegende, NE3b/NE4-Spaltenbedeutung) haben `wirkung:"hinweis"`, `umsetzbar:false`, Text „Nur Hinweis: Der Assistent liest sie; Import, Terminplan und Versand nicht.“ (`dump/api_v1_agent_regeln_eigene.json`, desktop_02). Die Karte heißt aber „Als Regel gemerkt — aktiv nach Freigabe“ – suggeriert Wirksamkeit. Der Assistent musste im Chat selbst erklären, dass nur die Sperrliste wirkt (desktop_00, Dock).
2. **Kontakt-Sammelsperre sperrt 0 Objekte.** Freigabe `kontakt_auf_sperrliste` → „Betroffene Objekte 0“ / Ergebnis „0 Objekte neu gesperrt“, obwohl `objekt_suche` für denselben Kontakt 377 Objekte fand (Chat-Dump). Danach widersprüchliche Assistenten-Aussagen („Sperre gilt noch nicht“ vs. „steht schon drauf“). Matching Kontaktname↔Objekte offenbar defekt oder nur für künftige Importe – nicht erklärt.
3. **Rohcode statt Label:** Grund `liste_termin_pruefen` (60 Fälle) wird wörtlich angezeigt (desktop_00, desktop_07).
4. **„null“ als Name:** 93 Eskalationen haben `contact_display_name:"null"` (String); Heute-Karte „Anrufen“ zeigt fett „null“ (desktop_00, Screenshot).
5. **Sortierung widerspricht Absicht:** Innerhalb „Überfällig“ wird aufsteigend nach Wartezeit sortiert – der am längsten wartende Fall steht unten (74 h, 78 h, 99 h, 119 h … in desktop_07). Die Heute-Karte zeigt so nicht die dringendsten 5.
6. **Posteingang ohne Paginierung:** API liefert 200 von 340 Mails + `next_cursor`, die UI ignoriert den Cursor; Kopf sagt „340 Nachrichten“, Tabelle zeigt 200 (desktop_09 hat genau 200 Zeilen). Ältere Mails (darunter unzugeordnete bis 60 Tage alt) sind unerreichbar.
7. **Klärfälle-Liste ebenso ohne Cursor** (`next_cursor` im Dump, nicht verwendet); Chat-Verlauf zeigt nur die letzten 32–40 Nachrichten einer Konversation mit 178 Nachrichten, kein „Ältere laden“.
8. **Aktion `confirm` nicht unterstützt:** 8 Fälle „Kein Tourtermin passt. Bitte zurückrufen.“ haben `allowed_actions=[confirm, snooze]`; die UI kennt nur approve/reject/snooze/zuordnen → nur Zurückstellen möglich, Fall nicht abschließbar.
9. **KI-Vorschläge praktisch nutzlos:** 158 von 158 Vorschlägen sind `eskalation_freigeben`, 153 davon mit „contradictory intent markers“ → immer „Unklar – bitte selbst lesen.“, Übernehmen gesperrt. Kein einziger `slot_bestaetigen`-Vorschlag im Archiv.
10. **Auto-Ausführung ohne Klick:** Chat-Aktionen der Stufe `direkt` (inkl. `einstellung_setzen` – ändert WE-Regel/Anruf-Vorlauf) laufen beim Rendern automatisch, wenn jünger als 5 Min. Ein Reload/zweiter Tab innerhalb 5 Min. kann erneut ausführen, wenn der Status-Rückmeldeaufruf scheiterte (Fehler wird nur in der Konsole geloggt).
11. **Falsches Ergebnis bei Terminplan-Freigabe im Chat:** Satz „… N Terminvorschläge angelegt, N Anschreiben eingereiht“ verwendet zweimal `angelegt`, obwohl Mails gebündelt werden (31 Objekte → 25 Mails laut Assistent). Die Heute-/Playbook-Variante nutzt korrekt `erste_mails`.
12. **Widersprüchliche Wirkungstexte:** `feiertag_eintragen` sagt „lässt sich im Chat mit „Rückgängig“ zurücknehmen“, die erzeugte Änderung hat aber `rueckgaengig_moeglich:false` (`dump/api_v1_agent_aenderungen.json`). `klaerfall_schliessen` sagt „Der Grund wird nicht gespeichert.“, sendet aber `reason`.
13. **Rollenprüfung inkonsistent:** Werkzeug `projektkalender_lesen` meldet „Dafür braucht es einen Admin; der Mitarbeiter im Chat ist keiner.“ – der Nutzer war laut `/api/v1/me` `role: admin`.
14. **Freigabe ohne Wirkung als „Freigegeben“:** `erkundung_schalten` endet mit Status `freigegeben`, Ergebnis „Die Erkundung ist schon eingeschaltet.“ – Karte hätte gar nicht entstehen dürfen.
15. **Absagen ohne Absage:** Der Assistent erzeugt Absage-Mails, sagt aber selbst „Die Mail allein sagt den Termin im System nicht ab. Die Buchung bleibt bestätigt …“ – Kunde sieht den Termin weiter auf der Buchungsseite. Paralleler Weg (Abwesenheit mit „Bestätigte Termine umbuchen 37“) war separat freizugeben → Doppelkommunikation möglich. Zudem nur 6 Freigaben pro Zug („Dafür hat dieser Zug nicht mehr gereicht“), Rest muss manuell nachgefordert werden.
16. **Anrufliste-Text falsch:** Abschnitt „Ohne Telefonnummer — nur per E-Mail erreichbar“ enthält auch `kein_mailkontakt`- und `zustellung_fehlgeschlagen`-Fälle, die gerade **nicht** per Mail erreichbar sind.
17. **Keine Gruppierung nach Kontakt:** Dieselbe Telefonnummer einer Hausverwaltung erscheint als viele Einzelanrufe (desktop_08: identische Nummer 5× hintereinander); „Nicht erreicht“ wirkt nur je Objekt.
18. **„Nicht erreicht“ nur in Heute**, nicht in der Anrufliste; nur „1 Tag“; kein Anrufprotokoll (Ergebnis, Notiz, Versuche).
19. **Projektkontext inkonsistent:** Heute ist projektgefiltert, „Antworten ohne Objekt“ und Posteingang nicht; der Assistent hat ein eigenes Projekt je Unterhaltung (Heute „Mittelmeiderich“, Dock „Krefeld_Benrad_Sued_01“ gleichzeitig, desktop_00). Leicht verwechselbar.
20. **Gesperrte Objekte verstopfen die Queue:** 108 Klärfälle auf Objekten mit Kontaktsperre (102 „Laut Liste schon bearbeitet“) bleiben in „Antworten entscheiden“ und zählen im Heute-Badge mit.
21. **Eigene ausgehende Mail als „Antwort“:** Bei `liste_termin_pruefen` zeigt Heute als Kundenantwort eine Mail des eigenen Teams (Signatur der Projektleitung) – irreführend (desktop_00).
22. **Lektionen ohne Inhalt:** 2 von 3 Lektionen lauten „Antwort als hilfreich bewertet“, Person „TLI Terminierung (Bot)“ statt des tatsächlichen Nutzers – Feedback wird als sinnlose Lektion gespeichert und falsch attribuiert.
23. **Beispieltexte aus fremdem Mandanten:** Placeholder „Lechhausen“ (Augsburg) passt zu keinem Projekt (Duisburg/Krefeld/Oberhausen).
24. **Missverständliche Warnung:** `chat_bereit=false` zeigt „Sprachdienst nicht eingerichtet“ – meint das LLM, nicht die Spracheingabe.
25. **Strg+K doppelt belegt** (Suche und Assistent); welches gewinnt, hängt vom Schalter ab; Tooltip widersprüchlich.
26. **Heute-Badge vermischt Einheiten:** addiert Klärfälle + Erkundungszahlen + *Anzahl* M365-Hinweise (2), aber nicht die Anrufe; 245 ist nicht interpretierbar.
27. **Sammel-Erledigen-Formular** nutzt unstilisierte native Buttons (inkonsistente UI); Abschlussgrund wird bei Einzel-Ablehnung anders behandelt.
28. **Klärfall-Detail-Links**: „Im Kalender ansehen“ führt auf den Standardkalender, nicht gefiltert auf Erkundungen; „Tageslink öffnen oder senden“ führt auf Einstellungen › Erkunder (Admin-Bereich).
29. **Anruf-Meldung** bietet das Bot-Konto als Empfänger an; Zeitfenster/Intervall nicht einstellbar.
30. **Vendor-Text im UI:** „Bitte ADAS Bescheid geben.“

## 6. Verbesserungsvorschläge

1. **Regeln erzwingbar machen:** Regeln als typisierte Policies (Kontakt-Sperre, Mindest-WE, Farblegende, Spaltenbedeutung) mit Wirkung in Import/Terminplan/Versand; Freitext-„Hinweise“ klar getrennt benennen („Notiz für den Assistenten“). Freigabe einer Regel zeigt Vorschau „betrifft N Objekte“.
2. **Kontakt-Sperrliste** mit sichtbarem Matching (Name normalisiert, Domain, Telefon), Vorschau der betroffenen Objekte vor Freigabe, Nachkontrolle.
3. **Einheitliche Grund-Taxonomie:** Server liefert nur Codes + Parameter; Labels zentral im Client; Freitext-Gründe abschaffen; fehlende Codes (z. B. `liste_termin_pruefen` → „Laut Liste bereits erledigt – Termin prüfen“) und Aktion `confirm` ergänzen. Unbekannte Codes generisch, nie roh.
4. **Queue-Sortierung:** älteste/dringendste zuerst; Filter nach Grund, Status, Sperre, Projekt; gesperrte Objekte separat oder automatisch schließen.
5. **Paginierung/Infinite Scroll** für Posteingang, Klärfälle, Chat-Verlauf; Zähler und Liste konsistent.
6. **Anrufliste als Arbeitswerkzeug:** Gruppierung nach Kontakt/Telefon, Anrufversuche mit Ergebnis (erreicht/nicht erreicht/Mailbox/falsche Nummer) und Notiz, Snooze 1/3/7 Tage, Direktaktionen (Termin wählen, Mailadresse korrigieren), korrekte Abschnittstexte, Leerwerte nie als „null“.
7. **Absage = Systemvorgang:** Ein Befehl „Termine wegen Ausfall absagen“ storniert Buchungen, informiert Kunden (gebündelt), erzeugt Neuvorschläge – statt loser Mails; keine Begrenzung „pro Zug“, stattdessen eine Sammelfreigabe mit Liste.
8. **Keine Auto-Ausführung von Änderungen:** Nur reine Navigation darf ohne Klick laufen; Einstellungsänderungen immer per Knopf, idempotent über Server-Status statt 5-Minuten-Fenster.
9. **KI-Antwortauswertung messbar machen:** Konfidenzverteilung, Anteil Auto-Entscheidungen, Gründe; Vorschläge mit konkreter Aktion (Slot bestätigen, Absage buchen) statt fast immer „eskalation_freigeben“.
10. **Ein Projektkontext:** Seiten, Zähler, Posteingang und Assistent teilen denselben Kontext (mit sichtbarem Hinweis, wenn eine Ansicht bewusst global ist).
11. **Heute-Badge** = Anzahl „zu erledigender Karten/Aufgaben“ oder getrennte Badges; Karten mit Priorität sortiert.
12. **Feedback sauber speichern** (Bewertung ≠ Lektion; korrekte Person).
13. **Rollen-/Rechte-Prüfung** zentral, identisch für UI, Werkzeuge und API; Fehlermeldungen nennen die fehlende Rolle korrekt.
14. **Freigaben** vorab validieren (keine No-op-Karten), Ergebnis-Sätze aus Serverzählern (Objekte vs. Mails), Wirkungstexte aus derselben Quelle wie das Verhalten (Rückgängig nur anbieten, wenn wirklich möglich).
15. **Tastenkürzel** entflechten (Strg+K Suche, z. B. Strg+J Assistent), Kürzelhilfe („?“).
16. **Posteingang**: Zuordnungsvorschläge (Adresse im Betreff/Text erkennen), Volltextsuche, Filter „Gehört zu keinem Objekt“, Projektfilter, Bulk-Aktionen.

## 7. Offene Fragen

1. Serverlogik der Klassifikation (Schwellen für „eindeutige Zusage“, Kriterien für `quarantined`, `intern`) – nur aus Labels/Daten abgeleitet, Backend nicht im Archiv.
2. Wie wird der Kontakt der Sammelsperre auf Objekte abgebildet, und warum 0 Treffer bei 377 gefundenen Objekten?
3. Exakte Semantik von `allowed_actions:"confirm"` und wie Cockpit diese Fälle ohne UI geschlossen hat.
4. Bedeutung/Herkunft der Eskalation `liste_termin_pruefen` (vermutlich Abgleich Liste ↔ bestehender Termin).
5. Wann und wie wird `anruf_nachfass` erzeugt (Vorlauf `anrufVorlaufTage`, Default 7?) – Einstellungs-Spec liegt bei Bereich Einstellungen.
6. Ob die Anruf-Meldung (E-Mail an Konten) tatsächlich versandt wurde; kein Versandprotokoll im Archiv.
7. Agent-Prompts, Modell, Kosten- und Zeitlimits („Zug“-Begrenzung auf ~6 Freigaben) – serverseitig, nicht exportiert.
8. Pfad/Methode für „aktuelles Projekt setzen“ (`/api/v1/me/projekt`): Methode im Bundle nicht eindeutig gelesen (PUT/POST mit `expected_version`).
9. Inhalt von `vorgeschlagene`→`freigegebene` Playbooks des Agenten (Dump leer) und Planungsstand (leer) – Verhalten nur aus UI-Code.
10. Ob der Chat-Verlauf serverseitig tatsächlich vollständig gespeichert ist (178 Nachrichten gezählt, 40 ausgeliefert).
