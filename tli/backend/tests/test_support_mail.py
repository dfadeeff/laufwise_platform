"""Audit 06 #8: a report reaches the support address, and the reporter hears back by mail. Nothing leaves before
M365 is connected: both mails wait in the Postausgang like every other mail."""

from __future__ import annotations

import copy
import uuid

import pytest
from sqlalchemy import select

from app.db.models import Postausgang
from app.vorgang import support
from tests.test_vorgang import MONTAG, anyio_backend, s, welt  # noqa: F401

pytestmark = pytest.mark.anyio


async def _mails(s, art):
    return list((await s.execute(select(Postausgang).where(Postausgang.art == art))).scalars())


async def test_meldung_und_antwort_gehen_per_mail(s, welt):
    w = copy.deepcopy(welt["werte"])
    w["support"] = {"email": "support@example.invalid"}
    m = await support.melden(s, "stoerung", "versand", "Es geht keine Mail hinaus.", None, "Postausgang", uuid.uuid4().hex,
                             w, MONTAG, "Büro Eins", email="buero@example.invalid")
    [an_support] = await _mails(s, "support_meldung")
    assert an_support.empfaenger == "support@example.invalid" and "Störung" in an_support.betreff and "Büro Eins" in an_support.text
    # the reporter's own follow-up does not mail them back
    await support.schreiben(s, m.id, "Noch ein Beispiel: Zeile 12.", None, 1, MONTAG, "Büro Eins", werte=w)
    assert await _mails(s, "support_antwort") == []
    await support.schreiben(s, m.id, "Versand wieder angestoßen.", "geloest", 2, MONTAG, "Support", werte=w)
    [antwort] = await _mails(s, "support_antwort")
    assert antwort.empfaenger == "buero@example.invalid" and "Gelöst" in antwort.betreff and "Versand wieder angestoßen." in antwort.text


async def test_ohne_support_adresse_keine_mail(s, welt):
    w = copy.deepcopy(welt["werte"])
    w["support"] = {"email": ""}
    await support.melden(s, "frage", "oberflaeche", "Wie exportiere ich?", None, None, uuid.uuid4().hex, w, MONTAG, "Lokal")
    assert await _mails(s, "support_meldung") == []
