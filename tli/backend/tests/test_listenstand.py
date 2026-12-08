"""Audit 06 #2: the OXG list already says what happened on site. A surveyed or built object must not get an
invitation; a "no build" object is locked. NE3b columns concern the street side and are ignored (TLI rule)."""

from __future__ import annotations

import io

import pytest
from openpyxl import Workbook
from sqlalchemy import select

from app.db.models import Objekt
from app.domain.listenstand import auswerten
from app.vorgang import importe
from tests.test_vorgang import MONTAG, anyio_backend, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


def test_regeln():
    assert auswerten({"NE4_Begehung": "Nein", "NE3b_Begehung": "Ja", "NE3b_Abnahme": "Ja"}, 4).leer
    e = auswerten({"NE4_Begehung": "Ja"}, 4)
    assert e.erkundet == ["NE4_Begehung: Ja"] and e.sperre is None
    assert auswerten({"NE4 Site Visit": "2025-05-16"}, 4).erkundet
    assert auswerten({"Installationsdatum": "2026-09-29", "Install KW": "09-13 Uhr"}, 4).erkundet
    assert auswerten({"gebaut": "0"}, 4).leer  # nothing built yet
    teil = auswerten({"gebaut": "2"}, 4)
    assert teil.erkundet and teil.sperre is None  # partly built: surveyed, installation still due
    voll = auswerten({"gebaut": "4"}, 4)
    assert voll.sperre == "bereits_bearbeitet" and voll.grund == "gebaut: 4"
    assert auswerten({"ne4_abnahme": "Ja", "Baustellenenddatum": "04.12.2024"}, 4).grund == "ne4_abnahme: Ja · Baustellenenddatum: 04.12.2024"
    assert auswerten({"buildout_decision": "NO_BUILD"}, 4).sperre == "kein_ausbau"
    assert auswerten({"buildout_decision": "BUILD"}, 4).leer


def _datei(zeilen):
    wb = Workbook()
    ws = wb.active
    ws.append(["OXG Object ID", "Straße", "PLZ", "Ort", "Units", "E-Mail", "NE4_Begehung", "NE4_Abnahme", "Build Out"])
    for z in zeilen:
        ws.append(z)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


async def test_import_setzt_stand_laut_liste(s, welt):
    w, pid = welt["werte"], welt["projekt"].id
    t = importe.lesen(_datei([
        ["L1", "Zqx-Listenweg 1", "47999", "Prüfstadt", 4, "a@example.invalid", "Nein", "Nein", "BUILD"],
        ["L2", "Zqx-Listenweg 2", "47999", "Prüfstadt", 4, "b@example.invalid", "Ja", "Nein", "BUILD"],
        ["L3", "Zqx-Listenweg 3", "47999", "Prüfstadt", 4, "c@example.invalid", "Ja", "Ja", "BUILD"],
        ["L4", "Zqx-Listenweg 4", "47999", "Prüfstadt", 4, "d@example.invalid", "Nein", "Nein", "NO_BUILD"],
    ]), "liste.xlsx")
    z = {k: x["spalte"] for k, x in importe.analyse(t)["vorschlag"].items()}
    p = await importe.pruefen(s, t, z, [])
    v = importe.vorschau(t, z, [], pid, p)
    assert (v["erkundet_laut_liste"], v["gesperrt_laut_liste"]) == (2, 2)
    await importe.ausfuehren(s, t, z, [], pid, v["stand"], w, MONTAG, "test")
    o = {x.extern_id: x for x in (await s.execute(select(Objekt).where(Objekt.extern_id.in_(["L1", "L2", "L3", "L4"])))).scalars()}
    assert (o["L1"].erkundung_status, o["L1"].sperre, o["L1"].lage) == ("offen", None, "noch_nicht_angeschrieben")
    assert (o["L2"].erkundung_status, o["L2"].sperre) == ("erkundet", None)
    assert (o["L3"].sperre, o["L3"].sperre_quelle, o["L3"].sperre_text) == ("bereits_bearbeitet", "liste", "NE4_Abnahme: Ja")
    assert o["L3"].lage == "gesperrt_laut_liste" and o["L3"].erkundung_status == "erkundet"
    assert (o["L4"].sperre, o["L4"].sperre_text) == ("kein_ausbau", "Build Out: NO_BUILD")


async def test_projekt_aus_spalte_legt_teilprojekte_an(s, welt):
    """Audit 06 #4: Cockpit took the project from `polygon` and created missing ones (Duisburg 6, Krefeld 7)."""
    from app.db.models import Projekt
    from app.vorgang import projekte
    w = welt["werte"]
    haupt = welt["projekt"]
    da = await projekte.anlegen(s, "Zqx_Polygon_A", haupt.gebiet, haupt.id, MONTAG, "test")
    wb = Workbook()
    ws = wb.active
    ws.append(["OXG Object ID", "Straße", "PLZ", "Ort", "Units", "E-Mail", "Polygon"])
    ws.append(["P1", "Zqx-Polyweg 1", "47999", "Prüfstadt", 4, "a@example.invalid", "zqx_polygon_a"])  # case does not matter
    ws.append(["P2", "Zqx-Polyweg 2", "47999", "Prüfstadt", 4, "b@example.invalid", "Zqx_Polygon_B"])  # new
    ws.append(["P3", "Zqx-Polyweg 3", "47999", "Prüfstadt", 4, "c@example.invalid", "Zqx_Polygon_B"])
    ws.append(["P4", "Zqx-Polyweg 4", "47999", "Prüfstadt", 4, "d@example.invalid", None])             # empty: the chosen project
    b = io.BytesIO()
    wb.save(b)
    t = importe.lesen(b.getvalue(), "liste.xlsx")
    z = {k: x["spalte"] for k, x in importe.analyse(t)["vorschlag"].items()}
    p = await importe.pruefen(s, t, z, [])
    plan = await importe.projekt_plan(s, t, 7, haupt.id, p)
    v = importe.vorschau(t, z, [], haupt.id, p, plan)
    assert v["projekte_neu"] == ["Zqx_Polygon_B"]
    await importe.ausfuehren(s, t, z, [], haupt.id, v["stand"], w, MONTAG, "test", projekt_spalte=7)
    neu = (await s.execute(select(Projekt).where(Projekt.name == "Zqx_Polygon_B"))).scalar_one()
    assert neu.haupt_id == haupt.id and neu.gebiet == haupt.gebiet
    o = {x.extern_id: x.projekt_id for x in (await s.execute(select(Objekt).where(Objekt.extern_id.like("P_")))).scalars()}
    assert o == {"P1": da.id, "P2": neu.id, "P3": neu.id, "P4": haupt.id}
