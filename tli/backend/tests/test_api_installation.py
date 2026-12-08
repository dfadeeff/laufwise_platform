"""Stage 2 over HTTP, rolled back: release → propose → the owner page → access check → Aushang list and PDF."""

from __future__ import annotations

import re
import uuid

import pytest
from sqlalchemy import update

from app.db.models import Erkundung, Ressource
from tests.test_api_vorgang import client  # noqa: F401 - fixture
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def test_freigabe_vorschlag_eigentuemerseite_zugang_aushang(client, s, welt):
    await s.execute(update(Ressource).where(Ressource.art == "trupp").values(aktiv=False))
    s.add(Ressource(id=uuid.uuid4(), art="trupp", name="Trupp Test", arbeitstage=[1, 2, 3, 4, 5], beginn_minute=540,
                    stunden_je_tag=9, aktiv=True))
    o = await objekt(s, welt, strasse="Rosenweg 7", we=6)
    s.add(Erkundung(id=uuid.uuid4(), objekt_id=o.id, erfasst_am=MONTAG, leitungsweg="wohnungssteiger", geschosse=3,
                    we_bestaetigt=6, aufwand_stunden=8.0, eigentuemer_art="weg"))
    o.erkundung_status = "erkundet"
    await s.flush()
    pid = str(welt["projekt"].id)

    f = (await client.post("/api/v1/installation/freigabe/folgen", json={"projekt_id": pid})).json()
    assert f["frei"] == 1
    r = await client.post("/api/v1/installation/freigabe", json={"projekt_id": pid, "stand": f["stand"]})
    assert r.status_code == 200, r.text

    karte = (await client.get(f"/api/v1/objekte/{o.id}/installation")).json()
    assert karte["moeglich"] and karte["zugang_noetig"] and karte["vorschlag"]["text"].startswith("Montag, 15. März 2027")
    r = await client.post(f"/api/v1/objekte/{o.id}/installation/vorschlag", json={"version": karte["version"]})
    assert r.status_code == 200, r.text

    detail = (await client.get(f"/api/v1/objekte/{o.id}")).json()
    mail = next(m for m in detail["mails"] if m["art"] == "erstanschreiben")
    token = re.search(r"/b/([A-Za-z0-9_-]{40,})", mail["text"]).group(1)
    seite = (await client.get(f"/api/public/buchung/{token}")).json()
    assert (seite["art"], seite["zustand"], seite["zugang_noetig"]) == ("installation", "vorgeschlagen", True)
    assert seite["termin"]["text"] == "Montag, 15. März 2027, 09:00–14:00 Uhr"
    assert {x["grund"] for t in seite["tage"] for x in t["slots"]} >= {"Vormittag", "Nachmittag"}

    ohne = await client.post(f"/api/public/buchung/{token}/bestaetigen")
    assert ohne.status_code == 409 and ohne.json()["error"]["code"] == "zugang_noetig"
    mit = (await client.post(f"/api/public/buchung/{token}/bestaetigen", json={"zugang": True})).json()
    assert mit["zustand"] == "bestaetigt"

    liste = (await client.get("/api/v1/aushang-liste", params={"von": "2027-03-01", "bis": "2027-03-31"})).json()
    [z] = liste["items"]
    assert (z["eigentuemer_art"], z["eigentuemer_quelle"], z["faellig"]) == ("weg", "erkundung", False)  # 14 days ahead
    pdf = await client.get(f"/api/v1/buchungen/{z['buchung_id']}/aushang.pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and pdf.headers["content-type"] == "application/pdf"
    h = (await client.post(f"/api/v1/aushang-liste/{z['buchung_id']}/haken", json={"ausgehaengt": True, "erwartet_version": z["version"]})).json()
    assert h["ausgehaengt_am"]
    alt = await client.post(f"/api/v1/aushang-liste/{z['buchung_id']}/haken", json={"ausgehaengt": False, "erwartet_version": z["version"]})
    assert alt.status_code == 409

    plan = (await client.get("/api/v1/installation/plan", params={"von": "2027-03-15", "bis": "2027-03-19"})).json()
    [t] = plan["trupps"]
    assert t["tage"][0]["objekte"][0]["adresse"].startswith("Rosenweg 7") and t["tage"][0]["we"] == 6


async def test_projektuebersicht_liefert_installationszahlen(client, s, welt):
    """Regression: the response model dropped `installation`, and the Projekte page crashed on p.installation.gesperrt."""
    r = await client.get("/api/v1/projekte/uebersicht")
    assert r.status_code == 200
    assert all("installation" in p for p in r.json())


async def test_heute_antwort_verliert_kein_feld(client, s, welt):
    """The response model once dropped `installationen_heute` and `support_offen` silently (same trap as the
    Projekte page): every key the Heute summary computes must reach the browser."""
    from app.vorgang import klaerung
    from app.vorgang.basis import einstellungen
    roh = await klaerung.heute(s, await einstellungen(s), MONTAG, None, worker_an=False)
    api = (await client.get("/api/v1/heute")).json()
    assert set(roh) <= set(api), set(roh) - set(api)


async def test_uebersicht_antwortet(client, s, welt):
    """A second `status_zaehler` in repo once shadowed the first and broke the overview (and the fibre on Heute)."""
    r = await client.get("/api/v1/uebersicht")
    assert r.status_code == 200, r.text
    assert any(x["status"] == "offen" for x in r.json()["status"])
