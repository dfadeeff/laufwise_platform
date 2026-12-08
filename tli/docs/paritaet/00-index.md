# Parität mit TLI Cockpit — Index und Bauplan

Quelle: Archiv `~/Documents/TLI_Cockpit_Export_2026-12-07/` (außerhalb Git). Die Spezifikationen beschreiben
Verhalten, Daten und Regeln in eigenen Worten — kein Cockpit-Quellcode, keine Personendaten.

| Datei | Bereich | Screens | Endpunkte | Regeln | Schwächen |
|---|---|---|---|---|---|
| [01](01-heute-assistent-posteingang.md) | Shell, Suchpalette, Heute, Assistent, Klärfälle, Anrufliste, Posteingang | 11 | ~70 | Aktions-/Freigabetypen, Eingangsklassen | 30 |
| [02](02-objekte-lebenszyklus-zusagen.md) | Objekte, Objektansicht, 16 Lagen, Lebenszyklus, Zusagen, Erkundung erfassen | 13 | 34 | ~70 | 22 |
| [03](03-kalender-planung-ressourcen.md) | Kalender, Aushang, Erkunder, Trupps, Terminarten, Aufwand, Slot-Engine, Kunden-PDF | 14 | 55 | 92 | 28 |
| [04](04-projekte-import-excel-berichte.md) | Projekte, Playbook, Import, Excel/Rückschreiben, Korrekturliste, Tagesreport, Protokoll | 7 (+42 Sichten) | ~117 | >100, 105 Protokollarten | 53 |
| [05](05-einstellungen-vorlagen-konto-buchungsseite.md) | Einstellungen, Absender, Automatik, Vorlagen, Verbindung, Support, Konto/2FA, Buchungsseite, Tageslink | 20 | 56 | 68 | 34 |

Endpunkte überlappen zwischen den Dateien; die Summe ist größer als die 149 eindeutigen Pfade.

## Querschnitt: was wir grundsätzlich anders machen

Diese Fehler tauchen in mehreren Bereichen auf. Sie werden einmal im Kern gelöst, nicht pro Screen.

1. **Regeln wirken, statt nur zu informieren.** Kontaktsperren, die 1-WE-Ausnahme, „nicht kontaktieren“ und Ruhezeiten
   werden als Vorbedingung *vor* jeder Mail und jeder Buchung geprüft (laufwise-Loop: precondition → allowlist).
   Cockpit: alle 10 Regeln sind „Nur Hinweis“, die Sammelsperre sperrte 0 von 377 Objekten.
2. **Keine Doppelbuchung, keine Buchung bei Abwesenheit oder an Feiertagen.** Das wird mit einem Constraint in der DB
   plus Prüfung im Planer garantiert. Eine Abwesenheit löst Umbuchungsvorschläge aus.
   Cockpit: 59 Doppelbelegungen, 38 Termine bei krankem Erkunder, 10 Termine an Heiligabend.
3. **Die Mail-Leiter hat einen harten Deckel.** Pro Objekt und Leiterstufe geht höchstens eine Mail raus, mit Ruhezeiten
   (keine Nacht, kein Wochenende) und Idempotenz gegen doppelte Bestätigungen.
   Cockpit: bis zu 12 Mails pro Objekt, 21 % am Wochenende, 25 doppelte Bestätigungen.
4. **Vorlagen werden geprüft.** Unbekannte oder in diesem Kontext leere Platzhalter blockieren das Speichern.
   Eine Änderung hebt die Freigabe auf. Die Dauer kommt aus der Terminart, nicht aus Freitext.
5. **Listen sind vollständig.** Überall Cursor-Paging statt „die neuesten 200“: Posteingang, Protokoll, Klärfälle, Chat,
   Importläufe. Tagesreport und Protokoll lassen sich nach Datum filtern.
6. **Ein Vokabular.** Jeder Status und jede Protokollart hat genau ein deutsches Label (`domain/status.py` ↔ `lib/format.ts`).
   Keine rohen Codes, kein „null“-Name. Die Optimistic-Locking-Version kommt aus den Daten, nie fest verdrahtet `1`.
7. **Excel-Rückschreiben ist nicht destruktiv.** Die Farblegende des Kunden bleibt erhalten. Massenänderungen
   (Legende, Listenabgleich) zeigen erst eine Vorschau mit Zahlen und brauchen eine zweite Bestätigung.
8. **Der Assistent ändert nichts ohne Klick.** Jede Aktion aus dem Chat ist ein Vorschlag mit Freigabe durch eine
   berechtigte Rolle.
9. **Klare Absenderidentität.** Eine Firma pro Mail, die konfiguriert wird. OXG und die Gestattung werden als
   Vertrauensanker genannt.

## Bauplan Stufe 1 (Parität, ohne externe Verbindung)

Alles, was nach außen ginge (Mail, Outlook, SharePoint), landet in einem **Postausgang**. Der ist im UI sichtbar, inklusive Vorschau.
Stufe 4 tauscht nur den Adapter hinter diesem Interface.

