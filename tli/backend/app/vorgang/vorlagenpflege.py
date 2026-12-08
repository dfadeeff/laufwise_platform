"""Template editor: list, history, save, approve, withdraw, preview (block D).

Cockpit let the operator change approved texts while keeping them approved (F13) and showed no other
person's text on a conflict (F14). Here a save always withdraws the approval and writes a version row;
a stale save is refused and the page shows the current text next to the own one.
"""

from __future__ import annotations

import re

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Objekt, Postausgang, Vorlage, VorlageVersion
from app.domain.mailhtml import render_html
from app.domain.vorlagen import BEISPIEL, PLATZHALTER, MailKontext, ObjektKontext, pruefe, render
from app.domain.vorlagen_standard import STANDARD
from app.vorgang.aktionen import Feldfehler
from app.vorgang.basis import Abgelehnt, protokolliere, referenz, termin_text
from app.vorgang.mails import _fusszeilen, mail_logos

ARTEN = {
    "erkundung_anfrage": ("Anfrage", "erkundung", "Erste Mail mit Terminvorschlag und Link"),
    "erkundung_erinnerung_1": ("1. Erinnerung", "erkundung", "Wenn nach dem Abstand keine Antwort kam"),
    "erkundung_erinnerung_2": ("2. Erinnerung", "erkundung", "Letzte Erinnerung der Runde"),
    "erkundung_ersatz": ("Ersatzvorschlag", "erkundung", "Ein Termin entfällt, ein neuer wird vorgeschlagen"),
    "erkundung_zweite_runde": ("Zweite Runde", "erkundung", "Neuer Anlauf nach einer abgelaufenen Runde"),
    "erkundung_bestaetigung": ("Bestätigung", "erkundung", "Nach der Zusage, mit Kalenderdatei"),
    "erkundung_storno": ("Absage", "erkundung", "Ein bestätigter Termin entfällt"),
    "link_umzug": ("Neuer Link (Umstellung)", "umstellung", "Einmal beim Wechsel vom Cockpit: jeder lebende Termin bekommt den neuen Link"),
    "erstanschreiben": ("Erstanschreiben", "installation", "Etappe 2"),
    "erinnerung_1": ("1. Erinnerung", "installation", "Etappe 2"),
    "erinnerung_2": ("2. Erinnerung", "installation", "Etappe 2"),
    "ersatz": ("Ersatzvorschlag", "installation", "Etappe 2"),
    "bestaetigung": ("Bestätigung", "installation", "Etappe 2"),
    "storno": ("Absage", "installation", "Etappe 2"),
}


def _dauer(art: str, werte: dict) -> int | None:
    return werte["terminart"]["erkundung"]["dauer_minuten"] if art.startswith("erkundung") else werte["terminart"]["installation"]["dauer_minuten"]


def _karte(v: Vorlage, werte: dict, zahlen: dict) -> dict:
    label, gruppe, wann = ARTEN.get(v.art, (v.art, "sonstige", ""))
    p = pruefe(v.art, v.betreff, v.text, _dauer(v.art, werte))
    return {"art": v.art, "label": label, "gruppe": gruppe, "wann": wann, "betreff": v.betreff, "version": v.version,
            "freigegeben": v.freigegeben, "freigegeben_von": v.freigegeben_von, "geaendert_am": v.geaendert_am,
            "fehler": p.fehler, "warnungen": p.warnungen, "gesendet": zahlen.get((v.art, "gesendet"), 0) + zahlen.get((v.art, "simuliert"), 0),
            "blockiert": zahlen.get((v.art, "blockiert"), 0)}


async def _zahlen(s: AsyncSession) -> dict:
    return {(a, st): n for a, st, n in (await s.execute(select(Postausgang.art, Postausgang.status, func.count()).group_by(Postausgang.art, Postausgang.status))).all()}


async def liste(s: AsyncSession, werte: dict) -> list[dict]:
    z = await _zahlen(s)
    rows = (await s.execute(select(Vorlage))).scalars().all()
    reihenfolge = list(ARTEN)
    return [_karte(v, werte, z) for v in sorted(rows, key=lambda v: reihenfolge.index(v.art) if v.art in ARTEN else 99)]


