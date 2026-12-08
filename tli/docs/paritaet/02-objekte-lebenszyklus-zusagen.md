# Parität 02 – Objekte, Objektansicht, Lebenszyklus („Lage“), Zusagen, Erkundung erfassen, Kontaktsperren

Stand: Archiv „TLI Cockpit“ vom 07.12.2026 (nur GET-Abzug, Frontend-Bundle, 72 Screenshots).
Quellen: `screenshots/desktop_03,04,26–41`, `mobil_03,04`, `desktop_14` (Abschnitt „Gesperrte Objekte“),
`code/lesbar/{Objektansicht,ObjektSchicht,Kommunikationsverlauf,UmbuchenDialog,Kontaktsperren,ListenFragen,VorschlagKarte,EinsatzStunden,Kalenderdatei,klient,einzelfall,erkundung,aufwand,strasse,objekt-mock,erkundung-mock}*.js`,
`index-*.js` (Objekte-/Zusagen-Liste, Label-Tabellen, API-Client), `daten/merged/objekte_alle.json` (9 157 Objekte),
`daten/merged/objekte_details.json` (Detail + Nachrichten + Protokoll je Objekt), `daten/dump/api_v1_objekte*`, `api_v1_zusagen.json`,
`api_v1_kontakt-sperrliste.json`, `api_v1_kontaktsperren_vorschlaege.json`, `daten/misc/api_v1_kontaktsperren_*`, `api_v1_aufwand_*`.

Alle Beispiele sind anonymisiert: `<Straße 1>`, `<Eigentümer>`, `Mitarbeiter A`, `Erkunder A`.
Sprache dieses Dokuments: Deutsch. Code-Bezeichner, Feldnamen, Enum-Werte und UI-Texte stehen wörtlich in `code`/„Anführungszeichen“.

---

## 0. Kurzfassung für Eilige

* Ein **Objekt** = ein Gebäude (Adresse, WE-Zahl, Kontakt) aus einer OXG-/Kundenliste. Es hat **zwei Phasen**: **Erkundung** (Begehung durch einen Erkunder, 30-min-Slot) und **Installation** (Trupp-Tag, WE-Kapazität). Jede Phase hat einen eigenen Status; zusätzlich gibt es eine **Kontaktsperre** und einen **Klärfall** (Eskalation).
* Der Server verdichtet das zu einer **„Lage“** (`lage.code` + Klartext + warum/seit/durch/von). Im Archiv kommen **16 Lage-Codes** vor, das Frontend kennt 2 weitere (`vorschlag_pausiert`, `vorschlag_nicht_fortsetzbar`).
* **Objekte › Liste** basiert technisch auf dem Endpunkt **`GET /api/v1/zusagen`** (Gruppen offen / keine_reaktion / zugesagt / eskaliert / abgesagt / erledigt). Der Menüpunkt **„Zusagen“ (desktop_04)** ist nur noch ein Alias auf Objekte › Liste – identischer Screen. Die frühere Board-Ansicht („Brett“) ist im Code vorhanden, aber nicht mehr erreichbar.
* Die **Objektansicht** ist ein Seitenpanel (Route `#objekt/{uuid}[/{abschnitt}][?buchung_id=…]`) mit 11 Karten: Kopf, Stand, Klärfall, Termine, „An dieses Objekt“, Sammelmail, Rückmeldung, Erkundung, Aufwand, Dokumente, Verlauf.
* **Aufwand**: vorläufig = 2 h + 2,5 h × WE; Faustformel nach Erkundung = 2 h + 1 h × WE × Faktor(Leitungsweg) (Faktoren schacht 1, leerrohr 1, treppenhaus 2,5, sonstiges 2,5, wohnungssteiger 3, fassade 3). An 91/91 Erfassungen im Archiv nachgerechnet. „Erfahrung“ (Median ähnlicher Objekte) ist gebaut, aber ohne freigegebene Tabelle nie aktiv.
* Größte Schwächen: Liste ist installationszentriert (1 254 von 1 258 Objekten unter „Keine Antwort“, obwohl Erkundungen bestätigt sind), „Termine als CSV“ exportiert ohne `art=erkundung` → leere Datei, zwei Lage-Codes teilen sich denselben Text „Noch nicht angeschrieben“, Erkundungs-Slots werden mit „0 WE frei“ beschriftet, 12 von 16 Status-Screenshots zeigen „Objekt gibt es nicht“ (Projektkontext-Falle), 494 Kontaktnamen beginnen mit „null “.

---

## 1. Übersicht der Screens / Teilansichten

| # | Screen | Route / Ort | Quelle im Archiv | Datenquelle |
|---|--------|-------------|------------------|-------------|
| S1 | Objekte › **Liste** | `#objekte` (Reiter „Liste“) | desktop_03, mobil_03 | **real** `GET /api/v1/zusagen` |
| S2 | **Zusagen** | `#zusagen` → wird auf Bereich „Objekte“ umgeleitet | desktop_04, mobil_04 (identisch zu S1) | real, wie S1 |
| S2a | Zusagen-**Board** („Brett“, Altansicht) | nicht mehr erreichbar (nur Code) | `index` Komponente Zusagen mit `ansicht="brett"` | real, wie S1 |
| S3 | Objekte-Reiter „Kalender“, „Aushang“ | `#kalender`, `#aushang` | desktop_05/06 | gehört zu Bereich Kalender/Aushang (andere Spezifikation); hier nur als Reiter erwähnt |
| S4 | **Objektansicht** (Akte, Seitenpanel) | `#objekt/{id}`, `#objekt/{id}/{abschnitt}`, `?buchung_id=` | desktop_26–41 | real `GET /api/v1/objekte/{id}/akte` u. a. |
| S4a | Objektansicht – Leerzustände/Fehler | gleiche Route | desktop_26, 29, 31–38, 40 („gibt es nicht“) | real |
| S5 | Dialog **Termin umbuchen** | aus S4 (Karte Termine) oder S1 (Zeilenaktion) | Code `UmbuchenDialog` | real |
| S6 | Formular **Erkundung im Büro erfassen** | Karte Erkundung in S4 | Code, desktop_27 (Ergebnis) | real |
| S7 | Formular **Befund nachtragen** | Karte Erkundung in S4 | Code, desktop_39/41 (Knopf) | real |
| S8 | Formular **Ohne Erkundung freigeben** / „Erkundung doch nötig“ | Karte Erkundung in S4 | Code, desktop_28/30/39/41 (Knopf) | real |
| S9 | Einzelfall-Aktionen „An dieses Objekt“: Neuer Terminvorschlag, Termin nicht wahrgenommen, Mail-Adresse ändern, Keine Mails mehr, Sperre aufheben | Karte in S4 | Code `einzelfall`, desktop_27/28/30/39/41 | real |
| S10 | Kommunikationsverlauf | Karte „Verlauf“ in S4 (aufklappbar) | Code, `…_messages.json` | real `GET /api/v1/objekte/{id}/messages` |
| S11 | **Gesperrte Objekte** (Kontaktsperren) inkl. „Pausierte Vorschläge“, „Stornierte Vorschläge zurückholen“ | Unterabschnitt im Screen **Korrekturliste** | desktop_14 / mobil_14 ab „Gesperrte Objekte“ | real `GET /api/v1/kontaktsperren…` |
| S12 | **Kontaktsperrliste** (Sammelsperre je Kontakt) | Block „Fragen zu Listen“ (im Assistent-Panel/Import) | desktop_03 rechts („Kontaktsperrliste · Kontakt wählen“) | real `…/kontakt-sperrliste` |
| S13 | Objekt-**Suchpalette** (Strg/⌘+K) | global, öffnet S4 | Code `Suchpalette`, `klient.sucheObjekte` | real `GET /api/v1/objekte?q=` |

**Mock-Module:** `objekt-mock-*.js`, `erkundung-mock-*.js`, `einzelfall-mock-*.js`, `aushang-mock-*.js`, `mock-*.js` werden nur geladen, wenn das Frontend **nicht** im API-Modus läuft (Hook `wz`: ohne `basisUrl` → Mock). Produktion lief mit `VITE_POLICY_API_SAME_ORIGIN=1`, also **alle Screens dieses Bereichs liefen gegen die echte API**. Die Mocks sind trotzdem wertvoll: `erkundung-mock` spiegelt die Server-Validierung (Wertebereiche, Fehlertexte), `objekt-mock` die Suchlogik.

**Feature-Schalter (Mandant), die diesen Bereich steuern** (`/api/v1/einstellungen/schalter`):
`oberflaeche_neu` (Objektansicht als Panel; ohne ihn klappt die Liste Zeilen inline auf und zeigt „Bis dahin finden Sie jedes Objekt unter Objekte › Liste.“; außerdem Stundenfelder im „Erledigt“-Dialog), `erkundung_aktiv` (Knöpfe der Erkundungskarte), `buendelung_aus` (Notbremse Sammelmail), Aushang-Schalter (Reiter „Aushang“, Aushang-PDF), `vorschlag_erneuern_automatisch`, `terminplan_nachschub`, `wegeplanung`, `listenabgleich` (wirken serverseitig auf Lage-Übergänge).

---

## 2. Screens im Detail

### S1 – Objekte › Liste (desktop_03, mobil_03)

**Zweck:** Alle Objekte des aktuell gewählten Projekts finden, nach Phase/Status filtern, Akte öffnen, CSV der Termine ziehen.

**Layout (Desktop):**
1. Seitenkopf: Titel „Objekte“ + Projektzusatz („Objekte · <Projekt>“), rechts runder Knopf „Assistent fragen“ (Tooltip „Assistent fragen“, `aria-label „Assistent fragen: Objekte“`), der dem Assistenten die vorbereitete Frage **„Wer hat noch nicht geantwortet?“** schickt.
2. Reiterleiste: „Liste“ · „Kalender“ · „Aushang“ (Aushang nur bei aktivem Aushang-Schalter; im Archiv ausgeblendet).
3. Zeile: Zähler „1 Objekt“ / „N Objekte“ (Summe `zaehler.gesamt`), Knopf **„Termine als CSV“** (Tooltip „Termine der nächsten drei Monate mit dieser Auswahl“).
4. Suchfeld (Typ search, Lupe, `sr-only`-Label „Objekte suchen“, Platzhalter **„Adresse, PLZ oder Stadtteil“**) + Knopf **„Filter“** (zeigt Badge „an“, wenn PLZ/Stadtteil/Trupp/Status gewählt).
5. Aufklappbares Filterfeld (`aria-controls="objekte-filter"`): Chip-Gruppen **„Stadtteil“**, **„PLZ“**, **„Trupp“** (Mehrfachauswahl, Werte vom Server `filter.{stadtteile,plz,trupps}`; Gruppen ohne Werte werden nicht angezeigt; Trupp-Werte werden lesbar gemacht: `trupp-standard-1` → „Trupp Standard 1“), Knopf **„Filter zurücksetzen“** (nur wenn etwas gesetzt). In der Listenansicht sind das Freitextfeld und die Status-Gruppe im Filterfeld ausgeblendet.
6. **Status-Chips** (Einfachauswahl, mit Zählern aus `zaehler`): „Offen“ (`offen`), „Keine Antwort“ (`keine_reaktion`), „Zugesagt“ (`zugesagt`), „Klärfall“ (`eskaliert`), „Abgesagt“ (`abgesagt`), „Erledigt“ (`erledigt`).
7. **Erkundungs-Chips** (nur, wenn mindestens ein geladenes Objekt `erkundung_status` hat): „Alle Erkundungen“, „Erkundung offen“, „Erkundung angefragt“, „Erkundung terminiert“, „Erkundet“, „Ohne Erkundung“. Initialwert aus URL-Hash `?erkundung=<offen|in_terminierung|terminiert|erkundet|nicht_noetig>`, sonst „alle“. Bei aktivem Filter Hinweis: „X von Y geladenen Objekten unter „<Status>“. „Weitere anzeigen“ lädt mehr.“
8. Tabelle (Kopfzeile nur ab `md`): **ADRESSE · WE · STATUS · TERMIN · TRUPP**.
9. Fuß: Knopf „Weitere N anzeigen“.

**Zeilenaufbau:**
* Adresse (fett, abgeschnitten) + **Kontakt-Pillen**: „Gesperrt: <Sperrgrund-Label>“ (rosa, Tooltip = Sperrgrund-Text), „Gestattung prüfen“ (bernstein, Tooltip „Vorher prüfen, ob die Gestattung vorliegt“), Eigentümerart-Pille (nur wenn ≠ unbekannt; Labels siehe 3.6).
* WE (Zahl).
* STATUS = **Lage-Pille**: Text `lage.text`, Tooltip „<warum> · seit <Datum> · durch <durch>“. Farbe nach Lage-Code (`vom_system_pausiert`, `vorschlag_pausiert`, `vorschlag_nicht_fortsetzbar` → bernstein; `von_hand_gestoppt` → violett; `gesperrt_laut_liste` → grau); sonst nach Objektstatus (neu=himmelblau, in_terminierung=blau, erinnerung_1=bernstein, erinnerung_2=orange, terminiert=grün, eskaliert=rosa, kontakt_ungueltig=violett, abgelehnt=stein, storniert=zink, zugang_gescheitert=rot, erledigt=grün). Ohne Lage: Status-Label (3.2).
* TERMIN = `termin_beginnt` (nur **Installations**-Buchung!) im Format „Mo 07.12., 16:30“, sonst „–“.
* TRUPP = lesbarer Trupp-Name oder „–“.
* Zweite Zeile (wenn Erkundung aktiv): „Terminart“ + Pille „Installation“/„Erkundung“ + Erkundungstermin (Format wie oben) · „Erkundung“ + Pille (Erkundung offen/angefragt/terminiert/Erkundet/Ohne Erkundung) · „Aufwand“ + „14,5 Std.“ + Quellen-Pille („Erkundung“ grün, „Erfahrung“ blau, „Faustformel“ grau, „Vorläufig“ bernstein; Tooltips: „Vor Ort bei der Erkundung eingetragen.“, „Typischer Wert ähnlicher Objekte aus der freigegebenen Erfahrungstabelle.“, „Aus Leitungsweg und Wohneinheiten gerechnet.“, „Grob nach Wohneinheiten geschätzt; nach der Erkundung genauer.“).

**Aktionen → API:**

| Aktion | Wirkung | API |
|--------|---------|-----|
| Seite öffnen / Filter ändern / Suche (300 ms entprellt) | lädt Gruppen, je Gruppe zunächst **6** Objekte | `GET /api/v1/zusagen?projekt_id=<akt.>&q=&plz=…&stadtteil=…&trupp=…&limit=6` |
| Status-Chip | wechselt angezeigte Gruppe (kein Request) | – |
| Erkundungs-Chip | filtert **nur clientseitig** die bereits geladenen Zeilen | – |
| „Weitere N anzeigen“ | lädt Gruppe nach: auf 60, danach je +120 | `GET /api/v1/zusagen?…&stand=<token>&gruppe=<schluessel>&offset=<n>&limit=<m>`; Fehler `zusagen_veraltet` → komplette Liste neu |
| Zeile klicken | mit `oberflaeche_neu`: öffnet Objektansicht (`#objekt/{id}`); sonst Inline-Detail (siehe S2a) | – |
| „Termine als CSV“ | Download `kalender-<von>-bis-<bis>.csv`, Zeitraum heute … heute+91 Tage, aktuelle Filter (q, plz, stadtteil, trupp) | `GET /api/v1/kalender/export?von&bis&q&plz&stadtteil&trupp&format=csv` (**ohne `art`** → nur Installation, siehe Fehler F2) |
| Assistent-Knopf | schickt Frage an Chat | Chat-Bereich (andere Spezifikation) |

