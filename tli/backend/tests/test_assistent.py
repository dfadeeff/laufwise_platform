"""Stage 3b: the assistant. A scripted fake model stands in — no request leaves the machine.

What is tested is ours: what the tools hand the model, that a proposal is only a card, that approval runs the
governed action against the state the card was made from, and that the model cannot reach an object it was
never shown.
"""

from __future__ import annotations

import copy
import json
import uuid
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select

from app.api.v1 import assistent as assistent_api
from app.api.v1 import ki as ki_api
from app.db.models import AssistentFreigabe, AssistentNachricht, AssistentUnterhaltung, Kontakt, Objekt, Protokoll
from app.db.session import get_session
from app.ki.modell import KiNichtVerfuegbar, Schritt
from app.main import app
from app.vorgang import aktionen, assistent
from app.vorgang.basis import Abgelehnt
from tests.test_vorgang import MONTAG, anyio_backend, objekt, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


def werkzeug(name: str, eingabe: dict, text: str = "") -> Schritt:
    inhalt = ([{"type": "text", "text": text}] if text else []) + [
        {"type": "tool_use", "id": f"tu_{uuid.uuid4().hex[:8]}", "name": name, "input": eingabe}]
    return Schritt(inhalt=inhalt, stop="tool_use", modell="fake-modell")


def antwort(text: str) -> Schritt:
    return Schritt(inhalt=[{"type": "text", "text": text}], stop="end_turn", modell="fake-modell")


def letztes_ergebnis(nachrichten: list[dict]) -> dict:
    [e] = [b for b in nachrichten[-1]["content"] if b["type"] == "tool_result"]
    return e


class Drehbuch:
    """Each step is a Schritt or a function of the messages so far (to use an id a tool returned)."""

    def __init__(self, *schritte, fehler: Exception | None = None):
        self.schritte, self.fehler, self.anfragen = list(schritte), fehler, []

    async def schritt(self, *, system, nachrichten, werkzeuge, aufwand="medium"):
        self.anfragen.append({"system": system, "nachrichten": copy.deepcopy(nachrichten), "werkzeuge": werkzeuge})
        if self.fehler:
            raise self.fehler
        n = self.schritte.pop(0)
        return n(nachrichten) if callable(n) else n


def gefundene_id(nachrichten) -> str:
    return json.loads(letztes_ergebnis(nachrichten)["content"])["treffer"][0]["id"]


@pytest.fixture
def werte(welt):
    w = copy.deepcopy(welt["werte"])
    w["ki"]["assistent"] = True
    return w


async def fragen(s, m, werte, frage="Was ist mit der Teststraße 1?", uid=None, jetzt=MONTAG):
    return await assistent.fragen(s, uid, frage, m, werte, jetzt, "test", False)


async def nachrichten(s, uid):
    return (await s.execute(select(AssistentNachricht).where(AssistentNachricht.unterhaltung_id == uid)
                            .order_by(AssistentNachricht.erstellt_am, AssistentNachricht.rolle.desc()))).scalars().all()


async def test_lesen_gibt_keine_mail_adressen_oder_telefonnummern_heraus(s, welt, werte):
    o = await objekt(s, welt, strasse="Lesestraße 3")
    (await s.execute(select(Kontakt).where(Kontakt.objekt_id == o.id))).scalar_one().telefon = "0170 5550123"
    m = Drehbuch(werkzeug("objekte_suchen", {"text": "Lesestraße", "projekt": None, "status": None, "limit": 5}),
                 lambda n: werkzeug("objekt_details", {"objekt_id": gefundene_id(n)}),
                 antwort("Die Lesestraße 3 ist **noch nicht angeschrieben**."))
    uid = await fragen(s, m, werte, "Wie steht die Lesestraße 3?")
    details = letztes_ergebnis(m.anfragen[-1]["nachrichten"])["content"]
    assert "Lesestraße 3" in details and '"hat_telefon": true' in details and '"hat_mail": true' in details
    alles = json.dumps([a["nachrichten"] for a in m.anfragen], ensure_ascii=False)
    assert "example.invalid" not in alles and "5550123" not in alles
    frage, antw = await nachrichten(s, uid)
    assert (frage.rolle, antw.rolle) == ("operator", "assistent") and "noch nicht angeschrieben" in antw.text
    assert [w["name"] for w in antw.werkzeuge] == ["objekte_suchen", "objekt_details"]
    u = await s.get(AssistentUnterhaltung, uid)
    assert [x["role"] for x in u.verlauf] == ["user", "assistant", "user", "assistant", "user", "assistant"]
    assert u.laeuft_seit is None and str(o.id) in u.bekannte_ids


