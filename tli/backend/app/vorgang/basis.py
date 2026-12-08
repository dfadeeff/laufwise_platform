"""Shared pieces of every action: refusal, settings, protocol, tokens, the object lock.

Every action follows the governed order (ARCHITECTURE.md §8): lock + precondition → write →
postcondition (re-read) → protocol → lage. A refused precondition raises `Abgelehnt` before anything is
written; the session is rolled back by the caller on any exception.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Einstellungen, Objekt, Protokoll
from app.domain.einstellungen import mit_standard


class Abgelehnt(Exception):
    """A precondition failed. `satz` is shown to the user as is (German, says what to do)."""

    def __init__(self, code: str, satz: str, status: int = 409) -> None:
        super().__init__(satz)
        self.code, self.satz, self.status = code, satz, status


async def einstellungen(s: AsyncSession) -> dict:
    row = await s.get(Einstellungen, 1)
    return mit_standard(row.werte if row else None)


def jetzt(werte: dict) -> datetime:
    return datetime.now(ZoneInfo(werte["zeitzone"]))


async def protokolliere(s: AsyncSession, zeit: datetime, art: str, akteur: str, objekt_id: uuid.UUID | None = None,
                        vorher: str | None = None, nachher: str | None = None, **details) -> None:
    await s.execute(insert(Protokoll).values(
        id=uuid.uuid4(), zeit=zeit, art=art, akteur=akteur, objekt_id=objekt_id, vorher=vorher, nachher=nachher,
        details={k: (str(v) if isinstance(v, (uuid.UUID, datetime)) else v) for k, v in details.items()}, quelle="tli",
    ))


async def sperre_objekt(s: AsyncSession, objekt_id: uuid.UUID, erwartet: int | None = None) -> Objekt:
    """Row lock for the duration of the transaction; with `erwartet`, refuse a stale view."""
    o = (await s.execute(select(Objekt).where(Objekt.id == objekt_id).with_for_update())).scalar_one_or_none()
    if o is None:
        raise Abgelehnt("nicht_gefunden", "Dieses Objekt gibt es nicht.", 404)
    if erwartet is not None and o.version != erwartet:
        raise Abgelehnt("veraltet", "Das Objekt hat sich inzwischen geändert. Bitte neu laden und noch einmal versuchen.")
    return o


def neues_token() -> tuple[str, str]:
    """(token for the link, sha256 to store). 32 random bytes, URL-safe."""
    t = secrets.token_urlsafe(32)
    return t, token_hash(t)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def referenz(objekt_id: uuid.UUID) -> str:
    return f"TLI-{objekt_id.hex[:8].upper()}"


WOCHENTAG = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONAT = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


def termin_text(beginnt: datetime, endet: datetime, tz: ZoneInfo) -> str:
    b, e = beginnt.astimezone(tz), endet.astimezone(tz)
    return f"{WOCHENTAG[b.weekday()]}, {b.day}. {MONAT[b.month - 1]} {b.year}, {b:%H:%M}–{e:%H:%M} Uhr"
