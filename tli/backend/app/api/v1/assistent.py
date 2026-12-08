"""HTTP for the assistant (stage 3b): ask, read the conversation, decide on proposal cards, switch rules."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.ki import get_modell
from app.api.v1.vorgang import _ctx
from app.config import settings
from app.db.session import get_session, transaktion
from app.ki.modell import Sprachmodell
from app.vorgang import assistent
from app.vorgang.basis import Abgelehnt
from app.auth.zugang import akteur

router = APIRouter(prefix="/api/v1/assistent")


class FrageIn(BaseModel):
    nachricht: str = Field(max_length=assistent.MAX_FRAGE)
    unterhaltung_id: uuid.UUID | None = None


class EntscheidungIn(BaseModel):
    version: int


class RegelIn(BaseModel):
    version: int
    aktiv: bool | None = None
    text: str | None = None


class BewertungIn(BaseModel):
    hilfreich: bool
    korrektur: str | None = None


@router.get("/status")
async def status(s: AsyncSession = Depends(get_session), m: Sprachmodell | None = Depends(get_modell)):
    werte, t = await _ctx(s)
    grund = None
    if m is None:
        grund = "Kein Schlüssel für den Sprachdienst eingerichtet."
    elif not werte["ki"]["assistent"]:
        grund = "Der Assistent ist ausgeschaltet (Einstellungen → Versand)."
    return {"verfuegbar": grund is None, "grund": grund, "offene_karten": len(await assistent.offene_karten(s, t))}


@router.get("/unterhaltungen")
async def unterhaltungen(s: AsyncSession = Depends(get_session)):
    return await assistent.unterhaltungen(s)


@router.get("/unterhaltungen/{uid}")
async def verlauf(uid: uuid.UUID, s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    return await assistent.verlauf(s, uid, t)


@router.post("/fragen")
async def fragen(body: FrageIn, s: AsyncSession = Depends(get_session), m: Sprachmodell | None = Depends(get_modell)):
    async with transaktion(s):
        werte, t = await _ctx(s)
    if m is None:
        raise Abgelehnt("ki_kein_schluessel", "Kein Schlüssel für den Sprachdienst eingerichtet.")
    uid = await assistent.fragen(s, body.unterhaltung_id, body.nachricht, m, werte, t, akteur(), settings.worker_an)
    return await assistent.verlauf(s, uid, t)


@router.get("/karten")
async def karten(s: AsyncSession = Depends(get_session)):
    _, t = await _ctx(s)
    return await assistent.offene_karten(s, t)


@router.post("/karten/{fid}/freigeben")
async def freigeben(fid: uuid.UUID, body: EntscheidungIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        werte, t = await _ctx(s)
        satz = await assistent.freigeben(s, fid, body.version, werte, t, akteur())
    return {"satz": satz}


@router.post("/karten/{fid}/ablehnen", status_code=204)
async def ablehnen(fid: uuid.UUID, body: EntscheidungIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        await assistent.ablehnen(s, fid, body.version, t, akteur())
    return Response(status_code=204)


@router.get("/regeln")
async def regeln(s: AsyncSession = Depends(get_session)):
    return await assistent.regeln(s)


@router.post("/regeln/{rid}")
async def regel_schalten(rid: uuid.UUID, body: RegelIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        if body.text is not None:
            await assistent.regel_aendern(s, rid, body.version, body.text, t, akteur())
        elif body.aktiv is not None:
            await assistent.regel_schalten(s, rid, body.version, body.aktiv, t, akteur())
    return await assistent.regeln(s)


@router.post("/nachrichten/{nid}/bewertung", status_code=204)
async def bewerten(nid: uuid.UUID, body: BewertungIn, s: AsyncSession = Depends(get_session)):
    async with transaktion(s):
        _, t = await _ctx(s)
        await assistent.bewerten(s, nid, body.hilfreich, body.korrektur, t, akteur())
    return Response(status_code=204)
