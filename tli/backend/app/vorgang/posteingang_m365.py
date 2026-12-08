"""Mail arriving in termin@ (stage 4b): classify, find the object, apply the same effect as a manual
assignment (klaerung.eingang_wirkung). Each message is its own transaction; reading it twice is a no-op
(unique Internet-Message-ID).

Only mail received after the inbox was switched on is processed: older mail is already in the record from
the Cockpit archive, and processing it again would reopen settled cases.
"""

from __future__ import annotations

import uuid
from datetime import datetime

import anyio
from sqlalchemy import String, cast, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import Buchungslink, Eingang, Klaerfall, Objekt, Postausgang, PostausgangObjekt, SyncStand
from app.domain import eingang as dom
from app.m365 import posteingang as m365in
from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar
from app.vorgang.basis import protokolliere, token_hash
from app.vorgang.klaerung import eingang_wirkung

DELTA, AB = "posteingang_delta", "posteingang_ab"
MAX_SEITEN = 10


def _nachricht(msg: dict) -> dom.Nachricht:
    kopf = {h["name"].lower(): h["value"] for h in msg.get("internetMessageHeaders") or []}
    absender = ((msg.get("from") or {}).get("emailAddress") or {}).get("address")
    return dom.Nachricht(absender=absender, betreff=msg.get("subject") or "", text=(msg.get("body") or {}).get("content") or "",
                         kopf=kopf, odata_typ=msg.get("@odata.type") or "#microsoft.graph.message")


async def _objekte(s: AsyncSession, h: dom.Hinweise, klassifikation: str) -> tuple[list[uuid.UUID], str]:
    """Strongest clue first; the first kind that names objects decides."""
    if h.message_ids:
        ids = list((await s.execute(select(PostausgangObjekt.objekt_id).join(Postausgang, Postausgang.id == PostausgangObjekt.postausgang_id)
                                    .where(Postausgang.internet_message_id.in_(h.message_ids)))).scalars())
        if ids:
            return sorted(set(ids), key=str), "dsn" if klassifikation == "bounce" else "in_reply_to"
    if h.mail_ids:
        ids = list((await s.execute(select(PostausgangObjekt.objekt_id).where(PostausgangObjekt.postausgang_id.in_(h.mail_ids)))).scalars())
        if ids:
            return sorted(set(ids), key=str), "dsn"
    if h.tokens:
        ids = list((await s.execute(select(Buchungslink.objekt_id).where(Buchungslink.token_hash.in_([token_hash(t) for t in h.tokens])))).scalars())
        if ids:
            return sorted(set(ids), key=str), "booking_token"
    for r in h.referenzen:  # TLI-1A2B3C4D = the first 8 hex digits of the object id; only if unique
        ids = list((await s.execute(select(Objekt.id).where(cast(Objekt.id, String).like(f"{r.lower()}%")).limit(2))).scalars())
        if len(ids) == 1:
            return ids, "referenz"
    return [], "none"


