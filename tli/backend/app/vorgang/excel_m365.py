"""Status back into the customer's Excel lists (stage 4d). Like the calendar: a reconciler, not hooks.

  should be = what our database says about each object (domain/excel_rueck.soll)
  is        = the list as downloaded this pass
  each difference = a write (runbook excel_zelle) — or, where a person typed something else, a conflict
                    for the office (`ExcelKonflikt`), decided once and remembered.

Guards, in order: the calendar of changes is a preview the office has seen (rules changed → off until a new
preview); a person's value is never overwritten without a decision; formulas never; rows painted by a table
style or conditional formatting never; a row colour never goes down the legend. No database lock is held
while Graph is called.
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import anyio
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import excel_rueck as dom
from app.db.models import Buchung, ExcelKonflikt, ExcelZelle, ExcelZiel, Klaerfall, Kontakt, Objekt
from app.m365 import excel as mx
from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar
from app.vorgang.basis import Abgelehnt, protokolliere

JE_LAUF = 100  # writes per file and pass; the rest follows a minute later
VORSCHAU_GILT = timedelta(hours=24)
VORSCHAU_ZEILEN = 300


@dataclass
class Zeile:
    objekt_id: str
    adresse: str
    feld: str
    spalte: str
    zelle: str
    ist: str | None
    soll: str | None
    urteil: str  # schreiben | unveraendert | konflikt | behalten | formel | fremd | zeile_unklar | spalte_fehlt | hoeher | design
    bereiche: tuple[str, ...] = ()


# ----------------------------------------------------------------------------- facts ---

async def _fakten(s: AsyncSession, anker: list[str]) -> list[tuple[Objekt, dom.Fakten]]:
    if not anker:
        return []
    os_ = list((await s.execute(select(Objekt).where(Objekt.extern_id.in_(anker)))).scalars())
    ids = [o.id for o in os_]
    beginn = {(oid, art): t for oid, art, t in (await s.execute(
        select(Buchung.objekt_id, Buchung.art, func.min(Buchung.beginnt))
        .where(Buchung.objekt_id.in_(ids), Buchung.status == "bestaetigt").group_by(Buchung.objekt_id, Buchung.art))).all()}
    tel = set((await s.execute(select(Kontakt.objekt_id).where(Kontakt.objekt_id.in_(ids), Kontakt.telefon.is_not(None)))).scalars())
    offen = set((await s.execute(select(Klaerfall.objekt_id).where(Klaerfall.objekt_id.in_(ids), Klaerfall.offen.is_(True)))).scalars())
    return [(o, dom.Fakten(o.erkundung_status, o.installation_status, o.vorgang_status, o.mail_unzustellbar, o.id in tel,
                           beginn.get((o.id, "erkundung")), beginn.get((o.id, "installation")), o.id in offen)) for o in os_]


# ------------------------------------------------------------------------------ plan ---

def _plan(z: ExcelZiel, b: mx.Blatt, fakten, zellen: dict, entschieden: dict, tz: ZoneInfo) -> list[Zeile]:
    out: list[Zeile] = []
    for o, f in fakten:
        adresse = f"{o.strasse}, {o.plz} {o.ort}"
        zeilen = b.anker.get(o.extern_id, [])
        if not zeilen:
            continue
        for r in z.regeln:
            soll = dom.soll(f, r["feld"], r["format"], tz)
            c = b.kopf.get(r["spalte"])
            if len(zeilen) > 1:
                out.append(Zeile(str(o.id), adresse, r["feld"], r["spalte"], "–", None, soll, "zeile_unklar"))
                continue
            if c is None:
                out.append(Zeile(str(o.id), adresse, r["feld"], r["spalte"], "–", None, soll, "spalte_fehlt"))
                continue
            roh = b.werte.get((zeilen[0], c))
            ist = dom.normal(roh)
            u = dom.urteil_zelle(ist, soll, zellen.get((o.id, r["feld"])), eigen=bool(r.get("eigen")), formel=dom.ist_formel(roh))
            if u == "konflikt" and (e := entschieden.get((o.id, r["feld"]))) and e.soll == soll:
                u = "schreiben" if e.status == "ueberschreiben" else "behalten"
            out.append(Zeile(str(o.id), adresse, r["feld"], r["spalte"], f"{get_column_letter(c)}{zeilen[0]}", ist, soll, u))
        if z.farben_aktiv and len(zeilen) == 1:
            zeile, a = zeilen[0], b.kopf[z.anker_spalte]
            ist = b.fuell(zeile, a)
            bed = dom.soll_bedeutung(f)
            soll = dom.hex_norm(z.farben.get(bed)) if bed else None
            u = dom.urteil_farbe(ist, soll, zellen.get((o.id, dom.FARBE_FELD)), z.farben, design=zeile in b.design)
            if u == "konflikt" and (e := entschieden.get((o.id, dom.FARBE_FELD))) and e.soll == soll:
                u = "schreiben" if e.status == "ueberschreiben" else "behalten"
            # cells someone coloured on their own stay as they are
            abweichend = {c for c in range(1, b.letzte_spalte + 1) if b.fuell(zeile, c) != ist}
            out.append(Zeile(str(o.id), adresse, dom.FARBE_FELD, "Zeilenfarbe", f"{get_column_letter(a)}{zeile}", ist, soll, u,
                             tuple(dom.bereiche(zeile, b.letzte_spalte, abweichend))))
    return out


async def _lesen(sm: async_sessionmaker, g: Graph, zid: uuid.UUID, werte: dict, jetzt: datetime) -> tuple[ExcelZiel, list[Zeile], mx.Blatt]:
    async with sm() as s:
        z = await s.get(ExcelZiel, zid)
    try:
        daten = await anyio.to_thread.run_sync(lambda: mx.laden(g, z.drive_id, z.item_id))
        b = await anyio.to_thread.run_sync(lambda: mx.lesen(daten, z.blatt, z.anker_spalte))
    except (GraphFehler, GraphNichtErreichbar, ValueError) as x:
        async with sm() as s, s.begin():
            zz = (await s.execute(select(ExcelZiel).where(ExcelZiel.id == zid).with_for_update())).scalar_one()
            zz.letzter_fehler, zz.fehler_am = str(x), jetzt
        raise Abgelehnt("excel_nicht_lesbar", f"Die Liste ließ sich nicht lesen: {x}")
    async with sm() as s:
        fakten = await _fakten(s, list(b.anker))
        zellen = {(x.objekt_id, x.feld): x.wert for x in (await s.execute(select(ExcelZelle).where(ExcelZelle.ziel_id == zid))).scalars()}
        entschieden = {(k.objekt_id, k.feld): k for k in (await s.execute(select(ExcelKonflikt).where(
            ExcelKonflikt.ziel_id == zid, ExcelKonflikt.status.in_(("excel_behalten", "ueberschreiben")))
            .order_by(ExcelKonflikt.entschieden_am))).scalars()}  # the latest decision per cell wins
    plan = _plan(z, b, fakten, zellen, entschieden, ZoneInfo(werte["zeitzone"]))
    async with sm() as s, s.begin():
        zz = (await s.execute(select(ExcelZiel).where(ExcelZiel.id == zid).with_for_update())).scalar_one()
        zz.gelesen_am, zz.letzter_fehler, zz.fehler_am = jetzt, None, None
    return z, plan, b


def _zaehler(plan: list[Zeile]) -> dict[str, int]:
    return dict(Counter((("farbe_" if p.feld == dom.FARBE_FELD else "") + p.urteil) for p in plan))


# ---------------------------------------------------------------------------- preview ---

async def vorschau(sm: async_sessionmaker, g: Graph, zid: uuid.UUID, werte: dict, jetzt: datetime) -> dict:
    """Reads the list, writes nothing. Enabling needs a preview of the current rules (≤ 24 h)."""
    z, plan, b = await _lesen(sm, g, zid, werte, jetzt)
    zugriff = await anyio.to_thread.run_sync(lambda: mx.zugriff(g, z.drive_id, z.item_id))
    fehlend = [r["spalte"] for r in z.regeln if r["spalte"] not in b.kopf]
    neu = {sp: f"{get_column_letter(b.letzte_spalte + i + 1)}1" for i, sp in enumerate(fehlend)}
    v = {"zugriff": zugriff, "zaehler": _zaehler(plan), "objekte": len({p.objekt_id for p in plan}), "neue_spalten": neu,
         "zeilen": [asdict(p) for p in plan if p.urteil not in ("unveraendert",)][:VORSCHAU_ZEILEN]}
    async with sm() as s, s.begin():
        zz = (await s.execute(select(ExcelZiel).where(ExcelZiel.id == zid).with_for_update())).scalar_one()
        zz.vorschau, zz.vorschau_am, zz.vorschau_stand = v, jetzt, zz.regeln_stand
    return v


def vorschau_frisch(z: ExcelZiel, jetzt: datetime) -> bool:
    return z.vorschau_stand == z.regeln_stand and z.vorschau_am is not None and jetzt - z.vorschau_am <= VORSCHAU_GILT


# ----------------------------------------------------------------------------- the pass ---

async def _konflikte(s: AsyncSession, zid: uuid.UUID, plan: list[Zeile], jetzt: datetime) -> int:
    neu = 0
    offen = {(k.objekt_id, k.feld): k for k in (await s.execute(select(ExcelKonflikt).where(
        ExcelKonflikt.ziel_id == zid, ExcelKonflikt.status == "offen").with_for_update())).scalars()}
    jetzt_konflikt = set()
    for p in plan:
        if p.urteil != "konflikt":
            continue
        key = (uuid.UUID(p.objekt_id), p.feld)
        jetzt_konflikt.add(key)
        if (k := offen.get(key)) is not None:
            if (k.ist, k.soll, k.zelle) != (p.ist, p.soll, p.zelle):
                k.ist, k.soll, k.zelle, k.version = p.ist, p.soll, p.zelle, k.version + 1
            continue
        s.add(ExcelKonflikt(id=uuid.uuid4(), ziel_id=zid, objekt_id=key[0], feld=p.feld, spalte=p.spalte, zelle=p.zelle,
                            ist=p.ist, soll=p.soll, status="offen", erstellt_am=jetzt, version=1))
        neu += 1
    for key, k in offen.items():
        if key not in jetzt_konflikt:  # settled by itself (status moved on, or someone fixed the cell)
            k.status, k.entschieden_am, k.entschieden_durch, k.version = "erledigt", jetzt, "System", k.version + 1
    return neu


async def _zeile_unklar(s: AsyncSession, z: ExcelZiel, plan: list[Zeile], jetzt: datetime) -> None:
    for oid in {p.objekt_id for p in plan if p.urteil == "zeile_unklar" and p.soll}:
        da = (await s.execute(select(Klaerfall.id).where(Klaerfall.grund == "m365_zeile_unklar", Klaerfall.offen.is_(True),
                                                         Klaerfall.objekt_id == uuid.UUID(oid)))).first()
        if not da:
            s.add(Klaerfall(id=uuid.uuid4(), objekt_id=uuid.UUID(oid), grund="m365_zeile_unklar", offen=True, erstellt_am=jetzt,
                            text=f"Mehrere Zeilen mit dieser OXG-ID in „{z.name}“, Blatt „{z.blatt}“ – Termin dort von Hand eintragen.",
                            details={"ziel_id": str(z.id)}, quelle="tli", version=1))


async def ziel_abgleichen(sm: async_sessionmaker, g: Graph, zid: uuid.UUID, werte: dict, jetzt: datetime) -> dict:
    try:
        z, plan, _ = await _lesen(sm, g, zid, werte, jetzt)
    except Abgelehnt as x:
        return {"nicht_lesbar": 1, "grund": x.satz}  # type: ignore[dict-item]
    async with sm() as s, s.begin():
        neu = await _konflikte(s, zid, plan, jetzt)
        await _zeile_unklar(s, z, plan, jetzt)
    out: Counter = Counter({"konflikt_neu": neu} if neu else {})
    for p in [p for p in plan if p.urteil == "schreiben"][:JE_LAUF]:
        w = mx.Schreiben("farbe" if p.feld == dom.FARBE_FELD else "wert", p.zelle, p.ist, p.soll, p.bereiche)
        e = await anyio.to_thread.run_sync(lambda w=w: mx.schreiben(g, z.drive_id, z.item_id, z.blatt, w))
        out[e.status] += 1
        if e.status != "ok":
            continue
        oid = uuid.UUID(p.objekt_id)
        async with sm() as s, s.begin():
            await s.execute(pg_insert(ExcelZelle).values(ziel_id=zid, objekt_id=oid, feld=p.feld, wert=p.soll, geschrieben_am=jetzt)
                            .on_conflict_do_update(index_elements=["ziel_id", "objekt_id", "feld"], set_={"wert": p.soll, "geschrieben_am": jetzt}))
            for k in (await s.execute(select(ExcelKonflikt).where(ExcelKonflikt.ziel_id == zid, ExcelKonflikt.objekt_id == oid,
                                                                    ExcelKonflikt.feld == p.feld, ExcelKonflikt.status == "ueberschreiben"))).scalars():
                k.status, k.version = "erledigt", k.version + 1
            await protokolliere(s, jetzt, "excel_geschrieben", "System", oid, p.ist or None, p.soll or None, datei=z.name, blatt=z.blatt,
                                zelle=p.zelle, spalte=p.spalte, ziel_id=zid, beleg=[e.beleg])
            zz = (await s.execute(select(ExcelZiel).where(ExcelZiel.id == zid).with_for_update())).scalar_one()
            zz.geschrieben_am = jetzt
    return dict(out)


async def excel_tick(sm: async_sessionmaker, g: Graph | None, werte: dict, jetzt: datetime) -> dict:
    if g is None or not werte["m365"]["excel"]:
        return {}
    async with sm() as s:
        ids = list((await s.execute(select(ExcelZiel.id).where(ExcelZiel.aktiv.is_(True)).order_by(ExcelZiel.name))).scalars())
    return {str(i): await ziel_abgleichen(sm, g, i, werte, jetzt) for i in ids}


# ---------------------------------------------------------------------- office actions ---

async def _ziel(s: AsyncSession, zid: uuid.UUID, version: int) -> ExcelZiel:
    z = (await s.execute(select(ExcelZiel).where(ExcelZiel.id == zid).with_for_update())).scalar_one_or_none()
    if z is None:
        raise Abgelehnt("nicht_gefunden", "Diese Liste gibt es nicht.", 404)
    if z.version != version:
        raise Abgelehnt("veraltet", "Die Liste wurde inzwischen geändert. Bitte neu laden.")
    return z


def regeln_pruefen(regeln: list[dict], farben: dict[str, str]) -> dict[str, str]:
    f: dict[str, str] = {}
    spalten = [(r.get("spalte") or "").strip() for r in regeln]
    if not regeln:
        f["regeln"] = "Bitte mindestens eine Spalte zuordnen."
    if any(not x for x in spalten):
        f["regeln"] = "Bitte den Spaltenkopf so eintragen, wie er in Excel steht."
    elif len(set(spalten)) != len(spalten):
        f["regeln"] = "Jede Spalte nur einmal zuordnen."
    for r in regeln:
        if r.get("feld") not in dom.FELDER or r.get("format") not in dom.FELDER.get(r.get("feld"), ("", ()))[1]:
            f["regeln"] = "Feld oder Format passt nicht."
    for b, h in farben.items():
        if b not in dom.BEDEUTUNGEN or dom.hex_norm(h) is None:
            f["farben"] = "Eine Farbe ist kein Hex-Wert wie #92D050 (Weiß zählt als keine Farbe)."
    if len({dom.hex_norm(h) for h in farben.values()}) != len(farben):
        f["farben"] = "Zwei Bedeutungen haben dieselbe Farbe."
    return f


async def regeln_speichern(s: AsyncSession, zid: uuid.UUID, version: int, anker: str, regeln: list[dict], farben: dict[str, str],
                           farben_aktiv: bool, jetzt: datetime, akteur: str) -> ExcelZiel:
    from app.vorgang.aktionen import Feldfehler
    z = await _ziel(s, zid, version)
    regeln = [{"spalte": r["spalte"].strip(), "feld": r["feld"], "format": r["format"], "eigen": r["spalte"].strip().endswith("(Assistent)")}
              for r in regeln]
    if f := regeln_pruefen(regeln, farben):
        raise Feldfehler(f)
    if not anker.strip():
        raise Feldfehler({"anker_spalte": "Bitte die Spalte mit der OXG-Objekt-ID angeben."})
    war = z.aktiv
    z.anker_spalte, z.regeln, z.farben, z.farben_aktiv = anker.strip(), regeln, {b: dom.hex_norm(h) for b, h in farben.items()}, farben_aktiv
    z.regeln_stand, z.aktiv, z.version = z.regeln_stand + 1, False, z.version + 1  # new rules → new preview before writing
    await protokolliere(s, jetzt, "excel_regeln_geaendert", akteur, None, "an" if war else "aus", "aus", datei=z.name, blatt=z.blatt)
    return z


async def schalten(s: AsyncSession, zid: uuid.UUID, version: int, aktiv: bool, jetzt: datetime, akteur: str) -> ExcelZiel:
    z = await _ziel(s, zid, version)
    if aktiv and not vorschau_frisch(z, jetzt):
        raise Abgelehnt("vorschau_fehlt", "Bitte zuerst die Vorschau zu den aktuellen Regeln ansehen (sie gilt 24 Stunden).")
    if aktiv and (z.vorschau or {}).get("zugriff") == "lesen":
        raise Abgelehnt("nur_lesen", "Das Konto darf diese Datei nur lesen. Bitte die Datei mit Bearbeitungsrecht freigeben "
                                     "und danach die Vorschau neu ansehen.")
    if aktiv and (z.vorschau or {}).get("neue_spalten"):
        raise Abgelehnt("spalten_fehlen", "In der Liste fehlen noch Spalten. Bitte zuerst anlegen oder die Zuordnung ändern.")
    z.aktiv, z.version = aktiv, z.version + 1
    await protokolliere(s, jetzt, "excel_rueckschreiben_an" if aktiv else "excel_rueckschreiben_aus", akteur, None, datei=z.name, blatt=z.blatt)
    return z


async def spalten_anlegen(sm: async_sessionmaker, g: Graph, zid: uuid.UUID, version: int, werte: dict, jetzt: datetime, akteur: str) -> dict:
    """Writes the missing headers into row 1, right of the last column — the places the preview showed.
    Only the assistant's own columns; a customer column is never invented."""
    async with sm() as s:
        z = await s.get(ExcelZiel, zid)
        if z is None or z.version != version:
            raise Abgelehnt("veraltet", "Die Liste wurde inzwischen geändert. Bitte neu laden.")
        if not vorschau_frisch(z, jetzt):
            raise Abgelehnt("vorschau_fehlt", "Bitte zuerst die Vorschau ansehen: sie zeigt, wo die Spalten hinkommen.")
        neu = dict((z.vorschau or {}).get("neue_spalten") or {})
    eigene = {r["spalte"] for r in z.regeln if r.get("eigen")}
    if not neu or set(neu) - eigene:
        raise Abgelehnt("keine_eigenen", "Nur die Spalten des Assistenten („… (Assistent)“) werden angelegt; Kundenspalten bitte in Excel anlegen.")
    ergebnis = {}
    for spalte, zelle in neu.items():
        e = await anyio.to_thread.run_sync(lambda sp=spalte, ze=zelle: mx.schreiben(g, z.drive_id, z.item_id, z.blatt, mx.Schreiben("wert", ze, "", sp)))
        ergebnis[spalte] = e.status
    async with sm() as s, s.begin():
        await protokolliere(s, jetzt, "excel_spalten_angelegt", akteur, None, None, ", ".join(neu), datei=z.name, blatt=z.blatt, ergebnis=ergebnis)
    await vorschau(sm, g, zid, werte, jetzt)
    return ergebnis