**Regeln:**
* Initial gewählter Status-Chip: „Offen“, wenn leer → erster nicht-leerer in der Reihenfolge offen, keine_reaktion, zugesagt, eskaliert, abgesagt, erledigt.
* Die Liste ist immer auf das **aktuelle Projekt** begrenzt (globaler Projektfilter, `projekt_id`).
* Paging-Konstanten: Startgröße 6, Schwelle 60, Schrittweite 120.
* Der Server liefert ein `stand`-Token (Hash); Nachladen mit veraltetem Token → Fehler `zusagen_veraltet`.

**Zustände / Leertexte:**
* Laden erstmalig: Skelett; Nachladen: „Wird aktualisiert …“ (Liste halbtransparent, `aria-busy`).
* Kein Treffer insgesamt: „Mit dieser Auswahl gibt es kein Objekt.“
* Gruppe leer: „Unter „<Gruppe>“ steht mit dieser Auswahl kein Objekt. Die Zahlen oben zeigen, wo welche stehen.“
* Erkundungsfilter leer: „Unter „<Gruppe>“ steht in den geladenen Zeilen keins mit „<Erkundungsstatus>“.“
* Fehler: generische Fehlerbox mit „Neu laden“/„Erneut“.
* Download-Fehler: Warnbox (z. B. PDF nicht verfügbar).

**Mobil (mobil_03):** gleiche Elemente; Tabellenkopf entfällt, WE/Termin/Trupp werden zu einer Zeile „5 WE · – [· Trupp]“ unter der Status-Pille zusammengefasst; Chips umbrechen.

---

### S2 – Zusagen (desktop_04, mobil_04)

* Navigationseintrag „Zusagen“ existiert noch (Titel-Mapping `zusagen: "Zusagen"`), die Route wird aber auf den Bereich **Objekte** abgebildet (`zusagen → objekte`). Screenshot desktop_04 ist **Byte-für-Byte der gleiche Inhalt** wie desktop_03.
* Datenquelle ist derselbe Endpunkt `GET /api/v1/zusagen`. Antwortstruktur siehe 4.
* Server-Gruppentitel (`gruppen[].titel`) lauten anders als die Listen-Chips: „Zugesagt“, **„Vorgeschlagen, wartet“** (offen), „Abgesagt“, **„Keine Reaktion“** (keine_reaktion), **„Eskaliert“** (eskaliert), „Erledigt“.
* Archiv-Zahlen (Projekt Mittelmeiderich, 1 258 Objekte): zugesagt 0, offen 0, abgesagt 3, keine_reaktion 1 254, eskaliert 1, erledigt 0.
* **Gruppenzuordnung (abgeleitet aus Daten + Code, nicht dokumentiert):** `zugesagt` ← Installationsvorgang `terminiert` (bestätigte Installationsbuchung); `offen` ← Installationsvorgang mit offenem Vorschlag (`in_terminierung`, `erinnerung_1/2`); `keine_reaktion` ← Status `neu` (egal, was in der Erkundung passiert); `eskaliert` ← `eskaliert`; `abgesagt` ← `abgelehnt`, `storniert`, `kontakt_ungueltig` (im Archiv: 3 × kontakt_ungueltig); `erledigt` ← `erledigt` (vermutlich auch `zugang_gescheitert` → nicht belegt).

### S2a – Zusagen-Board (Altansicht, nur im Code)

Für Parität dokumentiert, weil Funktionen daraus sonst verloren gingen:
* Drei Spalten (sm:2, lg:3) je Gruppe mit Titel und Zähler-Pille (Farbe: zugesagt grün, offen blau, abgesagt rosa, keine_reaktion bernstein, eskaliert rosa, erledigt neutral). Leer: „Nichts hier.“
* Filterfeld mit Freitext („Adresse, PLZ oder Ort“, Platzhalter „z. B. <Straßenname>“), Stadtteil/PLZ/Trupp und **Status**-Chips („Zugesagt“, „Vorgeschlagen“, „Abgesagt“, „Keine Reaktion“, „Eskaliert“, „Erledigt“).
* Karte je Objekt: Adresse, Badge „Klärfall offen“ (wenn Status eskaliert, aber in anderer Gruppe), Badge „Neuen Termin klären“ (wenn `absage_nachfass_am` gesetzt und keine Sperre), Kontakt-Pillen, Status-Pille; Unterzeile Stadtteil · WE · Termin · „hat geantwortet“/„keine Antwort“.
* „Weitere N anzeigen“ + „X von Y angezeigt — Suche und Filter oben gehen über alle.“ + „Weniger anzeigen“.
* **Inline-Detail** (auch in S1 ohne `oberflaeche_neu`): Adresse, Ansprechpartner, E-Mail (mailto, bei Sperre nur Text + Sperr-Pille), Telefon (tel:, ebenso), Eigentümer, Kontakt gesperrt (Grund-Label — Grundtext), Hinweis, Stadtteil, Objektstatus, **Nächster Schritt** (bei Absage-Nachfass: „Abgesagt am <Datum> — neuen Termin klären“ bzw. „… – Kontaktsperre, nicht anrufen“), Wunschfenster („kein Fenster genannt“ oder „von – bis“), Termin („noch kein Termin gebucht“ oder „Datum · Trupp“), Buchung („keine Buchung“/Vorgeschlagen/Bestätigt/Abgesagt/Abgelehnt), Letzte Antwort („keine Antwort“ oder Datum).
* **Inline-Aktionen:** „Umbuchen“ (Buchung proposed/confirmed, Status nicht abgeschlossen, Termin vorhanden; lädt Kalendertag und öffnet S5; Fehlertext „Der Termin steht nicht mehr im Kalender. Bitte die Liste neu laden.“), „Aushänge <TT.MM.> (PDF)“ und „Info-Blatt (PDF)“ (bestätigte Buchung), bei Status `terminiert`: „Erledigt“ (Bestätigungsdialog) und „Zugang gescheitert“ (Textfeld „Was ist passiert?“ Pflicht, Knopf „Melden“), bei `eskaliert`: „Zum Klärfall“.

---

### S4 – Objektansicht (Akte)

**Zweck:** Alles zu einem Objekt an einer Stelle: Status beider Phasen, Kontakt, Klärfall, Termine, Einzelaktionen, Erkundung, Aufwand, Dokumente, Verlauf.

**Öffnen:** Zeile in S1, Suchpalette (S13), Links aus Heute/Klärfällen/Kalender/Anrufliste, Direktlink `#objekt/{uuid}`.
Route-Grammatik: `#objekt/<uuid>` oder `#objekt/<uuid>/<abschnitt>` (Abschnitt `[a-z][a-z0-9-]{0,39}`, z. B. `verlauf`, `termine`, `erkundung`; `kalender` wird als `termine` behandelt) plus optional `?buchung_id=<[a-zA-Z0-9-]{1,64}>`. Beim Laden wird zu `#buchung-<id>` bzw. `#objekt-<abschnitt>` gescrollt; `verlauf` klappt den Verlauf direkt auf. Im Mock-Modus werden kurze IDs auf UUIDs `00000000-0000-4000-8000-…` gemappt.

**Layout:** Modaler Dialog (`role=dialog`, `aria-modal`), rechts einfahrendes Panel über abgedunkeltem Hintergrund; mobil volle Breite/Höhe, ab `md` max. 2xl breit mit linker Kante. Kopfzeile: „Zurück“ (Pfeil), Titel = Straße + Hausnummer (abgeschnitten, Tooltip), X „Objektansicht schließen“. Inhalt scrollt, Seite dahinter ist gesperrt (`overflow:hidden`). Fokusfalle; **Esc** schließt; Klick auf den Hintergrund schließt.

**Zustände:**
* Ohne ID: „Kein Objekt gewählt. Öffnen Sie eines aus Objekte › Liste oder suchen Sie mit Strg+K.“
* 404 im aktuellen Projekt: „Dieses Objekt gibt es nicht oder es gehört zu einem anderen Projekt. Suchen Sie in allen Projekten oder gehen Sie zurück.“ + Knöpfe **„In allen Projekten suchen“** (lädt Akte mit `projekt_id=alle`) und „Zurück“. 404 auch mit „alle“: „Dieses Objekt gibt es nicht oder es wurde entfernt. Gehen Sie zurück.“ (12 der 16 Status-Screenshots zeigen genau diesen Zustand, siehe F5.)
* Laden: Skelett (Kopf + 2 Karten), Titel „Objekt wird geladen“.
* Fehler: Fehlerbox mit „Neu laden“.
* Ohne Schalter `oberflaeche_neu`: Platzhalter „Objekt … Bis dahin finden Sie jedes Objekt unter Objekte › Liste.“

**Kartenreihenfolge und Inhalte:**

**K1 Kopf**
* Unterzeile: „<PLZ> <Ort> · <Stadtteil> · <N> WE“ (leere Teile entfallen; Server liefert oft „(ohne Stadtteil)“).
* Pillen: Lage-Pille (wie Liste), **Phasen-Pille** „Erkundung“ oder „Installation“ = Art der **ersten** Buchung, ohne Buchung immer „Installation“ (F10), ggf. rosa „Kontakt gesperrt“.
* Lage-Zeile: „<warum> · seit <TT.MM.JJJJ, HH:MM Uhr> · durch <durch>“.
* Bei Sperre: Warnbox „Kontakt gesperrt“ mit „<Sperrgrund-Label> — <Grundtext>“.
* Definitionsliste: **Kontakt** (Name), **Telefon** (tel-Link; bei Sperre nur Text + „Gesperrt: …“-Pille), **E-Mail** (mailto; bei Sperre ebenso), **Projekt**, **Eigentümer** (Label, 3.6), **OXG-ID** (`extern_id`, Monospace), **Wunschfenster** (nur wenn vorhanden; „kein Fenster genannt“ oder Datum–Datum), **Hinweis** („Vorher prüfen, ob die Gestattung vorliegt“).

**K2 Stand** (nur wenn mind. eine Zeile): Liste mit bis zu drei Zeilen „Erkundung: <stand> · <Herkunft>“, „Installation: <stand> · <Herkunft>“, „Sperre: <Grund> · <Herkunft>“; Tooltip „seit <Datum>“. Labels siehe 3.4/3.5; Herkunft = Quellenart-Label, ggf. „, <Text>“ (Text wird nicht doppelt angehängt, wenn er mit dem Label beginnt). Beispiele aus Screenshots: „Erkundung: erkundet · vor Ort erfasst, Erfasst vor Ort von Erkunder A am 07.12.“; „Installation: offen · aus dem Import, Noch kein Termin, nicht freigegeben (seit dem Import am 18.11.)“; „Erkundung: Termin bestätigt · aus der Buchung, Zusage Di, 01.12., 11:30 (Termin vorbei, noch nicht erfasst)“; „Installation: Kontakt ungültig · per Klick, Kontakt ungültig am 02.12. (Betrieb)“.

**K3 Klärfall** (rosa, nur wenn `akte.eskalation` gesetzt; Details im Klärfall-Spec, hier die objektbezogene Einbettung):
* Kopfsatz: Grund-Klartext (z. B. „Kein Zugang bei der Erkundung – neuen Termin klären“, „Mögliche Zusage – bitte lesen“, „Antwort eingegangen – bitte lesen“, „Termin fällt aus – bitte umbuchen“).
* Lädt den Vorgang über `GET /api/v1/eskalationen?objekt_id=` und Slots.
* **KI-/Vorschlagskarte**: Pille „KI-Vorschlag“/„Vorschlag“, Vorschlagstitel („Termin <Datum>, <Zeit> bestätigen“, „Eskalation freigeben“, „Kontakt als ungültig markieren“, „Vorgang zurückstellen“), Begründung (übersetzt, z. B. „Die Antwort sagt zweierlei.“, „Die Antwort sagt zu, aber es steht kein Termin zum Bestätigen bereit.“), Warnhinweise („Sensibel – bitte selbst entscheiden.“, „Unklar – bitte selbst lesen.“, „Eskaliert – bitte selbst entscheiden.“; Konfidenz < 0,5 ⇒ „Unklar“). Knöpfe „Vorschlag übernehmen“ (gesperrt bei mehrdeutig/sensibel/eskaliert/Konfidenz<0,5) und „Vorschlag verwerfen“ → `POST /api/v1/eskalationen/{id}/vorschlag {decision: accept|reject, vorschlag_id, expected_version}`.
* **Antworttext** der auslösenden/angehängten Mail („Antwort des Kunden“, „Angehängte Antwort“, „Auslösende Nachricht“) → `GET /api/v1/nachrichten/{id}/text`.
* **Eskalationskarte**: „Eskalation · <Grund> (seit <Datum>)“, Knopf „Freigeben“ (`approve`), „Mit dieser Mail schließen“ (`mit_interner_mail`), „Weitere Optionen“ → „Begründung: Eskalation ablehnen“ + „Eskalation ablehnen“ (`reject`, Pflichttext), „Zurückstellen um“ 1/3/7 Tage (`snooze`); Sammelantwort: „Für welche Objekte gilt die Antwort?“ mit Checkboxen/„Gilt für alle“, „Antwort zuordnen“/„Fall schließen“ (`zuordnen`). → `POST /api/v1/eskalationen/{id}/resolve {action, expected_version, slot_id?|objekt_ids?|nachricht_id?|reason?|tage?}`.
* **Terminvorschläge**: Radioliste der Slots (nach Rang sortiert, Tooltip Rang-Begründung) „Di 08.12. · 09:30–10:00 Uhr · N WE frei“ bzw. „… · X h frei[ · N Tage]“, Knopf „Termin bestätigen“ (bei Grund `termin_tag_entfaellt`: „Termin wählen“; bei Kontaktsperre: „Trotzdem bestätigen“ + Sperrhinweis), darunter „Begründung: Vorgang ablehnen“ (Pflicht) + „Vorgang ablehnen“.
* Nach Slot-Bestätigung erscheint oben eine Erfolgsbox „Bestätigt: <Datum>, <Zeit>. Bitte in Outlook eintragen.“ mit „Details kopieren“ (Zwischenablage; Meldungen „In die Zwischenablage kopiert.“ / „Kopieren nicht möglich. Bitte die Angaben abschreiben.“) und „Kalenderdatei (ICS)“.