| Block | Inhalt | Spez |
|---|---|---|
| A Kern | Statusmaschine und Lagen, Mail-Leiter → Postausgang, Slot-Engine mit Abwesenheit/Feiertag/Konflikt, Buchen/Umbuchen/Absagen, öffentliche Buchungsseite, Erkunder-Tageslink, Erkundung erfassen + Aufwand | 02, 03, 05 |
| B Arbeitsflächen | Heute, Klärfälle, Anrufliste, Posteingang (Zuordnung und Klassifikation von Hand), Objektansicht mit allen Aktionen, Kontaktsperren, Suchpalette | 01, 02 |
| C Daten | Projekte (Haupt-/Teilprojekte, Ruhen), Import mit Spaltenzuordnung (Datei-Upload), Listenabgleich mit Vorschau, Excel-Export/Rückschreiben als Datei, Korrekturliste, Tagesreport, Protokoll | 04 |
| D Konfiguration | Einstellungen, Automatik, Absender, Vorlagen (Editor + Vorschau + Prüfung), Terminarten, Aufwand, Erkunder/Trupps/Abwesenheiten, Feiertage, Support, Playbook | 03, 04, 05 |
| E später | Aushang-PDF und Installationsplaner (Stufe 2), Assistent/LLM (Stufe 3), M365 und Login über Entra (Stufe 4) | 01, 03 |

Jeder Block gilt als fertig, wenn jede Zeile der zugehörigen Spez im Code abgehakt ist und ein Test die wichtigsten
Regeln belegt.

### Stand Block A (07.12.2026)

**Gebaut und getestet** (`backend/tests/test_vorgang.py`, `test_api_vorgang.py`, `test_lage.py`, 43 Tests):
- Lage als reine Funktion; nach Mails oder Absage nie wieder „noch nicht angeschrieben“ (neu: `erkundung_ohne_termin`,
  `ohne_mailkontakt`, `wartet_auf_klaerung` bei offenem Klärfall). Gegen Cockpit: 110 Objekte weichen bewusst ab.
- Terminvorschlag mit Vorschau (Empfänger, Slot, Grund, bisheriger Vorschlag, Bestätigung bei < 2 WE oder offenem Klärfall).
- Slot-Engine: Einsatzfenster je Projekt, Arbeitszeit, Abwesenheit, Feiertage, Puffer, belegte Zeiten; Wegeplanung
  (gleiche Straße/PLZ zuerst) für den Vorschlag. Doppelbuchung scheitert an der Datenbank (`slot_vergeben`).
- Buchen, Umbuchen, Absagen (Büro und Eigentümer), Rückruf erbitten; Bestätigung und Absage mit ICS (fester UID, SEQUENCE).
- Mail-Leiter: Anfrage → 2 Erinnerungen (mit Ersatzvorschlag, wenn der alte verstrichen ist) → zweite Runde → Anrufliste;
  höchstens 3 Mails je Runde. Stopp bei Sperre, Buchung, Antwort, Unzustellbarkeit.
- Versand (simuliert): Sendefenster Mo–Fr 08–19, Tageslimit, Bestätigungen/Absagen sofort, Sperre und Bounce werden im
  Moment des Versands erneut geprüft. Nicht freigegebene oder fehlerhafte Vorlage → „Blockiert“ mit Grund.
- Öffentliche Buchungsseite `/b/<token>`: kein Bestätigen beim bloßen Öffnen (Mail-Scanner), Link bleibt nach Buchung gültig.
- Erkunder-Tageslink `/t/<token>`: ausstellen, ersetzen, sperren, Vorabendmail ab 18 Uhr; Erfassen und „Kein Zugang“ vom Handy.
- Erkundung erfassen mit Faustformel-Vorschlag, Kein Zugang (→ Klärfall), ohne Erkundung freigeben, wieder nötig.
- Kontaktsperre setzen/aufheben (hält wartende Mails wirklich an), Mail-Adresse ändern (löst Adress-Blockaden).
- Uhr: `scripts/tick.py` von Hand; Worker im Server nur mit `WORKER_AN=true` (aus, solange Cockpit noch läuft).

**Rest von Block A, erledigt am 08.12.2026** (`backend/tests/test_terminplan.py`, insgesamt 54 Tests):
- Terminplan je Gebiet (Seite „Terminplan“): Entwurf ohne Schreiben (Kandidaten, Plan je Tag, Kontakte mit den meisten
  Objekten, jeder übersprungene Grund mit Anzahl), Freigabe nur mit unverändertem `plan_hash`, höchstens 500 je Lauf.
  Wegeplanung im Plan: gleiche Straße am selben Tag, kein Slot doppelt. Neu gegenüber Cockpit: „kein Erkunder
  eingeteilt“ getrennt von „kein freier Termin“; die Anrufliste ist pro Lauf ebenfalls gedeckelt.
