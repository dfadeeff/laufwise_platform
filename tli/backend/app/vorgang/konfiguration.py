"""Settings and the setup checklist (block D).

One governed write: refuse a stale view (version), check every field against the server's catalogue,
merge only the fields sent (unknown stored keys survive – Cockpit F19), log each change with before/after.
"""

from __future__ import annotations

import copy
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Einsatzfenster, Einstellungen, Feiertag, Postausgang, Ressource, Vorlage
from app.domain import einstellungen as E
from app.domain import vorlagen
from app.vorgang.aktionen import Feldfehler
from app.vorgang.basis import Abgelehnt, protokolliere


def _gleich(a, b) -> bool:
    return a == b or (a in (None, "") and b in (None, ""))


async def lesen(s: AsyncSession) -> dict:
    row = await s.get(Einstellungen, 1)
    gespeichert = row.werte if row else {}
    werte = E.mit_standard(gespeichert)
    felder = [{"pfad": f.pfad, "bereich": f.bereich, "label": f.label, "typ": f.typ, "hilfe": f.hilfe, "min": f.min, "max": f.max,
               "leer_ok": f.leer_ok, "stufe": f.stufe, "optionen": [list(o) for o in f.optionen], "wert": E.lies(werte, f.pfad), "standard": E.lies(E.STANDARD, f.pfad),
               "gesetzt": E.lies(gespeichert, f.pfad) is not None} for f in E.FELDER]
    bekannt = {f.pfad for f in E.FELDER}
    weitere = []

    def sammeln(x, weg=""):
        for k, v in x.items():
            p = f"{weg}{k}"
            if p in E.NICHT_HIER or p in bekannt:
                continue
            if isinstance(v, dict) and not any(b.startswith(p + ".") for b in bekannt) and v:
                weitere.append({"pfad": p, "wert": v})
            elif isinstance(v, dict):
                sammeln(v, p + ".")
            else:
                weitere.append({"pfad": p, "wert": v})
    sammeln(gespeichert)
    return {"version": row.version if row else 0, "bereiche": E.BEREICHE, "felder": felder, "weitere": weitere,
            "hinweise": await hinweise(s, werte)}


async def hinweise(s: AsyncSession, werte: dict) -> list[dict]:
    """Not errors – things a person should know before relying on a value."""
    out = []
    if werte["buchungsseite_horizont_tage"] < 56:
        out.append({"pfad": "buchungsseite_horizont_tage",
                    "text": f"Die Kundenanforderung nennt Termine bis zu 8 Wochen im Voraus; eingestellt sind {werte['buchungsseite_horizont_tage']} Tage."})
    dauer = werte["terminart"]["erkundung"]["dauer_minuten"]
    for v in (await s.execute(select(Vorlage).where(Vorlage.art.like("erkundung_%")).order_by(Vorlage.art))).scalars():
        for w in vorlagen.pruefe(v.art, v.betreff, v.text, dauer).warnungen:
            if "Stunde" in w:
                out.append({"pfad": "terminart.erkundung.dauer_minuten", "text": f"Vorlage „{v.art}“: {w}", "ziel": f"/einstellungen/vorlagen?art={v.art}"})
    return out


async def aendern(s: AsyncSession, aenderungen: dict, erwartet: int, jetzt: datetime, akteur: str) -> dict:
    row = await s.get(Einstellungen, 1, with_for_update=True)
    if (row.version if row else 0) != erwartet:
        raise Abgelehnt("veraltet", "Die Einstellungen wurden inzwischen geändert. Bitte neu laden und noch einmal speichern.")
    fehler: dict[str, str] = {}
    sauber = {}
    for pfad, v in aenderungen.items():
        f = E.NACH_PFAD.get(pfad)
        if f is None:
            fehler[pfad] = "Diese Einstellung gibt es nicht."
            continue
        wert, fe = E.wert_pruefen(f, v)
        if fe:
            fehler[pfad] = fe
        else:
            sauber[pfad] = wert
    if fehler:
        raise Feldfehler(fehler)
    gespeichert = copy.deepcopy(row.werte if row else {})
    vorher = E.mit_standard(gespeichert)
    geaendert = {p: w for p, w in sauber.items() if not _gleich(E.lies(vorher, p), w)}
    if not geaendert:
        return {"version": row.version if row else 0, "geaendert": []}
    for p, w in geaendert.items():
        E.setze(gespeichert, p, w)
    if fehler := E.gesamt_pruefen(E.mit_standard(gespeichert), set(vorlagen.PLATZHALTER)):
        raise Feldfehler(fehler)
    if row is None:
        s.add(Einstellungen(id=1, werte=gespeichert, version=1))
        version = 1
    else:
        row.werte, row.version = gespeichert, row.version + 1
        version = row.version
    for p, w in geaendert.items():
        await protokolliere(s, jetzt, "einstellungen_gespeichert", akteur, None, vorher=_txt(E.lies(vorher, p)), nachher=_txt(w),
                            feld=p, label=E.NACH_PFAD[p].label)
    await s.flush()
    return {"version": version, "geaendert": list(geaendert)}


