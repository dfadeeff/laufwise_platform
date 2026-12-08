"""Sending claimed mails through termin@ (stage 4). The rules were applied when the mail was claimed
(`leiter.versand_tick` → status `sendet`); here only the mailbox decides.

Per mail, no DB lock is held while Graph is called:
  1. tx: lock the row; still `sendet`/`unbestaetigt`? (someone may have stopped it)
  2. no draft yet → create it, then tx: store draft id + Internet-Message-ID. A crash in between leaves an
     unsent draft in termin@ — never a sent mail without a record.
  3. runbook mail_senden (worker thread) → tx: record the ruling with its receipt.

`unbestaetigt` = the send may have happened. It is only ever re-run through the runbook, whose
precondition (not in Sent Items, still a draft) makes a second send impossible. After MAX_VERSUCHE it is
`blockiert` with a sentence telling the office to look into the mailbox.
"""

from __future__ import annotations

import base64
import re

import uuid
from datetime import datetime

import anyio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.db.models import Logo, Postausgang
from app.m365 import mail as m365mail
from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar
from app.vorgang.basis import protokolliere

MAX_VERSUCHE = 6
JE_LAUF = 40


async def _sperren(s, mid: uuid.UUID) -> Postausgang | None:
    m = (await s.execute(select(Postausgang).where(Postausgang.id == mid).with_for_update(skip_locked=True))).scalar_one_or_none()
    return m if m is not None and m.status in ("sendet", "unbestaetigt") else None


async def _eine(sm: async_sessionmaker, g: Graph, postfach: str, mid: uuid.UUID, jetzt: datetime) -> str:
    async with sm() as s, s.begin():
        m = await _sperren(s, mid)
        if m is None:
            return "uebersprungen"
        entwurf = m365mail.Entwurf(m.graph_entwurf_id, m.internet_message_id) if m.graph_entwurf_id else None
        felder = {"mail_id": str(m.id), "an": m.empfaenger, "betreff": m.betreff or "", "text": m.text or "", "ics": m.anhang_ics,
                  "html": m.html, "logos": [],
                  "dateien": [(a["name"], a["content_type"], base64.b64decode(a["daten"])) for a in m.anhaenge or []]}
        if m.html:  # the logos the HTML names, as they are now
            felder["logos"] = [(f"logo_{l.pos}", l.content_type, l.daten) for l in (await s.execute(select(Logo))).scalars()
                               if f"cid:logo_{l.pos}" in m.html]
            # a logo removed since queueing: drop its image rather than send a broken frame
            da = {cid for cid, _, _ in felder["logos"]}
            felder["html"] = re.sub(r'<img src="cid:(logo_\w+)"[^>]*>', lambda x: x.group(0) if x.group(1) in da else "", m.html)
    if entwurf is None:
        try:
            entwurf = await anyio.to_thread.run_sync(lambda: m365mail.entwurf_anlegen(g, postfach, **felder))
        except (GraphFehler, GraphNichtErreichbar) as x:
            async with sm() as s, s.begin():
                if (m := await _sperren(s, mid)) is not None:
                    m.sendeversuche += 1
                    m.grund = f"Entwurf im Postfach nicht angelegt: {x}"
                    if isinstance(x, GraphFehler) and m.sendeversuche >= MAX_VERSUCHE:
                        m.status = "blockiert"
            return "kein_entwurf"
        async with sm() as s, s.begin():
            if (m := await _sperren(s, mid)) is None:
                return "uebersprungen"  # stopped meanwhile; the draft stays unsent in termin@
            m.graph_entwurf_id, m.internet_message_id = entwurf.id, entwurf.internet_message_id

    e = await anyio.to_thread.run_sync(lambda: m365mail.senden(g, postfach, entwurf))
    async with sm() as s, s.begin():
        m = (await s.execute(select(Postausgang).where(Postausgang.id == mid).with_for_update())).scalar_one()
        if e.status in ("gesendet", "schon_gesendet"):
            m.status, m.grund = "gesendet", None
            await protokolliere(s, jetzt, "mail_gesendet", "System", m.objekt_id, None, m.art, mail_id=m.id, beleg=e.spur)
        elif e.status == "nicht_erreichbar":
            m.grund = f"Postfach gerade nicht erreichbar – neuer Versuch beim nächsten Lauf. ({e.grund})"
        else:
            m.sendeversuche += 1
            m.status = "unbestaetigt"
            m.grund = "Versand noch nicht in „Gesendete Elemente“ bestätigt – wird erneut geprüft."
            if m.sendeversuche >= MAX_VERSUCHE:
                m.status = "blockiert"
                m.grund = "Versand nicht bestätigt. Bitte im Postfach termin@ unter „Gesendete Elemente“ und „Entwürfe“ nachsehen."
                await protokolliere(s, jetzt, "mail_versand_unklar", "System", m.objekt_id, None, m.art, mail_id=m.id, beleg=e.spur)
    return e.status


async def graph_tick(sm: async_sessionmaker, g: Graph | None, postfach: str | None, jetzt: datetime) -> dict[str, int]:
    if g is None or not postfach:
        return {}
    async with sm() as s:
        ids = list((await s.execute(select(Postausgang.id).where(Postausgang.status.in_(("sendet", "unbestaetigt")))
                                    .order_by(Postausgang.gesendet_am).limit(JE_LAUF))).scalars())
    z: dict[str, int] = {}
    for mid in ids:
        r = await _eine(sm, g, postfach, mid, jetzt)
        z[r] = z.get(r, 0) + 1
    return z