- Sammelmail: ein Kontakt mit mehreren Objekten bekommt eine Mail, jedes Objekt mit eigenem Vorschlag und eigenen
  Links (R31, R53) – sofern die Vorlage `{{objektliste}}` als eigenen Absatz hat; sonst je Objekt eine Mail (Hinweis im
  Entwurf). Fällige Erinnerungen eines Kontakts werden ebenso gebündelt.
- Ohne Mail-Adresse → Klärfall `kein_mailkontakt` (Anrufliste), einmal je Objekt.
- Lauf stoppen: keine weiteren Erinnerungen, wartende Mails angehalten, Vorschläge bleiben gültig.
- „Laufend fortsetzen“ je Gebiet: werktags ab 8 Uhr, einmal am Tag, mit Tagesobergrenze und Horizont; das Schalten wird
  mit Person protokolliert. Läuft nur mit `WORKER_AN=true`.
- „Terminiert bis“ je Gebiet: begrenzt Plan, Vorschläge und Buchungsseite; danach sagt die Seite es klar.
- Buchungsseite: Tage, an denen der Erkunder schon in Straße/PLZ ist, zuerst, mit Hinweis „Techniker in der Nähe“ (R51).
- Abendmail an den Erkunder ab 18 Uhr nach dem letzten Termin: fehlende Ergebnisse plus frischer Tageslink, einmal je Tag.
- Geerbte Doppelbuchungen in der Objektkarte: Behalten (nur wenn die Datenbank den Slot frei findet), Verlegen, Absagen;
  der Klärfall schließt sich. Befund im Archiv: alle 59 waren Vorschläge, keine vom Eigentümer bestätigt.
- Abwesenheit (Team): erst Vorschau, dann speichern; offene Vorschläge bekommen einen neuen Termin, bestätigte Termine
  werden Klärfall `erkunder_abwesend`.
- Entwurf zeigt die echte erste Versandzeit (Sendefenster), nicht „jetzt“.

**Gefundene Cockpit-Fehler in Vorlagen:** `erkundung_zweite_runde` nutzt `{{termin}}`, das vor einer Buchung leer ist
(„Unsere Techniker sind am  wieder in Ihrem Gebiet“); `erkundung_anfrage` hat `{{objektliste}}` mitten im Satz. Beide
kommen deshalb nicht freigegeben an; TLI muss die korrigierten Texte freigeben.

### Stand Block B (08.12.2026)

Erledigt (66 Tests grün, 375 px ohne horizontales Scrollen, keine Konsolenfehler):

- **Heute** (Startseite): Antworten entscheiden (Top 5 mit Antwortauszug und ganzer Antwort), Anrufen (nach Nummer gebündelt), Erkundungen heute/morgen, fehlende Ergebnisse, Post ohne Objekt, wartender Postausgang, Warnungen (nicht freigegebene Vorlagen, Automatik aus). Jede Karte nur, wenn es etwas zu tun gibt.
- **Klärfälle**: Ansichten Offen / Erkundung schon erledigt / Zurückgestellt / Gesperrt; Filter nach Grund mit Zählern; Überfällige zuerst; Sammel-Erledigen mit Pflichtgrund und Versionsprüfung (alles oder nichts); Zurückstellen 1/3/7 Tage; Sammelantwort zuordnen mit Objektsuche.
- **Anrufliste**: eine Karte je Telefonnummer, `tel:`-Link, Ergebnis + Notiz für alle Objekte der Nummer, „Nicht erreicht“/„Mailbox“ bis zum nächsten Werktag 7 Uhr, Versuche am Objekt sichtbar, eigener Abschnitt ohne Nummer.
- **Posteingang**: alle 340 Nachrichten mit Art und Zuordnungsweg, Filter mit Zählern, Volltextsuche, Text aufklappbar, Zuordnen unzugeordneter Post (Adressvorschlag aus dem Betreff) oder „gehört zu keinem Objekt“.
- **Navigation**: Gruppen Arbeit / Planung / Stammdaten mit Zählern, Suche (⌘K) über Straße, Kontakt, Mail, OXG-ID und Telefonnummer, globales Objekt-Panel (`?objekt=`) mit „Mails und Anrufe“, mobile Leiste mit „Mehr“.
- **Objekt**: „Vorgang ablehnen“.

Befunde aus den Daten:
- 38 unzugeordnete Nachrichten haben keinen Text im Archiv (Cockpit lieferte Texte nur je Objekt).
- 134 offene Cockpit-Klärfälle hängen an schon erkundeten Objekten (60 × Listentermin prüfen, 49 × Sammelantwort) – eigene Ansicht zum gemeinsamen Schließen.

### Stand Block C (08.12.2026, laufend)

Erledigt (92 Tests grün, 375 px ohne horizontales Scrollen, keine Konsolenfehler):

