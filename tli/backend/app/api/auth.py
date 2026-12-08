"""Sign-in and sign-out (ADR-0003). /auth/* is outside /api/v1: it is how one gets a session in the first place."""

from __future__ import annotations

import html
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import anyio
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select

from app.auth import entra
from app.auth.zugang import (COOKIE, HOECHSTENS, VORSCHAU_COOKIE, Ich, anmeldung_aktiv, angemeldet, nur_admin, token_hash,
                             vorschau_aktiv, vorschau_token)
from app.config import settings
from app.db.models import Anmeldung, Benutzer, Sitzung
from app.db.session import get_sessionmaker
from app.vorgang.basis import Abgelehnt, einstellungen, protokolliere

router = APIRouter()
ROLLEN = ("admin", "buero")


def _redirect() -> str:
    return settings.basis_url.rstrip("/") + "/auth/callback"


def _ziel(z: str | None) -> str:
    return z if z and z.startswith("/") and not z.startswith("//") and not z.startswith("/auth") else "/"


def _seite(titel: str, satz: str, status: int = 403) -> HTMLResponse:
    return HTMLResponse(f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(titel)} · TLI Terminierung</title><style>body{{margin:0;min-height:100dvh;display:grid;place-items:center;background:#0b0d12;color:#ece8df;
font:15px/1.6 system-ui,sans-serif;padding:24px}}main{{max-width:420px;border:1px solid #ffffff1a;border-radius:20px;padding:28px;background:#ffffff08}}
h1{{font-size:20px;margin:0 0 8px}}a{{display:inline-block;margin-top:16px;padding:10px 18px;border-radius:999px;background:#e6cf9c;color:#111;text-decoration:none}}</style>
</head><body><main><h1>{html.escape(titel)}</h1><p>{html.escape(satz)}</p><a href="/anmelden">Neu anmelden</a></main></body></html>""", status_code=status)


@router.get("/auth/modus")
async def modus():
    """What the sign-in page shows: the Microsoft button, the preview password, or nothing (local)."""
    return {"modus": "vorschau" if vorschau_aktiv() else "microsoft" if anmeldung_aktiv() else "lokal"}


class VorschauIn(BaseModel):
    passwort: str


@router.post("/auth/vorschau", status_code=204)
async def vorschau_anmelden(body: VorschauIn):
    import asyncio
    import hmac
    if not vorschau_aktiv():
        raise Abgelehnt("nicht_gefunden", "Nicht verfügbar.", 404)
    if not hmac.compare_digest(body.passwort.encode(), (settings.vorschau_passwort or "").encode()):
        await asyncio.sleep(1)  # slows down guessing
        raise Abgelehnt("falsches_passwort", "Das Passwort stimmt nicht.", 401)
    r = Response(status_code=204)
    r.set_cookie(VORSCHAU_COOKIE, vorschau_token(), max_age=14 * 86400, httponly=True, samesite="lax", secure=True)
    return r


@router.get("/auth/login")
async def login(ziel: str | None = None):
    if not anmeldung_aktiv():
        return RedirectResponse(_ziel(ziel), 303)
    tenant, client_id, _ = settings.entra()
    state, nonce, verifier = entra.neue_anmeldung()
    jetzt = datetime.now(timezone.utc)
    async with get_sessionmaker()() as s, s.begin():
        await s.execute(delete(Anmeldung).where(Anmeldung.erstellt_am < jetzt - timedelta(minutes=10)))
        s.add(Anmeldung(state=state, nonce=nonce, verifier=verifier, ziel=_ziel(ziel), erstellt_am=jetzt))
    return RedirectResponse(entra.anmelde_url(tenant, client_id, _redirect(), state, nonce, verifier), 303)


@router.get("/auth/callback")
async def callback(request: Request, state: str = "", code: str = "", error: str = "", error_description: str = ""):
    if not anmeldung_aktiv():
        return RedirectResponse("/", 303)
    if error:
        return _seite("Anmeldung abgebrochen", "Microsoft hat die Anmeldung nicht abgeschlossen. " + error_description[:200])
    tenant, client_id, secret = settings.entra()
    jetzt = datetime.now(timezone.utc)
    async with get_sessionmaker()() as s, s.begin():
        a = await s.get(Anmeldung, state)
        if a is not None:
            await s.delete(a)  # one use
    if a is None or jetzt - a.erstellt_am > timedelta(minutes=10) or not code:
        return _seite("Anmeldung abgelaufen", "Die Anmeldung hat zu lange gedauert oder wurde schon benutzt.")
    try:
        ident = await anyio.to_thread.run_sync(lambda: entra.code_einloesen(tenant, client_id, secret, _redirect(), code, a.verifier, a.nonce))
    except entra.AnmeldungFehler as x:
        return _seite("Anmeldung nicht möglich", str(x))
    if settings.mfa_pflicht and not ident.mfa:
        return _seite("Zweiter Faktor fehlt", "Für diese App ist die Anmeldung mit zweitem Faktor (z. B. Authenticator) Pflicht. "
                                             "Bitte bei TLI die Mehrstufige Authentifizierung einrichten lassen.")
    token = secrets.token_urlsafe(32)
    async with get_sessionmaker()() as s, s.begin():
        b = (await s.execute(select(Benutzer).where((Benutzer.oid == ident.oid) | (func.lower(Benutzer.email) == ident.email))
                             .with_for_update())).scalars().first()
        start = {e.strip().lower() for e in settings.admin_emails.split(",") if e.strip()}
        if b is None and ident.email in start:
            b = Benutzer(id=uuid.uuid4(), email=ident.email, oid=ident.oid, name=ident.name, rolle="admin", aktiv=True,
                         angelegt_am=jetzt, angelegt_von="ADMIN_EMAILS", version=1)
            s.add(b)
        if b is None or not b.aktiv:
            await protokolliere(s, jetzt, "anmeldung_abgelehnt", ident.name, None, None, ident.email)
            return _seite("Kein Zugang", f"{ident.email} ist für diese App nicht freigeschaltet. Ein Admin von TLI kann Sie einladen.")
        if b.oid and b.oid != ident.oid:
            return _seite("Kein Zugang", "Diese E-Mail-Adresse gehört inzwischen zu einem anderen Microsoft-Konto. Bitte einen Admin fragen.")
        b.oid, b.name, b.zuletzt_am = ident.oid, ident.name, jetzt
        s.add(Sitzung(token_hash=token_hash(token), benutzer_id=b.id, erstellt_am=jetzt, zuletzt_am=jetzt,
                      geraet=(request.headers.get("user-agent") or "")[:300]))
        await protokolliere(s, jetzt, "angemeldet", b.name, None)
    r = RedirectResponse(a.ziel, 303)
    r.set_cookie(COOKIE, token, max_age=int(HOECHSTENS.total_seconds()), httponly=True, samesite="lax",
                 secure=settings.basis_url.startswith("https://"), path="/")
    return r


class AbmeldenIn(BaseModel):
    ueberall: bool = False


@router.post("/api/v1/abmelden", status_code=204)
async def abmelden(body: AbmeldenIn, request: Request, ich: Ich = Depends(angemeldet)):
    if ich.id is None:
        return None
    jetzt = datetime.now(timezone.utc)
    async with get_sessionmaker()() as s, s.begin():
        q = delete(Sitzung).where(Sitzung.benutzer_id == ich.id) if body.ueberall else \
            delete(Sitzung).where(Sitzung.token_hash == token_hash(request.cookies.get(COOKIE, "")))
        await s.execute(q)
        await protokolliere(s, jetzt, "abgemeldet", ich.name, None, None, "überall" if body.ueberall else None)
    return None


@router.get("/api/v1/me")
async def me(ich: Ich = Depends(angemeldet)):
    async with get_sessionmaker()() as s:
        werte = await einstellungen(s)
    return {"name": ich.name, "email": ich.email, "rolle": ich.rolle, "anmeldung": anmeldung_aktiv(), "vorschau": vorschau_aktiv(),
            "vier_augen": werte["vorlagen"]["vier_augen"] and anmeldung_aktiv()}


@router.get("/api/v1/me/sitzungen")
async def sitzungen(request: Request, ich: Ich = Depends(angemeldet)):
    """The person's own sessions (audit 06 wave 4). Ending one other session is not offered, only „überall abmelden“."""
    if ich.id is None:
        return []
    eigene = token_hash(request.cookies.get(COOKIE, ""))
    async with get_sessionmaker()() as s:
        rows = (await s.execute(select(Sitzung).where(Sitzung.benutzer_id == ich.id).order_by(Sitzung.zuletzt_am.desc()))).scalars().all()
    return [{"geraet": r.geraet or "Unbekanntes Gerät", "angemeldet_am": r.erstellt_am, "zuletzt_aktiv": r.zuletzt_am,
             "aktuelle": r.token_hash == eigene} for r in rows]


# ------------------------------------------------------------------------------ users ---

def _b(b: Benutzer) -> dict:
    return {"id": b.id, "version": b.version, "email": b.email, "name": b.name, "rolle": b.rolle, "aktiv": b.aktiv,
            "verbunden": b.oid is not None, "angelegt_am": b.angelegt_am, "angelegt_von": b.angelegt_von, "zuletzt_am": b.zuletzt_am}


@router.get("/api/v1/benutzer", dependencies=[Depends(nur_admin)])
async def benutzer_liste():
    async with get_sessionmaker()() as s:
        return [_b(b) for b in (await s.execute(select(Benutzer).order_by(Benutzer.aktiv.desc(), Benutzer.name))).scalars()]


class EinladenIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    name: str = Field(min_length=1, max_length=200)
    rolle: str


@router.post("/api/v1/benutzer", status_code=201)
async def einladen(body: EinladenIn, ich: Ich = Depends(nur_admin)):
    from app.vorgang.aktionen import Feldfehler
    email = body.email.strip().lower()
    if "@" not in email or " " in email:
        raise Feldfehler({"email": "Das ist keine gültige E-Mail-Adresse."})
    if body.rolle not in ROLLEN:
        raise Feldfehler({"rolle": "Admin oder Büro."})
    jetzt = datetime.now(timezone.utc)
    async with get_sessionmaker()() as s, s.begin():
        if (await s.execute(select(Benutzer.id).where(func.lower(Benutzer.email) == email))).first():
            raise Feldfehler({"email": "Diese Adresse ist schon eingeladen."})
        b = Benutzer(id=uuid.uuid4(), email=email, name=body.name.strip(), rolle=body.rolle, aktiv=True, angelegt_am=jetzt,
                     angelegt_von=ich.name, version=1)
        s.add(b)
        await protokolliere(s, jetzt, "benutzer_eingeladen", ich.name, None, None, f"{b.name} · {email} · {b.rolle}")
    return _b(b)


class AendernIn(BaseModel):
    version: int
    rolle: str
    aktiv: bool


@router.put("/api/v1/benutzer/{bid}")
async def aendern(bid: uuid.UUID, body: AendernIn, ich: Ich = Depends(nur_admin)):
    if body.rolle not in ROLLEN:
        raise Abgelehnt("rolle", "Admin oder Büro.", 422)
    jetzt = datetime.now(timezone.utc)
    async with get_sessionmaker()() as s, s.begin():
        b = (await s.execute(select(Benutzer).where(Benutzer.id == bid).with_for_update())).scalar_one_or_none()
        if b is None:
            raise Abgelehnt("nicht_gefunden", "Diese Person gibt es nicht.", 404)
        if b.version != body.version:
            raise Abgelehnt("veraltet", "Jemand hat die Person inzwischen geändert. Bitte neu laden.")
        if b.rolle == "admin" and (body.rolle != "admin" or not body.aktiv):
            admins = (await s.execute(select(func.count()).select_from(Benutzer).where(Benutzer.rolle == "admin", Benutzer.aktiv.is_(True)))).scalar_one()
            if admins <= 1:
                raise Abgelehnt("letzter_admin", "Es muss mindestens ein aktiver Admin bleiben.")
        vorher = f"{b.rolle} · {'aktiv' if b.aktiv else 'gesperrt'}"
        b.rolle, b.aktiv, b.version = body.rolle, body.aktiv, b.version + 1
        if not b.aktiv:
            await s.execute(delete(Sitzung).where(Sitzung.benutzer_id == b.id))  # locked out at once, not at the next expiry
        await protokolliere(s, jetzt, "benutzer_geaendert", ich.name, None, vorher, f"{b.rolle} · {'aktiv' if b.aktiv else 'gesperrt'}",
                            benutzer=b.email)
    return _b(b)
