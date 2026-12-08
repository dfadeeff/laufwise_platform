"""Daily report and Excel export.

A report is a frozen picture of every object on one day (one row per object). Generating again the same day
adds a version; no version is ever changed, and every day stays readable. The project filter is applied when
reading, so one snapshot serves every project. The object export uses the same row builder on live data.

Fixes against Cockpit (docs/paritaet/04 „Tagesreport“, §5 Nr. 12–14):
- every day and version can be opened and downloaded, not only today;
- „Erkundet“ is split into „mit Termin“ and „laut Liste“, so it no longer looks larger than „Zugesagt“
  without explanation;
- the table is one list with Erkundung and Installation side by side, filterable and searchable;
- the Excel has typed cells (dates are dates, numbers are numbers), a frozen header and a filter.
"""
from __future__ import annotations

import io
import json
import uuid
import zlib
from collections import Counter
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (Buchung, Eingang, Erkundung, Klaerfall, Kontakt, Objekt, Postausgang, PostausgangObjekt, Projekt,
                           Protokoll, Ressource, Tagesreport)
from app.domain.lage import LAGE_TEXT
from app.domain.status import LABEL, Status
from app.vorgang import installation, sperren
from app.vorgang.basis import Abgelehnt, protokolliere
from app.vorgang.klaerung import grund_text
from app.vorgang.mails import RAUS

ERKUNDUNG_TEXT = {"offen": "offen", "in_terminierung": "in Terminierung", "terminiert": "terminiert", "erkundet": "erkundet",
                  "nicht_noetig": "ohne Erkundung"}
UHRZEIT = time(5, 0)  # the automatic report of the day


def _status_text(code: str) -> str:
    try:
        return LABEL[Status(code)]
    except ValueError:
        return code


def naechster_schritt(o: Objekt, klaerfall: str | None, email: str | None, telefon: str | None, termin_status: str | None) -> str:
    if o.vorgang_status == "abgelehnt":
        return "Nichts zu tun (abgelehnt)"
    if o.sperre:
        return f"Gesperrt: {sperren.grund_text(o.sperre)}"
    if klaerfall:
        return f"Klärfall prüfen: {klaerfall}"
    if o.vorgang_status == "kontakt_ungueltig" or o.mail_unzustellbar:
        return "Kontakt klären"
    if o.erkundung_status in ("erkundet", "nicht_noetig"):
        return "Installation planen"
    if o.erkundung_status == "terminiert":
        return "Erkundung durchführen"
    if o.erkundung_status == "in_terminierung":
        return "Zusage abwarten" if termin_status == "vorgeschlagen" else "Neuen Vorschlag senden"
    if not email:
        return "Anrufen" if telefon else "Kontakt klären"
    return "Anschreiben (Terminplan)"


