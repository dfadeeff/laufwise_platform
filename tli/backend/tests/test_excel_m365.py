"""Stage 4d: status back into the customer's Excel list. A fake SharePoint file (a real openpyxl workbook)
stands in for Graph: downloads, cell reads and writes, fills. What is tested: a person's value is never
overwritten without a decision, the assistant's own columns stay current, formulas and striped rows are left
alone, a row colour never goes down the legend, and nothing is written without a fresh preview."""

from __future__ import annotations

import copy
import io
import json
import re
import uuid
from datetime import timedelta
from urllib.parse import unquote

import httpx
import pytest
from openpyxl import Workbook
from openpyxl.styles import PatternFill
from openpyxl.utils.cell import range_boundaries
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

import laufwise.engine.local
from app.db.models import ExcelKonflikt, ExcelZiel, Klaerfall, Objekt, Protokoll
from app.domain import excel_rueck as dom
from app.m365.graph import Graph
from app.vorgang import aktionen, excel_m365
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio
KOPF = ["OXG Object ID", "Straße", "NE4 Site Visit", "Summe", "Terminstatus (Assistent)", "Termin (Assistent)",
        "Erkundung (Assistent)", "Erkundungstermin (Assistent)"]


def test_urteile():
    assert dom.urteil_zelle("", "terminiert", None, eigen=False, formel=False) == "schreiben"
    assert dom.urteil_zelle("von Hand", "terminiert", None, eigen=False, formel=False) == "konflikt"
    assert dom.urteil_zelle("in Terminierung", "terminiert", "in Terminierung", eigen=False, formel=False) == "schreiben"
    assert dom.urteil_zelle("irgendwas", "terminiert", None, eigen=True, formel=False) == "schreiben"
    assert dom.urteil_zelle("=A1", "x", None, eigen=True, formel=True) == "formel"
    assert dom.urteil_zelle("von Hand", "", None, eigen=False, formel=False) == "fremd"  # never cleared
    f = dom.STANDARD_FARBEN
    assert dom.urteil_farbe("#92D050", "#FFC000", None, f, design=False) == "hoeher"  # never paint green rows orange
    assert dom.urteil_farbe("#FFC000", "#FFFF00", None, f, design=False) == "schreiben"
    assert dom.urteil_farbe("#00B0F0", "#FFC000", None, f, design=False) == "konflikt"
    assert dom.urteil_farbe(None, "#FFC000", None, f, design=True) == "design"
    assert dom.bereiche(5, 6, {3}) == ["A5:B5", "D5:F5"]


