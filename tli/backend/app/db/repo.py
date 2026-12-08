"""Every query lives here (CLAUDE.md §0: persistence owns the queries)."""

from __future__ import annotations

import re

import uuid
from datetime import datetime

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from sqlalchemy.dialects.postgresql import distinct_on

from app.db.models import (
    Buchung, Erkundung, Klaerfall, Kontakt, Objekt, Postausgang, PostausgangObjekt, Projekt, Protokoll, Ressource,
)


async def projekte_mit_zahlen(s: AsyncSession) -> list[tuple[Projekt, dict[str, int], int]]:
    projekte = (await s.scalars(select(Projekt).order_by(Projekt.gebiet, Projekt.name))).all()
    rows = (await s.execute(
        select(Objekt.projekt_id, Objekt.status, func.count(), func.sum(Objekt.we))
        .group_by(Objekt.projekt_id, Objekt.status)
    )).all()
    zahlen: dict[uuid.UUID, dict[str, int]] = {}
    we: dict[uuid.UUID, int] = {}
    for pid, status, n, w in rows:
        zahlen.setdefault(pid, {})[status] = n
        we[pid] = we.get(pid, 0) + (w or 0)
    return [(p, zahlen.get(p.id, {}), we.get(p.id, 0)) for p in projekte]


def _objekt_filter(q: Select, *, text: str | None, projekt_id: uuid.UUID | None, status: list[str] | None) -> Select:
    if projekt_id:
        q = q.where(or_(Objekt.projekt_id == projekt_id,
                        Objekt.projekt_id.in_(select(Projekt.id).where(Projekt.haupt_id == projekt_id))))
    if status:
        q = q.where(Objekt.status.in_(status))
    if text:
        like = f"%{text.strip()}%"
        bedingungen = [Objekt.strasse.ilike(like), Objekt.plz.ilike(like), Objekt.ort.ilike(like), Objekt.extern_id.ilike(like),
                       Objekt.id.in_(select(Kontakt.objekt_id).where(or_(
                           Kontakt.name.ilike(like), Kontakt.firma.ilike(like), Kontakt.email.ilike(like))))]
        ziffern = re.sub(r"\D", "", text)
        if len(ziffern) >= 4 and re.fullmatch(r"[\d\s()./+-]+", text.strip()):
            # a phone number: compare digits only, so spaces, slashes and dashes don't matter
            bedingungen.append(Objekt.id.in_(select(Kontakt.objekt_id).where(
                func.regexp_replace(Kontakt.telefon, "[^0-9]", "", "g").contains(ziffern))))
        q = q.where(or_(*bedingungen))
    return q


async def objekte_suchen(s: AsyncSession, *, text: str | None, projekt_id: uuid.UUID | None,
                         status: list[str] | None, limit: int, offset: int) -> tuple[list[tuple[Objekt, str | None]], int]:
    haupt = (select(Kontakt.objekt_id, func.min(func.coalesce(Kontakt.name, Kontakt.firma)).label("name"))
             .where(Kontakt.rolle == "haupt").group_by(Kontakt.objekt_id).subquery())
    q = _objekt_filter(select(Objekt, haupt.c.name).outerjoin(haupt, haupt.c.objekt_id == Objekt.id),
                       text=text, projekt_id=projekt_id, status=status)
    total = await s.scalar(_objekt_filter(select(func.count()).select_from(Objekt),
                                          text=text, projekt_id=projekt_id, status=status))
    rows = (await s.execute(q.order_by(Objekt.geaendert_am.desc(), Objekt.strasse).limit(limit).offset(offset))).all()
    return [(o, n) for o, n in rows], total or 0


async def status_zaehler(s: AsyncSession, *, text: str | None = None, projekt_id: uuid.UUID | None = None) -> dict[str, int]:
    """Counts per status for the same search, ignoring the status filter: every chip shows its number."""
    q = _objekt_filter(select(Objekt.status, func.count()).group_by(Objekt.status), text=text, projekt_id=projekt_id, status=None)
    return {st: n for st, n in (await s.execute(q)).all()}


async def listen_extras(s: AsyncSession, ids: list[uuid.UUID]) -> tuple[dict, dict]:
    """For one page: the next live appointment per object (proposed or confirmed) and the latest surveyed hours."""
    if not ids:
        return {}, {}
    termine = (await s.execute(
        select(Buchung.objekt_id, Buchung.art, Buchung.status, Buchung.beginnt, Ressource.name)
        .join(Ressource, Ressource.id == Buchung.ressource_id)
        .where(Buchung.objekt_id.in_(ids), Buchung.status.in_(("vorgeschlagen", "bestaetigt")))
        .order_by(Buchung.objekt_id, Buchung.beginnt).ext(distinct_on(Buchung.objekt_id)))).all()
    stunden = (await s.execute(
        select(Erkundung.objekt_id, Erkundung.aufwand_stunden).where(Erkundung.objekt_id.in_(ids))
        .order_by(Erkundung.objekt_id, Erkundung.erfasst_am.desc()).ext(distinct_on(Erkundung.objekt_id)))).all()
    return ({oid: {"art": art, "status": st, "beginnt": b, "ressource": r} for oid, art, st, b, r in termine},
            {oid: h for oid, h in stunden})