async def zeilen_bauen(s: AsyncSession, jetzt: datetime, ids: list[uuid.UUID] | None = None) -> list[dict]:
    """One row per object, from current state. `ids` limits the objects (export of a filtered list)."""
    def nur(q, spalte):
        return q.where(spalte.in_(ids)) if ids is not None else q

    rows = (await s.execute(nur(select(Objekt, Projekt.name).join(Projekt, Projekt.id == Objekt.projekt_id), Objekt.id))).all()
    kontakt = {k.objekt_id: k for k in (await s.execute(nur(select(Kontakt).where(Kontakt.rolle == "haupt"), Kontakt.objekt_id))).scalars()}
    namen = dict((await s.execute(select(Ressource.id, Ressource.name))).all())

    # the booking that matters: the next live one, else the last one that happened
    termin: dict[uuid.UUID, Buchung] = {}
    zugesagt: set[uuid.UUID] = set()
    for b in (await s.execute(nur(select(Buchung).where(Buchung.art == "erkundung",
                                                        Buchung.status.in_(("vorgeschlagen", "bestaetigt", "erledigt"))),
                                  Buchung.objekt_id).order_by(Buchung.beginnt))).scalars():
        if b.status in ("bestaetigt", "erledigt"):
            zugesagt.add(b.objekt_id)
        alt = termin.get(b.objekt_id)
        if b.beginnt > jetzt and b.status != "erledigt":
            if alt is None or alt.beginnt <= jetzt:
                termin[b.objekt_id] = b
        elif alt is None or (alt.beginnt <= jetzt and b.status != "vorgeschlagen"):
            termin[b.objekt_id] = b
    # the installation date that matters, same rule (Standard V1 §4: the site supervision dispatches from this list)
    inst_termin: dict[uuid.UUID, Buchung] = {}
    for b in (await s.execute(nur(select(Buchung).where(Buchung.art == "installation",
                                                        Buchung.status.in_(("vorgeschlagen", "bestaetigt", "erledigt"))),
                                  Buchung.objekt_id).order_by(Buchung.beginnt))).scalars():
        alt = inst_termin.get(b.objekt_id)
        if alt is None or b.status != "vorgeschlagen" or alt.status == "vorgeschlagen":
            inst_termin[b.objekt_id] = b
    tz = ZoneInfo("Europe/Berlin")
    befund = {e.objekt_id: e for e in (await s.execute(nur(select(Erkundung), Erkundung.objekt_id).order_by(Erkundung.erfasst_am))).scalars()}
    klaer: dict[uuid.UUID, str] = {}
    for oid, grund in (await s.execute(nur(select(Klaerfall.objekt_id, Klaerfall.grund).where(Klaerfall.offen.is_(True)),
                                           Klaerfall.objekt_id).order_by(Klaerfall.erstellt_am))).all():
        klaer[oid] = grund_text(grund)
    angeschrieben = set((await s.execute(nur(select(PostausgangObjekt.objekt_id).join(Postausgang).where(
        Postausgang.art.like("erkundung_%"), Postausgang.status.in_(RAUS)), PostausgangObjekt.objekt_id))).scalars())
    aktiv = dict((await s.execute(nur(select(Protokoll.objekt_id, func.max(Protokoll.zeit)).where(Protokoll.objekt_id.is_not(None))
                                      .group_by(Protokoll.objekt_id), Protokoll.objekt_id))).all())

    out = []
    for o, projekt in rows:
        k, b, e, ib = kontakt.get(o.id), termin.get(o.id), befund.get(o.id), inst_termin.get(o.id)
        email, telefon = (k.email if k else None), (k.telefon if k else None)
        ts = None
        if b:
            ts = "abgelaufen" if b.status == "vorgeschlagen" and b.reserviert_bis and b.reserviert_bis < jetzt else b.status
        erkundet = o.erkundung_status == "erkundet"
        out.append({
            "id": str(o.id), "oxg_id": o.extern_id, "projekt_id": str(o.projekt_id), "projekt": projekt.replace("_", " "),
            "strasse": o.strasse, "plz": o.plz, "ort": o.ort, "we": o.we,
            "kontakt": (k.name or k.firma) if k else None, "email": email, "telefon": telefon,
            "status": o.status, "status_text": _status_text(o.status), "lage_text": LAGE_TEXT.get(o.lage, o.lage),
            "erkundung": o.erkundung_status, "erkundung_text": ERKUNDUNG_TEXT.get(o.erkundung_status, o.erkundung_status),
            "termin": b.beginnt.isoformat() if b else None, "termin_ende": b.endet.isoformat() if b else None, "termin_status": ts,
            "erkunder": namen.get(b.ressource_id) if b else None,
            "installation_text": INSTALLATION_TEXT.get(o.installation_status, o.installation_status),
            "installationstermin": installation._text(ib, tz) + ("" if ib.status == "bestaetigt" else f" ({TERMINSTATUS.get(ib.status, ib.status)})")
            if ib else None,
            "trupp": namen.get(ib.ressource_id) if ib else None,
            "aushang": (f"hängt seit {ib.ausgehaengt_am.astimezone(tz):%d.%m.}" if ib.ausgehaengt_am else "fehlt")
            if ib and ib.status == "bestaetigt" else None,
            "we_bestaetigt": e.we_bestaetigt if e else None, "aufwand": e.aufwand_stunden if e else None,
            "zugang": {"erfasst": "ja", "kein_zugang": "nein"}.get(o.erkundung_ergebnis),
            "notiz": e.notiz if e else None,
            "naechster_schritt": naechster_schritt(o, klaer.get(o.id), email, telefon, ts),
            "klaerfall": klaer.get(o.id), "sperre": sperren.grund_text(o.sperre) if o.sperre else None,
            "letzte_aktivitaet": aktiv[o.id].isoformat() if o.id in aktiv else None,
            # flags for the Erkundung figures (counted per filter when read)
            "angeschrieben": o.id in angeschrieben, "zugesagt": o.id in zugesagt,
            "erkundet_quelle": ("termin" if e else "liste") if erkundet else None,
            "ergebnis_fehlt": bool(b and b.status == "bestaetigt" and b.endet < jetzt
                                   and o.erkundung_ergebnis not in ("erfasst", "kein_zugang")),
        })
    out.sort(key=lambda r: (r["projekt"], r["strasse"], r["plz"]))
    return out


