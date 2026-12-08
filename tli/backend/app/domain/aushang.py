"""The Aushang: an A4 notice for the residents, one page per installation date (Standard V1 §7, Optimierung §12).

Pure: data in, PDF bytes out. What the customer asked to be on it: address, date, time window, and what the
residents need to know — including that the owner agreed to the upgrade and that tenants get no new contract
and no costs (Standard V1 §8/§9; residents refused because they feared exactly that).
TLI said it will provide its own PDF template; until it arrives, this layout stands in.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas

TINTE = HexColor("#16181d")
GRAU = HexColor("#5b6070")
LINIE = HexColor("#d9d4c7")
AKZENT = HexColor("#9a7a3f")
FLAECHE = HexColor("#f6f2ea")

ARBEIT = {
    "schacht": "Die Leitung läuft durch den vorhandenen Schacht. Wir arbeiten im Keller und kurz in jeder Wohnung "
               "(Glasfaser-Anschlussdose).",
    "leerrohr": "Die Leitung läuft durch ein vorhandenes Leerrohr. Wir arbeiten im Keller und kurz in jeder Wohnung "
                "(Glasfaser-Anschlussdose).",
    "treppenhaus": "Die Leitung wird im Treppenhaus in einem Kabelkanal verlegt. Dafür bohren wir im Treppenhaus; in jeder "
                   "Wohnung setzen wir die Glasfaser-Anschlussdose.",
    "wohnungssteiger": "Die Leitung wird senkrecht von Wohnung zu Wohnung geführt. Bitte sorgen Sie dafür, dass an diesem "
                       "Tag alle Wohnungen zugänglich sind – ist eine Wohnung verschlossen, können wir nicht weiterarbeiten.",
}
ARBEIT_SONST = "Wir arbeiten im Keller, im Treppenhaus und kurz in jeder Wohnung (Glasfaser-Anschlussdose)."


@dataclass(frozen=True)
class Aushang:
    strasse: str
    plz_ort: str
    termin: str  # „Dienstag, 16. März 2027“ or „Donnerstag, 4. März bis Dienstag, 9. März 2027“
    zeit: str  # „09:00 – 14:00 Uhr“ / „jeweils 09:00 – 19:00 Uhr“
    leitungsweg: str | None
    firma: str
    kennzeichnung: str  # e.g. „im Auftrag der …“; empty if not set
    telefon: str | None
    email: str | None
    referenz: str


def _fragen(a) -> str:
    """Only offer what really exists: no „Rufen Sie uns an“ without a number."""
    if a.telefon and a.email:
        return f"Rufen Sie uns an ({a.telefon}) oder schreiben Sie an {a.email}."
    if a.telefon:
        return f"Rufen Sie uns an: {a.telefon}."
    if a.email:
        return f"Schreiben Sie uns: {a.email}."
    return ""


def _absatz(c: Canvas, text: str, x: float, y: float, breite: float, schrift: str, groesse: float, zeile: float) -> float:
    """Word-wrapped paragraph; returns the y below it."""
    for absatz in text.split("\n"):
        worte, z = absatz.split(), ""
        for w in worte:
            probe = f"{z} {w}".strip()
            if c.stringWidth(probe, schrift, groesse) > breite and z:
                c.setFont(schrift, groesse)
                c.drawString(x, y, z)
                y -= zeile
                z = w
            else:
                z = probe
        if z:
            c.setFont(schrift, groesse)
            c.drawString(x, y, z)
            y -= zeile
    return y


def _seite(c: Canvas, a: Aushang) -> None:
    b, h = A4
    rand = 20 * mm
    innen = b - 2 * rand
    # head
    c.setFillColor(AKZENT)
    c.rect(0, h - 8 * mm, b, 8 * mm, stroke=0, fill=1)
    c.setFillColor(GRAU)
    c.setFont("Helvetica", 10)
    c.drawString(rand, h - 20 * mm, "Information für alle Bewohnerinnen und Bewohner")
    c.setFillColor(TINTE)
    c.setFont("Helvetica-Bold", 30)
    c.drawString(rand, h - 34 * mm, "Glasfaser für Ihr Haus")
    c.setFont("Helvetica", 15)
    c.drawString(rand, h - 43 * mm, f"{a.strasse}, {a.plz_ort}")

    # date box
    oben = h - 54 * mm
    hoehe = 46 * mm
    c.setFillColor(FLAECHE)
    c.setStrokeColor(LINIE)
    c.roundRect(rand, oben - hoehe, innen, hoehe, 4 * mm, stroke=1, fill=1)
    c.setFillColor(GRAU)
    c.setFont("Helvetica", 11)
    c.drawString(rand + 8 * mm, oben - 11 * mm, "Installationstermin")
    c.setFillColor(TINTE)
    groesse = 24 if c.stringWidth(a.termin, "Helvetica-Bold", 24) < innen - 16 * mm else 17
    c.setFont("Helvetica-Bold", groesse)
    c.drawString(rand + 8 * mm, oben - 24 * mm, a.termin)
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(AKZENT)
    c.drawString(rand + 8 * mm, oben - 36 * mm, a.zeit)

    # body
    y = oben - hoehe - 14 * mm
    c.setFillColor(TINTE)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(rand, y, "Was an diesen Tagen passiert" if " bis " in a.termin else "Was an diesem Tag passiert")
    y = _absatz(c, ARBEIT.get(a.leitungsweg or "", ARBEIT_SONST), rand, y - 7 * mm, innen, "Helvetica", 11.5, 6 * mm)
    y -= 5 * mm
    c.setFont("Helvetica-Bold", 13)
    c.drawString(rand, y, "Für Mieterinnen und Mieter")
    y = _absatz(c, "Der Ausbau wurde mit dem Eigentümer des Hauses vereinbart. Für Sie entstehen dadurch keine neuen Verträge "
                   "und keine Kosten. Der Glasfaser-Anschluss gehört zur Ausstattung des Hauses – für die heutigen und für "
                   "künftige Bewohner. Ob und bei wem Sie später einen Internet-Vertrag abschließen, entscheiden Sie selbst.",
                rand, y - 7 * mm, innen, "Helvetica", 11.5, 6 * mm)
    y -= 5 * mm
    c.setFont("Helvetica-Bold", 13)
    c.drawString(rand, y, "Bitte")
    y = _absatz(c, "• Halten Sie den Zugang zu Keller und Treppenhaus frei.\n"
                   "• Sorgen Sie dafür, dass jemand die Wohnung öffnen kann – oder geben Sie einer Nachbarin, einem Nachbarn "
                   "oder der Hausverwaltung den Schlüssel."
                   + (f"\n• Fragen? {_fragen(a)}" if _fragen(a) else ""),
                rand, y - 7 * mm, innen, "Helvetica", 11.5, 6 * mm)

    # footer
    c.setStrokeColor(LINIE)
    c.line(rand, 34 * mm, b - rand, 34 * mm)
    c.setFillColor(TINTE)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(rand, 27 * mm, a.firma or "Ihr Glasfaser-Team")
    c.setFont("Helvetica", 10)
    c.setFillColor(GRAU)
    kontakt = " · ".join(x for x in (a.telefon, a.email) if x)
    if a.kennzeichnung:
        c.drawString(rand, 22 * mm, a.kennzeichnung)
    if kontakt:
        c.drawString(rand, 17 * mm, kontakt)
    c.drawRightString(b - rand, 17 * mm, f"Referenz {a.referenz}")


def pdf(aushaenge: list[Aushang]) -> bytes:
    """One page per notice, in the order given (the caller sorts by address, Standard V1 §7)."""
    puffer = io.BytesIO()
    c = Canvas(puffer, pagesize=A4, pageCompression=1)
    c.setTitle("Aushang Glasfaser-Installation")
    for a in aushaenge:
        _seite(c, a)
        c.showPage()
    c.save()
    return puffer.getvalue()


# --- Info-Blatt: one confirmed appointment, for the owner or whoever lets the team in (spec 02 K10) ----------
@dataclass(frozen=True)
class InfoBlatt:
    art: str  # erkundung | installation
    strasse: str
    plz_ort: str
    we: int
    termin: str
    zeit: str
    wer: str  # Erkunder or Trupp
    leitungsweg: str | None
    firma: str
    telefon: str | None
    email: str | None
    referenz: str


ERKUNDUNG = ("Unsere Technikerin oder unser Techniker sieht sich an, wie die Glasfaser durchs Haus geführt werden kann: "
             "Hausanschlussraum bzw. Keller, Treppenhaus und – wenn nötig – einzelne Wohnungen. Es wird nichts gebohrt "
             "und nichts verlegt.")


def info_blatt(i: InfoBlatt) -> bytes:
    puffer = io.BytesIO()
    c = Canvas(puffer, pagesize=A4, pageCompression=1)
    titel = "Technische Auskundung" if i.art == "erkundung" else "Glasfaser-Installation"
    c.setTitle(f"Info-Blatt {titel} {i.strasse}")
    b, h = A4
    rand = 20 * mm
    innen = b - 2 * rand
    c.setFillColor(AKZENT)
    c.rect(0, h - 8 * mm, b, 8 * mm, stroke=0, fill=1)
    c.setFillColor(GRAU)
    c.setFont("Helvetica", 10)
    c.drawString(rand, h - 20 * mm, "Info-Blatt zu Ihrem Termin")
    c.setFillColor(TINTE)
    c.setFont("Helvetica-Bold", 28)
    c.drawString(rand, h - 33 * mm, titel)
    c.setFont("Helvetica", 14)
    c.drawString(rand, h - 42 * mm, f"{i.strasse}, {i.plz_ort} · {i.we} {'Wohneinheit' if i.we == 1 else 'Wohneinheiten'}")

    oben, hoehe = h - 52 * mm, 52 * mm
    c.setFillColor(FLAECHE)
    c.setStrokeColor(LINIE)
    c.roundRect(rand, oben - hoehe, innen, hoehe, 4 * mm, stroke=1, fill=1)
    c.setFillColor(GRAU)
    c.setFont("Helvetica", 11)
    c.drawString(rand + 8 * mm, oben - 11 * mm, "Ihr Termin")
    c.setFillColor(TINTE)
    groesse = 22 if c.stringWidth(i.termin, "Helvetica-Bold", 22) < innen - 16 * mm else 16
    c.setFont("Helvetica-Bold", groesse)
    c.drawString(rand + 8 * mm, oben - 23 * mm, i.termin)
    c.setFont("Helvetica-Bold", 17)
    c.setFillColor(AKZENT)
    c.drawString(rand + 8 * mm, oben - 34 * mm, i.zeit)
    c.setFillColor(GRAU)
    c.setFont("Helvetica", 11)
    c.drawString(rand + 8 * mm, oben - 45 * mm, f"Es kommt: {i.wer}")

    y = oben - hoehe - 14 * mm
    c.setFillColor(TINTE)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(rand, y, "Was passiert")
    text = ERKUNDUNG if i.art == "erkundung" else ARBEIT.get(i.leitungsweg or "", ARBEIT_SONST)
    y = _absatz(c, text, rand, y - 7 * mm, innen, "Helvetica", 11.5, 6 * mm) - 5 * mm
    c.setFont("Helvetica-Bold", 13)
    c.drawString(rand, y, "Bitte")
    bitte = ("• Sorgen Sie dafür, dass wir zur vereinbarten Zeit in den Keller bzw. Hausanschlussraum kommen.\n"
             "• Passt der Termin nicht, sagen Sie uns bitte früh Bescheid – über den Link in Ihrer Mail oder telefonisch.")
    if i.art == "installation":
        bitte = ("• Bitte informieren Sie die Bewohnerinnen und Bewohner; wir hängen 10 Tage vorher einen Aushang aus.\n"
                 "• Halten Sie Keller und Treppenhaus frei und sorgen Sie dafür, dass die Wohnungen zugänglich sind.\n"
                 "• Für Mieterinnen und Mieter entstehen keine neuen Verträge und keine Kosten.")
    _absatz(c, bitte, rand, y - 7 * mm, innen, "Helvetica", 11.5, 6 * mm)

    c.setStrokeColor(LINIE)
    c.line(rand, 30 * mm, b - rand, 30 * mm)
    c.setFillColor(TINTE)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(rand, 23 * mm, i.firma or "Ihr Glasfaser-Team")
    c.setFont("Helvetica", 10)
    c.setFillColor(GRAU)
    kontakt = " · ".join(x for x in (i.telefon, i.email) if x)
    if kontakt:
        c.drawString(rand, 18 * mm, kontakt)
    c.drawRightString(b - rand, 18 * mm, f"Referenz {i.referenz}")
    c.showPage()
    c.save()
    return puffer.getvalue()
