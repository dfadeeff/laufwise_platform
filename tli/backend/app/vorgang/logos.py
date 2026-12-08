"""The two logos (audit 06 #7, spec 05 S2): left = network operator, right = company. PNG or SVG up to
500 kB. Only a PNG up to 300 kB goes into the mail head (app/vorgang/mails.mail_logos); SVG stays on documents."""
from __future__ import annotations

import base64
import binascii
import hashlib
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Logo
from app.vorgang.aktionen import Feldfehler
from app.vorgang.basis import Abgelehnt, protokolliere
from app.vorgang.mails import MAIL_LOGO_MAX

POSITIONEN = {"links": "Logo links (Netzbetreiber)", "rechts": "Logo rechts (Firma)"}
MAX = 500 * 1024
TYPEN = {"image/png": b"\x89PNG\r\n\x1a\n", "image/svg+xml": None}


def _pos(pos: str) -> str:
    if pos not in POSITIONEN:
        raise Abgelehnt("nicht_gefunden", "Es gibt nur ein Logo links und eines rechts.", 404)
    return pos


async def uebersicht(s: AsyncSession) -> dict:
    da = {l.pos: l for l in (await s.execute(select(Logo))).scalars()}
    return {p: ({"content_type": l.content_type, "groesse": len(l.daten), "sha256": l.sha256, "geaendert_am": l.geaendert_am,
                 "geaendert_von": l.geaendert_von, "im_mailkopf": l.content_type == "image/png" and len(l.daten) <= MAIL_LOGO_MAX}
                if (l := da.get(p)) else None) for p in POSITIONEN}


async def setzen(s: AsyncSession, pos: str, content_type: str, inhalt_b64: str, jetzt: datetime, akteur: str) -> dict:
    _pos(pos)
    if content_type not in TYPEN:
        raise Feldfehler({"datei": "Bitte ein PNG oder SVG wählen."})
    try:
        daten = base64.b64decode(inhalt_b64, validate=True)
    except (binascii.Error, ValueError):
        raise Feldfehler({"datei": "Die Datei kam nicht vollständig an. Bitte noch einmal wählen."}) from None
    if not daten:
        raise Feldfehler({"datei": "Die Datei ist leer."})
    if len(daten) > MAX:
        raise Feldfehler({"datei": "Das Logo ist größer als 500 kB."})
    kopf = TYPEN[content_type]
    if (kopf and not daten.startswith(kopf)) or (content_type == "image/svg+xml" and b"<svg" not in daten[:2000]):
        raise Feldfehler({"datei": "Der Inhalt passt nicht zum Dateityp."})
    if content_type == "image/svg+xml" and (b"<script" in daten.lower() or b"onload=" in daten.lower()):
        raise Feldfehler({"datei": "Dieses SVG enthält Skripte und wird nicht angenommen."})
    l = await s.get(Logo, pos, with_for_update=True)
    if l is None:
        l = Logo(pos=pos)
        s.add(l)
    l.content_type, l.daten, l.sha256 = content_type, daten, hashlib.sha256(daten).hexdigest()
    l.geaendert_am, l.geaendert_von = jetzt, akteur
    await s.flush()
    await protokolliere(s, jetzt, "einstellungen_gespeichert", akteur, None, None, None, label=f"{POSITIONEN[pos]} hochgeladen")
    return await uebersicht(s)


async def entfernen(s: AsyncSession, pos: str, jetzt: datetime, akteur: str) -> dict:
    l = await s.get(Logo, _pos(pos), with_for_update=True)
    if l is not None:
        await s.delete(l)
        await s.flush()
        await protokolliere(s, jetzt, "einstellungen_gespeichert", akteur, None, None, None, label=f"{POSITIONEN[pos]} entfernt")
    return await uebersicht(s)


async def bild(s: AsyncSession, pos: str) -> Logo:
    l = await s.get(Logo, _pos(pos))
    if l is None:
        raise Abgelehnt("nicht_gefunden", "Kein Logo.", 404)
    return l