- **Protokoll**: alle Ereignisarten mit deutschem Namen (keiner fällt auf den Rohschlüssel zurück), Gruppen, Filter nach Art, Wer, Person, Projekt, Zeitraum, Text; Routine ausgeblendet bis gewünscht; Seiten per Cursor ohne Lücken; CSV-Export des Filters.
- **Projekte**: anlegen, umbenennen (Name eindeutig ohne Groß/Klein, ≤ 120), einem Hauptprojekt zuordnen (eine Ebene, Folgen mit Erkundern vorher/nachher, `stand`), abschließen/archivieren/wieder aktiv mit Folgen, leeres Projekt löschen. Zahlen sind eine Zerlegung (Summe = Objekte), Hauptprojekte summieren ihre Teile, getrennt „Stand jetzt“ und „Erkundung“.
  Ruhendes Projekt: Terminplan überspringt mit `projekt_ruht`, Erinnerungen enden (`leitermail_nicht_gesendet_projekt_ruht`), keine Anrufliste, alte Klärfälle nur noch im Projekt; Termine und Vorschläge bleiben.
- **Sperren & Pausen**: Gruppen Projekt × Grund × Quelle, alle 1 769 gesperrten Objekte mit Suche und Seiten (Cockpit: 500), Aufheben einzeln/Gruppe mit Folgen und `stand`; pausierte Vorschläge mit „Termin freigeben“ (einzeln/alle); bestätigte Termine an gesperrten Objekten „bitte prüfen“.
- **Kontakt-Sperrliste**: Name/Firma (Leerzeichen, Groß/Klein egal), Mail-Adresse oder `@domain`; Vorschau zählt Treffer, neu gesperrte, Vorschläge, Termine; Entfernen gibt nur die durch den Eintrag gesperrten Objekte frei. `sperren.anwenden` für künftige Importe.

Befunde:
- Cockpits Sperrlisteneintrag einer Wohnungsgesellschaft passt bei uns zu 377 Objekten (genau die 377 aus Cockpits Fehler „0 von 377“); alle sind schon aus anderem Grund gesperrt (369 von Hand). Der Eintrag ist **nicht** übernommen – das Büro trägt ihn über die Seite ein, damit künftige Importe ihn beachten.
- Duisburg: 736 Objekte sind erkundet und danach gesperrt; deshalb unterscheiden sich „Erkundet“ im Stand (577) und in der Erkundung (1 313).

- **Import** (Objektliste .xlsx): Blatt wählbar (Vorgabe: das größte), Kopfzeile automatisch erkannt und änderbar, Zuordnung aus den Überschriften mit Sicherheit, jede Spalte höchstens einem Feld (Cockpit erlaubte doppelt), übrige Spalten als Zusatzangaben oder ausgeschlossen. Pflicht: Straße, PLZ, Ort, WE und **E-Mail oder Telefon** – ein fehlender Name hält eine Zeile nicht mehr auf (Cockpit verwarf daran 95 Duisburger Zeilen). PLZ mit verlorener führender Null wird repariert.
  Vorschau ohne Schreiben: neu / ergänzt / unverändert / nicht importiert / Hinweise / neu auf der Sperrliste. Bestätigung an SHA-256 der Datei und `stand` der Vorschau gebunden. Wiedererkennung über OXG-ID, sonst Adresse; ein erneuter Import **füllt nur leere Felder**, abweichende Werte werden als Hinweis gemeldet, nie überschrieben. Neue Objekte nur in ein aktives Projekt; Sperrliste greift im Import.
- **Korrekturliste**: je Lauf, getrennt „nicht importiert“ und „Hinweise“, Suche, Seiten, CSV. **Bisher importiert**: alle Läufe mit Mengengerüst.
- **Fehler gefunden und behoben**: Block-C-Routen lasen Einstellungen vor `transaktion(s)`; dadurch öffnete die Route nur einen Savepoint, antwortete 201 und schrieb nichts. Alle zehn Routen korrigiert; ein Quelltext-Test (`test_routen_transaktion.py`) verhindert die Reihenfolge künftig (geprüft: er schlägt bei der alten Reihenfolge an).

Neue Abhängigkeit: `openpyxl` (liest die Objektlisten, schreibt Tagesreport/Export; die Standardbibliothek kann kein .xlsx). Die Datei reist als base64 im JSON – so braucht es kein `python-multipart`.

- **Tagesreport**: eingefrorenes Bild aller Objekte je Tag und Version (automatisch ab 05:00 über die Uhr, sonst „Jetzt erzeugen“ = neue Version; `erwartet_version` verhindert Doppelte). Jeder Tag und jede Version bleibt abrufbar (Cockpit: nur heute). Projektfilter beim Lesen. „Braucht dich“ mit Links, „Am Vortag automatisch erledigt“, Erkundungs-Kennzahlen mit **„Erkundet mit Termin“ und „laut Liste“ getrennt** (Cockpit zeigte 2 287 > 362 Zusagen ohne Erklärung; hier 88 + 2 205), eine Liste mit Ansichten Alle / Braucht Handeln / Mit Termin, Suche, Seiten.
  Speicher: ≈ 0,6 MB je Report (zlib-JSON); erzeugen ≈ 1 s, lesen ≈ 0,1 s bei 9 180 Objekten.
