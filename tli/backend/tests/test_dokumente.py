"""Audit 06 #19: the Aushang (and the Info-Blatt) travel with the installation confirmation when switched on. Private
owners get the PDF; companies and property managers hang it themselves from the Aushang list; WEG and unknown owners
follow their own switch. The PDF is made when the mail is queued, so what the preview shows is what is sent."""

from __future__ import annotations

import copy

import pytest

from app.vorgang import installation as inst
from tests.test_installation import frei, trupp  # noqa: F401 - fixture
from tests.test_vorgang import MONTAG, anyio_backend, mails, s, welt  # noqa: F401 - fixtures

pytestmark = pytest.mark.anyio


async def _bestaetigt(s, welt, strasse, art, **dokumente):
    w = copy.deepcopy(welt["werte"])
    w["dokumente"].update({"aushang_an_bestaetigung": False, "infoblatt_an_bestaetigung": False, "aushang_weg_weg": "pdf",
                           "aushang_weg_unbekannt": "pdf", **dokumente})  # independent of what is stored
    o = await frei(s, welt, strasse, we=6, leitungsweg="schacht", stunden=6)
    o.eigentuemer_art = art
    await inst.vorschlag_senden(s, o.id, w, MONTAG, "Büro", erwartet=None)
    await inst.buchen(s, o.id, w, MONTAG, "kunde")
    [m] = await mails(s, o.id, "bestaetigung")
    return [a["name"] for a in m.anhaenge or []], m


async def test_aushang_und_infoblatt_an_der_bestaetigung(s, welt, trupp):
    namen, m = await _bestaetigt(s, welt, "Dokumentweg 1", "privat", aushang_an_bestaetigung=True, infoblatt_an_bestaetigung=True)
    assert namen == ["Aushang.pdf", "Info-Blatt.pdf"] and m.anhaenge[0]["daten"]  # the PDF itself is stored
    assert (await _bestaetigt(s, welt, "Dokumentweg 2", "privat"))[0] == []  # switches off (Cockpit's default)
    assert (await _bestaetigt(s, welt, "Dokumentweg 3", "hausverwaltung", aushang_an_bestaetigung=True))[0] == []  # hangs it up itself
    assert (await _bestaetigt(s, welt, "Dokumentweg 4", "weg", aushang_an_bestaetigung=True, aushang_weg_weg="liste"))[0] == []
    assert (await _bestaetigt(s, welt, "Dokumentweg 5", "weg", aushang_an_bestaetigung=True))[0] == ["Aushang.pdf"]


def test_anhang_geht_mit_in_den_entwurf():
    from app.m365 import mail as m365mail

    class G:
        def schreiben(self, methode, pfad, json=None):
            self.json = json
            return {"id": "e1", "internetMessageId": "<x>"}
    g = G()
    m365mail.entwurf_anlegen(g, "termin@x", mail_id="1", an="a@b", betreff="B", text="T", dateien=[("Aushang.pdf", "application/pdf", b"%PDF")])
    [a] = g.json["attachments"]
    assert (a["name"], a["contentType"], a.get("isInline", False)) == ("Aushang.pdf", "application/pdf", False)