# An owner's yes to a survey appointment: ours writes buchung_bestaetigt, the Cockpit archive erkundung_terminiert.
ZUSAGE = ("buchung_bestaetigt", "erkundung_terminiert")

async def _erledigt(s: AsyncSession, von: datetime, bis: datetime) -> list[str]:
    """What happened by itself on the day before (all projects)."""
    arten = dict((await s.execute(select(Protokoll.art, func.count()).where(Protokoll.zeit >= von, Protokoll.zeit < bis)
                                  .group_by(Protokoll.art))).all())
    mails = (await s.execute(select(func.count()).select_from(Postausgang).where(
        Postausgang.status.in_(RAUS), Postausgang.gesendet_am >= von, Postausgang.gesendet_am < bis))).scalar_one()
    teile = [
        (mails, "Mails hinausgegangen (bis Microsoft 365 verbunden ist: simuliert)"),
        (sum(arten.get(a, 0) for a in ZUSAGE), "Erkundungstermine zugesagt"),
        (arten.get("erkundung_erfasst", 0), "Erkundungen erfasst"),
        (arten.get("erinnerung_eingereiht", 0), "Erinnerungen eingereiht"),
        (arten.get("import_lauf", 0), "Listen importiert"),
    ]
    return [f"{n} {text}" for n, text in teile if n]


LEISTUNG_TAGE = 28


async def leistung(s: AsyncSession, bis: datetime, tz: ZoneInfo) -> dict:
    """Four figures over the last 28 days before `bis` (audit 06 wave 4). Kept apart from „automatisch erledigt“,
    and None when the window has no data, so nobody reads a 0 that was never measured."""
    from app.db.models import PostausgangObjekt, Ressource
    from app.vorgang.planung import _strasse
    von = bis - timedelta(days=LEISTUNG_TAGE)
    rows = (await s.execute(select(Buchung.ressource_id, Buchung.beginnt, Buchung.endet, Objekt.strasse, Ressource.stunden_je_tag)
                            .join(Objekt, Objekt.id == Buchung.objekt_id).join(Ressource, Ressource.id == Buchung.ressource_id)
                            .where(Buchung.art == "erkundung", Buchung.status.in_(("bestaetigt", "erledigt")),
                                   Buchung.beginnt >= von, Buchung.beginnt < bis))).all()
    tage: dict[tuple, dict] = {}
    for rid, beginnt, endet, strasse, stunden in rows:
        t = tage.setdefault((rid, beginnt.astimezone(tz).date()), {"strassen": set(), "minuten": 0, "stunden": stunden or 8})
        t["strassen"].add(_strasse(strasse))
        t["minuten"] += (endet - beginnt).total_seconds() / 60
    strassen = round(sum(len(t["strassen"]) for t in tage.values()) / len(tage), 2) if tage else None
    auslastung = round(sum(t["minuten"] for t in tage.values()) / sum(t["stunden"] * 60 for t in tage.values()), 3) if tage else None

    # requests old enough to have had six days for an answer
    erste = (select(Protokoll.objekt_id, func.min(Protokoll.zeit).label("zeit")).where(Protokoll.art == "erkundung_angefragt")
             .group_by(Protokoll.objekt_id).subquery())
    angefragt = (await s.execute(select(erste.c.objekt_id, erste.c.zeit).where(
        erste.c.zeit >= von - timedelta(days=6), erste.c.zeit < bis - timedelta(days=6)))).all()
    binnen = None
    if angefragt:
        zusagen = {}
        for oid, zeit in (await s.execute(select(Protokoll.objekt_id, Protokoll.zeit).where(
                Protokoll.art.in_(ZUSAGE), Protokoll.objekt_id.in_([a for a, _ in angefragt])))).all():
            zusagen.setdefault(oid, []).append(zeit)
        treffer = sum(1 for oid, zeit in angefragt if any(zeit <= z <= zeit + timedelta(days=6) for z in zusagen.get(oid, [])))
        binnen = round(treffer / len(angefragt), 3)

    n_zusagen = (await s.execute(select(func.count()).select_from(Protokoll).where(
        Protokoll.art.in_(ZUSAGE), Protokoll.zeit >= von, Protokoll.zeit < bis))).scalar_one()
    n_mails = (await s.execute(select(func.count(func.distinct(Postausgang.id))).select_from(Postausgang)
                               .join(PostausgangObjekt, PostausgangObjekt.postausgang_id == Postausgang.id)
                               .where(Postausgang.status.in_(RAUS), Postausgang.gesendet_am >= von, Postausgang.gesendet_am < bis))).scalar_one()
    return {"tage": LEISTUNG_TAGE, "strassen_je_erkunder_tag": strassen, "auslastung": auslastung,
            "zusage_binnen_6_tagen": binnen, "mails_je_zusage": round(n_mails / n_zusagen, 2) if n_zusagen else None}