- **Excel**: Tagesreport-Datei (Blatt „Objekte“ mit 24 Spalten, echte Datums- und Zahlenzellen, fixierte Kopfzeile, Autofilter; Blatt „Kennzahlen“), Download wird protokolliert. **Objekte → Excel**: genau der Filter der Objektliste, alle Seiten, aktueller Stand, dieselben Spalten.

Offen in Block C: Listenabgleich (Sperren aus Zeilenfarben und Freigabe-Spalten des Netzbetreibers, „erkundet laut Liste“) – braucht die Original-Excel-Listen des Netzbetreibers mit Farben; im Cockpit-Archiv liegen sie nicht.

### Stand Block D (08.12.2026)

Erledigt (104 Tests grün, 375 px ohne Überlauf, keine Konsolenfehler):
- **Einstellungen** mit Reitern Einrichten · Allgemein · Versand & Automatik · Absender · Vorlagen · Terminarten · Aufwand · Feiertage · Installation.
  Alle 52 Felder kommen mit Label, Bereich, Grenzen und Hilfetext vom Server (Cockpit F4, F15, F16). Speichern ändert nur die gesendeten Felder;
  nicht bediente Schlüssel (z. B. `dokumente`) bleiben erhalten und sind sichtbar (F19). Versionsprüfung, Feldfehler, Regeln über Felder hinweg
  (Versandfenster, Fallback braucht `{{buchungslink}}`, WE-Regel). Jede Änderung ein Protokolleintrag mit Feld, alt und neu.
  Hinweise: Buchungshorizont unter 8 Wochen (F30); Vorlagen, die „eine Stunde“ nennen, obwohl die Terminart anders dauert (F6).
- **Absender** mit Pflichtangaben einer GmbH (Anschrift, Registergericht, Geschäftsführung, Impressum- und Datenschutz-Link). Sie stehen unter jeder Mail (F18).
  Der Absendername ist ehrlich als „wirkt erst mit Microsoft 365“ beschriftet (F10).
- **Aufwand** aus den Einstellungen statt fest im Code (Erkundung erfassen und Erkunder-Tagesseite).
- **Einrichten**-Checkliste: Absender, Pflichtangaben, Vorlagen, Einsatzfenster, Feiertage (mind. 12 Monate), blockierte Mails, M365 als Info. Nie „alles eingerichtet“ bei offenen Punkten (F1).
- **Vorlagen**: Editor mit Platzhalter-Knöpfen, Prüfung und Vorschau live (Sammelmail, „kein Termin frei“), Versionsgeschichte (`vorlage_version`).
  Jede Änderung nimmt die Freigabe zurück (F13); Freigabe nur ohne Fehler; Konflikt zeigt den fremden Text daneben (F14).
- **Team**: Erkunder und Trupps anlegen und bearbeiten, „nicht mehr im Einsatz“ mit Folgen; **Einsatzfenster anlegen und löschen** (F8) mit Folgen;
  Abwesenheit entfernen. Betroffene Termine: Vorschlag → neuer Vorschlag, bestätigt → Klärfall (`einsatz_entfernt`, `erkunder_abwesend`).
- **Feiertage NRW** je Jahr (Ostern-Rechnung, Heiligabend/Silvester wählbar) und einzelne freie Tage, mit Folgen; Klärfall `feiertag` für bestätigte Termine (F9).
- **Support** mit Verlauf statt einer überschreibbaren Antwort (F22); „gelöst“ nur mit Text; wieder öffnen; Frist 8 Arbeitsstunden ohne Feiertage (R36 korrigiert);
  Seite, von der man kam, geht mit.

- **Playbook** je Hauptprojekt: 6 Schritte (Objektliste, Kapazität, Vorlagen, Terminplan entwerfen, Freigeben & senden, Zusagen) mit Ampel,
  Satz, Werten und Link auf den zuständigen Screen; daneben die Regeln (Antwortfrist, Wegeplanung, Sendelimit mit heutigem Verbrauch, Versandfenster,
  laufend fortsetzen). Nur lesend. Besser als Cockpit: Vorlagen zählen nur, was ein Lauf braucht (Cockpit: „7 von 5“); ein Hauptprojekt summiert
  seine Teilprojekte; **Teilgebiete ohne Erkunder** werden genannt (Krefeld: 6 von 7). Terminplan und Klärfälle nehmen das Projekt aus der Adresse.

