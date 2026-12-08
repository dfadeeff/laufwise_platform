"""The HTML side of a mail (audit 06 #7). Pure: same template, same substitution as the text version
(`vorlagen.vorbereiten`), laid out by Cockpit's rules (spec 05 R27):

- a paragraph that is only {{terminvorschlag}} or {{termin}} becomes the appointment box;
- "# " starts a heading, "## " the small line above it;
- from the first greeting paragraph on ("Mit freundlichen Grüßen" …) the rest is the signature;
- a line that is a link, or "Label: link", becomes a button; other links stay clickable in the text;
- the footer lines the sender adds come last, small.

Everything from lists and templates is escaped: an owner's name can never inject markup. Logos are inline
attachments referenced as cid:logo_<pos>; without a logo there is no empty frame.
"""
from __future__ import annotations

import html
import re

from app.domain.vorlagen import MailKontext, _absaetze, vorbereiten

GRUSS = re.compile(r"^(mit freundlichen grüßen|freundliche grüße|viele grüße|herzliche grüße|beste grüße),?$", re.I)
LINK_ZEILE = re.compile(r"^(?:→\s*)?(?:(.{1,60}?):\s*)?(https?://\S+)$")
URL = re.compile(r"(https?://[^\s<]+)")
BOX = {"{{terminvorschlag}}": "Unser Terminvorschlag für Ihr Objekt", "{{termin}}": "Ihr Termin"}

FARBE, TINTE, GRAU, LINIE = "#1f3a5f", "#1d1d1f", "#6b6b70", "#e6e6ea"


def _e(x: str) -> str:
    return html.escape(x, quote=True)


def _knopf(label: str, url: str) -> str:
    return (f'<p style="margin:14px 0"><a href="{_e(url)}" style="display:inline-block;background:{FARBE};color:#fff;'
            f'text-decoration:none;padding:11px 20px;border-radius:8px;font-weight:600">{_e(label)}</a></p>')


def _text(zeilen: list[str], stil: str = "") -> str:
    teile, puffer = [], []

    def fluss():
        if puffer:
            inhalt = "<br>".join(URL.sub(lambda m: f'<a href="{m.group(1)}" style="color:{FARBE}">{m.group(1)}</a>', _e(z)) for z in puffer)
            teile.append(f'<p style="margin:0 0 14px;{stil}">{inhalt}</p>')
            puffer.clear()

    for z in zeilen:
        m = LINK_ZEILE.match(z.strip())
        if m and not stil:
            fluss()
            teile.append(_knopf(m.group(1) or "Termin auswählen", m.group(2)))
        elif z.strip():
            puffer.append(z)
    fluss()
    return "".join(teile)


def render_html(betreff: str, text: str, k: MailKontext, *, logos: list[str]) -> str:
    vorlage, sub = vorbereiten(text, k)
    absaetze = _absaetze(vorlage)
    teile: list[str] = []
    signatur = False
    for i, roh in enumerate(absaetze):
        kern = roh.strip()
        if not kern:
            continue
        if kern in BOX:
            wert = sub(kern).strip()
            if wert:
                teile.append(f'<div class="terminbox" style="margin:18px 0;padding:16px 18px;border:1px solid {LINIE};border-left:4px solid {FARBE};'
                             f'border-radius:8px;background:#f6f8fb"><div style="font-size:12px;color:{GRAU};text-transform:uppercase;'
                             f'letter-spacing:.06em">{BOX[kern]}</div><div style="font-size:18px;font-weight:600;color:{TINTE};margin-top:4px">'
                             f'{_e(wert)}</div></div>')
            continue
        if not signatur and GRUSS.match(kern) and not any("link}}" in a for a in absaetze[i + 1:]):
            signatur = True
            teile.append('<div class="signatur" style="margin-top:22px">')
        zeilen = sub(roh).strip().split("\n")
        if signatur:
            fett = f'<p style="margin:0 0 14px">{_e(zeilen[0])}</p>' if GRUSS.match(kern) else \
                f'<p style="margin:0 0 4px;font-weight:600">{_e(zeilen[0])}</p>'
            teile.append(fett + (_text(zeilen[1:], f"color:{GRAU};font-size:13px") if len(zeilen) > 1 else ""))
            continue
        rest = []
        for z in zeilen:
            if z.startswith("## "):
                teile.append(f'<div style="font-size:12px;color:{GRAU};text-transform:uppercase;letter-spacing:.08em;margin:0 0 4px">{_e(z[3:])}</div>')
            elif z.startswith("# "):
                teile.append(f'<h1 style="font-size:21px;line-height:1.3;color:{TINTE};margin:0 0 16px">{_e(z[2:])}</h1>')
            else:
                rest.append(z)
        teile.append(_text(rest))
    if signatur:
        teile.append("</div>")
    body_text = sub(vorlage)
    fuss = "".join(f'<p style="margin:0 0 6px">{_e(z)}</p>' for z in k.fusszeilen if z and z not in body_text)
    # a table, not flex: Outlook ignores flex. Left logo left, right logo right, each in its own cell.
    zelle = lambda p, a: (f'<td align="{a}" style="width:50%">' + (f'<img src="cid:logo_{p}" alt="" style="max-height:44px;max-width:100%">'  # noqa: E731
                                                                   if p in logos else "") + "</td>")
    kopf = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-bottom:24px"><tr>'
            f'{zelle("links", "left")}{zelle("rechts", "right")}</tr></table>') if logos else ""
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><title>{_e(sub(betreff))}</title></head>'
            f'<body style="margin:0;background:#f2f2f5"><div style="max-width:600px;margin:0 auto;padding:24px 16px">'
            f'<div style="background:#fff;border-radius:12px;padding:28px 26px;font:15px/1.6 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:{TINTE}">'
            f'{kopf}{"".join(teile)}</div>'
            + (f'<div style="font:12px/1.5 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:{GRAU};padding:14px 26px">{fuss}</div>' if fuss else "")
            + "</div></body></html>")