async def erzeugen(s: AsyncSession, werte: dict, jetzt: datetime, akteur: str, erwartet: int | None) -> Tagesreport:
    tz = ZoneInfo(werte["zeitzone"])
    tag = jetzt.astimezone(tz).date()
    letzte = (await s.execute(select(func.max(Tagesreport.version)).where(Tagesreport.datum == tag))).scalar() or 0
    if erwartet is not None and erwartet != letzte + 1:
        raise Abgelehnt("veraltet", "Inzwischen hat jemand den Report erzeugt. Der aktuelle Stand ist neu geladen.")
    zeilen = await zeilen_bauen(s, jetzt)
    tag0 = datetime.combine(tag, time.min, tz)
    blockiert = (await s.execute(select(func.count()).select_from(Postausgang).where(Postausgang.status == "blockiert",
                                                                                      Postausgang.quelle == "tli"))).scalar_one()
    unzugeordnet = (await s.execute(select(func.count()).select_from(Eingang).where(Eingang.objekt_id.is_(None),
                                                                                    Eingang.sichtung.is_(None)))).scalar_one()
    kopf = {"erledigt": await _erledigt(s, tag0 - timedelta(days=1), tag0), "blockiert": blockiert, "unzugeordnet": unzugeordnet,
            "leistung": await leistung(s, tag0, tz)}
    r = Tagesreport(id=uuid.uuid4(), datum=tag, version=letzte + 1, erzeugt_am=jetzt, erzeugt_von=akteur, kopf=kopf,
                    zeilen=zlib.compress(json.dumps(zeilen, ensure_ascii=False).encode(), 6))
    s.add(r)
    await s.flush()
    await protokolliere(s, jetzt, "tagesreport_erzeugt", akteur, None, vorher=None, nachher=f"v{r.version}",
                        datum=tag.isoformat(), version=r.version, objekte=len(zeilen))
    return r


async def tagesreport_tick(s: AsyncSession, werte: dict, jetzt: datetime) -> str:
    """The automatic report: from 05:00 local time, once a day, if nobody made one yet."""
    lokal = jetzt.astimezone(ZoneInfo(werte["zeitzone"]))
    if lokal.time() < UHRZEIT:
        return "zu_frueh"
    if (await s.execute(select(Tagesreport.id).where(Tagesreport.datum == lokal.date()).limit(1))).first():
        return "schon_da"
    await erzeugen(s, werte, jetzt, "System", None)
    return "erzeugt"


# ------------------------------------------------------------------- reading ---

async def laden(s: AsyncSession, datum: date | None, version: int | None) -> Tagesreport:
    q = select(Tagesreport)
    if datum:
        q = q.where(Tagesreport.datum == datum)
    if version:
        q = q.where(Tagesreport.version == version)
    r = (await s.execute(q.order_by(Tagesreport.datum.desc(), Tagesreport.version.desc()).limit(1))).scalar_one_or_none()
    if r is None:
        raise Abgelehnt("kein_report", "Für diesen Tag wurde noch kein Tagesreport erzeugt.", 404)
    return r