async def detail(s: AsyncSession, art: str, werte: dict) -> dict:
    v = await s.get(Vorlage, art)
    if v is None:
        raise Abgelehnt("nicht_gefunden", "Diese Vorlage gibt es nicht.", 404)
    versionen = (await s.execute(select(VorlageVersion).where(VorlageVersion.art == art).order_by(VorlageVersion.version.desc()))).scalars()
    return {**_karte(v, werte, await _zahlen(s)), "text": v.text,
            "platzhalter": [{"name": k, "bedeutung": b, "beispiel": BEISPIEL.get(k, "")} for k, b in PLATZHALTER.items()],
            # „Standardtext übernehmen“ only when our default differs from what is there
            "standard": ({"betreff": STANDARD[art][0], "text": STANDARD[art][1]}
                         if art in STANDARD and (v.betreff, v.text) != STANDARD[art] else None),
            "versionen": [{"version": x.version, "betreff": x.betreff, "text": x.text, "gespeichert_am": x.gespeichert_am,
                           "gespeichert_von": x.gespeichert_von, "freigegeben_am": x.freigegeben_am, "freigegeben_von": x.freigegeben_von}
                          for x in versionen]}


async def _sperre(s: AsyncSession, art: str, erwartet: int) -> Vorlage:
    v = (await s.execute(select(Vorlage).where(Vorlage.art == art).with_for_update())).scalar_one_or_none()
    if v is None:
        raise Abgelehnt("nicht_gefunden", "Diese Vorlage gibt es nicht.", 404)
    if v.version != erwartet:
        raise Abgelehnt("veraltet", "Jemand hat die Vorlage inzwischen geändert. Der aktuelle Text steht jetzt neben Ihrem.")
    return v


async def speichern(s: AsyncSession, art: str, betreff: str, text: str, erwartet: int, jetzt: datetime, akteur: str) -> Vorlage:
    betreff, text = betreff.strip(), text.strip()
    fehler = {}
    if not betreff:
        fehler["betreff"] = "Bitte einen Betreff eingeben."
    elif len(betreff) > 200:
        fehler["betreff"] = "Der Betreff ist zu lang (höchstens 200 Zeichen)."
    if not text:
        fehler["text"] = "Bitte einen Text eingeben."
    elif len(text) > 10000:
        fehler["text"] = "Der Text ist zu lang (höchstens 10.000 Zeichen)."
    if fehler:
        raise Feldfehler(fehler)
    v = await _sperre(s, art, erwartet)
    if v.betreff == betreff and v.text == text:
        return v
    war = v.freigegeben
    v.betreff, v.text, v.version, v.geaendert_am = betreff, text, v.version + 1, jetzt
    v.freigegeben, v.freigegeben_von = False, None
    await s.execute(insert(VorlageVersion).values(art=art, version=v.version, betreff=betreff, text=text,
                                                  gespeichert_am=jetzt, gespeichert_von=akteur))
    await protokolliere(s, jetzt, "vorlage_gespeichert", akteur, None, vorher=f"v{erwartet}", nachher=f"v{v.version}",
                        vorlage=art, freigabe_zurueckgenommen=war)
    return v


async def freigeben(s: AsyncSession, art: str, erwartet: int, werte: dict, jetzt: datetime, akteur: str, *, vier_augen: bool = False) -> dict:
    """Four eyes (ADR-0003 D6): the caller decides whether it applies — only with real sign-in, where names are people."""
    v = await _sperre(s, art, erwartet)
    p = pruefe(art, v.betreff, v.text, _dauer(art, werte))
    if not p.ok:
        raise Abgelehnt("vorlage_fehler", "Die Vorlage hat noch Fehler und kann nicht freigegeben werden: " + " ".join(p.fehler))
    if v.freigegeben:
        return {"version": v.version, "blockiert": 0}
    if vier_augen:
        von = (await s.execute(select(VorlageVersion.gespeichert_von).where(VorlageVersion.art == art, VorlageVersion.version == v.version))).scalar_one_or_none()
        if von is not None and von == akteur:
            raise Abgelehnt("vier_augen", "Diese Fassung haben Sie selbst gespeichert. Freigeben muss eine zweite Person (Vier-Augen-Prinzip).", 403)
    v.freigegeben, v.freigegeben_von = True, akteur
    await s.execute(update(VorlageVersion).where(VorlageVersion.art == art, VorlageVersion.version == v.version)
                    .values(freigegeben_am=jetzt, freigegeben_von=akteur))
    await protokolliere(s, jetzt, "vorlage_freigegeben", akteur, None, vorher="entwurf", nachher=f"v{v.version}", vorlage=art)
    n = (await s.execute(select(func.count()).select_from(Postausgang).where(Postausgang.art == art, Postausgang.status == "blockiert"))).scalar_one()
    return {"version": v.version, "blockiert": n}


