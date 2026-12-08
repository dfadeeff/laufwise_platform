"""HTTP for stage 3: a reply read by the language model, and a person's decision on the suggestion."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.vorgang import _ctx
from app.db.session import get_session, transaktion
from app.ki.modell import KiNichtVerfuegbar, Sprachmodell, modell
from app.vorgang import ki_antwort
from app.vorgang.basis import Abgelehnt
from app.auth.zugang import akteur

router = APIRouter(prefix="/api/v1")


def get_modell() -> Sprachmodell | None:
    return modell()


@router.get("/klaerfaelle/{fall_id}/ki")
async def lesen(fall_id: uuid.UUID, s: AsyncSession = Depends(get_session), m: Sprachmodell | None = Depends(get_modell)):
    werte, _ = await _ctx(s)
    grund = None
    if m is None:
        grund = "Kein Schlüssel für den Sprachdienst eingerichtet."
    elif not werte["ki"]["antwortauswertung"]:
        grund = "Die KI-Auswertung ist ausgeschaltet (Einstellungen → Versand)."
    return {"verfuegbar": grund is None, "grund": grund, "vorschlag": await ki_antwort.lesen(s, fall_id, werte)}


@router.post("/klaerfaelle/{fall_id}/ki/auswerten")
async def auswerten(fall_id: uuid.UUID, s: AsyncSession = Depends(get_session), m: Sprachmodell | None = Depends(get_modell)):
    if m is None:
        raise Abgelehnt("ki_kein_schluessel", "Kein Schlüssel für den Sprachdienst eingerichtet.")
    async with transaktion(s):
        werte, t = await _ctx(s)
    try:
        await ki_antwort.auswerten(s, fall_id, m, werte, t)
    except KiNichtVerfuegbar as e:
        raise Abgelehnt("ki_nicht_verfuegbar", e.satz, 503) from None
    return await ki_antwort.lesen(s, fall_id, werte)


class UebernehmenIn(BaseModel):
    version: int
    aktion: str | None = None
    antwort_betreff: str | None = Field(None, max_length=200)
    antwort_text: str | None = Field(None, max_length=4000)


@router.post("/ki/vorschlaege/{vid}/uebernehmen")
async def uebernehmen(vid: uuid.UUID, body: UebernehmenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        antwort = (body.antwort_betreff or "", body.antwort_text or "") if (body.antwort_betreff or body.antwort_text) else None
        satz = await ki_antwort.uebernehmen(s, vid, body.version, body.aktion, antwort, werte, t, akteur())
        return {"satz": satz}


class VerwerfenIn(BaseModel):
    version: int
    richtig: str | None = None
    korrektur: str | None = Field(None, max_length=2000)


@router.post("/ki/vorschlaege/{vid}/verwerfen", status_code=204)
async def verwerfen(vid: uuid.UUID, body: VerwerfenIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        await ki_antwort.verwerfen(s, vid, body.version, body.richtig, body.korrektur, t, akteur())