async def test_ein_vorschlag_ist_nur_eine_karte_erst_die_freigabe_sperrt(s, welt, werte):
    o = await objekt(s, welt, strasse="Sperrweg 1")
    m = Drehbuch(werkzeug("objekte_suchen", {"text": "Sperrweg", "projekt": None, "status": None, "limit": 5}),
                 lambda n: werkzeug("objekt_sperren", {"objekt_id": gefundene_id(n), "grund": "Eigentümer will nur Post"}),
                 antwort("Ich habe eine Karte zur Freigabe erstellt."))
    uid = await fragen(s, m, werte, "Sperr bitte den Sperrweg 1, der Eigentümer will nur Post.")
    [k] = (await s.execute(select(AssistentFreigabe).where(AssistentFreigabe.unterhaltung_id == uid))).scalars().all()
    await s.refresh(o)
    assert k.status == "offen" and k.nachricht_id is not None and o.sperre is None
    assert await assistent.freigeben(s, k.id, k.version, werte, MONTAG, "büro") == "Objekt gesperrt."
    await s.refresh(o)
    assert o.sperre == "von_hand" and o.sperre_text == "Eigentümer will nur Post" and k.status == "freigegeben"
    assert (await s.execute(select(Protokoll).where(Protokoll.art == "assistent_freigegeben", Protokoll.objekt_id == o.id))).first()
    with pytest.raises(Abgelehnt) as x:
        await assistent.freigeben(s, k.id, k.version, werte, MONTAG, "büro")
    assert x.value.code == "bereits_entschieden"


async def test_eine_nie_gezeigte_objekt_id_erreicht_keine_aktion(s, welt, werte):
    o = await objekt(s, welt)
    m = Drehbuch(werkzeug("objekt_sperren", {"objekt_id": str(o.id), "grund": "x"}), antwort("Das ging nicht."))
    uid = await fragen(s, m, werte)
    e = letztes_ergebnis(m.anfragen[-1]["nachrichten"])
    assert e["is_error"] and "kam in diesem Gespräch nicht vor" in e["content"]
    assert not (await s.execute(select(AssistentFreigabe).where(AssistentFreigabe.unterhaltung_id == uid))).first()
    [_, antw] = await nachrichten(s, uid)
    assert antw.werkzeuge == [{"name": "objekt_sperren", "eingabe": {"objekt_id": str(o.id), "grund": "x"}, "ok": False}]


async def test_aendert_sich_das_objekt_vor_der_freigabe_passiert_nichts(s, welt, werte):
    o = await objekt(s, welt, strasse="Wandelweg 2")
    m = Drehbuch(werkzeug("objekte_suchen", {"text": "Wandelweg", "projekt": None, "status": None, "limit": 5}),
                 lambda n: werkzeug("mail_adresse_aendern", {"objekt_id": gefundene_id(n), "adresse": "neu@example.invalid"}),
                 antwort("Karte erstellt."))
    uid = await fragen(s, m, werte)
    [k] = (await s.execute(select(AssistentFreigabe).where(AssistentFreigabe.unterhaltung_id == uid))).scalars().all()
    await aktionen.sperren(s, o.id, "von Hand dazwischen", werte, MONTAG, "jemand")
    with pytest.raises(Abgelehnt) as x:
        await assistent.freigeben(s, k.id, k.version, werte, MONTAG, "büro")
    assert x.value.code == "inhalt_veraltet"
    assert (await s.execute(select(Kontakt.email).where(Kontakt.objekt_id == o.id, Kontakt.rolle == "haupt"))).scalar_one() \
        == "eigentuemer@example.invalid"