Offen aus Block D:
- Absender je Projekt (S3) und Logo.
- Anmeldung, 2FA, Sitzungen, Benutzer und Rollen (S10–S15, F23–F25), Microsoft-365-Reiter (S8): mit dem Login über Entra in Etappe 4.
  Bis dahin handelt jede Änderung als „Büro“; ein Vier-Augen-Prinzip für Vorlagen braucht Benutzer und kommt deshalb mit Etappe 4.

Daten, die auffielen: Erkunder Eins hat im Cockpit die E-Mail des Auftraggeber-Kontakts hinterlegt; eines seiner Einsatzfenster gilt Mo–So 00:00–24:00 für Duisburg und Oberhausen-Ost.

### Stand Etappe 2 – Installation (08.12.2026)
- **Freigabe** je Projekt oder Straße (Projekte → „Installation freigeben“), Standard nur erkundete Objekte, „ohne Erkundung“ als Option; Folgen vorher, `stand` beim Bestätigen.
- **Planer** (`app/planung/installation.py`, rein): zwei Halbtage 09–14 / 14–19, höchstens 2 Objekte und 12 WE je Trupp-Tag, ab 13 WE ein Tag allein, große Objekte mehrere Arbeitstage (Wochenende/Feiertag übersprungen), Wegeplanung (gleiche Straße > gleiche PLZ), Vorlauf 10 Werktage. Aufwand: Erkundung > Faustformel > vorläufig nach WE.
- **Vorgang**: Vorschlag per Mail mit Link, Eigentümer bestätigt oder wählt (Halbtag / ganzer Tag / mehrere Tage), Wohnungssteiger nur mit bestätigtem Zugang aller Wohnungen, Umbuchen, Absage mit Nachfass-Klärfall, Erledigt mit Ist-Stunden, „Kein Zugang“ → Klärfall. Erinnerungsleiter und Ersatztermin wie bei der Erkundung. Trupp-Abwesenheit und Feiertage verschieben offene Vorschläge, bestätigte werden Klärfall. Lage/Status folgen der Installation („Installiert“ → abgeschlossen).
- **Bildschirme**: Installation (Wochenplan je Trupp), Aushänge (Liste, Haken, PDF einzeln/alle/nur fehlende), Installationskarte im Objekt, Eigentümerseite in Installationsvariante, Trupp-Abwesenheiten im Team, Heute-Hinweise (Aushänge fällig, Mieterhinweis fehlt in den Vorlagen), Tagesreport/Excel mit Installation, Termin, Trupp, Aushang.
- **Aushang-PDF** (reportlab, A4): Adresse, Termin, Zeitfenster, Arbeit je Leitungsweg, Mieterhinweis (keine Verträge, keine Kosten). Ersetzt, sobald TLI seine Vorlage liefert.
- Behoben: `_strasse` schnitt Buchstaben a–h vom Straßennamen ab („Amselweg“ → „Amselw“).
- Neue Abhängigkeit: `reportlab` (PDF; die Standardbibliothek kann kein PDF).
- **Offen beim Kunden**: TLI-Vorlage für den Aushang; Cockpit hatte „max. 3 Objekte je Tag“ bei zwei Halbtagen (wirksam jetzt 2); Bedeutung von „Minimum WE je Trupp-Tag“ (jetzt nur Hinweis „unter dem Ziel“); Installations-Mailvorlagen ohne Mieterhinweis.

### Stand Etappe 3a – Antworten mit KI auswerten (08.12.2026)
- **Ablauf**: Klärfall mit Kundenantwort → „Mit KI auswerten“ (oder die Uhr, wenn der Schalter an ist) → Vorschlag: Absicht (Zusage, anderer Termin, Absage, falscher Kontakt, Rückruf, Frage, Beschwerde, Sonstiges), eindeutig ja/nein, Zusammenfassung, Zeitwunsch/neue Adresse/Telefon, Antwortentwurf.
- **Entscheidet ein Mensch**: höchstens eine Aktion, abgeleitet von *unseren* Regeln aus Absicht + aktuellem Objektstand (`domain/antwort.aktion_fuer`), beim Klick neu geprüft; ausgeführt über die bestehenden Aktionen (Termin bestätigen, Vorgang ablehnen, Adresse ändern, Anrufliste). Unklare Zusage, Steiger ohne Zugangsbestätigung → nur „Objekt öffnen“. Antwortentwurf editierbar, geht an den Absender, mit Signatur, in den Postausgang.
- **„Stimmt nicht“** hält die richtige Absicht fest (Messgröße für die Trefferquote); der Klärfall bleibt offen.
- **Sicherheit**: Mailtext eingezäunt als Daten, Antwort per JSON-Schema; keine Kontaktdaten im Prompt; ohne Schlüssel oder mit Schalter aus passiert nichts; Fehler des Dienstes ändern nichts am Fall.
- **Modell**: `claude-opus-5-5`, Aufwand `low`, serverseitiger Fallback bei Ablehnung. Nur `app/ki/modell.py` kennt das SDK.
- Neue Abhängigkeit: `anthropic` (offizielles SDK).
- **Offen**: Schalter „Antworten mit KI auswerten“ ist aus, bis TLI die Auftragsverarbeitung (AVV) mit Anthropic geklärt hat. Live-Test steht aus: das Guthaben des API-Kontos ist leer.
- **Etappe 3b (nächster Schritt)**: Assistent-Chat mit Lesewerkzeugen, Aktionen nur als Freigabe-Karten, gelernte Regeln erst nach Freigabe.