def zeilen(r: Tagesreport, projekt_ids: list[uuid.UUID] | None) -> list[dict]:
    alle = json.loads(zlib.decompress(r.zeilen))
    if projekt_ids is None:
        return alle
    ids = {str(x) for x in projekt_ids}
    return [z for z in alle if z["projekt_id"] in ids]


def kennzahlen(z: list[dict]) -> dict:
    erk = Counter(x["erkundet_quelle"] for x in z if x["erkundet_quelle"])
    return {
        "objekte": len(z), "status": dict(Counter(x["status"] for x in z)),
        "erkundung": {"angeschrieben": sum(x["angeschrieben"] for x in z), "zugesagt": sum(x["zugesagt"] for x in z),
                      "erkundet_termin": erk.get("termin", 0), "erkundet_liste": erk.get("liste", 0),
                      "ohne_zugang": sum(1 for x in z if x["zugang"] == "nein"),
                      "ergebnisse_fehlen": sum(x["ergebnis_fehlt"] for x in z)},
    }


def _zahl(n: int, eins: str, viele: str) -> str:
    return eins if n == 1 else viele.replace("{n}", f"{n:,}".replace(",", "."))


def braucht_dich(kopf: dict, z: list[dict], stand: datetime) -> list[dict]:
    out = []
    n = sum(1 for x in z if x["klaerfall"] and not x["sperre"])
    if n:
        out.append({"satz": _zahl(n, "1 Objekt hat einen offenen Klärfall.", "{n} Objekte haben einen offenen Klärfall."), "ziel": "/klaerfaelle"})
    n = sum(x["ergebnis_fehlt"] for x in z)
    if n:
        out.append({"satz": _zahl(n, "1 Erkundung ist vorbei, das Ergebnis fehlt noch.", "{n} Erkundungen sind vorbei, das Ergebnis fehlt noch."), "ziel": "/"})
    n = sum(1 for x in z if x["sperre"] and x["termin_status"] == "bestaetigt" and datetime.fromisoformat(x["termin"]) > stand)
    if n:
        out.append({"satz": _zahl(n, "1 gesperrtes Objekt hat einen bestätigten Termin – bitte prüfen.",
                                  "{n} gesperrte Objekte haben einen bestätigten Termin – bitte prüfen."), "ziel": "/sperren"})
    if n := kopf.get("blockiert", 0):
        out.append({"satz": _zahl(n, "1 Mail im Postausgang ist blockiert (alle Projekte).", "{n} Mails im Postausgang sind blockiert (alle Projekte)."),
                    "ziel": "/postausgang?status=blockiert"})
    if n := kopf.get("unzugeordnet", 0):
        out.append({"satz": _zahl(n, "1 Mail im Posteingang gehört noch zu keinem Objekt (alle Projekte).",
                                  "{n} Mails im Posteingang gehören noch zu keinem Objekt (alle Projekte)."), "ziel": "/posteingang"})
    return out


def filtern(z: list[dict], ansicht: str | None, q: str | None, status: str | None) -> list[dict]:
    if ansicht == "termine":
        z = [x for x in z if x["termin"]]
    elif ansicht == "handeln":
        z = [x for x in z if x["naechster_schritt"].startswith(("Klärfall", "Kontakt", "Anrufen", "Erkundung durchführen"))
             or x["ergebnis_fehlt"]]
    if status:
        z = [x for x in z if x["status"] == status]
    if q and q.strip():
        t = q.strip().lower()
        z = [x for x in z if t in " ".join(str(x[k] or "") for k in ("strasse", "plz", "ort", "kontakt", "email", "telefon", "oxg_id",
                                                                       "erkunder", "naechster_schritt")).lower()]
    return z


async def tage(s: AsyncSession) -> list[dict]:
    rows = (await s.execute(select(Tagesreport.datum, Tagesreport.version, Tagesreport.erzeugt_am, Tagesreport.erzeugt_von)
                            .order_by(Tagesreport.datum.desc(), Tagesreport.version.desc()))).all()
    return [{"datum": d, "version": v, "erzeugt_am": t, "erzeugt_von": w} for d, v, t, w in rows]


