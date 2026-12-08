"""Our default text for every mail template (audit 06 #27): what „Standardtext übernehmen“ loads into the editor.

Written for this system, not copied from Cockpit. They avoid Cockpit's known faults: the object list stands in its
own paragraph, the duration comes from {{dauer}} instead of a fixed „eine Stunde“, one sender only (the footer),
and installation mails tell residents there is no new contract and no cost (the client's PDF asks for that).
A default is never sent as it is: it lands in the editor, and the template still needs saving and approval.
"""

_GRUSS = "Mit freundlichen Grüßen\nIhr Team der Glasfaser-Terminierung"

_MIETER = ("Für die Bewohnerinnen und Bewohner entstehen dabei keine Kosten und keine neuen Verträge. "
           "Bitte informieren Sie sie über den Termin und sorgen Sie dafür, dass Keller und Treppenhaus zugänglich sind.")

STANDARD: dict[str, tuple[str, str]] = {
    "erkundung_anfrage": (
        "OXG Glasfaserausbau – Terminvorschlag für die Erkundung",
        f"""{{{{anrede}}}},

bevor Ihr Gebäude an das Glasfasernetz angeschlossen wird, sieht sich ein Techniker an, wo die Leitungen verlaufen können und wie er in Keller und Treppenhaus kommt. Das ist die Erkundung. Sie dauert etwa {{{{dauer}}}}.

Die Einzelheiten:

{{{{objektliste}}}}

{{{{aufforderung}}}}

{_GRUSS}"""),
    "erkundung_erinnerung_1": (
        "Erinnerung: Terminvorschlag für die Glasfaser-Erkundung",
        f"""{{{{anrede}}}},

wir haben Ihnen vor einigen Tagen einen Termin für die Glasfaser-Erkundung vorgeschlagen und noch keine Antwort erhalten. Der Vorschlag gilt weiterhin:

{{{{objektliste}}}}

{{{{aufforderung}}}}

{_GRUSS}"""),
    "erkundung_erinnerung_2": (
        "Letzte Erinnerung: Termin für die Glasfaser-Erkundung",
        f"""{{{{anrede}}}},

das ist unsere letzte Erinnerung zur Glasfaser-Erkundung. Ohne Termin können wir den Anschluss Ihres Gebäudes nicht vorbereiten.

{{{{objektliste}}}}

{{{{aufforderung}}}} Wenn Ihnen keiner passt, antworten Sie einfach auf diese E-Mail.

{_GRUSS}"""),
    "erkundung_ersatz": (
        "Neuer Terminvorschlag für die Glasfaser-Erkundung",
        f"""{{{{anrede}}}},

der bisher vorgeschlagene Termin für die Erkundung entfällt leider. Wir schlagen Ihnen einen neuen vor:

{{{{objektliste}}}}

{{{{aufforderung}}}}

{_GRUSS}"""),
    "erkundung_zweite_runde": (
        "OXG Glasfaserausbau – neuer Terminvorschlag für die Erkundung",
        f"""{{{{anrede}}}},

unsere Techniker sind bald wieder in Ihrer Gegend. Für die Glasfaser-Erkundung Ihres Gebäudes möchten wir gern einen Termin mit Ihnen finden:

{{{{objektliste}}}}

{{{{aufforderung}}}}

{_GRUSS}"""),
    "erkundung_bestaetigung": (
        "Bestätigt: Glasfaser-Erkundung am {{termin}}",
        f"""{{{{anrede}}}},

vielen Dank. Ihr Termin für die Glasfaser-Erkundung steht:

{{{{termin}}}}

Objekt: {{{{adresse}}}}
Der Techniker braucht etwa {{{{dauer}}}} und Zugang zu Keller und Treppenhaus. Den Termin finden Sie auch im Anhang für Ihren Kalender.

Verschieben oder absagen können Sie ihn hier:
{{{{buchungslink}}}}

Referenz: {{{{referenz}}}}

{_GRUSS}"""),
    "erkundung_storno": (
        "Abgesagt: Glasfaser-Erkundung am {{termin}}",
        f"""{{{{anrede}}}},

der folgende Termin für die Glasfaser-Erkundung findet nicht statt:

{{{{termin}}}}

Objekt: {{{{adresse}}}}

Über diesen Link wählen Sie einen neuen Termin:
{{{{buchungslink}}}}

Referenz: {{{{referenz}}}}

{_GRUSS}"""),
    "link_umzug": (
        "OXG Glasfaserausbau – Ihr Termin am {{termin}}: neuer Link",
        f"""{{{{anrede}}}},

für das Objekt {{{{adresse}}}} steht folgender Termin:

{{{{termin}}}}

Wir haben unser Terminsystem umgestellt. Der Link aus unseren früheren E-Mails funktioniert deshalb nicht mehr. Ihr Termin bleibt unverändert bestehen.

Über diesen neuen Link können Sie den Termin ansehen, verschieben oder absagen:
{{{{buchungslink}}}}

Referenz: {{{{referenz}}}}

{_GRUSS}"""),
    "erstanschreiben": (
        "OXG Glasfaserausbau – Termin für die Installation im Gebäude",
        f"""{{{{anrede}}}},

die Erkundung Ihres Gebäudes ist abgeschlossen. Jetzt verlegen wir die Glasfaser im Haus. Die Arbeiten dauern {{{{dauer}}}}.

{{{{objektliste}}}}

{{{{aufforderung}}}}

{_MIETER}

{_GRUSS}"""),
    "erinnerung_1": (
        "Erinnerung: Termin für die Glasfaser-Installation",
        f"""{{{{anrede}}}},

wir haben Ihnen einen Termin für die Glasfaser-Installation vorgeschlagen und noch keine Antwort erhalten:

{{{{objektliste}}}}

{{{{aufforderung}}}}

{_GRUSS}"""),
    "erinnerung_2": (
        "Letzte Erinnerung: Termin für die Glasfaser-Installation",
        f"""{{{{anrede}}}},

das ist unsere letzte Erinnerung zur Glasfaser-Installation in Ihrem Gebäude.

{{{{objektliste}}}}

{{{{aufforderung}}}} Wenn Ihnen keiner passt, antworten Sie einfach auf diese E-Mail.

{_GRUSS}"""),
    "ersatz": (
        "Neuer Terminvorschlag für die Glasfaser-Installation",
        f"""{{{{anrede}}}},

der bisher vorgeschlagene Installationstermin entfällt leider. Wir schlagen Ihnen einen neuen vor:

{{{{objektliste}}}}

{{{{aufforderung}}}}

{_GRUSS}"""),
    "bestaetigung": (
        "Bestätigt: Glasfaser-Installation am {{termin}}",
        f"""{{{{anrede}}}},

vielen Dank. Die Glasfaser-Installation in Ihrem Gebäude ist eingeplant:

{{{{termin}}}}

Objekt: {{{{adresse}}}}
Die Arbeiten dauern {{{{dauer}}}}. Den Termin finden Sie auch im Anhang für Ihren Kalender.

{_MIETER}

Verschieben oder absagen können Sie den Termin hier:
{{{{buchungslink}}}}

Referenz: {{{{referenz}}}}

{_GRUSS}"""),
    "storno": (
        "Abgesagt: Glasfaser-Installation {{termin}}",
        f"""{{{{anrede}}}},

der folgende Termin für die Glasfaser-Installation findet nicht statt:

{{{{termin}}}}

Objekt: {{{{adresse}}}}

Über diesen Link wählen Sie einen neuen Termin:
{{{{buchungslink}}}}

Referenz: {{{{referenz}}}}

{_GRUSS}"""),
}
