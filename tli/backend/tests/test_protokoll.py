"""Block C: the journal. Each test runs in a rolled-back transaction and filters on its own project or object,
so the archive rows in the database never count."""

from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app.db.models import Protokoll
from app.vorgang import protokoll
from app.vorgang.basis import protokolliere
from tests.test_vorgang import MONTAG, TZ, anyio_backend, objekt, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def test_jede_art_im_archiv_und_im_code_hat_ein_label(s):
    """Cockpit showed the raw key for 52 of 105 kinds and could not filter by them."""
    im_archiv = set((await s.execute(select(Protokoll.art).distinct())).scalars())
    code = "\n".join(p.read_text() for p in Path("app").rglob("*.py"))
    im_code = set(re.findall(r'protokolliere\(\s*s,\s*[\w.()]+,\s*"([a-z_]+)"', code))
    assert im_code, "the pattern must find the writers"
    fehlt = sorted((im_archiv | im_code) - set(protokoll.ARTEN))
    assert fehlt == []


async def test_unbekannte_art_zeigt_nie_den_rohen_schluessel():
    assert "_" not in protokoll.label("ganz_neue_art")


async def test_routine_ist_versteckt_bis_man_sie_will(s, welt):
    o = await objekt(s, welt, "A 1")
    await protokolliere(s, MONTAG, "m365_rueckschreiben", "System", o.id, spalte="Status", vorher="offen", nachher="terminiert")
    await protokolliere(s, MONTAG, "buchung_bestaetigt", "kunde", o.id, termin=MONTAG.isoformat())
    f = protokoll.Filter(objekt_id=o.id)
    r = await protokoll.seite(s, f, TZ, None, 50)
    assert [e["art"] for e in r["eintraege"]] == ["buchung_bestaetigt"]
    assert r["eintraege"][0]["akteur"] == "Eigentümer" and r["eintraege"][0]["zusammenfassung"]
    f.routine = True
    r = await protokoll.seite(s, f, TZ, None, 50)
    assert len(r["eintraege"]) == 2


async def test_cursor_blaettert_lueckenlos_auch_bei_gleicher_zeit(s, welt):
    o = await objekt(s, welt, "A 1")
    for i in range(7):  # three share the same second
        await protokolliere(s, MONTAG + timedelta(seconds=min(i, 3)), "anruf", "Büro", o.id, ergebnis="erreicht")
    gesehen, cursor = [], None
    while True:
        r = await protokoll.seite(s, protokoll.Filter(objekt_id=o.id), TZ, cursor, 2)
        gesehen += [e["id"] for e in r["eintraege"]]
        cursor = r["next_cursor"]
        if not cursor:
            break
    assert len(gesehen) == 7 == len(set(gesehen))


async def test_filter_projekt_akteur_zeitraum_und_suche(s, welt):
    o = await objekt(s, welt, "Lindenallee 5")
    await protokolliere(s, MONTAG, "erkundung_erfasst", welt["erkunder"].name, o.id, we_bestaetigt=4)
    await protokolliere(s, MONTAG - timedelta(days=3), "anruf", "Büro", o.id, ergebnis="mailbox")
    basis = dict(projekt_ids=[welt["projekt"].id])
    r = await protokoll.seite(s, protokoll.Filter(**basis, akteur_typ="buero"), TZ, None, 50)
    assert [e["art"] for e in r["eintraege"]] == ["anruf"]
    r = await protokoll.seite(s, protokoll.Filter(**basis, von=MONTAG.date()), TZ, None, 50)
    assert [e["art"] for e in r["eintraege"]] == ["erkundung_erfasst"]
    r = await protokoll.seite(s, protokoll.Filter(**basis, q="Lindenallee"), TZ, None, 50)
    assert r["gesamt"] == 2
    r = await protokoll.seite(s, protokoll.Filter(**basis, gruppe="klaerung"), TZ, None, 50)
    assert [e["label"] for e in r["eintraege"]] == ["Anruf eingetragen"]


async def test_export_hat_dieselben_zeilen_wie_der_filter(s, welt):
    o = await objekt(s, welt, "A 1")
    await protokolliere(s, MONTAG, "anruf", "Büro", o.id, ergebnis="erreicht", notiz="ruft zurück")
    text = await protokoll.export_csv(s, protokoll.Filter(objekt_id=o.id), TZ)
    zeilen = text.lstrip("﻿").strip().splitlines()
    assert zeilen[0].startswith("Zeit;Art;Was") and len(zeilen) == 2 and "ruft zurück" in zeilen[1]


def test_zusammenfassung_ohne_rohe_codes():
    """Audit 2026-12-08 (2): call results were missing, states and line routes showed raw codes."""
    from app.vorgang.protokoll import zusammenfassung
    assert zusammenfassung("anruf", None, "nicht_erreicht", {}) == "Nicht erreicht"
    assert "Steiger durch Wohnungen" in zusammenfassung("erkundung_erfasst", None, None, {"leitungsweg": "wohnungssteiger"})
    assert zusammenfassung("irgendwas", "in_terminierung", "terminiert", {}) == "Termin angefragt → Termin steht"
    assert zusammenfassung("irgendwas", "von_hand", "frei", {}) == "Von Hand gestoppt → frei"