**K4 Termine** (blau): Zeitleiste aller Buchungen (`akte.buchungen`).
* Leer: „Noch kein Termin. Der nächste Terminlauf schlägt einen vor; über einen Klärfall können Sie selbst einen wählen.“
* Eintrag: „Erkundung|Installation · <Datum>[ – <Enddatum> (N Tage)], <HH:MM–HH:MM Uhr>“, Status-Pille (Vorgeschlagen bernstein, Bestätigt grün, Abgesagt rosa, Abgelehnt rosa), Zeile Trupp/Erkunder („Trupp noch offen“), bei Vorschlag „Buchungslink gültig bis <Datum, Uhrzeit>“.
* Aktive Einträge (proposed/confirmed; bei `?buchung_id=` nur dieser) sind hervorgehoben und haben Aktionen: **„Umbuchen“** (nur wenn Objektstatus nicht abgelehnt/kontakt_ungueltig/erledigt/zugang_gescheitert) → S5; bei confirmed zusätzlich **„Kalenderdatei (ICS)“** (`GET /api/v1/objekte/{id}/termin.ics?buchung_id=`; Fehler „Für dieses Objekt ist kein Termin bestätigt.“), **„Info-Blatt (PDF)“** (`GET /api/v1/buchungen/{id}/info-blatt`), **„Aushänge des Tages (PDF)“** (Tooltip „Alle Aushänge dieses Tages in einem PDF“, `GET /api/v1/aushaenge?von=<Tag>&bis=<Tag>`, Header `X-Aushaenge-Fehlend` → „N Aushänge fehlen darin.“).
* Download-Erfolg: „<Dateiname> wurde heruntergeladen.“

**K5 „An dieses Objekt“** (Einzelfall-Aktionen, S9) – Knopfleiste:
* „Neuer Terminvorschlag“ (deaktiviert bei Kontaktsperre)
* „Termin nicht wahrgenommen“ (nur ohne Sperre und wenn eine **bestätigte Erkundungsbuchung** existiert, deren Beginn ≤ jetzt)
* „Mail-Adresse ändern“ (immer)
* bei Sperre: „Sperre aufheben“ (nur Verwaltung/Admin; sonst Text „Die Sperre aufheben darf die Verwaltung.“); ohne Sperre: „Keine Mails mehr“.
Details in 2.S9.

**K6 Sammelmail** (nur wenn Bündel oder Sammelmails existieren):
* Je Bündel: „Dieses Objekt steht allein im Bündel seines Kontakts.“ oder „Der Kontakt bekommt eine Mail für dieses und <ein weiteres Objekt|N weitere Objekte>, je Objekt mit eigenem Terminvorschlag und Link.“; Folgestufe „Nächste Mail: <Mailart>, fällig <Datum>.“ oder Abschluss: `versandt` „Alle Mails der Leiter sind verschickt.“, `ein_objekt` „Aufgelöst: nur noch ein Objekt war offen, es läuft mit eigener Leiter weiter.“, `kein_offenes_objekt` „Aufgelöst: kein Objekt war mehr offen.“, `notbremse` „Aufgelöst: die Bündelung ist ausgeschaltet, jedes Objekt bekommt wieder seine eigene Mail.“, sonst „Das Bündel ist abgeschlossen.“; Objektliste mit „(dieses Objekt)“ und Pillen „in der nächsten Mail“/„nicht mehr dabei“.
* Zähler-Pille „1 Sammelmail“/„N Sammelmails“; Liste „<Mailart> · <Versandzustand> · <Datum>“ + „Zusammen mit <Adresse>; <Adresse>“.

**K7 Rückmeldung** (grün; nur wenn Installationsstatus `terminiert` oder bereits Rückmeldungen existieren): Liste „Erledigt|Zugang gescheitert · <Datum> · <von> / <Begründung>“; bei `terminiert` eingebettet: Knopf „Erledigt“ → Dialog „<Adresse> als erledigt melden?“ (Text „Danach ist der Termin abgeschlossen und lässt sich nicht mehr umbuchen, absagen oder zurücknehmen.“, bei zukünftigem Termin vorangestellt „Der Termin ist erst am <Datum>.“; mit `oberflaeche_neu` zusätzlich optionale Felder **„Personenstunden (freiwillig)“** (>0 … ≤1000) und **„Personen vor Ort (freiwillig)“** (1 … 20), Hinweis „Aus diesen Zahlen lernt die Aufwandsschätzung. Leer lassen geht auch.“, Knopf „Erledigt melden“); Textfeld „Was ist passiert?“ + „Zugang gescheitert“ (Pflichttext). → `POST /api/v1/objekte/{id}/rueckmeldung`. Meldungen „Als erledigt gemeldet.“ / „Zugang gescheitert gemeldet.“

**K8 Erkundung** (nur wenn `akte.erkundung` vorhanden). Kopf-Pille (bernstein offen „fehlt“, blau in_terminierung „Termin in Klärung“, blau terminiert „Termin steht“, grün „erkundet“, neutral „nicht nötig“). Inhalt je Ergebnis:
* `erfasst`: Definitionsliste Leitungsweg, Geschosse, Wohneinheiten, Zugang („Keller ja/nein/–, Treppenhaus …, Wohnungen …“), Eigentümer, Aufwand („6 h (System: 11 h, Faustformel)“), ggf. Notiz; Fußzeile „Erfasst am <Datum> von <Person> (vor Ort|im Büro).“
* `offen` mit Büro-Notiz: Warnbox „Vorgemerkter Befund“ + Notiz.
* `kein_zugang`: Warnbox „Kein Zugang am <Datum>“ + „„<Grund>“ Den neuen Termin klärt die Anrufliste.“ bzw. „Ohne Grund gemeldet. …“.
* `nicht_noetig`: „Ohne Erkundung freigegeben am <Datum> von <Person>. Aufwand X h.“
* sonst: bei `terminiert` „Die Erkundung fehlt noch; der Termin steht. Der Erkunder trägt das Ergebnis vor Ort ein.“, sonst „Die Erkundung fehlt noch. Gibt ein Erkunder das Ergebnis am Telefon durch, erfassen Sie es hier.“
* Knöpfe (nur mit `erkundung_aktiv`): **„Im Büro erfassen“** bzw. bei erfasst **„Im Büro ändern“** → S6; **„Befund nachtragen“** (nur Ergebnis offen und Status nicht erkundet/nicht_noetig) → S7; **„Ohne Erkundung freigeben“** (Ergebnis ≠ erfasst und Status ≠ nicht_noetig) → S8; **„Erkundung doch nötig“** (Status nicht_noetig; sofort, ohne Rückfrage).

**K9 Aufwand**: große Zahl „<X h> Personenstunden“, Quellen-Pille („Erkundung“, „aus N ähnlichen Objekten“, „Faustformel“, „vorläufig, Erkundung fehlt“), Erklärsatz (erkundung: „Vor Ort bei der Erkundung eingetragen.“; erfahrung: „Median ähnlicher Objekte aus der freigegebenen Erfahrungstabelle.“ + „ Tabelle N.“; faustformel: „Aus Leitungsweg und Wohneinheiten gerechnet; die Erfahrung hat für diese Art Objekt noch zu wenige Vergleiche.“; vorläufig: „Grob nach Wohneinheiten geschätzt. Nach der Erkundung wird der Wert genauer.“), ggf. „Beim Einsatz am <Datum> gemeldet: X h mit N Person(en).“

**K10 Dokumente**: Wenn `dokumente.info_blatt` und eine bestätigte Buchung: „Info-Blatt (PDF)“ + „Kalenderdatei (ICS)“; sonst Text „Info-Blatt und Kalenderdatei gibt es, sobald ein Termin bestätigt ist.“ Zusätzlich „Aushang (PDF)“ (nur bestätigte **Installations**-Buchung und `dokumente.aushang`; `GET /api/v1/buchungen/{id}/aushang`; Fehler: `pdf_unavailable` „PDFs gehen auf diesem Server noch nicht.“, `pdf_timeout` „Das PDF hat zu lange gedauert. …“, 404 „Der Termin ist nicht mehr bestätigt. Bitte die Akte neu laden.“).

**K11 Verlauf** (S10): aufklappbar („Aufklappen“/„Zuklappen“), Titel „Verlauf (N)“ nach dem Laden, lädt erst beim Öffnen; „Verlauf wird geladen …“; Fehler „Der Verlauf konnte nicht geladen werden.“ + „Noch einmal“.

**Allgemeine Mutationsregeln der Akte:** jede Aktion sendet `Idempotency-Key` (UUID, pro Aktion+Eingabe gemerkt) und `expected_version` (Objekt- bzw. Erkundungs-/Buchungsversion). Nach Erfolg wird die Akte neu geladen. Fehlertexte: Netzwerk „Keine Verbindung zum Server. Es ist nichts geschehen; bitte noch einmal versuchen.“; 403 „Das darf nur die Verwaltung.“; veraltet „Das Objekt hat sich inzwischen geändert. Bitte schließen und neu öffnen.“; Feldfehler werden aneinandergehängt; sonst „Das hat nicht geklappt. Bitte gleich noch einmal versuchen.“ 401 → Login.

---

### S5 – Dialog „Termin umbuchen“

* Öffnet aus K4 oder Listenzeile. Modal, mobil unten angedockt.
* Kopf: „Termin umbuchen“, „<Adresse>, <PLZ> <Ort> · N WE“, „Aktuell: <Datum, Zeit | Mehrtages-Zeitraum> · <Erkunder/Trupp> [· X h]“, Knopf „Schließen“ (auch Esc).
* Lädt freie Slots: `GET /api/v1/kalender/slots?buchung_id&von&bis` mit `von = max(min(heute, Termin), Termin−45 Tage)`, `bis = von + 91 Tage`. Antwort `{buchung:{id,status,version,slot_id}, items:[slot]}`.
* Slot-Knopf: Datum/Zeit (bzw. „<Tage>, ab HH:MM Uhr“), Person/Trupp, „X von Y WE frei“ bzw. „X von Y h frei“ + „N Tage“, Rang-Begründung, Tooltip „Rang N“; aktueller Slot deaktiviert mit Pille „Aktueller Termin“.
* Leer: „In diesem Zeitraum ist kein Trupp-Tag frei, der N WE aufnehmen kann.“; Laden „Freie Termine werden geladen …“.
* Fuß: „Bitte einen Termin wählen.“ / „Der Trupp-Tag wird sofort umgebucht.“, Knopf „Umbuchen“ („Wird umgebucht …“), deaktiviert ohne Wahl oder bei aktuellem Slot.
* `POST /api/v1/kalender/umbuchen {buchung_id, slot_id, expected_version}`; Erfolg → „Der Termin wurde umgebucht.“
* Fehler (Titel „Umbuchen nicht möglich“): `invalid_transition` → „Dieser Vorgang ist abgeschlossen (<abgelehnt|storniert|Kontakt ungültig|erledigt|Zugang gescheitert>) und nimmt keinen Termin mehr an. …“; `stale_object` → „Diese Buchung hat sich inzwischen geändert. …“; `slot_unavailable` → „Der gewählte Termin ist nicht mehr frei — der Trupp-Tag hat nicht genug Kapazität oder ist inzwischen exklusiv belegt. …“; `booking_rejected` → „Diese Buchung lässt sich nicht verschieben. …“; 403 → „Umbuchen ist für dieses Konto nicht freigegeben.“ Idempotency-Key wird bei Netz-/Serverfehler für den Retry behalten.
* Protokoll-Spur: `buchung_umgebucht` (details `slot_alt`, `slot_id`, `termin`, `termin_alt`, ggf. `klaerfaelle_erledigt`). Der Eigentümer erhält laut Assistent-Texten eine Mail mit der neuen Zeit (Mail selbst nicht im Archiv belegt).

---

### S6 – „Erkundung im Büro erfassen“ (PUT /objekte/{id}/erkundung)

**Felder** (Startwerte aus bestehendem Ergebnis):

| Feld | UI | Typ | Default | Validierung (Server, gespiegelt im Mock) | Fehlertext |
|------|----|-----|---------|------------------------------------------|-----------|
| `leitungsweg` | Select „Leitungsweg“, erste Option „Bitte wählen“ | Enum | bisheriger Wert oder leer | Pflicht, ∈ {schacht, leerrohr, treppenhaus, wohnungssteiger, fassade, sonstiges} | „Bitte den Leitungsweg wählen.“ |
| `eigentuemer_art` | Select „Eigentümer“ | Enum | bisher oder `unbekannt` | ∈ {privat, weg, hausverwaltung, unternehmen, unbekannt} | – |
| `geschosse` | Text „Geschosse“, inputmode numeric | Ganzzahl | bisher oder leer | 1 … 60 | „Bitte die Zahl der Geschosse angeben (1 bis 60).“ |
| `we_bestaetigt` | Text „Wohneinheiten“, numeric | Ganzzahl | bisher bestätigte WE, sonst WE des Objekts | 0 … 999 | „Bitte die Zahl der Wohneinheiten angeben (0 bis 999).“ |
| `aufwand_personenstunden` | Text „Aufwand in Personenstunden“, inputmode decimal, Komma erlaubt | Dezimal | bisher (mit Komma) oder leer | > 0 und ≤ 1000, **Pflicht** | „Bitte die Personenstunden angeben: mehr als 0 und höchstens 1000, z. B. 6,5.“ |
| `zugang_keller`, `zugang_treppenhaus`, `zugang_wohnung` | Fieldset „Zugang“: „Keller zugänglich“, „Treppenhaus zugänglich“, „Wohnungen zugänglich“ | bool | bisher oder false | – | – |
| `notiz` | Textarea „Notiz (freiwillig)“, 3 Zeilen | Text | bisher | max. 2000 Zeichen (maxLength) | – |

Leere Zahlenfelder werden als `NaN` gesendet (→ Feldfehler vom Server). Knöpfe „Erkundung speichern“ („Speichert …“) / „Abbrechen“. Request: `PUT /api/v1/objekte/{id}/erkundung?projekt_id=alle` mit Headern `Idempotency-Key`, Body `{expected_version, leitungsweg, geschosse, we_bestaetigt, zugang_keller, zugang_treppenhaus, zugang_wohnung, eigentuemer_art, aufwand_personenstunden, notiz}`. Antwort `{erkundung:{…}}` (Feldliste 3.7). Erfolg: Status → `erkundet`, Meldung „Die Erkundung ist gespeichert. Der Aufwand rechnet ab jetzt mit diesem Wert.“ Fehler: 403 „Ohne Erkundung freigeben darf nur ein Admin.“ (Text passt nicht zur Aktion, F13), `funktion_aus` „Die Erkundung ist ausgeschaltet; erfassen geht erst, wenn sie eingeschaltet ist.“, veraltet „Die Erkundung wurde inzwischen geändert. Bitte die Seite neu laden …“, 400/422 „Bitte die markierten Felder prüfen.“ + Feldtexte unter den Feldern (`role=alert`, `aria-invalid`).

