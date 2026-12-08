"""FastAPI app: the API plus the built SPA from `backend/static` (ADR-0001 D2: one service)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from app.api import public
from app.api.v1 import assistent as assistent_api
from app.api.v1 import excel as excel_api
from app.api import auth as auth_api
from app.auth.zugang import angemeldet
from app.api.v1 import daten, installation, ki, klaerung, konfig, vorgang
from app.api.v1.routes import router
from app.m365.graph import graph
from app.config import settings
from app.db.session import get_sessionmaker
from app.ki.modell import modell
from app.vorgang import aktionen, anruf_meldung, excel_m365, kalender_m365, ki_antwort, leiter, posteingang_m365, tagesreport, terminplan, terminplan_installation, versand_m365
from app.vorgang.basis import Abgelehnt, einstellungen, jetzt

log = logging.getLogger("tli.worker")


async def uhr_tick() -> dict:
    """One pass of the clock. Also run by `scripts/tick.py` by hand."""
    sm = get_sessionmaker()
    async with sm() as s:
        werte = await einstellungen(s)
    t = jetzt(werte)
    out = {"dauerlauf": await terminplan.dauerlauf_tick(sm, werte, t),
           "dauerlauf_installation": await terminplan_installation.dauerlauf_tick(sm, werte, t),
           "leiter": await leiter.leiter_tick(sm, werte, t)}
    async with sm() as s, s.begin():
        out["vorabend"] = await leiter.vorabend_tick(s, werte, t)
    async with sm() as s, s.begin():
        out["tageslink_aenderung"] = await leiter.aenderung_tick(s, werte, t)
    async with sm() as s, s.begin():
        out["abendmail"] = await leiter.abendmail_tick(s, werte, t)
    async with sm() as s, s.begin():
        out["anruf_nachfass"] = await leiter.nachfass_tick(s, werte, t)
    async with sm() as s, s.begin():
        out["lage"] = await leiter.lage_tick(s, werte, t)
    g = graph()
    echt = g is not None and werte["m365"]["versand"]
    async with sm() as s, s.begin():
        out["versand"] = await leiter.versand_tick(s, werte, t, echt)
    if echt:
        out["m365_versand"] = await versand_m365.graph_tick(sm, g, settings.m365_postfach, t)
    if g is not None and werte["m365"]["excel"]:
        out["m365_excel"] = await excel_m365.excel_tick(sm, g, werte, t)
    if g is not None and werte["m365"]["kalender"]:
        out["m365_kalender"] = await kalender_m365.kalender_tick(sm, g, werte, t)
    if g is not None and werte["m365"]["empfang"]:
        out["m365_empfang"] = await posteingang_m365.posteingang_tick(sm, g, settings.m365_postfach, werte, t)
    async with sm() as s, s.begin():
        out["anruf_meldung"] = await anruf_meldung.tick(s, werte, t)
    async with sm() as s, s.begin():
        out["tagesreport"] = await tagesreport.tagesreport_tick(s, werte, t)
    out["ki"] = await ki_antwort.ki_tick(sm, modell(), werte, t)
    return out


async def _uhr() -> None:
    while True:
        try:
            log.info("tick %s", await uhr_tick())
        except Exception:  # noqa: BLE001 - the clock must keep running; the next tick retries
            log.exception("tick failed")
        await asyncio.sleep(60)


@contextlib.asynccontextmanager
async def lebenszyklus(app: FastAPI):
    task = asyncio.create_task(_uhr()) if settings.worker_an else None
    yield
    if task:
        task.cancel()

STATIC = Path(__file__).resolve().parent.parent / "static"


def create_app() -> FastAPI:
    # Real data is never served without sign-in: outside "local" the app needs Entra ID (ADR-0003) and https.
    if settings.umgebung == "vorschau":
        # the preview never holds real data, so it must not be able to reach anything real either
        echt = [n for n in ("anthropic_api_key", "m365_tenant_id", "m365_client_id", "m365_client_secret", "m365_postfach",
                            "entra_tenant_id", "entra_client_id", "entra_client_secret") if getattr(settings, n)]
        if echt:
            raise RuntimeError(f"Vorschau startet nicht mit echten Zugangsdaten: {', '.join(echt)}.")
        if len(settings.vorschau_passwort or "") < 12:
            raise RuntimeError("VORSCHAU_PASSWORT fehlt oder ist kürzer als 12 Zeichen.")
        if not settings.basis_url.startswith("https://"):
            raise RuntimeError("BASIS_URL muss mit https:// beginnen.")
    elif settings.umgebung != "local":
        if settings.entra() is None:
            raise RuntimeError("Ohne Microsoft-Anmeldung (ENTRA_*/M365_*) darf die App nur lokal laufen (umgebung=local).")
        if not settings.basis_url.startswith("https://"):
            raise RuntimeError("BASIS_URL muss mit https:// beginnen: das Sitzungs-Cookie geht nur verschlüsselt raus.")

    app = FastAPI(title="TLI Terminierung", version="0.1.0", lifespan=lebenszyklus)
    geschuetzt = [Depends(angemeldet)]  # every /api/v1 route: a session, the CSRF header on writes, the actor
    for r in (router, vorgang.router, klaerung.router, daten.router, konfig.router, installation.router, ki.router,
              assistent_api.router, excel_api.router):
        app.include_router(r, dependencies=geschuetzt)
    app.include_router(auth_api.router)
    app.include_router(public.router)  # owners' booking page and the Erkunder's day link: by token, no sign-in

    @app.exception_handler(Abgelehnt)
    async def abgelehnt(_: Request, e: Abgelehnt) -> JSONResponse:
        fehler = {"code": e.code, "message": e.satz}
        if isinstance(e, aktionen.Feldfehler):
            fehler["felder"] = e.felder
        return JSONResponse({"error": fehler}, status_code=e.status)

    if STATIC.exists():
        app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

        @app.get("/{pfad:path}", include_in_schema=False)
        async def spa(pfad: str) -> Response:
            if pfad.startswith("api/"):
                return JSONResponse({"error": {"code": "nicht_gefunden", "message": "Unbekannte Adresse."}}, status_code=404)
            datei = (STATIC / pfad).resolve()
            # never serve anything outside static/ ("../" in the path)
            if pfad and datei.is_file() and datei.is_relative_to(STATIC.resolve()):
                return FileResponse(datei)
            return FileResponse(STATIC / "index.html")

    return app


app = create_app()