async def test_ablehnen_und_ablaufen_aendern_nichts(s, welt, werte):
    o = await objekt(s, welt, strasse="Neinweg 4")
    schritte = lambda: (werkzeug("objekte_suchen", {"text": "Neinweg", "projekt": None, "status": None, "limit": 5}),  # noqa: E731
                        lambda n: werkzeug("vorgang_ablehnen", {"objekt_id": gefundene_id(n), "grund": "will nicht"}), antwort("Karte."))
    uid = await fragen(s, Drehbuch(*schritte()), werte)
    uid = await fragen(s, Drehbuch(*schritte()), werte, "Und noch einmal.", uid, MONTAG + timedelta(minutes=1))
    k1, k2 = (await s.execute(select(AssistentFreigabe).where(AssistentFreigabe.unterhaltung_id == uid)
                              .order_by(AssistentFreigabe.erstellt_am))).scalars().all()
    await assistent.ablehnen(s, k1.id, k1.version, MONTAG, "büro")
    with pytest.raises(Abgelehnt) as x:
        await assistent.freigeben(s, k2.id, k2.version, werte, MONTAG + timedelta(hours=25), "büro")
    assert x.value.code == "abgelaufen"
    await s.refresh(o)
    assert k1.status == "abgelehnt" and o.vorgang_status not in aktionen.ABGESCHLOSSEN
    v = await assistent.verlauf(s, uid, MONTAG + timedelta(hours=25))
    assert [c["status"] for c in v["karten"]] == ["abgelehnt", "abgelaufen"]
    assert len(v["nachrichten"]) == 4


async def test_gemerkte_regel_steht_erst_nach_freigabe_im_prompt(s, welt, werte):
    regel = "Hausverwaltung Musterbau nur telefonisch."
    m = Drehbuch(werkzeug("regel_merken", {"text": regel, "projekt": None}), antwort("Karte zum Merken erstellt."))
    uid = await fragen(s, m, werte, f"Merk dir: {regel}")
    [k] = (await s.execute(select(AssistentFreigabe).where(AssistentFreigabe.unterhaltung_id == uid))).scalars().all()
    m2 = Drehbuch(antwort("ok"))
    await fragen(s, m2, werte, "Hallo", uid)
    assert regel not in m2.anfragen[0]["system"]
    await assistent.freigeben(s, k.id, k.version, werte, MONTAG, "büro")
    m3 = Drehbuch(antwort("ok"))
    await fragen(s, m3, werte, "Hallo", uid)
    assert f"- {regel}" in m3.anfragen[0]["system"]
    [r] = [x for x in await assistent.regeln(s) if x["text"] == regel]
    await assistent.regel_schalten(s, r["id"], r["version"], False, MONTAG, "büro")
    m4 = Drehbuch(antwort("ok"))
    await fragen(s, m4, werte, "Hallo", uid)
    assert regel not in m4.anfragen[0]["system"]


async def test_aus_geschaltet_oder_dienst_fehler(s, welt, werte):
    aus = copy.deepcopy(werte)
    aus["ki"]["assistent"] = False
    with pytest.raises(Abgelehnt) as x:
        await fragen(s, Drehbuch(antwort("x")), aus)
    assert x.value.code == "ki_aus"
    uid = await fragen(s, Drehbuch(fehler=KiNichtVerfuegbar("Das Guthaben beim Sprachdienst ist aufgebraucht.")), werte)
    [_, f] = await nachrichten(s, uid)
    u = await s.get(AssistentUnterhaltung, uid)
    assert f.rolle == "fehler" and "Guthaben" in f.text and u.laeuft_seit is None
    # the question stays in the history; the next one joins it so the roles still alternate
    m = Drehbuch(antwort("Jetzt geht es."))
    await fragen(s, m, werte, "Noch einmal?", uid)
    [u1] = m.anfragen[0]["nachrichten"]
    assert u1["role"] == "user" and [b["text"] for b in u1["content"]] == ["Was ist mit der Teststraße 1?", "Noch einmal?"]


async def test_sperrliste_karte_nennt_die_folgen_und_prueft_sie_bei_freigabe(s, welt, werte):
    a = await objekt(s, welt, strasse="Listenweg 1", email="info@musterbau.example")
    m = Drehbuch(werkzeug("kontakt_sperrliste", {"eintrag": "@musterbau.example", "notiz": None}), antwort("Karte erstellt."))
    uid = await fragen(s, m, werte, "Sperr alles von @musterbau.example")
    [k] = (await s.execute(select(AssistentFreigabe).where(AssistentFreigabe.unterhaltung_id == uid))).scalars().all()
    assert ["Neu gesperrt", "1"] in k.zeilen
    await objekt(s, welt, strasse="Listenweg 2", email="buero@musterbau.example")  # the consequences changed
    with pytest.raises(Abgelehnt) as x:
        await assistent.freigeben(s, k.id, k.version, werte, MONTAG, "büro")
    assert x.value.code == "inhalt_veraltet"
    await s.refresh(a)
    assert a.sperre is None