**Wie der Aufwand berechnet wird** (Server; Einstellungen `GET/PUT /api/v1/aufwand/einstellungen`, Archivwerte = Standard v1):
* `sockel_stunden` = 2, `je_we_stunden` = 1, `ohne_erkundung_je_we_stunden` = 2,5, `mindest_vergleichsobjekte` = 5, `faktoren` = {schacht 1, leerrohr 1, treppenhaus 2,5, wohnungssteiger 3, fassade 3, sonstiges 2,5}.
* **vorläufig** (keine Erkundung): `sockel + ohne_erkundung_je_we × WE` → 2 + 2,5 × WE (Liste: 2 WE → 7 h, 4 WE → 12 h, 5 WE → 14,5 h, 10 WE → 27 h).
* **Faustformel** (nach Erkundung, wenn keine Erfahrung greift): `sockel + je_we × WE_bestätigt × faktor(leitungsweg)` → z. B. 9 WE Schacht = 11 h. **Verifiziert an allen 91 `erkundung_erfasst`-Protokolleinträgen (91/91).** Geschosse fließen nicht ein.
* **Erfahrung**: Median vergleichbarer Objekte aus einer **freigegebenen Erfahrungstabelle** (Zellen nach Leitungsweg × WE-Klasse × Geschoss-Klasse; Median, p25, p75, Anzahl), nur wenn ≥ `mindest_vergleichsobjekte`. `GET /api/v1/aufwand/tabellen` lieferte `items: []` → nie aktiv.
* **Erkundung**: der vom Erkunder/Büro eingetragene Wert gewinnt immer; die Systemschätzung wird als `aufwand_vorschlag` + `aufwand_vorschlag_quelle` daneben gespeichert und angezeigt („6 h (System: 11 h, Faustformel)“).
* Tatsächliche Stunden aus der Installations-Rückmeldung (`tatsaechliche_personenstunden`, `personen_vor_ort`) werden in der Akte gezeigt und sollen die Erfahrungstabelle speisen.
* Archiv-Befund: eingetragener Wert / Faustformel-Vorschlag Median **0,55** (Spanne 0,20–1,0); eingetragener Wert / vorläufige Schätzung Median **0,28**. 88 von 91 Erfassungen weichen vom Vorschlag ab.

### S7 – „Befund nachtragen“

* Select „Nachtrag“: „Befund vormerken“ (immer), „Kein Zugang“ und „Niemand angetroffen“ (nur wenn eine **bestätigte Erkundungsbuchung mit Beginn ≤ jetzt** existiert).
* Bei „vormerken“: Textarea „Bisheriger Befund“ (max. 2000, Pflicht) → Body `{expected_version, nachtrag:"vormerken", notiz}`; Ergebnis bleibt `offen`, Notiz erscheint als „Vorgemerkter Befund“; Meldung „Befund vorgemerkt.“
* Bei „kein_zugang“/„niemand_angetroffen“: Satz „Der Termin am <Datum> wird storniert. Die Anrufliste erhält einen Klärfall.“ → Body `{expected_version, nachtrag, buchung_id, buchung_version}`; Ergebnis `kein_zugang`, Erkundungsstatus `offen`, Buchung storniert, Klärfall `erkundung_kein_zugang`; Meldung „Der Termin ist storniert und steht zur Klärung auf der Anrufliste.“
* Knöpfe „Nachtrag speichern“ / „Abbrechen“. Endpoint wie S6.

### S8 – „Ohne Erkundung freigeben“ / „Erkundung doch nötig“

* Text: „Das Objekt geht ohne Erkundung in die Installation. Dafür braucht es eine Schätzung des Aufwands. Das darf nur ein Admin.“ Feld „Aufwand in Personenstunden“ (decimal, > 0 … ≤ 1000). Knopf „Ohne Erkundung freigeben“ („Gibt frei …“) → `PUT …/erkundung {expected_version, erkundung_status:"nicht_noetig", aufwand_personenstunden}`. Meldung „Das Objekt ist ohne Erkundung freigegeben.“ Knopf ist für alle sichtbar, Server lehnt Nicht-Admins ab (F12).
* „Erkundung doch nötig“: sofort `PUT …/erkundung {expected_version, erkundung_status:"offen"}`; Meldung „Die Erkundung ist wieder offen. War das Objekt noch nie angefragt, nimmt es der nächste Terminplan der Erkundung; sonst geht ein neuer Vorschlag hier am Objekt.“ Setzt Ergebnisfelder zurück.

### S9 – Einzelfall-Aktionen „An dieses Objekt“

Alle Aktionen nutzen die **Vorschau** `GET /api/v1/objekte/{id}/terminvorschlag[?adresse=<neu>|?nicht_wahrgenommen=1]` → Felder `moeglich, code, satz, version, art (erkundung|installation), empfaenger, termin_text, alter_vorschlag, alter_vorschlag_id, termin_slot_id, vorschau_stand, hinweise[], klaerfaelle[], bestaetigung, erinnerungen, naechste_erinnerung, nach_dem_aufheben, termin_nicht_wahrgenommen, ersetzter_termin_id`.

Vorschau-Darstellung (wenn `moeglich`): Tabelle „Empfänger“, „Terminart“, „Vorgeschlagener Termin“, „Bisheriger Vorschlag“ („keiner“ oder „<Text>; wird storniert, sein Link gilt nicht mehr“), „Mails: 1“; Warnboxen je `hinweise[]`; bei `bestaetigung` Checkbox „<bestaetigung> Ja, trotzdem senden.“ (Pflicht zum Senden). Wenn nicht möglich: Warnbox mit `satz`.

1. **Neuer Terminvorschlag** → Vorschau laden; „Vorschlag senden“ → `POST /api/v1/objekte/{id}/terminvorschlag {expected_version, empfaenger, klaerfaelle:[ids], bestaetigt, vorschau_stand, alter_vorschlag_id, termin_slot_id}`. Erfolg: „Der Vorschlag ist eingereiht: genau eine Mail an <empfaenger>. Sie geht mit dem Versand raus.“ Bei `bestaetigung_noetig` oder `stale_object` wird die Vorschau automatisch neu geladen und die Checkbox zurückgesetzt; Sonderfall „Der Termin ist inzwischen vergeben …“.
2. **Termin nicht wahrgenommen** → Vorschau mit `nicht_wahrgenommen=1`; Text „Der Termin am <Datum> gilt dann als nicht wahrgenommen und wird storniert. Dazu geht keine eigene Absage hinaus. Der Eigentümer bekommt die normale Anfrage mit einem neuen Termin.“; „Neuen Vorschlag senden“ → wie 1 plus `nicht_wahrgenommen:true, ersetzter_termin_id`. Erfolg: „Der Termin ist als nicht wahrgenommen vermerkt. Der neue Vorschlag ist eingereiht: genau eine Mail an <empfaenger>.“
3. **Mail-Adresse ändern** → Text „Bisher: <alt>.“ / „Bisher ist keine Mail-Adresse hinterlegt.“; Feld „Neue Mail-Adresse“ (type email, keine Client-Prüfung); Checkbox „Danach genau einen neuen Terminvorschlag senden“ (Default an; fehlt bei Sperre). Zweistufig: 1. Knopf „Vorschau zeigen“ (Vorschau mit `?adresse=`), 2. Knopf „Ändern und neu senden“ (wenn möglich) bzw. „Nur die Adresse ändern“; ohne Checkbox direkt „Adresse ändern“. Ändert man die Adresse nach der Vorschau, verfällt die Vorschau. → `POST /api/v1/objekte/{id}/mail-adresse {expected_version, adresse}` → danach ggf. `POST …/terminvorschlag` mit neuer Version. Meldungen: „Die Mail-Adresse ist jetzt <neu> (vorher <alt>).“ + „Erinnerungen an die alte Adresse gehen jetzt dorthin.“ bzw. bei `mail_unterwegs` „Die wartende Anfrage geht an die neue Adresse; eine zweite gibt es nicht.“ bzw. „Der Vorschlag ist eingereiht: genau eine Mail an <empfänger>.“ bzw. Warnung „Der Vorschlag ging nicht hinaus: <Grund>“. Protokoll `kontakt_adresse_geaendert` (vorher `alte_adresse` → nachher `neue_adresse`).
4. **Keine Mails mehr** (Sperre setzen) → Erklärtext: ab dem Klick keine Mail mehr (keine Erinnerung, kein Terminplan); fällige Erinnerung beendet die Leiter ohne Mail; offene Vorschläge pausieren (Termin bleibt, Link sagt „zurzeit nicht buchbar“); nach Aufheben gelten sie wieder, sonst Aufgabe unter „Gesperrte Objekte“; bestätigter Termin bleibt; was schon im Versand liegt (Bestätigung, Absage, fertiger Sammelmail-Entwurf) geht noch hinaus; nächster Import hebt die Sperre nicht auf. Feld **„Grund“** (Textarea, 2 Zeilen, max. 500, Pflicht; Hinweis „Alle Mitarbeiter sehen den Grund am Objekt. Schreiben Sie möglichst keine Namen hinein.“). → `POST /api/v1/objekte/{id}/sperre-setzen {expected_version, grund}` → `{version, vorschlaege_pausiert, termin_bleibt, mails_im_versand}`. Meldung zusammengesetzt: „Dieses Objekt bekommt keine Mails mehr.“ [+ „Pausiert: N offener Vorschlag; …“] [+ „Der bestätigte Termin bleibt; absagen geht im Kalender.“] [+ „Schon im Versand und nicht mehr aufzuhalten: N Mail(s).“]. Ergebnis: `kontakt_sperre = von_hand`, Lage `von_hand_gestoppt`.
5. **Sperre aufheben** (nur Verwaltung) → lädt Vorschau, zeigt „Dieses Objekt bekommt danach wieder Mails. <nach_dem_aufheben>“; → `POST /api/v1/objekte/{id}/sperre-aufheben {expected_version}` → `{id, version, kontakt_sperre_aufgehoben}`; „Die Sperre ist aufgehoben.“

### S10 – Kommunikationsverlauf

Quelle `GET /api/v1/objekte/{id}/messages` → `{inbound[], outbox[], protokoll[]}`; zusammengeführt und **chronologisch aufsteigend** sortiert (Tie-Break ID). Protokolleinträge der Arten `outbox_dispatch` und `inbound_*` werden ausgeblendet (Dubletten).
* Titel „Kommunikationsverlauf“, leer: „Noch keine Kommunikation zu diesem Objekt.“
* Spalten: Richtung („Ausgehend“, „Eingehend“, „Intern geschrieben“ bei Klassifikation `intern`, „Aktion“ für Protokoll) · Zeitpunkt · Betreff.
* Ausgehend: Betreff = Mailart-Label (3.8), Sonderfälle „Einzelmail (freigegeben)“, „Antwort auf Kundenmail (freigegeben)“; Unterzeile Versandzustand (3.8). Zustände `draft_unknown`, `delivery_unknown`, `failed` → Zeile rosa hinterlegt.
* Eingehend: Betreff der Mail, Unterzeile „von <Absender>“.
* Aktion: Protokoll-Kurztext + Details, Unterzeile Person/Akteur.

### S11 – Gesperrte Objekte (Kontaktsperren), im Screen „Korrekturliste“

* Titel „Gesperrte Objekte“, rechts „1 Objekt bekommt keine Mail“ / „N Objekte bekommen keine Mail“.
* Erklärung: „Gesperrt hat der Import nach den Freigabe-Spalten des Netzbetreibers. Der Grund steht so da, wie ihn die Liste schreibt. Entwurf und Versand lassen diese Objekte aus.“
* **Pausierte Vorschläge** (Region): „N offene Vorschläge pausieren in diesem Projekt|in allen Projekten. Die Kapazität bleibt reserviert, und der Link sagt „zurzeit nicht buchbar“. Mit dem Aufheben der Sperren: <Server-Satz>“. Aufgabenliste: „N Vorschläge warten auf Ihre Entscheidung, nach <frist_tage=14> Tagen Pause, kurz vor dem Termin oder weil sie nicht wieder gelten können; …“ je Eintrag Adresse, Termin, Satz; Knöpfe „Wieder gelten lassen“ (`POST /kontaktsperren/pausiert/fortsetzen {buchung_id}` → „Der Vorschlag für <Adresse> gilt wieder. Es geht keine Mail hinaus, und seine Erinnerungen bleiben beendet.“), „Freigeben“ und „Kapazität aller freigeben“ (Bestätigung „Kapazität freigeben?“: „… wird storniert und der Termin frei. Der Link gilt danach nicht mehr, und die Erinnerungen enden. Fällt die Sperre, lässt er sich zurückholen, solange der Termin noch frei ist. Es geht keine Mail hinaus.“ → `POST /kontaktsperren/pausiert/freigeben {projekt_id|"alle", buchung_id | aufgaben_stand}` → `{freigegeben}`; Konflikt → „Die Aufgaben haben sich geändert. Bitte prüfen Sie die neue Rückfrage.“).
* **Stornierte Vorschläge**: „N Vorschläge hat eine Kontaktsperre storniert, die nicht mehr steht. Zurückgeholt gelten sie wieder mit Termin und Link. <Erinnerungs-Satz>“ bzw. „Kein Vorschlag, den eine Kontaktsperre storniert hat, lässt sich zurückholen.“; „Storniert bleiben N: <Grund> (n); …“; Knopf „Vorschläge zurückholen“ → Bestätigung „Stornierte Vorschläge zurückholen?“ → `POST /kontaktsperren/vorschlaege/zurueckholen {expected_version:1, projekt_id}` → „N Vorschläge zurückgeholt. … M bleiben storniert; diese Termine bucht ein Mensch, etwa im Klärfall.“ Erinnerungs-Satz: „Bei <diesem Vorschlag|N dieser Vorschläge> ist die nächste Erinnerung schon fällig und geht gleich hinaus, sonst sofort keine Mail.“ / „Sofort geht keine Mail hinaus.“ / „… läuft die Terminplan-Leiter weiter …“ / „… kommt keine Erinnerung mehr.“
* **Filter-Chips** nach Sperrgrund („Alle“ + je Grund mit Zähler) + neutraler Zähler „Gestattung prüfen: N“ (Tooltip „Anschreiben erlaubt, vorher die Gestattung prüfen“).
* **Gruppentabelle**: Projekt · Sperrgrund (+ Pille „aus Zeilenfarbe“) · Objekte · Aktion „Alle mit diesem Grund aufheben“ bzw. „Alle aus der Zeilenfarbe aufheben“ → `POST /api/v1/projekte/{id}/sperren-aufheben {expected_version:1, kontakt_sperre, aus_farbe?}` → `{aufgehoben}`; Meldung „N Sperren „<Grund>“[ aus der Zeilenfarbe] in <Projekt> aufgehoben.“
* **Objekttabelle**: Objekt (Adresse, „<Projekt> · <Blatt>“) · Sperre und Grund (Pille Grund, „aus Zeilenfarbe“, Hinweis-Pille, Grundtext z. B. „ne4_abnahme: Ja“, „Farbe Orange: ausgekundet“) · „Sperre aufheben“ (`POST /objekte/{id}/sperre-aufheben`).
* Bestätigungsdialoge mit Wirkungssatz: Zeilenfarbe: „Die Sperre kam aus der Zeilenfarbe in der Liste. Bleibt die Farbe gleich, sperrt der nächste Import nicht wieder; färbt die Liste <die Zeile|eine Zeile> neu ein, sperrt er wieder.“; Hand: „Ein Mitarbeiter hatte sie von Hand gestoppt.“; Liste: „Der Netzbetreiber hatte „<Grund>“ vermerkt.“ + Pausiert-Satz aus `GET /kontaktsperren/pausiert?objekt_id|projekt_id&kontakt_sperre&aus_farbe`.
* Nicht-Verwalter: Knöpfe deaktiviert mit Tooltip „Ändern dürfen hier nur Admins. Sie können alles einsehen; zum Ändern wenden Sie sich an einen Admin.“
* Server liefert max. 500 Objekte (`gekuerzt`): „Gezeigt werden die ersten N von M. Filtern Sie nach Sperrgrund oder wählen Sie ein Projekt.“; leer „Kein Objekt ist gesperrt.“; Laden „Die Sperren werden geladen …“.

