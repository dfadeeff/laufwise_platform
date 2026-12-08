"""Block C: importing an object list. Files are built in memory; every test rolls back."""

from __future__ import annotations

import io
import uuid

import pytest
from openpyxl import Workbook
from sqlalchemy import select

from app.db.models import ImportBefund, Kontakt, Objekt
from app.vorgang import aktionen, importe, sperren
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio
KOPF = ["OXG Object ID", "Straße", "Hausnummer", "PLZ", "Ort", "Units", "Ansprechpartner", "E-Mail", "Telefon", "Polygon"]


def datei(zeilen: list[list], titel=True) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Objekte"
    if titel:
        ws.append(["OXG Glasfaser – Objektliste"])
        ws.append([])
    ws.append(KOPF)
    for z in zeilen:
        ws.append(z)
    wb.create_sheet("Legende").append(["Farbe", "Bedeutung"])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def zeile(nr: int, **x):
    basis = dict(id=f"99{nr:05d}", strasse=f"Zqx-Importweg", hnr=str(nr), plz="47999", ort="Prüfstadt", we=4, name=f"Eigentümer {nr}",
                 email=f"e{nr}@example.invalid", tel=None, polygon="Prüf_01")
    basis.update(x)
    return [basis["id"], basis["strasse"], basis["hnr"], basis["plz"], basis["ort"], basis["we"], basis["name"], basis["email"], basis["tel"], basis["polygon"]]


def test_kopfzeile_und_vorschlag():
    t = importe.lesen(datei([zeile(1)]), "liste.xlsx")
    assert (t.blatt, t.kopfzeile) == ("Objekte", 3)  # the larger sheet, header below the title
    a = importe.analyse(t)
    v = {k: x["spalte"] for k, x in a["vorschlag"].items()}
    assert v == {"extern_id": 1, "strasse": 2, "hausnummer": 3, "plz": 4, "ort": 5, "we": 6, "kontakt_name": 7, "email": 8, "telefon": 9}
    assert a["spalten"][9]["beispiele"] == ["Prüf_01"]


def test_zuordnung_eine_spalte_ein_feld_und_ein_kontaktweg():
    kopf = KOPF
    basis = {"strasse": 2, "plz": 4, "ort": 5, "we": 6, "email": 8}
    assert importe.zuordnung_pruefen(basis, [], kopf)
    with pytest.raises(aktionen.Feldfehler) as x:
        importe.zuordnung_pruefen(basis | {"telefon": 8}, [], kopf)
    assert "mehreren Feldern" in x.value.felder["telefon"]
    with pytest.raises(aktionen.Feldfehler) as x:
        importe.zuordnung_pruefen({k: v for k, v in basis.items() if k != "email"}, [], kopf)
    assert "Telefon" in x.value.felder["email"]
    with pytest.raises(aktionen.Feldfehler):
        importe.zuordnung_pruefen({k: v for k, v in basis.items() if k != "plz"}, [], kopf)


async def test_vorschau_import_und_wiederholung(s, welt):
    w = welt["werte"]
    pid = welt["projekt"].id
    alt = await objekt(s, welt, "Zqx-Importweg 9")
    alt.plz, alt.ort = "47999", "Prüfstadt"
    await s.flush()
    f = await sperren.sperrliste_folgen(s, "@gesperrt.invalid", MONTAG)
    await sperren.sperrliste_setzen(s, "@gesperrt.invalid", None, f["stand"], w, MONTAG, "test")

    inhalt = datei([
        zeile(1),
        zeile(2, name=None),                          # no name, but an e-mail: imported (Cockpit dropped these)
        zeile(3, plz=None),                           # missing PLZ: not imported
        zeile(4, hnr="1", id="9900099"),              # same address as row 1: duplicate
        zeile(5, email=None, tel=None),               # nobody reachable
        zeile(6, plz="4799"),                         # Excel ate the leading zero
        zeile(7, email="kaputt", tel="0203 123"),     # bad mail, phone ok: imported with a remark
        zeile(8, email="x@gesperrt.invalid"),         # on the block list
        zeile(9, id=None, we=6, tel="0203 999"),      # existing object: phone filled in, WE differ → remark
    ])
    t = importe.lesen(inhalt, "liste.xlsx")
    z = {k: x["spalte"] for k, x in importe.analyse(t)["vorschlag"].items()}
    p = await importe.pruefen(s, t, z, [])
    v = importe.vorschau(t, z, [], pid, p)
    assert (v["gelesen"], v["neu"], v["ergaenzt"], v["zur_korrektur"], v["gesperrt_neu"]) == (9, 5, 1, 3, 1)
    codes = {(b["zeile"], b["code"]) for b in v["befunde"]}
    assert {(6, "pflicht_fehlt"), (7, "doppelt"), (8, "kein_kontakt"), (10, "ungueltig"), (12, "abweichend")} <= codes
    assert v["zusatzspalten"] == 1  # Polygon

    with pytest.raises(Abgelehnt):
        await importe.ausfuehren(s, t, z, [], pid, "alt", w, MONTAG, "test")
    lauf = await importe.ausfuehren(s, t, z, [], pid, v["stand"], w, MONTAG, "test")
    assert (lauf.neu, lauf.ergaenzt, lauf.zur_korrektur, lauf.gesperrt) == (5, 1, 3, 1)

    neu = {o.extern_id: o for o in (await s.execute(select(Objekt).where(Objekt.extern_id.like("99000%")))).scalars()}
    assert neu["9900006"].plz == "04799" and neu["9900001"].extern_felder == {"Polygon": "Prüf_01"}
    assert neu["9900001"].lage == "noch_nicht_angeschrieben" and neu["9900008"].sperre == "sperrliste"
    k = (await s.execute(select(Kontakt).where(Kontakt.objekt_id == neu["9900007"].id))).scalar_one()
    assert (k.email, k.telefon) == (None, "0203 123")
    await s.refresh(alt)
    k_alt = (await s.execute(select(Kontakt).where(Kontakt.objekt_id == alt.id))).scalar_one()
    assert (k_alt.telefon, k_alt.email, alt.we) == ("0203 999", "eigentuemer@example.invalid", 4)  # filled, not overwritten
    arten = {b.art for b in (await s.execute(select(ImportBefund).where(ImportBefund.lauf_id == lauf.id))).scalars()}
    assert arten == {"fehler", "hinweis"}
    assert (await importe.befunde(s, lauf.id, art="fehler"))["gesamt"] == 3

    # the same list again changes nothing
    p2 = await importe.pruefen(s, t, z, [])
    assert (len(p2.neu), len(p2.ergaenzt)) == (0, 0)