# --------------------------------------------------------------------- Excel ---

INSTALLATION_TEXT = {"gesperrt": "nicht freigegeben", "offen": "freigegeben", "in_terminierung": "angefragt", "terminiert": "Termin steht",
                     "erledigt": "installiert", "zugang_gescheitert": "kein Zugang"}

SPALTEN = [  # (key, Überschrift, Breite)
    ("oxg_id", "OXG-ID", 11), ("strasse", "Straße", 28), ("plz", "PLZ", 7), ("ort", "Ort", 14), ("we", "WE", 5),
    ("projekt", "Projekt", 22), ("kontakt", "Kontakt", 26), ("email", "E-Mail", 28), ("telefon", "Telefon", 16),
    ("status_text", "Status", 18), ("lage_text", "Lage", 34), ("erkundung_text", "Erkundung", 16), ("termin", "Termin", 17),
    ("termin_status", "Terminstatus", 13), ("erkunder", "Erkunder", 18),
    ("installation_text", "Installation", 18), ("installationstermin", "Installationstermin", 36), ("trupp", "Trupp", 12),
    ("aushang", "Aushang", 14), ("we_bestaetigt", "WE bestätigt", 8),
    ("aufwand", "Aufwand (h)", 8), ("zugang", "Zugang", 8), ("naechster_schritt", "Nächster Schritt", 34),
    ("klaerfall", "Klärfall", 30), ("sperre", "Sperre", 24), ("letzte_aktivitaet", "Letzte Aktivität", 17), ("notiz", "Notiz", 40),
    ("id", "ID", 38),
]
TERMINSTATUS = {"vorgeschlagen": "vorgeschlagen", "bestaetigt": "bestätigt", "erledigt": "erledigt", "abgelaufen": "abgelaufen"}
KOPF_FUELLUNG = PatternFill("solid", fgColor="1F2937")


def xlsx(titel: str, zeilen_: list[dict], tz: ZoneInfo, *, kennzahlen_: dict | None = None, hinweise: list[str] | None = None) -> bytes:
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Objekte")
    for i, (_, _, breite) in enumerate(SPALTEN, start=1):
        ws.column_dimensions[get_column_letter(i)].width = breite
    ws.freeze_panes = "C3"
    ws.append([titel])
    kopf = []
    for _, text, _ in SPALTEN:
        c = WriteOnlyCell(ws, value=text)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), KOPF_FUELLUNG
        kopf.append(c)
    ws.append(kopf)
    for z in zeilen_:
        werte = []
        for key, _, _ in SPALTEN:
            v = z.get(key)
            if key in ("termin", "letzte_aktivitaet") and v:
                v = datetime.fromisoformat(v).astimezone(tz).replace(tzinfo=None)  # a real date cell, local time
            elif key == "termin_status" and v:
                v = TERMINSTATUS.get(v, v)
            werte.append(v)
        ws.append(werte)
    ws.auto_filter.ref = f"A2:{get_column_letter(len(SPALTEN))}{len(zeilen_) + 2}"

    if kennzahlen_ is not None:
        k = wb.create_sheet("Kennzahlen")
        k.column_dimensions["A"].width, k.column_dimensions["B"].width = 44, 12
        k.append([titel])
        k.append([])
        k.append(["Objekte", kennzahlen_["objekte"]])
        for code, n in sorted(kennzahlen_["status"].items(), key=lambda x: -x[1]):
            k.append([f"Status: {_status_text(code)}", n])
        k.append([])
        e = kennzahlen_["erkundung"]
        for text, key in (("Erkundung angeschrieben", "angeschrieben"), ("Zusagen", "zugesagt"),
                          ("Erkundet mit Termin", "erkundet_termin"), ("Erkundet laut Liste", "erkundet_liste"),
                          ("Ohne Zugang", "ohne_zugang"), ("Ergebnis fehlt", "ergebnisse_fehlen")):
            k.append([text, e[key]])
        if hinweise:
            k.append([])
            k.append(["Am Vortag automatisch erledigt (alle Projekte)"])
            for h in hinweise:
                k.append([h])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()