### Stand Etappe 3b – Assistent (08.12.2026)
- **Seite „Assistent“** (Cockpit `#assistent`): Gespräche, Chat, Freigabe-Karten, gemerkte Regeln. Vorschlags-Chips füllen das Feld, senden nicht.
- **Lesewerkzeuge**: Objekte suchen, Objekt-Details, Heute, Klärfälle, Termine (≤ 62 Tage), Projekte. Mail-Adressen und Telefonnummern gehen nicht an den Dienst („hat Telefon: ja“).
- **Vorschlagswerkzeuge** erzeugen nur eine Karte: Objekt sperren, Vorgang ablehnen, Mail-Adresse ändern, Kontakt auf die Sperrliste, Regel merken. Freigabe führt die bestehende Aktion aus – mit der Objektversion bzw. dem Folgen-Stand von damals; hat sich etwas geändert, wird abgewiesen („inhalt_veraltet“). Karten gelten 24 h.
- **Nur gezeigte Objekte**: Eine Objekt-ID, die in diesem Gespräch nicht aus einem Werkzeug kam, erreicht keine Aktion.
- **Regeln** („Merk dir: …“) erst nach Freigabe, an/aus schaltbar, stehen danach im Systemprompt. Sie ändern Import, Plan und Versand nicht – dafür gibt es Sperren und die Sperrliste (Cockpit: Regeln wirkten auf 0 von 377).
- **Schalter** „Assistent einschalten“ (Einstellungen → Versand), aus bis zur AVV. Kein DB-Lock, während das Modell denkt; Verlauf append-only inkl. Denkblöcke; max. 8 Runden je Frage.
- **Nicht übernommen aus Cockpit**: das Dock rechts auf jeder Seite und „?“-Knöpfe auf Heute (später, wenn der Assistent live geprüft ist); Mails schreiben und Termine buchen über den Chat (bleibt in Objektkarte/Klärfällen, wo die Regeln schon greifen).

### Stand Etappe 4a/4b – Microsoft 365: Versand und Posteingang (08.12.2026)
- **Versand aus termin@** (`m365.versand`, aus): Regeln entscheiden beim Beanspruchen (`sendet`), dann Entwurf im Postfach → laufwise-Runbook `mail_senden` → „gesendet“ erst, wenn die Mail unter „Gesendete Elemente“ steht. Verlorene Antwort, Absturz, langsames Postfach, Ausfall: nie eine zweite Mail (Tests mit Fake-Graph). Nach 6 unbestätigten Versuchen „blockiert“ mit Hinweis aufs Postfach. Beleg (Hash vorher/nachher) im Protokoll.
- **Posteingang termin@** (`m365.empfang`, aus): Delta-Abfrage, nur lesend. Klassifikation (Antwort, Unzustellbar, Abwesenheit, Kalender, Intern), Zuordnung über In-Reply-To/References, Original im Bounce (Message-ID, X-TLI-Mail), Buchungslink, TLI-Referenz. Wirkung wie beim Zuordnen von Hand (eine Funktion). Sammelmail → Klärfall „Objekt unklar“; Bounce einer Sammelmail gilt für alle ihre Objekte. Mails vor dem Einschalten bleiben außen vor (Cockpit-Archiv). Abgelaufener Delta-Link → Neustart ohne Doppel.
- **Etappe 4 abgeschlossen** (4e: Anmeldung, Rollen, Vier-Augen – siehe unten).

### Stand Etappe 4c – Outlook-Kalender je Erkunder/Trupp (08.12.2026)
- **Schalter** `m365.kalender` (aus). Je Ressource im Team ein Feld „Outlook-Kalender (Postfach)“; nur diese werden abgeglichen.
- **Abgleich statt Haken in jeder Aktion** (`app/vorgang/kalender_m365.py`): Soll = bestätigte Buchungen, Ist = Termine im Kalender mit unserer Buchungs-ID (erweiterte Eigenschaft) und Buchungsversion. Jeder Unterschied = ein Schritt des laufwise-Runbooks `kalender_termin` (eintragen / verschieben / austragen), Nachbedingung liest den Kalender neu. Verlorene Antwort beim Eintragen → kein zweiter Termin.
- **Von Hand in Outlook verschoben oder gelöscht** → Klärfall „In Outlook von Hand geändert“, nichts wird überschrieben (ADR-0002 D4). „In Outlook zurücksetzen“ = unsere Zeit gilt; „Übernehmen“ = normal umbuchen im Objekt.
- **Belegt aus Outlook** (fremde Termine, nicht „frei“) fließt in die Planung: Erkunder minutengenau, Trupps ganzer Tag. **Fail-closed**: Kalender länger als 30 min nicht gelesen → Ressource wird gar nicht angeboten.
- Termintext im Kalender: Adresse, WE, Referenz, Hauptkontakt mit Telefon; keine Teilnehmer, keine Einladung an Dritte.

