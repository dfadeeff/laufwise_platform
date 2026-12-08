# Microsoft 365 für die TLI Terminierung einrichten

**Für:** die Person, die bei TLI Microsoft 365 verwaltet (Rolle „Globaler Administrator“ oder
„Anwendungsadministrator“ plus „Exchange-Administrator“).
**Dauer:** etwa 30–45 Minuten.
**Ergebnis:** vier Werte, die Sie uns auf sicherem Weg schicken (nicht per E-Mail, siehe Schritt 7).

Die Terminierung arbeitet dann so:

| Was | Wofür | Ab wann |
|---|---|---|
| Anmeldung mit dem TLI-Konto | Mitarbeiter melden sich mit Microsoft an, mit zweitem Faktor | sofort |
| Postfach `termin@tli-technik.de` | Terminvorschläge senden, Antworten lesen | erst wenn das alte Cockpit keine Mails mehr schickt |
| Outlook-Kalender der Erkunder und Trupps | Termine eintragen, belegte Zeiten lesen | wenn Sie es freigeben |
| Excel-Listen in SharePoint | Stand je Objekt zurückschreiben | wenn Sie es freigeben |

Alles ist in der Anwendung einzeln abschaltbar und zunächst **aus**. Nichts wird verschickt oder in
Kalender eingetragen, bevor Sie und wir es gemeinsam einschalten.

---

## 1. App registrieren

1. <https://entra.microsoft.com> öffnen → **Identität › Anwendungen › App-Registrierungen** →
   **Neue Registrierung**.
2. Name: `TLI Terminierung`.
3. Unterstützte Kontotypen: **Nur Konten in diesem Organisationsverzeichnis** (ein Mandant).
4. Umleitungs-URI: Plattform **Web**, Adresse `https://<unsere Adresse>/auth/callback`.
   Die genaue Adresse nennen wir Ihnen vor dem Start.
5. **Registrieren**.
6. Auf der Übersichtsseite notieren:
   - **Verzeichnis-ID (Mandant)**: das ist die *Tenant-ID*;
   - **Anwendungs-ID (Client)**: das ist die *Client-ID*.

## 2. Geheimen Schlüssel anlegen

1. In der App: **Zertifikate & Geheimnisse › Geheime Clientschlüssel › Neuer geheimer Clientschlüssel**.
2. Beschreibung `Terminierung`, Gültigkeit **12 Monate**.
3. Den **Wert** (nicht die „Geheimnis-ID“) sofort kopieren, er wird nur einmal angezeigt.
4. Bitte einen Kalendereintrag zwei Wochen vor Ablauf anlegen: dann braucht es einen neuen Schlüssel.

## 3. Berechtigungen

In der App: **API-Berechtigungen › Berechtigung hinzufügen › Microsoft Graph**.

**Delegierte Berechtigungen** (für die Anmeldung der Mitarbeiter):

- `openid`, `profile`, `email`

**Anwendungsberechtigungen** (die Terminierung arbeitet ohne angemeldeten Benutzer, z. B. nachts):

| Berechtigung | Wofür |
|---|---|
| `Mail.ReadWrite` | Entwurf im Postfach `termin@` anlegen und Antworten lesen. Es wird nichts verschoben oder gelöscht. |
| `Mail.Send` | den Entwurf aus `termin@` senden |
| `Calendars.ReadWrite` | Termine in den Kalendern der Erkunder und Trupps eintragen und belegte Zeiten lesen |
| `Sites.Selected` | nur die SharePoint-Seiten, die Sie in Schritt 5 ausdrücklich freigeben |

Danach **Administratorzustimmung für TLI erteilen** klicken. Alle Zeilen müssen den Status
„Gewährt“ zeigen.

> **Wichtig:** Ohne Schritt 4 dürften `Mail.*` und `Calendars.*` auf **alle** Postfächer zugreifen.
> Schritt 4 begrenzt das auf die Postfächer, die die Terminierung wirklich braucht.

## 4. Zugriff auf bestimmte Postfächer begrenzen (Exchange)

1. Eine **E-Mail-aktivierte Sicherheitsgruppe** anlegen, z. B. `terminierung-postfaecher@tli-technik.de`.
2. Mitglieder: `termin@tli-technik.de` und das Postfach jedes Erkunders und Trupps, dessen Kalender
   die Terminierung führen soll.
3. In der **Exchange Online PowerShell**:

