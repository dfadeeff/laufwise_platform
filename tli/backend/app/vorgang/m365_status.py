"""Microsoft 365 status and „Verbindung testen“ (audit 06 #28).

The credentials stay in the server's environment (never in the browser or the database); the page shows only
whether each one is set. The test reads the mailbox once, and the Outlook calendar of every active person or
crew that has one entered, so TLI sees per calendar whether the app may read it. It sends and changes nothing.
"""

from __future__ import annotations

import json
from datetime import datetime

import anyio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Einstellungen, Ressource
from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar
from app.vorgang.basis import einstellungen, protokolliere

SCHLUESSEL = "m365_pruefung"
MAX_KALENDER = 40


async def lesen(s: AsyncSession) -> dict:
    from app.config import settings

    werte = await einstellungen(s)
    return {
        "konfiguration": {"tenant": bool(settings.m365_tenant_id), "client_id": bool(settings.m365_client_id),
                          "secret": bool(settings.m365_client_secret), "postfach": settings.m365_postfach},
        "schalter": werte.get("m365", {}),
        "letzte_pruefung": werte.get(SCHLUESSEL),
    }


def _lies(g: Graph, pfad: str, params: dict) -> tuple[bool, str | None]:
    try:
        g.anfrage("GET", pfad, params=params)
        return True, None
    except GraphFehler as x:
        return False, x.nachricht or str(x)
    except GraphNichtErreichbar as x:
        return False, str(x)


async def testen(s: AsyncSession, g: Graph | None, postfach: str | None, jetzt: datetime, akteur: str) -> dict:
    if g is None or not postfach:
        e = {"am": jetzt.isoformat(), "grund": "nicht_konfiguriert", "postfach": postfach,
             "meldung": "Tenant-ID, Client-ID, Secret und Postfach sind auf dem Server noch nicht hinterlegt.", "kalender": []}
    else:
        ok, fehler = await anyio.to_thread.run_sync(
            lambda: _lies(g, f"/users/{postfach}/mailFolders/inbox", {"$select": "id,totalItemCount"}))
        kalender = []
        for r in (await s.execute(select(Ressource).where(Ressource.aktiv.is_(True), Ressource.m365_kalender.is_not(None))
                                  .order_by(Ressource.name).limit(MAX_KALENDER))).scalars():
            kok, kf = await anyio.to_thread.run_sync(lambda r=r: _lies(g, f"/users/{r.m365_kalender}/calendar", {"$select": "id"}))
            kalender.append({"name": r.name, "postfach": r.m365_kalender, "ok": kok, "meldung": kf})
        e = {"am": jetzt.isoformat(), "grund": "ok" if ok else "graph_fehler", "postfach": postfach,
             "meldung": "Microsoft Graph hat geantwortet." if ok else f"Das Postfach ließ sich nicht lesen: {fehler}",
             "kalender": kalender}
    row = await s.get(Einstellungen, 1, with_for_update=True)
    werte = json.loads(json.dumps(row.werte if row else {}))
    werte[SCHLUESSEL] = e
    if row is None:
        s.add(Einstellungen(id=1, werte=werte, version=1))
    else:
        row.werte, row.version = werte, row.version + 1
    await protokolliere(s, jetzt, "m365_verbindung_getestet", akteur, None, None, e["grund"], postfach=postfach,
                        kalender_ok=sum(k["ok"] for k in e["kalender"]), kalender=len(e["kalender"]))
    return e