async def verarbeiten(s: AsyncSession, msg: dict, werte: dict, jetzt: datetime, eigene_domain: str) -> Eingang | None:
    n = _nachricht(msg)
    klass = dom.klassifizieren(n, eigene_domain)
    neu, zitat = dom.ohne_zitat(n.text) if klass in ("reply", "intern", "calendar_reply") else (n.text, None)
    objekte, zuordnung = await _objekte(s, dom.hinweise(n, klass), klass)
    eid = uuid.uuid4()
    r = await s.execute(pg_insert(Eingang).values(
        id=eid, empfangen_am=datetime.fromisoformat(msg["receivedDateTime"].replace("Z", "+00:00")), absender=n.absender,
        betreff=n.betreff or None, klassifikation=klass, zuordnung=zuordnung, objekt_id=objekte[0] if len(objekte) == 1 else None,
        text=neu[:20000] or None, zitat=(zitat or "")[:5000] or None, version=1, quelle="tli",
        internet_message_id=msg.get("internetMessageId") or f"<graph-{msg['id']}>",
    ).on_conflict_do_nothing(index_elements=["internet_message_id"]).returning(Eingang.id))
    if r.scalar_one_or_none() is None:
        return None  # read before
    e = await s.get(Eingang, eid)
    if len(objekte) == 1 or (klass == "bounce" and objekte):  # a bounced Sammelmail: one address, all its objects
        for oid in objekte:
            o = (await s.execute(select(Objekt).where(Objekt.id == oid).with_for_update())).scalar_one()
            await eingang_wirkung(s, e, o, werte, jetzt, "System", "automatisch zugeordnet")
    elif objekte and klass in ("reply", "calendar_reply", "intern"):
        adressen = {o.id: f"{o.strasse}, {o.plz} {o.ort}" for o in (await s.execute(select(Objekt).where(Objekt.id.in_(objekte)))).scalars()}
        s.add(Klaerfall(id=uuid.uuid4(), objekt_id=None, grund="sammelantwort_zuordnen", text="Antwort auf eine Sammelmail – Objekt unklar",
                        offen=True, erstellt_am=jetzt, nachricht_id=e.id, quelle="tli", version=1,
                        details={"sammel_objekte": [{"id": str(i), "adresse": adressen.get(i)} for i in objekte]}))
    await protokolliere(s, jetzt, "eingang_empfangen", "System", e.objekt_id, None, klass, eingang_id=e.id, zuordnung=zuordnung,
                        objekte=len(objekte))
    return e


async def _stand(sm: async_sessionmaker, name: str) -> str | None:
    async with sm() as s:
        x = await s.get(SyncStand, name)
        return x.wert if x else None


async def _setzen(s: AsyncSession, name: str, wert: str, jetzt: datetime) -> None:
    await s.execute(pg_insert(SyncStand).values(name=name, wert=wert, aktualisiert_am=jetzt)
                    .on_conflict_do_update(index_elements=["name"], set_={"wert": wert, "aktualisiert_am": jetzt}))


async def posteingang_tick(sm: async_sessionmaker, g: Graph | None, postfach: str | None, werte: dict, jetzt: datetime) -> dict[str, int]:
    if g is None or not postfach:
        return {}
    ab = await _stand(sm, AB)
    if ab is None:
        async with sm() as s, s.begin():
            await _setzen(s, AB, jetzt.isoformat(), jetzt)
        ab = jetzt.isoformat()
    ab_dt = datetime.fromisoformat(ab)
    domain = postfach.split("@", 1)[-1]
    link = await _stand(sm, DELTA)
    z = {"neu": 0, "schon_da": 0, "aelter": 0}
    try:
        for _ in range(MAX_SEITEN):
            ids, weiter, fertig = await anyio.to_thread.run_sync(lambda l=link: m365in.delta_seite(g, postfach, l))
            for mid in ids:
                msg = await anyio.to_thread.run_sync(lambda m=mid: m365in.nachricht(g, postfach, m))
                if msg is None:
                    continue
                if datetime.fromisoformat(msg["receivedDateTime"].replace("Z", "+00:00")) < ab_dt:
                    z["aelter"] += 1
                    continue
                async with sm() as s, s.begin():
                    z["neu" if await verarbeiten(s, msg, werte, jetzt, domain) else "schon_da"] += 1
            link = weiter or fertig
            async with sm() as s, s.begin():  # after the page: a restart resumes here, re-reading at most this page
                await _setzen(s, DELTA, link, jetzt)
            if not weiter:
                break
    except GraphFehler as x:
        if x.status == 410:  # delta link expired: start over; `ab` and the unique id keep it from repeating anything
            async with sm() as s, s.begin():
                await s.execute(SyncStand.__table__.delete().where(SyncStand.name == DELTA))
        z["fehler"] = 1
        z["grund"] = str(x)  # type: ignore[assignment]
    except GraphNichtErreichbar as x:
        z["fehler"] = 1
        z["grund"] = str(x)  # type: ignore[assignment]
    return z