### Stand Etappe 4d – Zurückschreiben in die Excel-Listen im SharePoint (08.12.2026)
- **Schalter** `m365.excel` (aus) plus je Liste „Zurückschreiben einschalten“ – nur mit Vorschau zu den aktuellen Regeln (≤ 24 h). Jede Änderung an Zuordnung/Farben schaltet die Liste aus (Cockpit: „eigene Spalten anlegen“ schaltete ohne Vorschau ein).
- **Seite „Excel-Listen“** (Daten): Liste per Freigabelink hinzufügen (Blatt, Ankerspalte), Zuordnung Spalte → Feld → Format, Farbregel, Vorschau mit Urteil je Zelle, fehlende Assistenten-Spalten rechts anlegen, **eine Fragenliste über alle Dateien** mit Mehrfachauswahl (Cockpit: Konflikte nur je Datei, 98 unbearbeitet), „Zuletzt eingetragen“.
- **Eine Regel statt drei Modi**: eingetragen wird nur in leere Zellen, in Zellen mit unserem letzten Wert und in die Spalten „… (Assistent)“. Alles andere ist eine Frage; die Entscheidung gilt, bis sich unser Wert ändert. Haben wir nichts einzutragen, bleibt ein Eintrag von Hand stehen (keine Frage). Nie in Formeln.
- **Zeilenfarben nach Rang** (keine < erkundet < Installation terminiert < installiert/nicht gebaut): nie nach unten (Cockpit färbte am 03.12. 28 grüne Zeilen orange). Unbekannte Farbe = Frage statt Sperre. Einzeln gefärbte Zellen ausgespart, Tabellen-/Regel-Design nie überfärbt.
- **Lesen**: Datei einmal je Lauf laden und mit openpyxl lesen (Werte, Formeln, Farben in einem Aufruf). **Schreiben**: je Zelle/Zeile ein Schritt des laufwise-Runbooks `excel_zelle` – Vorbedingung liest die Zelle neu (hat jemand seit dem Lesen getippt → nichts schreiben), Nachbedingung liest zurück. Werte als Text (`@`), damit Excel „07.12.2026“ nicht je nach Sprache umdeutet. Höchstens 100 Schreibvorgänge je Datei und Lauf.
- Mehrere Zeilen mit derselben OXG-ID → Klärfall „Excel-Liste: Zeile nicht eindeutig“.
- Noch nicht: Listenabgleich und Import direkt aus SharePoint (gleiche Lesestrecke, braucht die echten Listen), Statustexte je Liste änderbar (heute feste Texte: „in Terminierung“, „terminiert“, „erkundet“, „Installation terminiert“, „installiert“, „abgelehnt“, „Kontakt ungültig“).

### Stand Etappe 4e – Anmeldung mit Microsoft, Rollen, Vier-Augen (08.12.2026, ADR-0003)

- [x] Anmeldung mit Entra ID (OIDC, Code + PKCE), nur eingeladene Personen; erste Admins aus `ADMIN_EMAILS`
- [x] Zweiter Faktor wird geprüft (`amr: mfa`, `MFA_PFLICHT`) – im Cockpit stand „Pflicht“, galt aber nicht
- [x] Sitzung serverseitig (Cookie HttpOnly, nur Hash in der DB), 8 h Leerlauf / 12 h maximal, „Überall abmelden“
- [x] Schreibende Aufrufe nur mit `X-TLI`-Header (CSRF)
- [x] Rollen Büro / Admin, serverseitig geprüft (35 Admin-Routen + „Überschreiben“ in Excel)
- [x] Protokoll nennt die Person statt „Büro“; An- und Abmeldung, abgelehnte Anmeldung, Einladung, Rollenwechsel im Protokoll
- [x] Vier-Augen-Freigabe der Vorlagen (Einstellung `vorlagen.vier_augen`, nur mit Anmeldung)
- [x] Seite „Zugänge“: einladen, Rolle, sperren (Sperre beendet alle Sitzungen sofort), letzter Admin bleibt
- [x] Außerhalb `local` startet die App nur mit Entra und `https://`
- [x] Admin-Aktionen sind für Büro ausgeblendet oder gesperrt, mit Hinweis (Projekte, Einstellungen, Feiertage, Vorlagen-Freigabe, Team, Einsatzfenster, Excel, Terminplan-Frist/Dauerlauf). Lokal testbar mit `LOKAL_ROLLE=buero`
- [ ] Dritte Rolle „nur lesen“ (offen, ADR-0003)
