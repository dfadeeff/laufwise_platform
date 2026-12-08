"""Cutover from Cockpit (audit 06 #1). Cockpit's mails link to termin.tli-tech.de/booking/<token>; those tokens
are not in the archive (only ~150 survive in quoted replies), so they cannot be honoured one by one. Instead every
owner with a live appointment gets one mail with a link to our booking page, and /booking/* on our side explains
the change to anyone who still clicks an old link. Nothing is sent before an admin has seen the numbers."""

from __future__ import annotations

import hashlib
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Buchung, Objekt
from app.vorgang.aktionen import _neuer_link, links
from app.vorgang.basis import Abgelehnt, protokolliere
from app.vorgang.mails import MailObjekt, einreihen, empfaenger

ART = "link_umzug"
LEBEND = ("bestaetigt", "vorgeschlagen")


async def _ziele(s: AsyncSession, jetzt: datetime) -> list[tuple[Objekt, Buchung]]:
    """The next live appointment per object: one mail per object, about the date that matters next."""
    rows = (await s.execute(select(Objekt, Buchung).join(Buchung, Buchung.objekt_id == Objekt.id)
                            .where(Buchung.status.in_(LEBEND), Buchung.beginnt > jetzt, Objekt.sperre.is_(None))
                            .order_by(Objekt.id, Buchung.beginnt))).all()
    erste: dict = {}
    for o, b in rows:
        erste.setdefault(o.id, (o, b))
    return list(erste.values())


def _stand(ids: list) -> str:
    return hashlib.sha256("|".join(sorted(map(str, ids))).encode()).hexdigest()[:16]


async def folgen(s: AsyncSession, jetzt: datetime) -> dict:
    ziele = await _ziele(s, jetzt)
    ohne = 0
    for o, _ in ziele:
        if not (await empfaenger(s, o.id))[0]:
            ohne += 1
    return {"objekte": len(ziele), "bestaetigt": sum(b.status == "bestaetigt" for _, b in ziele),
            "vorgeschlagen": sum(b.status == "vorgeschlagen" for _, b in ziele), "ohne_mail": ohne,
            "stand": _stand([o.id for o, _ in ziele])}


async def senden(s: AsyncSession, werte: dict, jetzt: datetime, akteur: str, stand: str) -> dict:
    ziele = await _ziele(s, jetzt)
    if _stand([o.id for o, _ in ziele]) != stand:
        raise Abgelehnt("veraltet", "Seit der Vorschau haben sich Termine geändert. Bitte die Zahlen neu laden.")
    tz_tage = werte["terminart"]["erkundung"]["link_gueltig_tage"]
    n = 0
    for o, b in ziele:
        # A booking's own link keeps working until the appointment; never retire a proposal's live link here.
        tage = max(tz_tage, (b.beginnt - jetzt).days + 2)
        token, _ = await _neuer_link(s, o.id, jetzt, tage, entwerten=False, art="installation" if b.art != "erkundung" else "erkundung")
        m = await einreihen(s, ART, [MailObjekt(o, links(werte, token)[0])], werte, jetzt,
                            schluessel=f"{ART}:{o.id}", termin=(b.beginnt, b.endet))
        n += m.status != "blockiert"
    await protokolliere(s, jetzt, "altlinks_ersetzt", akteur, None, None, f"{len(ziele)} Objekte", bereit=n)
    return {"objekte": len(ziele), "bereit": n, "blockiert": len(ziele) - n}