### S12 – Kontaktsperrliste (Sammelsperre je Kontaktname)

* Block „Kontaktsperrliste“ mit Select „Kontakt wählen“ (Werte aus `GET /api/v1/kontakt-sperrliste` → `{items:[Kontaktname]}`; Archiv: 1 Eintrag).
* Gewählter Kontakt: Vorschau „N Objekte im Bestand betroffen.“ (`GET /kontakt-sperrliste?kontakt=&aufheben=true|false` → `{objekte}`), Knopf „Kontakt von der Sperrliste entfernen“ bzw. (Anlage-Variante) „Kontakt für alle Projekte und künftigen Importe sperren“ → `POST /kontakt-sperrliste {expected_version:1, kontakt, erwartet:<Vorschauzahl>, aufheben}` → `{satz}`. Fehler → Vorschau neu („Vorschau neu laden“).
* Wirkung (lt. Assistent-Texten): Sperre gilt für alle Projekte und künftige Importe, offene Vorschläge pausieren, Link sagt „zurzeit nicht buchbar“. Anlage erfolgt im Archiv nur über den Assistenten (Freigabe-Karte, verfällt nach 24 h).

### S13 – Suchpalette (Strg/⌘ + K)

* Titel „Objekt suchen“, Platzhalter „Adresse, Name, Telefon oder OXG-ID“, Esc-Hinweis; Pfeiltasten/Enter.
* Eingabe-Normalisierung: sieht die Eingabe wie eine Telefonnummer aus (nur Ziffern/Leer/()/.-, ≥ 4 Ziffern), werden alle Nicht-Ziffern außer „+“ entfernt; sonst Kleinbuchstaben. Mindestens 2 Zeichen („Mindestens zwei Zeichen: Straße, Name, Mail, Telefonnummer oder OXG-ID.“).
* `GET /api/v1/objekte?limit=8&q=<norm>&projekt_id=…` → `items[{id, address{street,postal_code,city}, contact{display_name}, status, we_count}]`.
* Leer: „Kein Objekt gefunden. Prüfen Sie die Schreibweise oder suchen Sie nach der Telefonnummer.“; Fehler: „Die Suche hat nicht geklappt. …“; „Suche läuft …“.

---

## 3. Datenmodell und Enums

### 3.1 Objekt (Liste `GET /api/v1/objekte`, Detail `GET /api/v1/objekte/{id}`)
Liste: `id, address{street, postal_code, city}, we_count, contact{display_name, channel(email|telefon)}, status, version, updated_at, appointment_window (im Archiv immer null), projekt_id, eigentuemer_art, lage{…}, kontakt_sperre?`. Cursor-Paging über `next_cursor` (Base64 „<updated_at>|<id>“).
Detail zusätzlich: `contact.phone, extern_id (OXG-ID), extern_felder{…} (alle Spalten der Quelle, Strings), import{id, snapshot_ref "<Datei> · <Blatt>", status}, quelle_blatt, kontakt_hinweis (gestattung_pruefen|null), kontakt_sperre, kontakt_sperre_grund, review{required, reason ("open_review")}, zusatzkontakte[{rolle (vertreter|eigentuemer|frueherer_kontakt), name, firma, email, telefon}], object{…Kopie der Listenform}`.
Häufige `extern_felder` (Auszug): units, polygon, permission, contract_type, oxg_object_id, permission_homes, buildout_decision, homes_delta, homes_planned, ne3b_site_visit, ne3b_inspection, ne4_site_visit, ne4_inspection, ne4_begehung, ne4_abnahme, ne3b_begehung, ne3b_abnahme, permission_status, permission_vorhanden, permission_vertragsdatum, fehlende_we, pdp_polygon_id, installationsdatum, install_kw, gebaut, ak_ausgefuehrt, ak_abgerechnet, datum_auskundung, termination_date, reklamation.

### 3.2 Objekt-/Vorgangsstatus `status` (Installationsvorgang)
`neu` „Neu“ · `in_terminierung` „In Terminierung“ · `erinnerung_1` „Erinnerung 1“ · `erinnerung_2` „Erinnerung 2“ · `terminiert` „Terminiert“ · `eskaliert` „Eskaliert“ · `kontakt_ungueltig` „Kontakt ungültig“ · `abgelehnt` „Abgelehnt“ · `storniert` „Storniert“ · `zugang_gescheitert` „Zugang gescheitert“ · `erledigt` „Erledigt“.
Abgeschlossen (kein Umbuchen): abgelehnt, kontakt_ungueltig, erledigt, zugang_gescheitert. Archiv: 9 152 × neu, 3 × kontakt_ungueltig, 1 × eskaliert, 1 × abgelehnt.

### 3.3 Lage (`lage`)
`{code, text, warum?, seit (ISO), durch (Klartext-Akteur), von (kunde|system|mensch)}`. Vollständige Liste in Abschnitt 3.9/2-Zustände unten.

### 3.4 Erkundungsstatus (`erkundung.status`, Stand-Zeile, Listen-Pille, Karten-Pille)
| Wert | Stand-Label | Listen-Pille | Karten-Pille |
|------|------------|--------------|--------------|
| `offen` | offen | Erkundung offen | fehlt |
| `in_terminierung` | angefragt, Antwort offen | Erkundung angefragt | Termin in Klärung |
| `terminiert` | Termin bestätigt | Erkundung terminiert | Termin steht |
| `erkundet` | erkundet | Erkundet | erkundet |
| `nicht_noetig` | nicht nötig | Ohne Erkundung | nicht nötig |
Ergebnis (`erkundung.ergebnis`): `offen`, `erfasst`, `kein_zugang`, `nicht_noetig`. Erfasst über: `tageslink` („vor Ort“), `cockpit` („im Büro“).

### 3.5 Installationsstand (Stand-Zeile) und Herkunft
Installation: `offen` „offen“, `freigegeben` „freigegeben, noch nicht angefragt“, `in_terminierung` „angefragt, Antwort offen“, `terminiert` „Termin bestätigt“, `bereits_bearbeitet` „schon bearbeitet“, `erledigt`, `abgelehnt`, `storniert`, `eskaliert` „im Klärfall“, `kontakt_ungueltig` „Kontakt ungültig“.
Herkunft (`quelle.art`): `liste_spalte`/`liste_farbe` „laut Liste“, `erfassung` „vor Ort erfasst“, `buchung` „aus der Buchung“, `freigabe` „freigegeben“, `klick` „per Klick“, `import` „aus dem Import“, `unbekannt` „Herkunft unbekannt“.

### 3.6 Kontakt-Enums
Kontaktsperre `kontakt_sperre`: `kickoff_ausstehend` „Baukickoff ausstehend“, `nur_objektbetreuer` „Nur über den Objektbetreuer“, `nur_ueber_cm` „Nur über das Customer Management“, `investorenbestand` „Investorenbestand“, `storniert` „Storniert“, `kein_ausbau` „Kein Ausbau geplant“, `bereits_bearbeitet` „Laut Liste schon bearbeitet“, `von_hand` „Von Hand gestoppt“, `unbekannt` „Unklare Freigabe“. Pille: „Gesperrt: <Label>“. Archiv: bereits_bearbeitet 1 174, von_hand 374, investorenbestand 167, kein_ausbau 28, unbekannt 17, kickoff_ausstehend 8, storniert 1 (gesamt 1 769).
Hinweis `kontakt_hinweis`: `gestattung_pruefen` „Vorher prüfen, ob die Gestattung vorliegt“ / Pille „Gestattung prüfen“ (Archiv: 0).
Eigentümerart `eigentuemer_art`: `privat` „Privat“, `weg` **„Eigentümergemeinschaft“ (Kopf/Liste) bzw. „WEG“ (Erkundungsformular)**, `hausverwaltung` „Hausverwaltung“, `unternehmen` „Unternehmen“, `unbekannt` „Unbekannt“. Archiv: privat 4 405, unbekannt 3 520, unternehmen 1 184, weg 44, hausverwaltung 4.
Kanal `contact.channel`: `email` (7 961), `telefon` (1 196).

### 3.7 Akte (`GET /api/v1/objekte/{id}/akte`)
`objekt{id, adresse{strasse, plz, ort, stadtteil}, we_count, status, eigentuemer_art, projekt{name}, kontakt{name, kanal, adresse(=E-Mail), telefon}, kontakt_sperre, kontakt_sperre_grund, kontakt_hinweis, lage, extern_id, wunschfenster{von,bis}|null, version}`,
`buchungen[{id, art(erkundung|installation), status(proposed|confirmed|cancelled|rejected), version, beginn, ende, tage[], trupp|trupp_tag, slot_id, link_gueltig_bis, minuten, aufwand_abweichung}]`,
`eskalation{id, grund, status, version, erlaubte_aktionen[], erstellt_am}|null`,
`rueckmeldungen[{id, am, ergebnis(erledigt|zugang_gescheitert), begruendung, von}]`,
`erkundung{status, ergebnis, leitungsweg, geschosse, we_bestaetigt, zugang_keller, zugang_treppenhaus, zugang_wohnung, eigentuemer_art, aufwand_personenstunden, aufwand_vorschlag, aufwand_vorschlag_quelle, notiz, kein_zugang_grund, erfasst_ueber, erfasst_von, erfasst_am, version}|null`,
`aufwand{personenstunden, quelle(erkundung|erfahrung|faustformel|vorlaeufig), vergleichsobjekte, tabelle_nummer, tatsaechlich{personenstunden, personen_vor_ort, am}}`,
`dokumente{info_blatt, aushang}`,
`sammelversand{buendel[{id, art, stufe(anfrage|erinnerung_1|erinnerung_2|…|null), faellig_am, abschluss(versandt|ein_objekt|kein_offenes_objekt|notbremse), objekte[{id, adresse, offen}]}], mails[{id, operation, state, erstellt_am, objekte[{id, adresse}]}]}`,
`stand{erkundung{stand, seit, quelle{art,text}}, installation{…}, sperre{grund, text, quelle}}`.
Leitungsweg: `schacht` „Schacht“, `leerrohr` „Leerrohr“, `treppenhaus` „Treppenhaus“, `wohnungssteiger` „Wohnungssteiger“, `fassade` „Fassade“, `sonstiges` „Sonstiges“.

### 3.8 Mailarten und Versandzustände (Outbox)
Mailart (`operation`): `anfrage`/`erstanschreiben` „Erstanschreiben“, `erinnerung_1`, `erinnerung_2`, `bestaetigung` „Terminbestätigung“, `ersatz` „Ersatzvorschlag“, `storno` „Stornierung“, `erkundung_anfrage` „Erkundung: Anfrage“, `erkundung_erinnerung_1/2`, `erkundung_bestaetigung`, `erkundung_storno`, `erkundung_ersatz` „Erkundung: Ersatzvorschlag“, `erkundung_zweite_runde` „Erkundung: zweite Einladung“, `einzelmail`, `kundenmail_antwort`. Archiv: erkundung_anfrage 899, erinnerung_1 604, bestaetigung 422, erinnerung_2 378, einzelmail 14, storno 4, kundenmail_antwort 1 – **keine einzige Installationsmail**.
Versandzustand (`state`): `pending` „Wartet auf Versand“, `draft_created` „Entwurf angelegt“, `draft_unknown` „Entwurf unklar — vor jedem erneuten Senden abgleichen“, `send_submitted`/`sent` „Gesendet“, `delivery_unknown` „Zustellung unklar — Rückmeldung abwarten, nicht blind wiederholen“, `failed` „Versand fehlgeschlagen“, `reconciled` „Abgeglichen“, `superseded` „Nicht gesendet — überholt“. `sammel` = Anzahl Objekte in der Sammelmail (0 = Einzelmail; bis 21 im Archiv).
Eingang (`klassifikation`): `reply`, `auto_reply`, `bounce`, `quarantined`, `calendar_reply`, `intern`.
Erinnerungsleiter (aus Sammelmail-Beispiel desktop_30): Anfrage Tag 0, Erinnerung 1 nach 2 Tagen, Erinnerung 2 nach weiteren 2 Tagen (09:2x Uhr), Buchungslink 30 Tage gültig (`link_gueltig_bis` ≈ Anfrage + 30 Tage).

### 3.9 Lage-Codes (vollständig) – Bedeutung, Entstehung, Archiv-Häufigkeit

