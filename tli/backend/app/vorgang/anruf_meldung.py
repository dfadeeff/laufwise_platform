"""„Neue Anrufe per E-Mail“ (docs/paritaet/01 S9, audit 06 #20). The chosen accounts get the new cases of the call list
collected in one mail — at most every `intervall_minuten`, Mon–Fri from `ab_stunde` to `bis_stunde`. Only what came onto
the list after switching on is reported; the last such mail marks what was reported, so nothing comes twice."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Benutzer, Einstellungen, Klaerfall, Postausgang
from app.vorgang.basis import Abgelehnt, protokolliere

ART = "anruf_meldung"
MAX_EMPFAENGER = 20


def _version(cfg: dict) -> str:
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, default=str).encode()).hexdigest()[:16]


async def _cfg(s: AsyncSession) -> dict:
    from app.domain.einstellungen import mit_standard
    row = await s.get(Einstellungen, 1)
    return mit_standard(row.werte if row else None)["anruf_meldung"]


async def lesen(s: AsyncSession) -> dict:
    cfg = await _cfg(s)
    konten = (await s.execute(select(Benutzer).where(Benutzer.aktiv.is_(True)).order_by(Benutzer.name))).scalars().all()
    return {"werte": cfg, "version": _version(cfg), "max_empfaenger": MAX_EMPFAENGER,
            "konten": [{"id": b.id, "name": b.name, "email": b.email} for b in konten]}


async def setzen(s: AsyncSession, empfaenger: list[uuid.UUID], version: str, jetzt: datetime, akteur: str) -> dict:
    row = await s.get(Einstellungen, 1, with_for_update=True)
    cfg = await _cfg(s)
    if version != _version(cfg):
        raise Abgelehnt("veraltet", "Jemand hat die Auswahl inzwischen geändert. Bitte neu laden.")
    ids = sorted(set(empfaenger), key=str)
    if len(ids) > MAX_EMPFAENGER:
        raise Abgelehnt("zu_viele", f"Höchstens {MAX_EMPFAENGER} Konten.", 422)
    aktiv = {b.id: b for b in (await s.execute(select(Benutzer).where(Benutzer.id.in_(ids), Benutzer.aktiv.is_(True)))).scalars()}
    if len(aktiv) != len(ids):
        raise Abgelehnt("kein_konto", "Nur aktive Konten können Meldungen bekommen.", 422)
    neu = {**cfg, "empfaenger": [str(i) for i in ids],
           "melden_ab": (cfg["melden_ab"] or jetzt.isoformat()) if ids else None}
    werte = json.loads(json.dumps(row.werte if row else {}))
    werte["anruf_meldung"] = neu
    if row is None:
        s.add(Einstellungen(id=1, werte=werte, version=1))
    else:
        row.werte, row.version = werte, row.version + 1
    await s.flush()
    await protokolliere(s, jetzt, "anruf_meldung_geaendert", akteur, None, f"{len(cfg['empfaenger'])} Konten",
                        ", ".join(aktiv[i].name for i in ids) or "niemand")
    return {"empfaenger": len(ids), "erste_aktivierung": bool(ids) and not cfg["melden_ab"]}


async def tick(s: AsyncSession, werte: dict, jetzt: datetime) -> int:
    """Queues one mail per account if there is something new and the window and the interval allow it."""
    from app.vorgang.klaerung import GRUENDE, anrufliste

    cfg = werte["anruf_meldung"]
    if not cfg["empfaenger"] or not cfg["melden_ab"]:
        return 0
    lokal = jetzt.astimezone(ZoneInfo(werte["zeitzone"]))
    if lokal.isoweekday() > 5 or not cfg["ab_stunde"] <= lokal.hour < cfg["bis_stunde"]:
        return 0
    letzte = (await s.execute(select(func.max(Postausgang.erstellt_am)).where(Postausgang.art == ART))).scalar()
    if letzte and jetzt - letzte < timedelta(minutes=cfg["intervall_minuten"]):
        return 0
    seit = max(x for x in (letzte, datetime.fromisoformat(cfg["melden_ab"])) if x)
    anrufgruende = [g for g, x in GRUENDE.items() if x.anruf is not None]
    neue = set((await s.execute(select(Klaerfall.objekt_id).where(
        Klaerfall.offen.is_(True), Klaerfall.grund.in_(anrufgruende), Klaerfall.erstellt_am > seit, Klaerfall.erstellt_am <= jetzt))).scalars())
    if not neue:
        return 0
    zeilen = [(g, e) for g in await anrufliste(s, jetzt) for e in g.eintraege if e.objekt_id in neue]
    if not zeilen:
        return 0
    konten = (await s.execute(select(Benutzer).where(Benutzer.id.in_([uuid.UUID(i) for i in cfg["empfaenger"]]),
                                                     Benutzer.aktiv.is_(True)))).scalars().all()
    n = len(zeilen)
    text = (f"{n} {'neuer Fall' if n == 1 else 'neue Fälle'} auf der Anrufliste:\n\n"
            + "\n".join(f"- {e.adresse} ({e.we} WE): {e.aufgabe}" + (f" – Tel. {g.telefon}" if g.telefon else " – keine Telefonnummer")
                        for g, e in zeilen[:50])
            + (f"\n… und {n - 50} weitere." if n > 50 else "")
            + f"\n\nZur Anrufliste: {werte['oeffentliche_url'].rstrip('/')}/anrufliste\n\n"
              "Diese Mail kommt, weil Ihr Konto unter Einstellungen › Versand & Automatik › „Neue Anrufe per E-Mail“ angehakt ist.")
    for b in konten:
        await s.execute(insert(Postausgang).values(
            id=uuid.uuid4(), art=ART, objekt_id=None, empfaenger=b.email, betreff=f"Anrufliste: {n} {'neuer Fall' if n == 1 else 'neue Fälle'}",
            text=text, status="wartet", erstellt_am=jetzt, faellig_am=jetzt, schluessel=f"{ART}:{b.id}:{jetzt.isoformat()}", quelle="tli"))
    return len(konten)