class FakeDatei:
    def __init__(self):
        self.wb = Workbook()
        self.ws = self.wb.active
        self.ws.title = "Tabelle1"
        self.ws.append(KOPF)
        self.schreibaufrufe = 0
        self.nur_lesen = False

    def zeile(self, oxg, **werte) -> int:
        self.ws.append([oxg, "Testweg"] + [None] * (len(KOPF) - 2))
        z = self.ws.max_row
        for k, v in werte.items():
            self.ws.cell(z, KOPF.index(k) + 1, v)
        return z

    def wert(self, z, kopf):
        return self.ws.cell(z, KOPF.index(kopf) + 1).value

    def faerben(self, z, hexwert):
        for c in range(1, len(KOPF) + 1):
            self.ws.cell(z, c).fill = PatternFill("solid", fgColor="FF" + hexwert.lstrip("#"))

    def farbe(self, z, c=1):
        return dom.hex_norm(self.ws.cell(z, c).fill.fgColor.rgb) if self.ws.cell(z, c).fill.fill_type == "solid" else None

    def __call__(self, r: httpx.Request) -> httpx.Response:
        if r.url.host == "login.microsoftonline.com":
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        pfad = unquote(r.url.path)
        if pfad.endswith("/createSession"):  # write access check (audit 06 #26)
            if getattr(self, "nur_lesen", False):
                return httpx.Response(403, json={"error": {"code": "accessDenied", "message": "read only"}})
            return httpx.Response(201, json={"id": "sitzung"})
        if pfad.endswith("/content"):
            b = io.BytesIO()
            self.wb.save(b)
            return httpx.Response(200, content=b.getvalue())
        adresse = re.search(r"range\(address='([^']+)'\)", pfad).group(1)
        c1, z1, c2, z2 = range_boundaries(adresse)
        if pfad.endswith("/format/fill") and r.method == "GET":
            return httpx.Response(200, json={"color": self.farbe(z1, c1) or "#FFFFFF"})
        self.schreibaufrufe += 1
        if pfad.endswith("/format/fill/clear"):
            for c in range(c1, c2 + 1):
                self.ws.cell(z1, c).fill = PatternFill()
            return httpx.Response(204)
        if pfad.endswith("/format/fill"):
            for c in range(c1, c2 + 1):
                self.ws.cell(z1, c).fill = PatternFill("solid", fgColor="FF" + json.loads(r.content)["color"].lstrip("#"))
            return httpx.Response(200, json={})
        if r.method == "GET":
            self.schreibaufrufe -= 1
            v = self.ws.cell(z1, c1).value
            return httpx.Response(200, json={"values": [[v if v is not None else ""]], "numberFormat": [["General"]]})
        if r.method == "PATCH":
            self.ws.cell(z1, c1).value = json.loads(r.content)["values"][0][0] or None
            return httpx.Response(200, json={})
        return httpx.Response(400)


@pytest.fixture(autouse=True)
def ohne_warten(monkeypatch):
    monkeypatch.setattr(laufwise.engine.local.time, "sleep", lambda _s: None)


@pytest.fixture
def fake():
    return FakeDatei()


@pytest.fixture
def g(fake):
    return Graph("t", "c", "x", transport=httpx.MockTransport(fake), schlafen=lambda _s: None)


@pytest.fixture
def sm(s):
    return async_sessionmaker(bind=s.bind, expire_on_commit=False, join_transaction_mode="create_savepoint")


@pytest.fixture
def werte(welt):
    w = copy.deepcopy(welt["werte"])
    w["m365"]["excel"] = True
    return w


@pytest.fixture
async def ziel(s):
    regeln = dom.STANDARD + [{"spalte": "NE4 Site Visit", "feld": "erkundung_termin", "format": "datum", "eigen": False},
                             {"spalte": "Summe", "feld": "terminstatus", "format": "text", "eigen": False}]
    z = ExcelZiel(id=uuid.uuid4(), name="Test.xlsx", web_url="https://sp.example/x", drive_id="D", item_id=f"I{uuid.uuid4().hex[:6]}",
                  blatt="Tabelle1", anker_spalte="OXG Object ID", regeln=regeln, farben=dict(dom.STANDARD_FARBEN), farben_aktiv=True,
                  aktiv=False, regeln_stand=1, version=1)
    s.add(z)
    await s.flush()
    return z


async def neu(s, cls, key):
    x = await s.get(cls, key)
    await s.refresh(x)
    return x


async def terminiert(s, welt, werte, oxg, strasse) -> Objekt:
    o = await objekt(s, welt, strasse=strasse)
    o.extern_id = oxg
    await s.flush()
    await aktionen.vorschlag_senden(s, o.id, werte, MONTAG, "test", erwartet=o.version)
    await aktionen.buchen(s, o.id, werte, MONTAG, "kunde")
    return o


async def einschalten(s, sm, g, ziel, werte):
    await excel_m365.vorschau(sm, g, ziel.id, werte, MONTAG)
    z = await neu(s, ExcelZiel, ziel.id)
    await excel_m365.schalten(s, z.id, z.version, True, MONTAG, "büro")
    await s.flush()