async def test_neue_objekte_nur_in_aktives_projekt(s, welt):
    t = importe.lesen(datei([zeile(1)], titel=False), "liste.xlsx")
    z = {k: x["spalte"] for k, x in importe.analyse(t)["vorschlag"].items()}
    p = await importe.pruefen(s, t, z, [])
    with pytest.raises(aktionen.Feldfehler):
        await importe.ausfuehren(s, t, z, [], None, importe.vorschau(t, z, [], None, p)["stand"], welt["werte"], MONTAG, "test")
    welt["projekt"].status = "archiviert"
    await s.flush()
    v = importe.vorschau(t, z, [], welt["projekt"].id, p)
    with pytest.raises(aktionen.Feldfehler):
        await importe.ausfuehren(s, t, z, [], welt["projekt"].id, v["stand"], welt["werte"], MONTAG, "test")


def test_unlesbare_datei():
    with pytest.raises(Abgelehnt) as x:
        importe.lesen(b"kein excel", "x.xlsx")
    assert x.value.code == "datei_unlesbar"


def test_grosse_listen_bis_64_mb_werden_gelesen():
    """Audit 06 #3: Cockpit's Duisburg list was 37.5 MB; 20 MB refused it."""
    from app.vorgang import importe
    with pytest.raises(Abgelehnt) as e:
        importe.lesen(b"\0" * (38 * 1024 * 1024), "duisburg.xlsx")
    assert e.value.code == "datei_unlesbar"  # read, not refused for size
    with pytest.raises(Abgelehnt) as e:
        importe.lesen(b"\0" * (65 * 1024 * 1024), "riesig.xlsx")
    assert e.value.code == "zu_gross"


async def test_zusatzkontakte_und_eigentuemer_art(s, welt):
    """Audit 06 #25: the list's representative and owner come in as extra contacts, the owner type is read;
    an object already there only gets what it lacks."""
    kopf = ["Straße", "PLZ", "Ort", "Units", "E-Mail", "Vertreter Name", "Vertreter E-Mail", "Eigentümer Art"]
    wb = Workbook()
    ws = wb.active
    ws.append(kopf)
    ws.append(["Zqx-Kontaktweg 1", "47999", "Prüfstadt", 6, "hv@example.invalid", "Frau Vertreter", "vertr@example.invalid", "WEG"])
    ws.append(["Zqx-Kontaktweg 2", "47999", "Prüfstadt", 3, "p@example.invalid", None, None, "Privatperson"])
    b = io.BytesIO()
    wb.save(b)
    t = importe.lesen(b.getvalue(), "liste.xlsx")
    z = {k: x["spalte"] for k, x in importe.analyse(t)["vorschlag"].items()}
    assert z["vertreter_name"] == 6 and z["vertreter_email"] == 7 and z["eigentuemer_art"] == 8 and z["email"] == 5
    p = await importe.pruefen(s, t, z, [])
    v = importe.vorschau(t, z, [], welt["projekt"].id, p)
    await importe.ausfuehren(s, t, z, [], welt["projekt"].id, v["stand"], welt["werte"], MONTAG, "test")
    o1 = (await s.execute(select(Objekt).where(Objekt.strasse == "Zqx-Kontaktweg 1"))).scalar_one()
    o2 = (await s.execute(select(Objekt).where(Objekt.strasse == "Zqx-Kontaktweg 2"))).scalar_one()
    assert (o1.eigentuemer_art, o2.eigentuemer_art) == ("weg", "privat")
    k = (await s.execute(select(Kontakt).where(Kontakt.objekt_id == o1.id, Kontakt.rolle == "vertreter"))).scalar_one()
    assert (k.name, k.email) == ("Frau Vertreter", "vertr@example.invalid")
    assert not (await s.execute(select(Kontakt).where(Kontakt.objekt_id == o2.id, Kontakt.rolle == "vertreter"))).first()