def _txt(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return "an" if v else "aus"
    if isinstance(v, list):
        return ", ".join(["", "Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][t] for t in v)
    return str(v)


async def einrichten(s: AsyncSession, werte: dict, jetzt: datetime) -> list[dict]:
    """The setup checklist. Never says „alles eingerichtet“ while a point is open (Cockpit F1)."""
    from app.vorgang.klaerung import GENUTZTE_VORLAGEN

    punkte = []
    a = werte["absender"]
    fehlt = [lbl for k, lbl in (("firma", "Firma"), ("kontakt_name", "Ansprechpartner"), ("kontakt_email", "E-Mail")) if not a.get(k)]
    punkte.append({"code": "absender", "titel": "Absender", "ziel": "/einstellungen/absender", "ok": not fehlt,
                   "text": "Firma, Ansprechpartner und E-Mail sind gesetzt." if not fehlt else f"Es fehlt: {', '.join(fehlt)}."})
    fehlt = [lbl for k, lbl in (("anschrift", "Anschrift"), ("registergericht", "Registergericht"), ("geschaeftsfuehrung", "Geschäftsführung")) if not a.get(k)]
    punkte.append({"code": "pflichtangaben", "titel": "Pflichtangaben in Mails", "ziel": "/einstellungen/absender", "ok": not fehlt,
                   "text": "Stehen unter jeder Mail." if not fehlt else f"Es fehlt: {', '.join(fehlt)}. Eine GmbH muss sie in geschäftlichen Mails nennen."})
    offen = list((await s.execute(select(Vorlage.art).where(Vorlage.art.in_(list(GENUTZTE_VORLAGEN)), Vorlage.freigegeben.is_(False)))).scalars())
    punkte.append({"code": "vorlagen", "titel": "Vorlagen freigegeben", "ziel": "/einstellungen/vorlagen", "ok": not offen,
                   "text": "Alle genutzten Vorlagen sind freigegeben." if not offen else
                   f"Nicht freigegeben: {', '.join(GENUTZTE_VORLAGEN[x] for x in offen)}. Mails dieser Art bleiben im Postausgang blockiert."})
    heute = jetzt.date()
    ohne = []
    for r in (await s.execute(select(Ressource).where(Ressource.art == "erkunder", Ressource.aktiv.is_(True)).order_by(Ressource.name))).scalars():
        n = (await s.execute(select(func.count()).select_from(Einsatzfenster).where(
            Einsatzfenster.ressource_id == r.id, Einsatzfenster.aktiv.is_(True),
            (Einsatzfenster.gueltig_bis.is_(None)) | (Einsatzfenster.gueltig_bis >= heute)))).scalar_one()
        if not n:
            ohne.append(r.name)
    punkte.append({"code": "einsatz", "titel": "Erkunder eingeplant", "ziel": "/team", "ok": not ohne,
                   "text": "Jeder aktive Erkunder hat ein gültiges Einsatzfenster." if not ohne else f"Ohne Einsatzfenster: {', '.join(ohne)}."})
    letzter = (await s.execute(select(func.max(Feiertag.datum)))).scalar()
    ok = letzter is not None and letzter >= heute + timedelta(days=365)
    punkte.append({"code": "feiertage", "titel": "Feiertage", "ziel": "/einstellungen/feiertage", "ok": ok,
                   "text": f"Eingetragen bis {letzter:%d.%m.%Y}." if ok else
                   (f"Nur bis {letzter:%d.%m.%Y} eingetragen – danach würden Termine an Feiertagen vorgeschlagen." if letzter else "Keine Feiertage eingetragen.")})
    n = (await s.execute(select(func.count()).select_from(Postausgang).where(Postausgang.status == "blockiert"))).scalar_one()
    punkte.append({"code": "postausgang", "titel": "Postausgang", "ziel": "/postausgang?status=blockiert", "ok": not n,
                   "text": "Keine blockierte Mail." if not n else f"{n} Mail{'s' if n != 1 else ''} blockiert."})
    punkte.append({"code": "m365", "titel": "Microsoft 365", "ziel": None, "ok": None,
                   "text": "Wird zuletzt verbunden (Etappe 4). Bis dahin landen Mails im Postausgang und gehen nicht hinaus."})
    return punkte