| Code | Text (`lage.text`) | `warum` (Vorlage) | `von` / typische `durch` | n |
|------|-------------------|-------------------|--------------------------|---|
| `noch_nicht_angeschrieben` | Noch nicht angeschrieben | – | system / „Import der Liste“ | 2 800 |
| `unter_erstkontakt` | **Noch nicht angeschrieben** | „Das Objekt hat N WE; „Erstkontakt ab WE“ steht auf M.“ | system / „Import der Liste“ | 3 196 |
| `gesperrt_laut_liste` | Gesperrt laut Liste | Sperrgrund-Label (z. B. „Laut Liste schon bearbeitet“, „Investorenbestand“, „Kein Ausbau geplant“, „Unklare Freigabe“, „Baukickoff ausstehend“, „Storniert“) | system / „Import der Liste“ | 1 249 |
| `vom_system_pausiert` | Vom System pausiert | „Laut Liste schon bearbeitet“ oder „Farbe <Farbe>: <Bedeutung> in der Liste <Datei>, Blatt <Blatt>“ (auch „Farbe Türkis (#…): nicht in TLIs Legende …“) | system / Bot, „Cockpit“, „Import von <Mitarbeiter>“, „Import der Liste“ | 146 |
| `von_hand_gestoppt` | Keine Mails: von Hand gestoppt [, Vorschlag pausiert] | eingegebener Sperrgrund | mensch / „Cockpit“, Mitarbeiter | 374 |
| `erkundung_wartet` | Erkundungsanfrage wartet auf den Versand | „Die erste Mail ist noch nicht hinausgegangen.“ | system / „System“ | 2 |
| `erkundung_angefragt` | Erkundung angefragt, Antwort offen | – | system / Mitarbeiter, „System“, Bot | 167 |
| `erkundung_mail_zurueck` | Erkundungsmail kam nicht an | „Die Adresse kam als unzustellbar zurück. An dieselbe geht kein neuer Vorschlag; die Vorschau am Objekt sagt, was geht.“ | system / „Mailserver“, Mitarbeiter | 45 |
| `erkundung_antwort` | Antwort zur Erkundung, wartet auf Bearbeitung | – | kunde / „Eigentümer per Mail“, Mitarbeiter | 37 |
| `erkundung_ohne_vorschlag` | Erkundung angefragt, kein offener Vorschlag | „Der Vorschlag ist nicht mehr offen. Der Terminplan schreibt dieses Objekt nicht neu an; ein neuer Terminvorschlag geht am Objekt.“ | system / Bot, Mitarbeiter, „Eigentümer per Mail“ | 9 |
| `erkundung_termin` | Erkundungstermin bestätigt | „Termin am TT.MM.JJJJ HH:MM“ | kunde / „Eigentümer über den Link“ (191), „Eigentümer per Mail“ (2) | 193 |
| `erkundung_kein_zugang` | Kein Zugang bei der Erkundung | „Die Erkundung ist wieder offen; der Klärfall nennt den Grund.“ | mensch / „Cockpit“ | 8 |
| `wartet_auf_installation` | Wartet auf die Installation | „Die Erkundung ist eingetragen.“ | system / „Import von <Mitarbeiter>“ (734), „System“, „Cockpit“ | 926 |
| `wartet_auf_klaerung` | Wartet auf Klärung | Klärfallgrund, z. B. „Antwort eingegangen – bitte lesen“ | system / „Eigentümer per Mail“ | 1 |
| `kontakt_ungueltig` | Kontakt ungültig | „Die Mail kam nicht an, oder die Adresse wurde als ungültig markiert.“ | system / „Mailserver“ | 3 |
| `abgelehnt` | Abgelehnt | – | mensch / Mitarbeiter | 1 |
| `vorschlag_pausiert`, `vorschlag_nicht_fortsetzbar` | (nur im Frontend bekannt, bernstein) | – | – | 0 |

Kennzahlen je Code aus `objekte_details` (Objekte mit ausgehender Mail / mit Eingang / mit Bounce): erkundung_termin 193/23/0; erkundung_angefragt 167/5/0; erkundung_mail_zurueck 45/45/45; erkundung_antwort 37/37/5; vom_system_pausiert 87/39/4; von_hand_gestoppt 5/5/0; gesperrt_laut_liste 3/0/0; unter_erstkontakt und noch_nicht_angeschrieben 0/0/0. Alle `unter_erstkontakt` haben WE < 2, alle `noch_nicht_angeschrieben` WE ≥ 2.

### 3.10 Protokoll-Ereignisse am Objekt (Archiv-Häufigkeit; Basis für Verlauf und Zustandsmaschine)
`m365_rueckschreiben` 7 985 (Status in Excel-Zelle geschrieben, mit Datei/Blatt/Zelle/Spalte „Erkundung (Assistent)“), `erkundung_laut_liste` 3 281 (offen→erkundet), `kontakt_sperre_aufgehoben` 1 256, `erkundung_laut_liste_zurueck` 1 230 (erkundet→offen), `listenabgleich` 1 023, `erkundung_angefragt` 881 (offen→in_terminierung; details buchung_id, slot_id, trupp_tag „erkunder-<id>-<Datum>“, link_gueltig_bis, runde, wegeplanung, alte_vorschlaege, erneuert), `kontakt_sperre_gesetzt` 699 (frei→von_hand|bereits_bearbeitet; links_entwertet, vorschlaege_pausiert/storniert, buchungen_pausiert/storniert, termin_bestaetigt), `buchung_bestaetigt` 380, `erkundung_terminiert` 380 (in_terminierung→terminiert; Akteur kunde/graph/operator), `extern_feld_gesetzt` 124, `liste_treffer_beauftragt/eingetragen` 124, `anrufliste_kein_mailkontakt` 107, `klaerfall_freigegeben` 96, `erkundung_vorschlag_zurueckgeholt` 94, `erkundung_erfasst` 91 (terminiert→erkundet; erkunder via Tageslink), `klaerfaelle_nachgezogen` 49, `buchung_umgebucht` 44, `agent_freigabe_freigegeben` 21, `proposal_reject` 11, `erkundung_kein_zugang` 10 (terminiert→offen), `buchung_storniert` 10, `erkundung_storniert` 10, `tag_ausfall_vorgemerkt` 9 (proposed→ersatz_ausstehend), `tour_rueckruf` 8, `kontakt_adresse_geaendert` 6, `klaerfall_abgelehnt` 4, `ersatzvorschlag_nicht_angelegt` 2, `sammelantwort_eingegangen` 1, `leiter_gestoppt` 1, `objekt_abgelehnt` 1 (neu→abgelehnt).
Akteure: `operator`, `kunde`, `system`, `graph` (Mailserver/Kalenderantwort), `agent`, `betrieb`, `erkunder`.

---

## 2b. Lebenszyklus / Zustandsmaschine

### Ebenen
Ein Objekt hat vier unabhängige Zustandsdimensionen; die **Lage** ist eine serverseitige Ableitung daraus (Priorität unten):
1. **Erkundung** (`erkundung.status`): offen → in_terminierung → terminiert → erkundet | nicht_noetig.
2. **Installation** (Vorgangsstatus `status` + Stand): offen → freigegeben → in_terminierung/erinnerung_1/erinnerung_2 → terminiert → erledigt | zugang_gescheitert; Seitenausgänge eskaliert, abgelehnt, storniert, kontakt_ungueltig, bereits_bearbeitet.
3. **Kontaktsperre**: frei ↔ {von_hand, bereits_bearbeitet (Liste/Zeilenfarbe), investorenbestand, kein_ausbau, kickoff_ausstehend, storniert, unbekannt, nur_objektbetreuer, nur_ueber_cm} + Sammelsperre über Kontaktsperrliste.
4. **Klärfall** (Eskalation offen/resolved).
Zusätzlich je Buchung: proposed → confirmed | cancelled | rejected; pausiert (bei Sperre) ↔ wieder gültig; storniert (Kapazität freigegeben).

### Erkundung – Übergänge und Auslöser
| Von | Nach | Auslöser | Protokoll / Lage |
|-----|------|----------|------------------|
| (Import) | offen | Import neuer Zeile | Lage `noch_nicht_angeschrieben` (WE ≥ Erstkontakt ab WE) bzw. `unter_erstkontakt` |
| offen | erkundet | Liste meldet Begehung (Spalten NE4 Site Visit/AK ausgeführt/… oder Zeilenfarbe Orange/Gelb/Grün/Rot) | `erkundung_laut_liste` → Lage `wartet_auf_installation` (oder `gesperrt_laut_liste`/`vom_system_pausiert`, wenn zugleich gesperrt) |
| erkundet | offen | Liste nimmt Begehung zurück / Spaltenregel zurückgenommen | `erkundung_laut_liste_zurueck`, `listenabgleich` |
| offen | in_terminierung | Terminplan-Freigabe oder Dauerlauf (morgens, Werktage, max. 150/Tag, 21 Tage Horizont), „Neuer Terminvorschlag“ am Objekt | `erkundung_angefragt` → Mail `erkundung_anfrage` (Status pending → Lage `erkundung_wartet`, danach `erkundung_angefragt`) |
| in_terminierung | in_terminierung | Erinnerung 1/2 (je +2 Tage), Ersatzvorschlag, zweite Runde, Vorschlag erneuert | Mails `erkundung_erinnerung_1/2`, `erkundung_ersatz`, `erkundung_zweite_runde` |
| in_terminierung | (Lage) `erkundung_mail_zurueck` | Bounce der Anfrage | Eingang `bounce`; neuer Vorschlag an dieselbe Adresse gesperrt; Klärfall „Mail kam zurück – Adresse am Telefon klären“ |
| in_terminierung | (Lage) `erkundung_antwort` | Antwortmail des Eigentümers, noch nicht verarbeitet | Eingang `reply`; Klärfall (KI-Vorschlag) |
| in_terminierung | (Lage) `erkundung_ohne_vorschlag` | Vorschlag nicht mehr offen (Eigentümer wünscht Rückruf über Link `tour_rueckruf`, Link abgelaufen, Vorschlag storniert) | Terminplan schreibt **nicht** neu an |
| in_terminierung | terminiert | Eigentümer bucht über Link / Zusage per Mail (KI oder Mensch bestätigt Slot) / Kalenderantwort | `buchung_bestaetigt` + `erkundung_terminiert` → Mail `erkundung_bestaetigung` → Lage `erkundung_termin` |
| terminiert | terminiert | Umbuchen (Eigentümer über Link oder Büro) | `buchung_umgebucht` |
| terminiert/in_terminierung | offen | Storno (Eigentümer/Betrieb), Tag fällt aus | `erkundung_storniert`, `buchung_storniert`, `tag_ausfall_vorgemerkt` → Klärfall „Termin fällt aus – bitte umbuchen“ |
| terminiert | erkundet | Erkunder trägt über **Tageslink** ein, oder Büro „Im Büro erfassen“ | `erkundung_erfasst` → Lage `wartet_auf_installation` |
| terminiert | offen (Ergebnis kein_zugang) | Erkunder meldet „Kein Zugang“/„Niemand angetroffen“ (Tageslink oder „Befund nachtragen“) | `erkundung_kein_zugang`; Buchung storniert; Klärfall `erkundung_kein_zugang` → Anrufliste; Lage `erkundung_kein_zugang` |
| terminiert (vorbei) | in_terminierung | „Termin nicht wahrgenommen“ | alter Termin storniert ohne Absage, neue Anfrage |
| beliebig (≠ erfasst) | nicht_noetig | Admin „Ohne Erkundung freigeben“ (+ Aufwand) oder Projekt-Freigabe „ohne Erkundung“ | Lage `wartet_auf_installation` |
| nicht_noetig | offen | „Erkundung doch nötig“ | – |

### Kontaktsperre – Übergänge
* frei → `von_hand`: „Keine Mails mehr“ (Grund Pflicht) oder Assistent-Freigabe; offene Vorschläge pausiert (Link „zurzeit nicht buchbar“), Leiter endet, bestätigter Termin bleibt. Lage `von_hand_gestoppt`.
* frei → Listengrund: Import/Listenabgleich liest Freigabe-Spalten des Netzbetreibers (`ne4_abnahme: Ja`, „NE4 Inspection: <Datum>“, Investorenbestand, kein Ausbau …) oder Zeilenfarbe (Legende). Hatte das Objekt schon einen laufenden Vorgang → Lage `vom_system_pausiert`; sonst `gesperrt_laut_liste`. (Ableitung aus Daten; Server-Regel nicht einsehbar.)
* Sperre → frei: „Sperre aufheben“ (Objekt), „Alle mit diesem Grund aufheben“ (Projekt), Listenabgleich/Spaltenantwort („Design“/„Sperrt nicht“), Kontakt von der Sperrliste entfernen. Pausierte Vorschläge gelten wieder, wenn der Tag noch buchbar ist; sonst Aufgabe (14-Tage-Frist) → „Wieder gelten lassen“ / „Freigeben“ (Kapazität). Von Sperre stornierte Vorschläge → „Vorschläge zurückholen“.
* Der nächste Import hebt **eine Handsperre nie** auf; eine Farbsperre wird erneut gesetzt, wenn die Liste die Zeile neu einfärbt.

### Installation – Übergänge (soweit im Archiv belegt; Installationsmails gab es noch nicht)
offen → (Projekt „Installation freigeben“, nur Verwaltung; ganz / Straßen / Objekt-IDs / ohne Erkundung) freigegeben → (Terminplan Installation, Erstkontakt ab WE, WE-Kapazität Trupp-Tag min 6/max 12) in_terminierung → erinnerung_1 → erinnerung_2 → terminiert (Zusage) → Rückmeldung `erledigt` | `zugang_gescheitert`. Jederzeit: eskaliert (Klärfall), abgelehnt (Klärfall „Vorgang ablehnen“ mit Begründung, `POST /objekte/{id}/decision`), kontakt_ungueltig (Bounce/Klärfall „Kontakt als ungültig markieren“), storniert.

### Ableitungsreihenfolge der Lage (Rekonstruktion, zur Verifikation im Neubau)
1. Status `abgelehnt` → `abgelehnt`; `kontakt_ungueltig` → `kontakt_ungueltig`; `eskaliert` → `wartet_auf_klaerung`.
2. Sperre `von_hand` → `von_hand_gestoppt`; Listen-/Farbsperre → `vom_system_pausiert` (wenn Vorgang lief) sonst `gesperrt_laut_liste`.
3. Erkundung erkundet/nicht_noetig → `wartet_auf_installation` (Installationslagen für spätere Phasen nicht im Archiv).
4. Ergebnis kein_zugang → `erkundung_kein_zugang`.
5. Bestätigte Erkundungsbuchung → `erkundung_termin`.
6. Letzte Anfrage gebounct → `erkundung_mail_zurueck`; unverarbeitete Antwort → `erkundung_antwort`.
7. Anfrage noch im Versand → `erkundung_wartet`; offener Vorschlag → `erkundung_angefragt`; in_terminierung ohne offenen Vorschlag → `erkundung_ohne_vorschlag`.
8. WE < „Erstkontakt ab WE“ → `unter_erstkontakt`; sonst `noch_nicht_angeschrieben`.

### Pro Lage: was die Objektansicht zeigt und anbietet

Gemeinsam für alle: K1 Kopf, K2 Stand, K4 Termine, K5 („Neuer Terminvorschlag“ – deaktiviert bei Sperre –, „Mail-Adresse ändern“, „Keine Mails mehr“ bzw. „Sperre aufheben“), K9 Aufwand, K10 Dokumente, K11 Verlauf. Unterschiede:

| Screenshot | Lage | Im Archiv dargestellt? | Besonderheiten in der Akte | Angebotene Aktionen (zusätzlich) und Wirkung |
|---|---|---|---|---|
| desktop_26 | `erkundung_termin` | nein (Panel „gibt es nicht“) | Termine: Erkundung „Bestätigt“ mit Erkunder; Erkundungskarte „Termin steht“; Aufwand vorläufig | „Umbuchen“, „Kalenderdatei (ICS)“, „Info-Blatt (PDF)“, „Aushänge des Tages (PDF)“; ab Terminbeginn „Termin nicht wahrgenommen“ (storniert, neue Anfrage), „Befund nachtragen“ (vormerken / Kein Zugang / Niemand angetroffen), „Im Büro erfassen“, „Ohne Erkundung freigeben“ |
| desktop_27 | `wartet_auf_installation` | **ja** | Stand „Erkundung: erkundet · vor Ort erfasst …“, „Installation: offen · aus dem Import, Noch kein Termin, nicht freigegeben“; Erkundungskarte mit Ergebnisliste; Aufwand „Erkundung“; im Beispiel zusätzlich noch offener Klärfall „Mögliche Zusage – bitte lesen“ mit Installations-Slots | „Im Büro ändern“ (Korrektur des Ergebnisses), Klärfall-Aktionen; weitere Erkundungsknöpfe entfallen |
| desktop_28 | `erkundung_kein_zugang` | **ja** | Klärfall „Kein Zugang bei der Erkundung – neuen Termin klären“ mit Erkunder-Slots; Termin „Abgesagt“; Erkundungskarte Warnbox „Kein Zugang am …“ + Grundzitat + „Den neuen Termin klärt die Anrufliste.“ | Klärfall: Slot wählen → „Termin bestätigen“ (neue Erkundungsbuchung), „Vorgang ablehnen“, „Freigeben“/„Weitere Optionen“; „Im Büro erfassen“, „Ohne Erkundung freigeben“; „Neuer Terminvorschlag“ |
| desktop_29 | `vom_system_pausiert` | nein | Kopf: Pille bernstein, rosa „Kontakt gesperrt“, Warnbox Sperrgrund; Telefon/Mail ohne Links; Stand-Zeile „Sperre: …“; pausierter Vorschlag „Vorgeschlagen“ | „Neuer Terminvorschlag“ deaktiviert; „Sperre aufheben“ (nur Verwaltung, sonst Hinweis); Aufheben lässt pausierte Vorschläge wieder gelten |
| desktop_30 | `erkundung_ohne_vorschlag` | **ja** | Kopf-Lage „… kein offener Vorschlag …“; Klärfall (KI-Vorschlag „Eskalation freigeben“, „Die Antwort sagt zweierlei.“, Angehängte Antwort); Sammelmail-Karte „3 Sammelmails … Alle Mails der Leiter sind verschickt.“; Erkundung „fehlt“, Kein-Zugang-Box | „Neuer Terminvorschlag“ ist der vorgesehene Weg (Terminplan schreibt nicht neu an); Klärfall-Aktionen; „Im Büro erfassen“, „Ohne Erkundung freigeben“ |
| desktop_31 | `erkundung_angefragt` | nein | Termine: Erkundung „Vorgeschlagen“, „Buchungslink gültig bis …“; Erkundungskarte „Termin in Klärung“; ggf. Sammelmail „Nächste Mail: Erkundung: Erinnerung 1, fällig …“ | „Umbuchen“ des Vorschlags; „Neuer Terminvorschlag“ (storniert alten Vorschlag, alter Link ungültig, genau 1 Mail); „Befund nachtragen“ (nur vormerken); „Im Büro erfassen“; „Ohne Erkundung freigeben“ |
| desktop_32 | `erkundung_wartet` | nein | wie angefragt; Verlauf zeigt Mail „Wartet auf Versand“ | „Mail-Adresse ändern“ → Meldung „Die wartende Anfrage geht an die neue Adresse; eine zweite gibt es nicht.“ (`mail_unterwegs`) |
| desktop_33 | `erkundung_antwort` | nein | Klärfall mit KI-Vorschlag + Antworttext des Kunden | Vorschlag übernehmen/verwerfen, Termin bestätigen, Eskalation freigeben/ablehnen/zurückstellen, Vorgang ablehnen |
| desktop_34 | `gesperrt_laut_liste` | nein | Kopf: graue Lage-Pille, „Kontakt gesperrt“-Warnbox „Laut Liste schon bearbeitet — ne4_abnahme: Ja“; kein Termin | nur „Mail-Adresse ändern“ (ohne Vorschlags-Checkbox), „Sperre aufheben“ (Verwaltung); Erkundungsknöpfe je nach Status |
| desktop_35 | `erkundung_mail_zurueck` | nein | Klärfall „Mail kam zurück – Adresse am Telefon klären“; Verlauf mit Eingang „bounce“ | „Mail-Adresse ändern“ + „Danach genau einen neuen Terminvorschlag senden“ (Hauptweg); „Neuer Terminvorschlag“ an alte Adresse nicht möglich (Vorschau-Satz) |
| desktop_36 | `von_hand_gestoppt` | nein | violette Lage-Pille; Sperre „Von Hand gestoppt — <Grund>“ (häufigster Grund im Archiv: Zugang über Wohnungsgesellschaft/Schlüssel) | „Sperre aufheben“ (Verwaltung) |
| desktop_37 | `abgelehnt` | nein | Status-Pille „Abgelehnt“; kein Umbuchen | „Neuer Terminvorschlag“ (Server entscheidet, ob möglich), „Mail-Adresse ändern“, „Keine Mails mehr“ |
| desktop_38 | `unter_erstkontakt` | nein | Lage-Text **identisch** „Noch nicht angeschrieben“, Unterschied nur im `warum` („Das Objekt hat 1 WE; „Erstkontakt ab WE“ steht auf 2.“); Aufwand vorläufig | „Neuer Terminvorschlag“ (manuell trotz Schwelle möglich, sofern Server zulässt), „Ohne Erkundung freigeben“, „Im Büro erfassen“ |
| desktop_39 | `kontakt_ungueltig` | **ja** | Stand „Erkundung: angefragt, Antwort offen · … (Mail kam nicht an)“, „Installation: Kontakt ungültig · per Klick …“; Klärfall „Termin fällt aus – bitte umbuchen“ nur mit „Termin wählen“; Termin „Vorgeschlagen“ 24.12., „Buchungslink gültig bis 18.12.“ | „Mail-Adresse ändern“, „Neuer Terminvorschlag“, „Befund nachtragen“, „Im Büro erfassen“, „Ohne Erkundung freigeben“; **kein** Umbuchen (abgeschlossener Status) |
| desktop_40 | `noch_nicht_angeschrieben` | nein | Termine leer („Noch kein Termin. Der nächste Terminlauf schlägt einen vor …“); Erkundung „fehlt“ | „Neuer Terminvorschlag“ (Erstkontakt von Hand), „Im Büro erfassen“, „Ohne Erkundung freigeben“, „Keine Mails mehr“ |
| desktop_41 | `wartet_auf_klaerung` | **ja** | Klärfall „Antwort eingegangen – bitte lesen“, KI „Die Antwort sagt zu, aber es steht kein Termin zum Bestätigen bereit.“; Termin Erkundung „Bestätigt“ (vorbei); Erkundung „Termin steht“; Stand „Termin vorbei, noch nicht erfasst“ | Klärfall-Aktionen; „Umbuchen“, ICS/Info-Blatt/Aushänge; „Termin nicht wahrgenommen“; „Befund nachtragen“ (inkl. Kein Zugang/Niemand angetroffen); „Im Büro erfassen“; „Ohne Erkundung freigeben“ |

---

## 4. Endpunkte (dieser Bereich)

Alle Requests: Cookie-Session + CSRF; Mutationen mit `Content-Type: application/json`, `Idempotency-Key: <uuid>` und `expected_version`. Fehlerformat `{error:{code, message, correlation_id, field_errors:[{field, message}]}}`. HTTP-Mapping: 401/403 → abgemeldet, 403 `forbidden_role` → keine Berechtigung, 404 → nicht gefunden, 409 `stale_object|stale_rule|stale_template|plan_veraltet|proposal_mismatch|invalid_transition` → veraltet (sonst Konflikt), 422 `requires_manual_decision`, 400/422 → ungültige Eingabe. Antwortheader `X-Sitzung-Ablauf` verlängert die Sitzungsanzeige. Projektfilter wird als `projekt_id=<id|alle>` angehängt.

| Methode | Pfad | Zweck | Request | Response |
|---|---|---|---|---|
| GET | `/api/v1/zusagen` | Objekte-Liste/Zusagen gruppiert | `projekt_id, q, plz*, stadtteil*, trupp*, status*, stand, gruppe, offset, limit` | `{stand, zaehler{gesamt, offen, keine_reaktion, zugesagt, eskaliert, abgesagt, erledigt}, filter{plz[], stadtteile[], trupps[]}, gruppen[{schluessel, titel, anzahl, objekte[{id, adresse, plz, ort, stadtteil, wohneinheiten, status, version, termin_von, termin_bis, gruppe, buchung_id, buchung_status, buchung_version, termin_beginnt, trupp_tag, hat_geantwortet, letzte_antwort, absage_nachfass_am?, ansprechpartner, email?, telefon?, eigentuemer_art, kontakt_sperre?, kontakt_sperre_grund?, kontakt_hinweis?, lage, terminart?, erkundung_status, erkundungstermin?, aufwand{personenstunden, quelle}}]}]}`; Fehler `zusagen_veraltet` |
| GET | `/api/v1/objekte` | Objektliste (Cursor) / Suche | `limit (8 bei Suche), q, cursor, projekt_id` | `{items[Objekt-Liste], next_cursor}` |
| GET | `/api/v1/objekte/{id}` | Objekt-Detail inkl. Kontaktlage, Zusatzkontakte, Quellspalten | – | Objekt-Detail (3.1) |
| GET | `/api/v1/objekte/{id}/akte` | Akte für Objektansicht | `projekt_id` (oder `alle`) | Akte (3.7) |
| GET | `/api/v1/objekte/{id}/messages` | Verlauf | – | `{inbound[{id, received_at, subject, from_label, klassifikation, sammel}], outbox[{id, created_at, operation, state, attempt_count, sammel}], protokoll[{id, zeit, art, akteur, person_id, person, objekt_id, objekt, vorher, nachher, details{}}]}` |
| GET | `/api/v1/objekte/{id}/termin.ics` | Kalenderdatei | `buchung_id?, projekt_id` | `text/calendar`, Dateiname aus `Content-Disposition` |
| GET | `/api/v1/objekte/{id}/terminvorschlag` | Vorschau Einzelvorschlag | `adresse?` / `nicht_wahrgenommen=1?` | siehe S9 |
| POST | `/api/v1/objekte/{id}/terminvorschlag` | genau einen Vorschlag einreihen | `{expected_version, empfaenger, klaerfaelle[], bestaetigt, vorschau_stand, alter_vorschlag_id, termin_slot_id, nicht_wahrgenommen?, ersetzter_termin_id?}` | `{empfaenger, …}`; Fehler `bestaetigung_noetig`, `stale_object`, `mail_unterwegs` |
| POST | `/api/v1/objekte/{id}/mail-adresse` | E-Mail ändern | `{expected_version, adresse}` | `{version}` |
| POST | `/api/v1/objekte/{id}/sperre-setzen` | „Keine Mails mehr“ | `{expected_version, grund}` | `{version, vorschlaege_pausiert, termin_bleibt, mails_im_versand}` |
| POST | `/api/v1/objekte/{id}/sperre-aufheben` | Sperre aufheben (Verwaltung) | `{expected_version}` | `{id, version, kontakt_sperre_aufgehoben}` |
| PUT | `/api/v1/objekte/{id}/erkundung?projekt_id=alle` | Erkundung erfassen / nachtragen / nicht nötig / wieder nötig | S6 / `{nachtrag, notiz}` / `{nachtrag, buchung_id, buchung_version}` / `{erkundung_status:"nicht_noetig", aufwand_personenstunden}` / `{erkundung_status:"offen"}` (+ `expected_version`) | `{erkundung{…}}`; Fehler `validation_failed`, `funktion_aus`, `stale_object`, 403 |
| POST | `/api/v1/objekte/{id}/rueckmeldung` | Einsatz erledigt / Zugang gescheitert | `{ergebnis, expected_version, begruendung?, tatsaechliche_personenstunden?, personen_vor_ort?}` | – |
| POST | `/api/v1/objekte/{id}/decision` | Entscheidung am Vorgang (z. B. ablehnen) | `{action, reason, expected_version}` | – |
| GET | `/api/v1/eskalationen?objekt_id=` | Klärfall zur Akte | – | Vorgang + Slots (Klärfall-Spec) |
| POST | `/api/v1/eskalationen/{id}/resolve` | Klärfall lösen | `{action(approve|reject|snooze|zuordnen|mit_interner_mail), expected_version, slot_id?, objekt_ids?, nachricht_id?, reason?, tage?}` | – |
| POST | `/api/v1/eskalationen/{id}/vorschlag` | KI-Vorschlag übernehmen/verwerfen | `{decision(accept|reject), vorschlag_id, expected_version}` | – |
| GET | `/api/v1/nachrichten/{id}/text` | Mailtext im Klärfall | – | Text |
| GET | `/api/v1/kalender/slots` | freie Slots zum Umbuchen | `buchung_id, von, bis` | `{buchung{id,status,version,slot_id}, items[slot{id, beginnt, endet, trupp_tag, person_name?, we_frei, we_kapazitaet, minuten?, rang, rang_begruendung}]}` |
| POST | `/api/v1/kalender/umbuchen` | Buchung umbuchen | `{buchung_id, slot_id, expected_version}` | –; Fehler `invalid_transition`, `stale_object`, `slot_unavailable`, `booking_rejected` |
| GET | `/api/v1/kalender/export` | „Termine als CSV“ | `von, bis, q, plz*, stadtteil*, trupp*, format=csv` (optional `art=erkundung`, wird hier **nicht** gesetzt) | CSV `Datum;Von;Bis;Trupp;Welle;Status;Adresse;PLZ;Ort;Stadtteil;Wohneinheiten;Objektstatus;Buchung;Projekt;Erkunder;Terminart;Stand` |
| GET | `/api/v1/kalender?von&bis` | Tag laden für Umbuchen aus Liste | s. Kalender-Spec | – |
| GET | `/api/v1/buchungen/{id}/info-blatt` | Info-Blatt PDF | – | PDF |
| GET | `/api/v1/buchungen/{id}/aushang` | Aushang PDF | – | PDF; Fehler `pdf_unavailable`, `pdf_timeout` |
| GET | `/api/v1/aushaenge` | Aushänge eines Tages | `von, bis` | PDF + Header `X-Aushaenge-Fehlend` |
| GET | `/api/v1/kontaktsperren` | Gesperrte Objekte | `projekt_id?, kontakt_sperre?` | `{gesamt, gekuerzt, zaehler{grund:n}, hinweise{gestattung_pruefen:n}, gruppen[{projekt_id, projekt_name, kontakt_sperre, aus_farbe, anzahl}], items[{id, version, street, postal_code, city, projekt_id, projekt_name, kontakt_sperre, kontakt_sperre_grund, kontakt_hinweis, quelle_blatt, aus_farbe, lage}]}` (max. 500 Items) |
| GET | `/api/v1/kontaktsperren/vorschlaege` | stornierte, zurückholbare Vorschläge | `projekt_id` | `{projekt_id, objekte, zurueckholbar, nach_art{}, ausgelassen[{grund, satz, anzahl}], ausgelassen_gesamt, erinnerung_faellig, erinnerung_laeuft, erinnerung_zu_ende}` |
| POST | `/api/v1/kontaktsperren/vorschlaege/zurueckholen` | zurückholen | `{expected_version, projekt_id|"alle"}` | wie GET (anzahl …) |
| GET | `/api/v1/kontaktsperren/pausiert` | pausierte Vorschläge/Aufgaben | `objekt_id? projekt_id? kontakt_sperre? aus_farbe?` | `{projekt_id, pausiert, objekte, nach_art{}, aufgaben, aufgaben_stand, aufgaben_objekte, frist_tage, aeltester_am, aufgaben_liste[{buchung_id, adresse, termin, satz, kann_wieder_gelten}], fortsetzung{zurueck, nicht_zurueck, gruende[], erinnerungen_laufen, erinnerungen_faellig, erinnerungen_nicht, erkundung_zurueck, groesse_angepasst, satz}}` |
| POST | `/api/v1/kontaktsperren/pausiert/freigeben` | Kapazität freigeben (stornieren) | `{expected_version:1, projekt_id, buchung_id | aufgaben_stand}` | `{freigegeben}` |
| POST | `/api/v1/kontaktsperren/pausiert/fortsetzen` | pausierten Vorschlag wieder gelten lassen | `{expected_version:1, buchung_id}` | – |
| POST | `/api/v1/projekte/{id}/sperren-aufheben` | Sperren eines Grundes im Projekt aufheben | `{expected_version, kontakt_sperre, aus_farbe?}` | `{projekt_id, kontakt_sperre, aufgehoben}` |
| GET | `/api/v1/kontakt-sperrliste` | gesperrte Kontaktnamen | `kontakt?, aufheben?` | `{items[name]}` bzw. `{objekte}` |
| POST | `/api/v1/kontakt-sperrliste` | Kontakt sperren / entsperren | `{expected_version:1, kontakt, erwartet, aufheben}` | `{satz}` |
| GET/PUT | `/api/v1/aufwand/einstellungen` | Aufwandsparameter | PUT `{expected_version, faktoren, sockel_stunden, je_we_stunden, ohne_erkundung_je_we_stunden, mindest_vergleichsobjekte}` | `{faktoren, sockel_stunden, je_we_stunden, ohne_erkundung_je_we_stunden, mindest_vergleichsobjekte, version, quelle}` |
| GET | `/api/v1/aufwand/tabellen` | Erfahrungstabellen | – | `{items[]}` |

**Zählung:** 34 Endpunkt-Varianten (Methode+Pfad) in diesem Bereich, davon 15 unter `/api/v1/objekte*`.

---

## 5. Schwächen / Fehler (mit Belegen)

**F1 – Liste/Zusagen ist installationszentriert, Erkundung unsichtbar in Status-Chips.** `api_v1_zusagen.json`: 1 254 von 1 258 Objekten unter „Keine Antwort/Keine Reaktion“, darunter 133 × `erkundung_termin` (bestätigte Erkundungen!), 131 × angefragt, 280 × wartet_auf_installation, 263 × unter_erstkontakt. „Zugesagt 0“ trotz 193 bestätigter Erkundungstermine im Gesamtbestand. Die Spalte TERMIN zeigt nur `termin_beginnt` (Installation) → „–“, obwohl in Zeile 2 ein Erkundungstermin steht (desktop_03, sechste Zeile <Straße 6>: „TERMIN –“, darunter „Erkundung Mo 07.12., 17:30“).

**F2 – „Termine als CSV“ liefert eine leere Datei.** Die Liste ruft `/api/v1/kalender/export` ohne `art=erkundung`; Archiv: Export ohne `art` = nur Kopfzeile (1 Zeile), mit `art=erkundung` 575 Datensätze für denselben Monat.

**F3 – Zwei Lage-Codes, gleicher Text.** `unter_erstkontakt` (3 196, alle 1 WE, werden nie angeschrieben) und `noch_nicht_angeschrieben` (2 800) zeigen beide „Noch nicht angeschrieben“. Unterschied nur im Tooltip. Disponenten können „wartet auf ersten Lauf“ nicht von „wird nie angeschrieben“ unterscheiden; 1-WE-Objekte zählen zudem als „Erkundung offen“ und bekommen eine vorläufige Aufwandsschätzung.

**F4 – Erkundungs-Slots als „0 WE frei“ beschriftet.** desktop_28/30: alle 50 Slots „… · 0 WE frei“. Die Slotkarte nutzt WE-Kapazität, wenn `minuten` fehlt; Erkundungs-Slots haben keine WE-Kapazität. Wirkt wie „ausgebucht“, ist aber frei.

**F5 – Deep-Links scheitern am Projektkontext.** 12 von 16 Status-Screenshots (26, 29, 31–38, 40) zeigen „Dieses Objekt gibt es nicht oder es gehört zu einem anderen Projekt.“ Die Akte wird nur im aktuellen Projekt gesucht; erst „In allen Projekten suchen“ hilft. Links aus Mails/Chat/Klärfällen anderer Projekte führen so ins Leere.

**F6 – Doppelte Slot-Zeilen ohne Unterscheidung.** desktop_27: jeder Tag erscheint zweimal („Di 08.12. · 09:00–18:00 Uhr · 12 WE frei“ ×2) – zwei Trupps, aber Trupp-Name fehlt in der Zeile; Auswahl ist Glückssache.

**F7 – Widersprüche in derselben Akte.**
* desktop_41: Klärfall-Kopf „seit 26.11.2026“, Eskalationskarte „seit 19.11.2026“. KI sagt „kein Termin zum Bestätigen bereit“, obwohl ein bestätigter Termin existiert (Kundenmail nennt falschen Monat 01.02. statt 01.12. – keine Plausibilitätswarnung).
* desktop_39: Vorschlag am 24.12. 17:00 (Heiligabend), Buchungslink gültig nur bis 18.12. – Link verfällt vor dem Termin. Stand „Erkundung: angefragt, Antwort offen“ neben Lage „Kontakt ungültig“.
* desktop_30: Lage „Erkundung angefragt, kein offener Vorschlag … durch Eigentümer per Mail“, Stand-Zeile „Kein Zugang bei der Erkundung“.
* desktop_27/41: Karte „Dokumente“ sagt „Info-Blatt und Kalenderdatei gibt es, sobald ein Termin bestätigt ist.“, während die Termine-Karte darüber für den bestätigten Termin ICS/Info-Blatt anbietet.
* desktop_27: „Wartet auf die Installation“, aber ein Klärfall „Mögliche Zusage“ von 19.11. mit **Installations**-Slots ist noch offen (Installation „nicht freigegeben“) – Bestätigen wäre möglich, obwohl nicht freigegeben.

**F8 – Drei Namen für denselben Erkundungsstatus.** `in_terminierung` = „angefragt, Antwort offen“ (Stand) = „Erkundung angefragt“ (Liste) = „Termin in Klärung“ (Karte); `offen` = „offen“ / „Erkundung offen“ / „fehlt“. Ebenso Gruppen: Chip „Offen“/„Keine Antwort“/„Klärfall“ vs. Server-Titel „Vorgeschlagen, wartet“/„Keine Reaktion“/„Eskaliert“. Eigentümerart `weg` = „Eigentümergemeinschaft“ vs. „WEG“.

**F9 – Kontaktnamen mit „null “.** 494 Objekte haben `display_name` wie „null <Firma>“ (desktop_27/41 „Kontakt null …“); Zusatzkontakte mit `name:"null"`. Import verkettet fehlende Vornamen als Text „null“ – landet auch in Mail-Anrede `{{kontaktname}}`.

**F10 – Phasen-Pille im Kopf rät.** Ohne Buchung zeigt der Kopf immer „Installation“ (Default), obwohl das Objekt in der Erkundungsphase ist; mit mehreren Buchungen zählt nur die erste.

**F11 – Erkundungs-Chips filtern nur geladene Zeilen.** Bei 1 254 Objekten in der Gruppe und 6 geladenen sieht man „X von 6 geladenen …“; serverseitiger Filter fehlt. Der Chip schreibt den Hash `?erkundung=` nicht zurück → nicht teilbar.

**F12 – Rechte erst nach dem Klick.** „Ohne Erkundung freigeben“ wird allen gezeigt, nur Admins dürfen (Text sagt es, Server lehnt ab). „Erkundung doch nötig“ verwirft das Ergebnis ohne Rückfrage.

**F13 – Falsche Fehlermeldung.** Jeder 403 in der Erkundungskarte (auch beim Erfassen/Nachtragen) lautet „Ohne Erkundung freigeben darf nur ein Admin.“

**F14 – Aufwandsformeln stark überhöht und Vorschlag nicht im Formular.** Erfasste Werte liegen im Median bei 55 % der Faustformel und 28 % der vorläufigen Schätzung (91 Erfassungen); 88/91 weichen ab. Geschosse werden erfasst, fließen aber nicht ein. Im Büro-Formular wird der Systemvorschlag nicht angezeigt, das Aufwandsfeld ist Pflicht ohne Vorbelegung. Die Erfahrungstabelle ist nie freigegeben worden (`items: []`). Doppelte Aufwandsanzeige (Erkundungskarte + Aufwandskarte) mit unterschiedlichen Erklärsätzen für dieselbe Quelle („Median …“ vs. „Typischer Wert …“).

**F15 – Ungenutzte Daten.** `zusatzkontakte` (5 405 Vertreter, 822 Eigentümer, 5 frühere Kontakte) und `extern_felder` (Netzbetreiber-Spalten) werden vom Client gemappt, aber **nirgends angezeigt**. Die Akte zeigt nur OXG-ID. `review.required` (4 × `open_review`) erscheint nicht in der Akte.

**F16 – Manuelle Outlook-Pflege.** Nach Slot-Bestätigung: „Bitte in Outlook eintragen.“ + „Details kopieren“ – kein automatischer Kalendereintrag; Fehlerquelle bei Erkrankung/Umbuchung.

**F17 – Umbuchen ohne Rückmeldung zur Kundenkommunikation.** Dialog sagt „Der Trupp-Tag wird sofort umgebucht.“ (auch bei Erkundung, wo es keinen Trupp gibt), aber nicht, ob/welche Mail an den Eigentümer geht; keine Bestätigungsstufe. Slotfenster kann bis 45 Tage vor dem Termin beginnen (Vergangenheit?).

**F18 – Toter Code / tote Route.** Board-Ansicht „Zusagen“ inkl. Inline-Aktionen ist nicht mehr erreichbar; Navigationseintrag „Zusagen“ führt auf identischen Screen. `erinnerungen`/`naechste_erinnerung` der Vorschau werden gemappt, aber nie angezeigt.

**F19 – Uneinheitliche „durch“-Angaben.** „Cockpit“ als Akteur (wer?), `von:"kunde"` mit `durch:<Mitarbeiter>` (24 × `erkundung_antwort`), Personennamen im Akteur-Feld und in Freitext-Gründen (Hinweis „möglichst keine Namen“ ist nur eine Bitte). Häufigster Handsperr-Grund (369×) ist identischer Fließtext → hätte ein Enum/Projektregel sein müssen.

**F20 – E-Mail-Validierung fehlt clientseitig**, „Mail-Adresse ändern“ akzeptiert jede Eingabe bis zum Server; Telefon-only-Kontakte (1 196) haben keinen sichtbaren Hinweis, dass „Neuer Terminvorschlag“ nicht gehen kann (erst Vorschau-Satz).

**F21 – Paging-Sprünge.** Start 6 Zeilen, dann 60, dann +120 – „Weitere 54 anzeigen“ wirkt willkürlich; kein Sortier-Umschalter (fest nach Adresse), keine Spaltensortierung.

**F22 – Kein Hinweis bei Sammelmail-Sperre.** „Keine Mails mehr“ lässt fertige Sammelmail-Entwürfe, die auch andere Objekte nennen, noch hinausgehen (steht im Erklärtext) – ein gesperrtes Objekt kann also noch in einer Mail erwähnt werden.

---

## 6. Verbesserungsvorschläge

1. **Phasenbewusste Liste:** Status-Chips je Phase (Erkundung: offen / angefragt / terminiert / erkundet / ohne; Installation: nicht freigegeben / freigegeben / angefragt / terminiert / erledigt) mit serverseitigen Zählern und Filtern; TERMIN-Spalte zeigt den nächsten Termin der aktiven Phase; Chip-Wahl in URL.
2. **Eine Lage-Taxonomie, ein Label je Zustand** (Tabelle 3.9 als einzige Quelle, inkl. eigener Texte „Unter Erstkontakt-Schwelle (1 WE)“); Lage-Ableitung als dokumentierte, testbare Funktion statt Server-Blackbox.
3. **CSV/ICS-Export pro Phase** (`art` immer setzen, Wahl im UI), Excel-Export der gefilterten Objektliste.
4. **Projektunabhängige Deep-Links:** Akte per ID global auflösen und Projekt automatisch wechseln (mit Hinweis).
5. **Slot-Darstellung typgerecht:** Erkundung in Minuten/Erkunder, Installation in WE/Trupp; Trupp/Erkunder-Name in jeder Zeile; Duplikate zusammenfassen.
6. **Konsistenzprüfungen:** Link-Gültigkeit ≥ Termin; keine Vorschläge an Feiertagen/Heiligabend ohne Freigabe; KI-Plausibilität (Datum in Antwort ≠ Termin → Warnung); offener Installations-Klärfall bei nicht freigegebener Installation sperren.
7. **Rollen sichtbar machen:** Admin-Aktionen ausblenden/deaktivieren mit Begründung; „Erkundung doch nötig“ mit Bestätigung und Undo; korrekte 403-Texte je Aktion.
8. **Aufwand:** Systemvorschlag im Formular vorbelegen und Abweichung begründen lassen; Formel aus Ist-Daten kalibrieren (aktuelle Faktoren ≈ ×0,5), Geschosse berücksichtigen; Erfahrungstabelle automatisch vorschlagen, wenn ≥ 5 Vergleichsobjekte; nur eine Aufwandskarte.
9. **Import-Hygiene:** „null“-Strings beim Import als leer behandeln; Zusatzkontakte, Netzbetreiber-Felder, Review-Flag in der Akte anzeigen (eigene Karte „Quelle/Liste“ mit Datei, Blatt, Zeile).
10. **Kalender-Integration** statt „Bitte in Outlook eintragen“ (Graph-Kalender des Erkunders); Umbuchen mit Vorschau der Kundenmail und Bestätigung.
11. **Sperrgründe strukturieren:** Handsperre mit Kategorie (z. B. „Schlüssel über Wohnungsgesellschaft“, „kein Ausbau gewünscht“, „verstorben/Erbe unklar“, „Verwaltung nicht zuständig“) + Freitext; Sammelsperre je Kontakt/Verwaltung direkt im UI (nicht nur via Assistent); Sammelmail-Entwürfe bei Sperre neu rendern.
12. **Audit lesbar machen:** Akteur immer als Rolle + Person + Kanal; Verlauf filterbar (Mails / Aktionen / Liste), Excel-Rückschreibungen gruppiert (7 985 Einträge verstopfen sonst den Verlauf).
13. **Paging/Sortierung:** virtuelles Scrollen, Sortierung nach Adresse/WE/Termin/Lage-seit; Massenaktionen (mehrere Objekte sperren, freigeben, Vorschlag senden) mit Vorschau.
14. **Telefon-only-Kontakte** sichtbar kennzeichnen und direkt der Anrufliste zuordnen.

---

## 7. Offene Fragen (aus dem Archiv nicht bestimmbar)

1. Exakte serverseitige Ableitungs- und Prioritätsregel der Lage (Abschnitt 2b ist eine Rekonstruktion) und Lage-Codes der späteren Installationsphase (im Archiv gab es keine Installationsvorschläge/-mails).
2. Exakte Zuordnung Objektstatus → Zusagen-Gruppe für `storniert`, `zugang_gescheitert`, `erinnerung_*` (nur teilweise belegt).
3. Unterschiedsregel `vom_system_pausiert` vs. `gesperrt_laut_liste` (59 pausierte Objekte ohne jede ausgehende Mail).
4. Welche Mail der Eigentümer bei „Umbuchen“ aus dem Büro erhält (Vorlage, Zeitpunkt); ob der Slot-Zeitraum Vergangenheitsslots ausfiltert.
5. Server-Validierung von `mail-adresse` (Format, Dubletten, Sperrliste) und Bedingungen für `moeglich=false` beim Einzelvorschlag (Texte `satz`, `hinweise`, `bestaetigung` nur zur Laufzeit).
6. Inhalt/Layout von Info-Blatt- und Aushang-PDF (laut README nie erzeugt).
7. Body von `GET /objekte/{id}/akte` ist nicht abgezogen – Felder stammen aus dem Client-Mapping; Feldtypen/Optionalität serverseitig unbekannt.
8. Wie `aufwand_abweichung` und `minuten` je Buchung berechnet und genutzt werden.
9. Vollständige Wertebereiche für `kontakt_hinweis` (nur `gestattung_pruefen` bekannt) und `bundle.art`/`stufe`.
10. Ob „Erstkontakt ab WE“ projekt- oder mandantenweit gilt (Assistent nennt „für alle Projekte 2“).
11. Ob 1-WE-Objekte in der Erkundungsstatistik absichtlich als „offen“ zählen.
12. Rechte-Matrix: wer darf Sperre setzen (alle?), Sperre aufheben (Verwaltung/Admin), Ohne-Erkundung (Admin), Umbuchen (Konto-Freigabe) – Rollenmodell selbst ist nicht im Archiv.