async def test_ohne_frische_vorschau_wird_nicht_eingeschaltet(s, sm, g, ziel, werte):
    with pytest.raises(Abgelehnt) as x:
        await excel_m365.schalten(s, ziel.id, ziel.version, True, MONTAG, "büro")
    assert x.value.code == "vorschau_fehlt"
    await excel_m365.vorschau(sm, g, ziel.id, werte, MONTAG)
    z = await neu(s, ExcelZiel, ziel.id)
    z = await excel_m365.regeln_speichern(s, z.id, z.version, "OXG Object ID", z.regeln, z.farben, True, MONTAG, "büro")
    with pytest.raises(Abgelehnt):  # rules changed after the preview
        await excel_m365.schalten(s, z.id, z.version, True, MONTAG, "büro")


async def test_vorschau_schreibt_nichts_und_zeigt_alles(s, welt, werte, sm, g, fake, ziel):
    await terminiert(s, welt, werte, "OXG-1", "Excelweg 1")
    fake.zeile("OXG-1", **{"NE4 Site Visit": "von Hand", "Summe": "=1+1"})
    v = await excel_m365.vorschau(sm, g, ziel.id, werte, MONTAG)
    assert fake.schreibaufrufe == 0
    assert v["zaehler"]["konflikt"] == 1 and v["zaehler"]["formel"] == 1 and v["zaehler"]["schreiben"] == 2


async def test_schreibt_eigene_spalten_fragt_bei_fremden_und_merkt_die_entscheidung(s, welt, werte, sm, g, fake, ziel):
    o = await terminiert(s, welt, werte, "OXG-2", "Excelweg 2")
    z = fake.zeile("OXG-2", **{"NE4 Site Visit": "von Hand", "Erkundung (Assistent)": "in Terminierung"})
    await einschalten(s, sm, g, ziel, werte)
    r = await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG)
    assert r == {"konflikt_neu": 1, "ok": 2}
    assert fake.wert(z, "Erkundung (Assistent)") == "terminiert" and re.fullmatch(r"\d\d\.\d\d\.\d{4} \d\d:\d\d", fake.wert(z, "Erkundungstermin (Assistent)"))
    assert fake.wert(z, "NE4 Site Visit") == "von Hand"  # a person's value stays
    assert (await s.execute(select(Protokoll).where(Protokoll.art == "excel_geschrieben", Protokoll.objekt_id == o.id))).first()
    assert await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG) == {}  # nothing twice, one question
    [k] = (await s.execute(select(ExcelKonflikt).where(ExcelKonflikt.ziel_id == ziel.id))).scalars().all()
    await excel_m365.entscheiden(s, {k.id: k.version}, "excel_behalten", MONTAG, "büro")
    await s.flush()
    assert await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG) == {} and fake.wert(z, "NE4 Site Visit") == "von Hand"
    # the status moves on → the soll changes → a new question, the old answer does not carry over
    await aktionen.absagen(s, o.id, werte, MONTAG, "büro", grund="test", mail=False)
    await s.flush()
    r = await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG)
    # the cancellation left a Klärfall (new date to agree): the row says so, in text and purple (audit 06 #26)
    assert r == {"ok": 5}  # the person's „von Hand“ stays and is no longer asked about: we have nothing to put there
    assert fake.wert(z, "Erkundungstermin (Assistent)") is None and fake.wert(z, "Erkundung (Assistent)") is None
    assert fake.wert(z, "Terminstatus (Assistent)") == "in Klärung" and fake.farbe(z) == "#7030A0"


async def test_ueberschreiben_auf_wunsch(s, welt, werte, sm, g, fake, ziel):
    await terminiert(s, welt, werte, "OXG-3", "Excelweg 3")
    z = fake.zeile("OXG-3", **{"NE4 Site Visit": "von Hand"})
    await einschalten(s, sm, g, ziel, werte)
    await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG)
    [k] = (await s.execute(select(ExcelKonflikt).where(ExcelKonflikt.ziel_id == ziel.id))).scalars().all()
    await excel_m365.entscheiden(s, {k.id: k.version}, "ueberschreiben", MONTAG, "büro")
    await s.flush()
    await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG)
    assert re.fullmatch(r"\d\d\.\d\d\.\d{4}", fake.wert(z, "NE4 Site Visit"))
    assert (await neu(s, ExcelKonflikt, k.id)).status == "erledigt"


