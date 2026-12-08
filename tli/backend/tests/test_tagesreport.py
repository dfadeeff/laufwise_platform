"""Block C: daily report and Excel export. Rolled-back transactions."""

from __future__ import annotations

import io
from datetime import timedelta
from zoneinfo import ZoneInfo

import pytest
from openpyxl import load_workbook

from app.vorgang import aktionen, tagesreport
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


def _meine(z, welt):
    return [x for x in z if x["projekt_id"] == str(welt["projekt"].id)]


async def test_zeilen_naechster_schritt_und_termin(s, welt):
    w = welt["werte"]
    a = await objekt(s, welt, "Reportweg 1")
    b = await objekt(s, welt, "Reportweg 2", email=None)
    c = await objekt(s, welt, "Reportweg 3")
    await aktionen.vorschlag_senden(s, a.id, w, MONTAG, "test", erwartet=a.version)
    await aktionen.sperren(s, c.id, "will nicht", w, MONTAG, "test")
    z = {x["strasse"]: x for x in await tagesreport.zeilen_bauen(s, MONTAG, [a.id, b.id, c.id])}
    assert z["Reportweg 1"]["termin_status"] == "vorgeschlagen" and z["Reportweg 1"]["erkunder"] == "Test Erkunder"
    assert z["Reportweg 1"]["naechster_schritt"] == "Zusage abwarten"
    assert z["Reportweg 2"]["naechster_schritt"] == "Kontakt klären"  # neither mail nor phone in the fixture
    assert z["Reportweg 3"]["naechster_schritt"] == "Gesperrt: Von Hand gestoppt"


async def test_versionen_und_veraltet(s, welt):
    w = welt["werte"]
    await objekt(s, welt, "Versionsweg 1")
    r1 = await tagesreport.erzeugen(s, w, MONTAG, "test", None)
    with pytest.raises(Abgelehnt) as x:
        await tagesreport.erzeugen(s, w, MONTAG, "test", r1.version)  # someone else was faster
    assert x.value.code == "veraltet"
    r2 = await tagesreport.erzeugen(s, w, MONTAG, "test", r1.version + 1)
    assert r2.version == r1.version + 1 and r2.datum == r1.datum
    alt = await tagesreport.laden(s, r1.datum, r1.version)
    assert _meine(tagesreport.zeilen(alt, [welt["projekt"].id]), welt)[0]["strasse"] == "Versionsweg 1"
    k = tagesreport.kennzahlen(tagesreport.zeilen(alt, [welt["projekt"].id]))
    assert k["objekte"] == 1 and sum(k["status"].values()) == 1


async def test_automatik_einmal_ab_fuenf(s, welt):
    w = welt["werte"]
    tz = ZoneInfo(w["zeitzone"])
    frueh = MONTAG.astimezone(tz).replace(hour=4, minute=59)
    assert await tagesreport.tagesreport_tick(s, w, frueh) == "zu_frueh"
    morgen = frueh + timedelta(days=40, minutes=2)  # a day without reports in the real data
    assert await tagesreport.tagesreport_tick(s, w, morgen) == "erzeugt"
    assert await tagesreport.tagesreport_tick(s, w, morgen + timedelta(hours=3)) == "schon_da"


async def test_excel_hat_echte_typen(s, welt):
    a = await objekt(s, welt, "Excelweg 1", we=7)
    await aktionen.vorschlag_senden(s, a.id, welt["werte"], MONTAG, "test", erwartet=a.version)
    z = await tagesreport.zeilen_bauen(s, MONTAG, [a.id])
    tz = ZoneInfo(welt["werte"]["zeitzone"])
    wb = load_workbook(io.BytesIO(tagesreport.xlsx("Test", z, tz, kennzahlen_=tagesreport.kennzahlen(z))))
    ws = wb["Objekte"]
    kopf = [c.value for c in ws[2]]
    zeile = {k: c.value for k, c in zip(kopf, ws[3])}
    assert zeile["Straße"] == "Excelweg 1" and zeile["WE"] == 7 and zeile["Terminstatus"] == "vorgeschlagen"
    assert hasattr(zeile["Termin"], "year")  # a date cell, not text
    assert ws.freeze_panes == "C3" and ws.auto_filter.ref == f"A2:{ws.cell(2, len(kopf)).column_letter}3"
    assert "Kennzahlen" in wb.sheetnames


async def test_leistung_kennzahlen(s, welt):
    """Audit 06 wave 4: four performance figures of the last 28 days, apart from „automatisch erledigt“
    (Cockpit mixed them in and showed „keine Datengrundlage“ for months). No data → None, never a made-up 0."""
    import uuid
    from app.db.models import Buchung, Protokoll
    tz = ZoneInfo("Europe/Berlin")
    leer = await tagesreport.leistung(s, MONTAG + timedelta(days=30), tz)
    assert set(leer) == {"strassen_je_erkunder_tag", "auslastung", "zusage_binnen_6_tagen", "mails_je_zusage", "tage"}
    a = await objekt(s, welt, strasse="Amselweg 1")
    b = await objekt(s, welt, strasse="Amselweg 3")
    c = await objekt(s, welt, strasse="Birkenweg 2")
    tag = MONTAG + timedelta(days=1, hours=9)
    for i, o in enumerate((a, b, c)):
        s.add(Buchung(id=uuid.uuid4(), objekt_id=o.id, ressource_id=welt["erkunder"].id, art="erkundung", status="bestaetigt",
                      beginnt=tag + timedelta(minutes=30 * i), endet=tag + timedelta(minutes=30 * i + 30)))
        s.add(Protokoll(id=uuid.uuid4(), zeit=tag - timedelta(days=3), art="erkundung_angefragt", akteur="t", objekt_id=o.id, quelle="tli", details={}))
    s.add(Protokoll(id=uuid.uuid4(), zeit=tag - timedelta(days=1), art="buchung_bestaetigt", akteur="t", objekt_id=a.id, quelle="tli", details={}))
    await s.flush()
    k = await tagesreport.leistung(s, MONTAG + timedelta(days=10), tz)
    assert k["strassen_je_erkunder_tag"] == 2.0
    assert k["auslastung"] == round(90 / (8 * 60), 3)
    assert k["zusage_binnen_6_tagen"] == round(1 / 3, 3)