```powershell
Connect-ExchangeOnline
New-ApplicationAccessPolicy -AppId <Client-ID> `
  -PolicyScopeGroupId terminierung-postfaecher@tli-technik.de `
  -AccessRight RestrictAccess `
  -Description "TLI Terminierung: nur termin@ und die Kalender der Erkunder und Trupps"
```

4. Prüfen (nach bis zu einer Stunde wirksam):

```powershell
Test-ApplicationAccessPolicy -Identity termin@tli-technik.de -AppId <Client-ID>   # Granted
Test-ApplicationAccessPolicy -Identity <ein anderes Postfach> -AppId <Client-ID>   # Denied
```

Neue Erkunder oder Trupps später einfach in die Gruppe aufnehmen.

> Microsoft bietet dafür inzwischen auch „RBAC für Anwendungen“ in Exchange an. Wenn Sie das schon
> nutzen, ist es ebenso gut; sagen Sie uns, welchen Weg Sie gewählt haben.

**Trupps ohne eigenes Postfach** (z. B. externe Partner): pro Trupp ein **Raumpostfach** oder
**Gerätepostfach** anlegen (kostenlos, keine Lizenz) und in die Gruppe aufnehmen. Der Kalender gehört
dann dem Trupp, nicht einer Person.

## 5. SharePoint-Listen freigeben (später)

Erst nötig, wenn die Terminierung den Stand in die Excel-Listen zurückschreiben soll.
Mit `Sites.Selected` sieht die App zunächst **keine** Seite. Pro Seite, auf der die Listen liegen,
erteilen Sie Schreibrechte, z. B. in PowerShell mit dem Modul PnP:

```powershell
Grant-PnPAzureADAppSitePermission -AppId <Client-ID> -DisplayName "TLI Terminierung" `
  -Site https://<ihr-mandant>.sharepoint.com/sites/<Seite> -Permissions Write
```

Danach schicken Sie uns die Freigabelinks der drei Listen (Krefeld, Duisburg, Oberhausen).
Ob die App die Dateien über diese Links erreicht, prüfen wir gemeinsam beim ersten Test.

## 6. Anmeldung absichern

- Für alle Mitarbeiter, die die Terminierung nutzen, **Multi-Faktor-Authentifizierung** aktivieren.
  Die Terminierung lässt nur Anmeldungen mit zweitem Faktor zu.
- Optional: in **Unternehmensanwendungen › TLI Terminierung › Eigenschaften** „Zuweisung erforderlich“
  auf **Ja** stellen und nur die betroffenen Mitarbeiter zuweisen.
- Nennen Sie uns die E-Mail-Adressen der **ersten Admins**. Weitere Kollegen laden die Admins dann in
  der Terminierung selbst ein (Rollen „Admin“ und „Büro“).

## 7. Werte übermitteln

Bitte **nicht per E-Mail** schicken, sondern über einen Weg mit Ablauf, z. B. einen einmal lesbaren
Link (z. B. aus Ihrem Passwort-Manager) oder telefonisch:

1. Tenant-ID
2. Client-ID
3. Geheimer Clientschlüssel (Wert) und sein Ablaufdatum
4. Postfach: `termin@tli-technik.de`

Dazu ohne Geheimhaltung: die Adressen der ersten Admins, welche Postfächer in der Gruppe sind,
und (später) die Freigabelinks der Excel-Listen.

## 8. Was danach passiert

1. Wir hinterlegen die Werte auf dem Server (nie im Browser, nie in der Datenbank).
2. In der Terminierung unter **Einstellungen › Versand** klicken wir gemeinsam
   **„Verbindung testen“**: sie liest einmal das Postfach und jeden eingetragenen Kalender und zeigt
   je Postfach „Zugriff ok“ oder den Fehler. Dabei wird nichts gesendet oder geändert.
3. Eingehende Mails lesen schalten wir zuerst ein.
4. **Senden** schalten wir erst an dem Tag ein, an dem das alte Cockpit keine Mails mehr verschickt,
   sonst bekämen Eigentümer jede Mail doppelt.

## Zurücknehmen

Alles lässt sich jederzeit beenden: in Entra den geheimen Schlüssel löschen oder die App deaktivieren.
Die Terminierung kann danach nichts mehr in Microsoft 365 lesen oder schreiben.

Fragen: <Ansprechpartner und Telefon eintragen>