async def test_geaendert_zwischen_lesen_und_schreiben_wird_nicht_ueberschrieben(s, welt, werte, sm, g, fake, ziel, monkeypatch):
    await terminiert(s, welt, werte, "OXG-4", "Excelweg 4")
    z = fake.zeile("OXG-4")
    await einschalten(s, sm, g, ziel, werte)
    echt = excel_m365.mx.lesen

    def lesen_dann_tippt_jemand(*a):
        b = echt(*a)
        fake.ws.cell(z, KOPF.index("NE4 Site Visit") + 1, "gerade getippt")
        return b
    monkeypatch.setattr(excel_m365.mx, "lesen", lesen_dann_tippt_jemand)
    r = await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG)
    assert r.get("geaendert") == 1 and fake.wert(z, "NE4 Site Visit") == "gerade getippt"


async def test_zeilenfarbe_folgt_der_legende_nie_nach_unten(s, welt, werte, sm, g, fake, ziel):
    oben = await objekt(s, welt, strasse="Farbweg 1")
    unten = await objekt(s, welt, strasse="Farbweg 2")
    fremd = await objekt(s, welt, strasse="Farbweg 3")
    for o, oxg in ((oben, "F1"), (unten, "F2"), (fremd, "F3")):
        o.extern_id, o.erkundung_status = oxg, "erkundet"
    await s.flush()
    z1, z2, z3 = fake.zeile("F1"), fake.zeile("F2"), fake.zeile("F3")
    fake.faerben(z1, "#92D050")  # installed in the customer's list: stays green
    fake.faerben(z3, "#00B0F0")  # someone's own marking
    fake.ws.cell(z2, 3).fill = PatternFill("solid", fgColor="FF00B0F0")  # one cell marked by hand
    await einschalten(s, sm, g, ziel, werte)
    await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG)
    assert fake.farbe(z1) == "#92D050" and fake.farbe(z3) == "#00B0F0"
    assert fake.farbe(z2) == "#FFC000" and fake.farbe(z2, 3) == "#00B0F0"
    [k] = (await s.execute(select(ExcelKonflikt).where(ExcelKonflikt.ziel_id == ziel.id))).scalars().all()
    assert (k.feld, k.objekt_id, k.ist) == ("zeilenfarbe", fremd.id, "#00B0F0")


async def test_streifen_design_wird_nie_gefaerbt_und_doppelte_zeile_ist_klaerfall(s, welt, werte, sm, g, fake, ziel):
    from openpyxl.formatting.rule import CellIsRule
    o = await objekt(s, welt, strasse="Streifenweg 1")
    d = await objekt(s, welt, strasse="Doppelweg 1")
    o.extern_id, o.erkundung_status, d.extern_id, d.erkundung_status = "S1", "erkundet", "D1", "erkundet"
    await s.flush()
    z = fake.zeile("S1")
    fake.zeile("D1"), fake.zeile("D1")
    fake.ws.conditional_formatting.add(f"A{z}:H{z}", CellIsRule(operator="equal", formula=['"x"'], fill=PatternFill("solid", fgColor="FFDDDDDD")))
    await einschalten(s, sm, g, ziel, werte)
    await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG)
    assert fake.farbe(z) is None and fake.wert(z, "Erkundung (Assistent)") == "erkundet"
    assert (await s.execute(select(Klaerfall).where(Klaerfall.objekt_id == d.id, Klaerfall.grund == "m365_zeile_unklar"))).first()


