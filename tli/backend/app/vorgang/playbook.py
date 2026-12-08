"""Playbook: the six-step control panel for one project (block D, docs/paritaet/04 „Playbook“).

Read-only. It sums what the other screens already own and links there; every number is computed here
on the server. Fixes from Cockpit: the template count only counts what a run needs (it showed „7 von 5“),
and a main project shows the sum of its sub-projects instead of zeros.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (LIVE_BUCHUNG, Buchung, Erkundung, ImportLauf, Klaerfall, Kontakt, Leiter, Objekt, Postausgang,
                           PostausgangObjekt, Projekt, Vorlage)
from app.domain.vorlagen import pruefe
from app.planung.slots import freie_slots, tagesfenster, werktage_spaeter
from app.vorgang import terminplan
from app.vorgang.basis import Abgelehnt
from app.vorgang.klaerung import GRUENDE
from app.vorgang.planung import belegungen, erkunder, feiertage, frist_fuer
from app.vorgang.mails import RAUS

NOETIG = {"erkundung_anfrage": "Anfrage", "erkundung_erinnerung_1": "1. Erinnerung", "erkundung_erinnerung_2": "2. Erinnerung",
          "erkundung_bestaetigung": "Bestätigung", "erkundung_storno": "Absage"}
WAHLWEISE = {"erkundung_ersatz": "Ersatzvorschlag", "erkundung_zweite_runde": "Zweite Runde"}


def _n(x: int) -> str:
    return f"{x:,}".replace(",", ".")


def _schritt(nr: int, code: str, titel: str, status: str, satz: str, werte: list[tuple[str, str]], ziel: str, knopf: str) -> dict:
    return {"nr": nr, "code": code, "titel": titel, "status": status, "satz": satz, "werte": [{"label": a, "wert": b} for a, b in werte],
            "ziel": ziel, "knopf": knopf}


async def laden(s: AsyncSession, projekt_id: uuid.UUID, werte: dict, jetzt: datetime) -> dict:
    p = await s.get(Projekt, projekt_id)
    if p is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Projekt gibt es nicht.", 404)
    tz = ZoneInfo(werte["zeitzone"])
    ids = await terminplan.projekt_ids(s, projekt_id)
    im = Objekt.projekt_id.in_(ids)
    schritte = []

    # 1 Objektliste
    z = dict((await s.execute(select(Objekt.erkundung_status, func.count()).where(im).group_by(Objekt.erkundung_status))).all())
    objekte = sum(z.values())
    erkundet = z.get("erkundet", 0) + z.get("nicht_noetig", 0)
    laut_liste = (await s.execute(select(func.count()).select_from(Objekt).where(
        im, Objekt.erkundung_status == "erkundet", ~exists().where(Erkundung.objekt_id == Objekt.id)))).scalar_one()
    gesperrt = (await s.execute(select(func.count()).select_from(Objekt).where(im, Objekt.sperre.is_not(None)))).scalar_one()
    lauf = (await s.execute(select(ImportLauf).where(ImportLauf.projekt_id.in_(ids)).order_by(ImportLauf.gestartet_am.desc()))).scalars().first()
    schritte.append(_schritt(
        1, "objektliste", "Objektliste", "fertig" if objekte else "blockiert",
        f"{_n(objekte)} Objekte, davon brauchen {_n(z.get('offen', 0))} noch eine Erkundung; {_n(erkundet)} sind erkundet ({_n(laut_liste)} laut Liste)."
        if objekte else "Noch keine Objekte – zuerst eine Liste importieren.",
        [("Objekte", _n(objekte)), ("Im Gange", _n(objekte - erkundet - z.get("offen", 0))), ("Gesperrt", _n(gesperrt)),
         ("Letzter Import", f"{lauf.dateiname} · {lauf.gestartet_am.astimezone(tz):%d.%m.%Y %H:%M}" if lauf else "aus dem Cockpit übernommen")],
        "/import", "Zum Import"))

    # 2 Kapazität – the same window the Terminplan plans in
    ft = await feiertage(s)
    heute = jetzt.astimezone(tz).date()
    von = werktage_spaeter(heute, werte["fruehester_termin_werktage"], ft)
    bis = heute + timedelta(days=werte["buchungsseite_horizont_tage"])
    if (frist := await frist_fuer(s, projekt_id)) is not None:
        bis = min(bis, frist)
    leute = await erkunder(s)
    ta = werte["terminart"]["erkundung"]
    tage, namen, slots, gedeckt = 0, set(), set(), set()
    if bis >= von:
        belegt = await belegungen(s, datetime.combine(von, datetime.min.time(), tz), datetime.combine(bis + timedelta(days=1), datetime.min.time(), tz))
        for e in leute:
            d = von
            while d <= bis:
                offen = {pid for pid in ids if tagesfenster(e, d, pid, ft)}
                if offen:
                    tage += 1
                    namen.add(e.name)
                    gedeckt |= offen
                d += timedelta(days=1)
        for pid in ids:
            for sl in freie_slots(leute, pid, von, bis, dauer=ta["dauer_minuten"], puffer=ta.get("puffer_minuten") or 0, belegt=belegt,
                                  feiertage=ft, tz=tz, nicht_vor=jetzt):
                slots.add((sl.ressource_id, sl.beginnt))
    zeitraum = f"{von:%d.%m.%Y} – {bis:%d.%m.%Y}" if bis >= von else "—"
    teil = [x for x in ids if x != projekt_id] or ids
    ohne = sorted(n.replace("_", " ") for pid, n in (await s.execute(select(Projekt.id, Projekt.name).where(Projekt.id.in_(teil)))).all()
                  if pid not in gedeckt)
    if not tage:
        satz = ("Der Zeitraum ist vorbei: „Terminiert bis“ liegt vor dem frühesten Termin." if bis < von else
                "Kein Erkunder ist für dieses Projekt eingeplant – unter Team ein Einsatzfenster anlegen.")
    else:
        satz = f"{_n(tage)} Erkunder-Tage mit {_n(len(slots))} freien Terminen von {zeitraum} ({', '.join(sorted(namen))})."
    if ohne and tage:
        satz += f" Ohne Erkunder: {len(ohne)} von {len(teil)} Teilgebieten – dort kann niemand einen Termin bekommen."
    schritte.append(_schritt(2, "kapazitaet", "Kapazität", "blockiert" if not slots else ("offen" if ohne else "fertig"), satz,
                             [("Erkunder-Tage", _n(tage)), ("Freie Termine", _n(len(slots))), ("Zeitraum", zeitraum),
                              ("Terminiert bis", f"{frist:%d.%m.%Y}" if frist else "offen")]
                             + ([("Ohne Erkunder", ", ".join(ohne))] if ohne and tage else []), "/team", "Zum Team"))

    # 3 Vorlagen – only what a run needs counts toward ready
    vs = {v.art: v for v in (await s.execute(select(Vorlage).where(Vorlage.art.in_([*NOETIG, *WAHLWEISE])))).scalars()}
    def bereit(art: str) -> bool:
        v = vs.get(art)
        return bool(v and v.freigegeben and pruefe(art, v.betreff, v.text, ta["dauer_minuten"]).ok)
    fehlen = [lbl for a, lbl in NOETIG.items() if not bereit(a)]
    optional = [lbl for a, lbl in WAHLWEISE.items() if not bereit(a)]
    schritte.append(_schritt(
        3, "vorlagen", "Vorlagen", "blockiert" if fehlen else "fertig",
        (f"Nicht bereit: {', '.join(fehlen)}. Mails dieser Art bleiben im Postausgang blockiert." if fehlen else
         f"Alle {len(NOETIG)} nötigen Vorlagen sind freigegeben und fehlerfrei.")
        + (f" Wahlweise, noch nicht bereit: {', '.join(optional)}." if optional else ""),
        [("Bereit", f"{len(NOETIG) - len(fehlen)} von {len(NOETIG)}")], "/einstellungen/vorlagen", "Zu den Vorlagen"))

    # 4 Terminplan-Entwurf – counts only, no planning
    e = await terminplan.entwurf(s, projekt_id, werte, jetzt, max_objekte=0)
    uebersprungen = {k: v for k, v in e.uebersprungen.items() if k != "max_erreicht"}
    mit_mail = exists().where(Kontakt.objekt_id == Objekt.id, Kontakt.rolle == "haupt", Kontakt.email.is_not(None), Kontakt.email != "")
    telefon = (await s.execute(select(func.count()).select_from(Objekt).where(
        im, Objekt.erkundung_status == "offen", Objekt.sperre.is_(None), Objekt.we >= werte["erstkontakt_ab_we"],
        ~mit_mail | Objekt.mail_unzustellbar.is_(True)))).scalar_one()
    uebersprungen.pop("kontakt_ist_keine_mailadresse", None)
    gruende = [f"{_n(v)} {terminplan.UEBERSPRUNGEN.get(k, k).rstrip('.')}" for k, v in sorted(uebersprungen.items(), key=lambda x: -x[1])
               if k != "vorgang_laeuft_bereits"]
    schritte.append(_schritt(
        4, "entwurf", "Terminplan entwerfen", "offen" if e.kandidaten else ("blockiert" if "projekt_ruht" in uebersprungen else "fertig"),
        (f"{_n(e.kandidaten)} Objekte warten auf einen Terminvorschlag per Mail." if e.kandidaten else "Kein Objekt wartet auf eine erste Mail.")
        + (" Der Entwurf rechnet den Plan, ohne etwas zu schreiben." if e.kandidaten else ""),
        [("Per Mail", _n(e.kandidaten)), ("Ohne Mail-Adresse", _n(telefon))] + [("Nicht dabei", g) for g in gruende[:4]],
        f"/terminplan?projekt={projekt_id}", "Zum Terminplan"))

    # 5 Freigeben & senden
    mz = dict((await s.execute(select(Postausgang.status, func.count(func.distinct(Postausgang.id))).join(PostausgangObjekt)
                               .join(Objekt, Objekt.id == PostausgangObjekt.objekt_id).where(im).group_by(Postausgang.status))).all())
    leitern = (await s.execute(select(func.count()).select_from(Leiter).join(Objekt, Objekt.id == Leiter.objekt_id).where(
        im, Leiter.beendet.is_(None), Leiter.naechste_faellig.is_not(None)))).scalar_one()
    raus, wartet, blockiert = mz.get("gesendet", 0) + mz.get("simuliert", 0), mz.get("wartet", 0) + mz.get("zurueckgestellt", 0), mz.get("blockiert", 0)
    schritte.append(_schritt(
        5, "versand", "Freigeben & senden", "blockiert" if blockiert else ("offen" if wartet else ("fertig" if raus else "offen")),
        (f"{_n(blockiert)} Mails sind blockiert. " if blockiert else "") +
        (f"{_n(raus)} Mails hinausgegangen, {_n(wartet)} warten auf ihr Sendefenster." if raus or wartet else "Noch keine Mail für dieses Projekt.")
        + (f" {_n(mz.get('ueberholt', 0))} wurden gestoppt, weil eine Antwort oder ein neuer Termin dazwischenkam." if mz.get("ueberholt") else ""),
        [("Laufende Erinnerungen", _n(leitern)), ("Warten", _n(wartet)), ("Hinaus", _n(raus)), ("Blockiert", _n(blockiert))],
        "/postausgang", "Zum Postausgang"))

    # 6 Zusagen
    bz = dict((await s.execute(select(Buchung.status, func.count()).join(Objekt, Objekt.id == Buchung.objekt_id).where(
        im, Buchung.art == "erkundung", Buchung.status.in_(LIVE_BUCHUNG), Buchung.beginnt >= jetzt).group_by(Buchung.status))).all())
    antwort = [g for g, x in GRUENDE.items() if x.antwort]
    offen = (await s.execute(select(func.count()).select_from(Klaerfall).join(Objekt, Objekt.id == Klaerfall.objekt_id).where(
        im, Klaerfall.offen.is_(True), Klaerfall.grund.in_(antwort)))).scalar_one()
    schritte.append(_schritt(
        6, "zusagen", "Zusagen", "offen" if offen else "fertig",
        f"{_n(bz.get('bestaetigt', 0))} kommende Erkundungen sind zugesagt, {_n(bz.get('vorgeschlagen', 0))} Vorschläge warten auf Antwort."
        + (f" {_n(offen)} Antworten von Eigentümern warten auf Sie." if offen else ""),
        [("Zugesagt", _n(bz.get("bestaetigt", 0))), ("Vorgeschlagen", _n(bz.get("vorgeschlagen", 0))), ("Antworten offen", _n(offen))],
        f"/klaerfaelle?projekt={projekt_id}", "Zu den Klärfällen"))

    heute0 = datetime.combine(heute, datetime.min.time(), tz)
    gesendet_heute = (await s.execute(select(func.count()).select_from(Postausgang).where(
        Postausgang.status.in_(RAUS), Postausgang.gesendet_am >= heute0))).scalar_one()
    dauer = (werte.get("terminplan_nachschub") or {}).get(str(projekt_id))
    regeln = [
        {"name": "Antwortfrist", "wert": f"{ta['antwortfrist_tage']} Tage" if ta["antwortfrist_tage"] else "aus",
         "wirkung": f"Ein Vorschlag bleibt {ta['antwortfrist_tage']} Tage für den Eigentümer reserviert, danach wird der Termin wieder frei."
         if ta["antwortfrist_tage"] else "Ein Vorschlag ist nicht reserviert.", "ziel": "/einstellungen/terminarten"},
        {"name": "Wegeplanung", "wert": f"bis {werte['wegeplanung_tage']} Tage" if werte["wegeplanung_tage"] else "aus",
         "wirkung": (f"Eine Erkundung liegt möglichst an einem Tag, an dem der Erkunder schon in der Straße ist – dafür bis zu {werte['wegeplanung_tage']} Tage später."
                     if werte["wegeplanung_tage"] else "Jedes Objekt bekommt den ersten freien Termin, gleich wo es liegt."), "ziel": "/einstellungen/allgemein"},
        {"name": "Sendelimit", "wert": f"{_n(werte['versand']['sendelimit_je_tag'])} je Tag · heute {_n(gesendet_heute)}",
         "wirkung": f"Anfragen und Erinnerungen zählen mit, Bestätigungen und Absagen nicht. Auf Dauer trägt das etwa "
                    f"{_n(werte['versand']['sendelimit_je_tag'] // werte['versand']['max_leitermails_je_runde'])} neue Anfragen je Tag "
                    f"(bis zu {werte['versand']['max_leitermails_je_runde']} Mails je Anfrage).", "ziel": "/einstellungen/versand"},
        {"name": "Versandfenster", "wert": f"{werte['versand']['fenster_von']}–{werte['versand']['fenster_bis']} Uhr",
         "wirkung": "Was außerhalb fällig wird, wartet auf das nächste Fenster.", "ziel": "/einstellungen/versand"},
        {"name": "Laufend fortsetzen", "wert": f"an · höchstens {dauer['max_je_tag']} je Tag" if dauer else "aus",
         "wirkung": "Neue Objekte bekommen täglich von selbst einen Vorschlag." if dauer else "Neue Vorschläge gibt es nur über einen freigegebenen Entwurf.",
         "ziel": f"/terminplan?projekt={projekt_id}"},
    ]
    return {"projekt": {"id": p.id, "name": p.name, "gebiet": p.gebiet, "status": p.status}, "schritte": schritte, "regeln": regeln}