async def test_http_fragen_und_freigeben(s, welt, werte, monkeypatch):
    o = await objekt(s, welt, strasse="Netzweg 9")

    async def sitzung():
        yield s

    async def ctx(_):
        return werte, MONTAG
    app.dependency_overrides[get_session] = sitzung
    app.dependency_overrides[ki_api.get_modell] = lambda: Drehbuch(
        werkzeug("objekte_suchen", {"text": "Netzweg", "projekt": None, "status": None, "limit": 5}),
        lambda n: werkzeug("objekt_sperren", {"objekt_id": gefundene_id(n), "grund": "Rechtsstreit"}),
        antwort("Die Karte wartet auf Ihre Freigabe."))
    monkeypatch.setattr(assistent_api, "_ctx", ctx)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            r = await c.post("/api/v1/assistent/fragen", json={"nachricht": "Sperr den Netzweg 9, Rechtsstreit."})
            assert r.status_code == 200, r.text
            v = r.json()
            [karte] = v["karten"]
            assert v["nachrichten"][-1]["text"] == "Die Karte wartet auf Ihre Freigabe." and karte["status"] == "offen"
            assert (await c.get("/api/v1/assistent/status")).json()["offene_karten"] >= 1
            r = await c.post(f"/api/v1/assistent/karten/{karte['id']}/freigeben", json={"version": karte["version"]})
            assert r.status_code == 200 and r.json()["satz"] == "Objekt gesperrt."
            r = await c.post(f"/api/v1/assistent/karten/{karte['id']}/ablehnen", json={"version": karte["version"]})
            assert r.status_code == 409 and r.json()["error"]["code"] == "bereits_entschieden"
            r = await c.post("/api/v1/assistent/fragen", json={"nachricht": "  "})
            assert r.status_code == 422
    finally:
        app.dependency_overrides.clear()
    await s.refresh(o)
    assert o.sperre == "von_hand"


async def test_regel_versionen_und_bewertung(s, welt, werte):
    """Audit 06 wave 4: changing a rule keeps the old wording as a version; an answer can be rated with a correction."""
    regel = "Hausverwaltung Musterbau nur telefonisch."
    m = Drehbuch(werkzeug("regel_merken", {"text": regel, "projekt": None}), antwort("Karte zum Merken erstellt."))
    uid = await fragen(s, m, werte, f"Merk dir: {regel}")
    [k] = (await s.execute(select(AssistentFreigabe).where(AssistentFreigabe.unterhaltung_id == uid))).scalars().all()
    await assistent.freigeben(s, k.id, k.version, werte, MONTAG, "büro")
    [r] = [x for x in await assistent.regeln(s) if x["text"] == regel]
    neu = "Hausverwaltung Musterbau nur telefonisch, nie vor 9 Uhr."
    await assistent.regel_aendern(s, r["id"], r["version"], neu, MONTAG, "chef")
    [r2] = [x for x in await assistent.regeln(s) if x["id"] == r["id"]]
    assert r2["text"] == neu and r2["version"] == r["version"] + 1
    assert [v["text"] for v in r2["versionen"]] == [regel]
    with pytest.raises(Abgelehnt):
        await assistent.regel_aendern(s, r["id"], r["version"], "alt", MONTAG, "chef")  # stale version
    m2 = Drehbuch(antwort("ok"))
    await fragen(s, m2, werte, "Hallo", uid)
    assert f"- {neu}" in m2.anfragen[0]["system"] and f"- {regel}\n" not in m2.anfragen[0]["system"]

    [a] = (await s.execute(select(AssistentNachricht).where(AssistentNachricht.unterhaltung_id == uid,
                                                            AssistentNachricht.rolle == "assistent").limit(1))).scalars().all()
    await assistent.bewerten(s, a.id, False, "Bitte immer zuerst die Projektfrist nennen.", MONTAG, "büro")
    v = await assistent.verlauf(s, uid, MONTAG)
    n = next(x for x in v["nachrichten"] if x["id"] == a.id)
    assert n["bewertung"] == {"hilfreich": False, "korrektur": "Bitte immer zuerst die Projektfrist nennen.", "von": "büro"}
    [frage] = [x for x in v["nachrichten"] if x["rolle"] == "operator"][:1]
    with pytest.raises(Abgelehnt):
        await assistent.bewerten(s, frage["id"], True, None, MONTAG, "büro")  # only answers can be rated