async def entscheiden(s: AsyncSession, versionen: dict[uuid.UUID, int], aktion: str, jetzt: datetime, akteur: str) -> int:
    if aktion not in ("excel_behalten", "ueberschreiben"):
        raise Abgelehnt("aktion", "Excel behalten oder überschreiben.", 422)
    ks = list((await s.execute(select(ExcelKonflikt).where(ExcelKonflikt.id.in_(list(versionen))).with_for_update())).scalars())
    if len(ks) != len(versionen):
        raise Abgelehnt("nicht_gefunden", "Einen dieser Konflikte gibt es nicht.", 404)
    for k in ks:
        if k.status != "offen":
            raise Abgelehnt("kein_konflikt", "Ein Konflikt wartet auf keine Entscheidung mehr. Bitte neu laden.")
        if k.version != versionen[k.id]:
            raise Abgelehnt("veraltet", "Ein Konflikt hat sich inzwischen geändert. Bitte neu laden.")
        k.status, k.entschieden_am, k.entschieden_durch, k.version = aktion, jetzt, akteur, k.version + 1
        await protokolliere(s, jetzt, "excel_konflikt_entschieden", akteur, k.objekt_id, k.ist, k.soll if aktion == "ueberschreiben" else k.ist,
                            aktion=aktion, zelle=k.zelle, spalte=k.spalte)
    return len(ks)