async def objekt_ids_suchen(s: AsyncSession, *, text: str | None, projekt_id: uuid.UUID | None,
                            status: list[str] | None) -> list[uuid.UUID]:
    """Every id the object list would show for this filter (the export takes all, not one page)."""
    return list((await s.execute(_objekt_filter(select(Objekt.id), text=text, projekt_id=projekt_id, status=status))).scalars())


async def objekt_detail(s: AsyncSession, objekt_id: uuid.UUID):
    o = await s.scalar(select(Objekt).options(selectinload(Objekt.kontakte)).where(Objekt.id == objekt_id))
    if o is None:
        return None
    projekt = await s.get(Projekt, o.projekt_id)
    buchungen = (await s.execute(
        select(Buchung, Ressource.name).join(Ressource, Ressource.id == Buchung.ressource_id)
        .where(Buchung.objekt_id == objekt_id).order_by(Buchung.beginnt.desc())
    )).all()
    erkundungen = (await s.scalars(select(Erkundung).where(Erkundung.objekt_id == objekt_id)
                                   .order_by(Erkundung.erfasst_am.desc()))).all()
    verlauf = (await s.scalars(select(Protokoll).where(Protokoll.objekt_id == objekt_id)
                               .order_by(Protokoll.zeit.desc()).limit(500))).all()
    klaerfaelle = (await s.scalars(select(Klaerfall).where(Klaerfall.objekt_id == objekt_id)
                                   .order_by(Klaerfall.offen.desc(), Klaerfall.erstellt_am.desc()))).all()
    mails = (await s.scalars(select(Postausgang).join(PostausgangObjekt, PostausgangObjekt.postausgang_id == Postausgang.id)
                             .where(PostausgangObjekt.objekt_id == objekt_id).order_by(Postausgang.erstellt_am.desc()))).all()
    return o, projekt, buchungen, erkundungen, verlauf, klaerfaelle, mails


async def ressourcen(s: AsyncSession) -> list[Ressource]:
    return list((await s.scalars(select(Ressource).order_by(Ressource.art, Ressource.name))).all())


async def buchungen_im_zeitraum(s: AsyncSession, von: datetime, bis: datetime, art: str | None):
    q = (select(Buchung, Objekt, Ressource.name)
         .join(Objekt, Objekt.id == Buchung.objekt_id).join(Ressource, Ressource.id == Buchung.ressource_id)
         .where(and_(Buchung.beginnt >= von, Buchung.beginnt < bis)).order_by(Buchung.beginnt))
    if art:
        q = q.where(Buchung.art == art)
    return (await s.execute(q)).all()


async def buchungen_zaehler(s: AsyncSession, von: datetime, bis: datetime, projekt_id: uuid.UUID | None = None) -> dict[str, int]:
    q = select(Buchung.status, func.count()).where(and_(Buchung.beginnt >= von, Buchung.beginnt < bis))
    if projekt_id:
        q = q.where(Buchung.objekt_id.in_(_objekt_filter(select(Objekt.id), text=None, projekt_id=projekt_id, status=None)))
    rows = (await s.execute(q.group_by(Buchung.status))).all()
    return {k: v for k, v in rows}


async def erkundungen_ohne_ergebnis(s: AsyncSession, bis: datetime) -> int:
    """Confirmed surveys in the past whose object never got a result."""
    return await s.scalar(
        select(func.count(func.distinct(Buchung.objekt_id)))
        .where(Buchung.art == "erkundung", Buchung.status.in_(["bestaetigt", "erledigt"]), Buchung.beginnt < bis,
               ~Buchung.objekt_id.in_(select(Erkundung.objekt_id)))
    ) or 0


async def aufwand_nach_leitungsweg(s: AsyncSession) -> list[tuple[str, int, float, float]]:
    return (await s.execute(
        select(Erkundung.leitungsweg, func.count(), func.avg(Erkundung.aufwand_stunden),
               func.avg(Erkundung.we_bestaetigt))
        .where(Erkundung.leitungsweg.is_not(None)).group_by(Erkundung.leitungsweg)
        .order_by(func.count().desc()))).all()


async def letzte_ereignisse(s: AsyncSession, limit: int = 12):
    return (await s.execute(
        select(Protokoll, Objekt.strasse, Objekt.ort).outerjoin(Objekt, Objekt.id == Protokoll.objekt_id)
        .where(Protokoll.art.in_(["buchung_bestaetigt", "erkundung_erfasst", "inbound_reply", "erkundung_angefragt",
                                  "buchung_umgebucht", "klaerfall_freigegeben"]))
        .order_by(Protokoll.zeit.desc()).limit(limit))).all()