async def test_fehlende_eigene_spalten_werden_rechts_angelegt(s, sm, g, fake, ziel, werte):
    fake.ws.delete_cols(len(KOPF))  # „Erkundungstermin (Assistent)“ is missing
    v = await excel_m365.vorschau(sm, g, ziel.id, werte, MONTAG)
    assert v["neue_spalten"] == {"Erkundungstermin (Assistent)": "H1"}
    z = await neu(s, ExcelZiel, ziel.id)
    with pytest.raises(Abgelehnt):
        await excel_m365.schalten(s, z.id, z.version, True, MONTAG, "büro")
    assert await excel_m365.spalten_anlegen(sm, g, z.id, z.version, werte, MONTAG + timedelta(minutes=1), "büro") == {"Erkundungstermin (Assistent)": "ok"}
    assert fake.ws["H1"].value == "Erkundungstermin (Assistent)"


async def test_http_konflikte_und_entscheidung(s, welt, werte, sm, g, fake, ziel):
    from httpx import ASGITransport, AsyncClient
    from app.db.session import get_session
    from app.main import app
    await terminiert(s, welt, werte, "OXG-H", "Httpweg 1")
    fake.zeile("OXG-H", **{"NE4 Site Visit": "von Hand"})
    await einschalten(s, sm, g, ziel, werte)
    await excel_m365.ziel_abgleichen(sm, g, ziel.id, werte, MONTAG)

    async def sitzung():
        yield s
    app.dependency_overrides[get_session] = sitzung
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            [k] = [x for x in (await c.get("/api/v1/excel/konflikte")).json() if x["ziel_id"] == str(ziel.id)]
            assert k["ist"] == "von Hand" and k["spalte"] == "NE4 Site Visit"
            r = await c.post("/api/v1/excel/konflikte/entscheiden", json={"versionen": {k["id"]: k["version"]}, "aktion": "excel_behalten"})
            assert r.json() == {"entschieden": 1}
            assert (await c.post("/api/v1/excel/konflikte/entscheiden", json={"versionen": {k["id"]: k["version"]}, "aktion": "excel_behalten"})).status_code == 409
            [z] = [x for x in (await c.get("/api/v1/excel/ziele")).json() if x["id"] == str(ziel.id)]
            assert z["aktiv"] and z["konflikte_offen"] == 0
            assert (await c.get("/api/v1/excel/geschrieben", params={"ziel_id": str(ziel.id)})).json()
    finally:
        app.dependency_overrides.clear()


def test_klaerung_lila_und_rot_bei_zugang_gescheitert():
    """Audit 06 #26: TLI's legend also has purple (Klärung) and red (not built at the appointment)."""
    def f(**x):
        basis = dict(erkundung_status="offen", installation_status="offen", vorgang_status="neu", mail_unzustellbar=False,
                     hat_telefon=True, erkundung_beginnt=None, installation_beginnt=None)
        return dom.Fakten(**(basis | x))
    assert dom.soll_bedeutung(f(installation_status="zugang_gescheitert")) == "nicht_gebaut"
    assert dom.soll_bedeutung(f(klaerfall_offen=True)) == "klaerung"
    assert dom.soll_bedeutung(f(erkundung_status="erkundet", klaerfall_offen=True)) == "erkundet"  # a real status wins
    assert dom.terminstatus(f(klaerfall_offen=True)) == "in Klärung"
    farben = dom.STANDARD_FARBEN
    assert dom.urteil_farbe("#7030A0", None, "#7030A0", farben, design=False) == "schreiben"  # ours: cleared when resolved
    assert dom.urteil_farbe("#7030A0", None, None, farben, design=False) == "hoeher"  # a person's purple stays


async def test_nur_lesen_wird_erkannt_und_nicht_eingeschaltet(s, sm, g, fake, ziel, werte):
    fake.nur_lesen = True
    v = await excel_m365.vorschau(sm, g, ziel.id, werte, MONTAG)
    assert v["zugriff"] == "lesen"
    z = await neu(s, ExcelZiel, ziel.id)
    with pytest.raises(Abgelehnt) as x:
        await excel_m365.schalten(s, z.id, z.version, True, MONTAG, "büro")
    assert x.value.code == "nur_lesen"