async def widerrufen(s: AsyncSession, art: str, erwartet: int, jetzt: datetime, akteur: str) -> None:
    v = await _sperre(s, art, erwartet)
    if not v.freigegeben:
        return
    v.freigegeben, v.freigegeben_von = False, None
    await s.execute(update(VorlageVersion).where(VorlageVersion.art == art, VorlageVersion.version == v.version)
                    .values(freigegeben_am=None, freigegeben_von=None))
    await protokolliere(s, jetzt, "vorlage_widerrufen", akteur, None, vorher=f"v{v.version}", nachher="entwurf", vorlage=art)


async def vorschau(s: AsyncSession, art: str, betreff: str, text: str, werte: dict, jetzt: datetime,
                   objekt_id: uuid.UUID | None, sammel: bool, ohne_vorschlag: bool) -> dict:
    """Render unsaved text exactly as the outbox would, with an example or a real object. Writes nothing."""
    tz = ZoneInfo(werte["zeitzone"])
    url = werte["oeffentliche_url"].rstrip("/")
    o = await s.get(Objekt, objekt_id) if objekt_id else None
    beispiele = [(o.strasse, f"{o.plz} {o.ort}", o.we, referenz(o.id)) if o else ("Musterstraße 12", "47798 Krefeld", 6, "TLI-1A2B3C4D")]
    if sammel:
        beispiele.append(("Musterstraße 14", beispiele[0][1], 4, "TLI-5E6F7A8B"))
    dauer = _dauer(art, werte) or 60
    tag = (jetzt.astimezone(tz) + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0)
    while tag.weekday() >= 5:
        tag += timedelta(days=1)
    objekte = []
    for i, (strasse, plz_ort, we, ref) in enumerate(beispiele):
        b = tag + timedelta(minutes=(dauer + 15) * i)
        objekte.append(ObjektKontext(
            adresse=f"{strasse}, {plz_ort}", strasse=strasse, plz_ort=plz_ort, we=we, referenz=ref,
            buchungslink=f"{url}/b/BEISPIEL{i + 1}",
            vorschlag_text=None if ohne_vorschlag else termin_text(b, b + timedelta(minutes=dauer), tz),
            bestaetigungslink=None if ohne_vorschlag else f"{url}/b/BEISPIEL{i + 1}/ja"))
    p = pruefe(art, betreff, text, _dauer(art, werte))
    k = MailKontext(
        objekte=objekte, kontaktname="Frau Muster" if not o else "", anrede=werte["anrede"],
        termin_text=termin_text(tag, tag + timedelta(minutes=dauer), tz), frist=jetzt + timedelta(days=werte["terminart"]["erkundung"]["link_gueltig_tage"]),
        dauer_text=f"{dauer} Minuten" if art.startswith("erkundung") or art == "link_umzug" else "2 Arbeitstage",
        zeitraum_text=f"{termin_text(tag, tag, tz).split(',')[0]}, {tag:%d.%m.%Y}" if art.startswith("erkundung")
        else f"{termin_text(tag, tag, tz).split(',')[0]}, {tag:%d.%m.}, bis {termin_text(tag + timedelta(days=1), tag, tz).split(',')[0]}, {tag + timedelta(days=1):%d.%m.%Y}",
        fallback=werte["fallback_ohne_vorschlag"], fusszeilen=_fusszeilen(werte))
    b, t = render(betreff, text, k)
    html = mit_logo_urls(render_html(betreff, text, k, logos=await mail_logos(s))) if p.ok else None
    a = werte["absender"]
    return {"betreff": b, "text": t, "html": html, "von": a.get("absendername") or a.get("firma") or "Terminierung",
            "fehler": p.fehler, "warnungen": p.warnungen}


def mit_logo_urls(html: str) -> str:
    """For the browser preview: the inline cid: references point at the logo images the app serves."""
    return re.sub(r'src="cid:logo_(\w+)"', lambda m: f'src="/api/v1/einstellungen/logos/{m.group(1)}/bild"', html)
