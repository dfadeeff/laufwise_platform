"""Who is acting (ADR-0003). A dependency on every /api/v1 router: it finds the session, refuses without one,
checks the CSRF header on writes, and puts the person into a context variable the routes read through
`akteur()` — so the record names the person instead of „Büro“.

It uses its own short database session: reading through the request's session before the route opens its
transaction would turn that transaction into a savepoint that is never committed (tests/test_routen_transaktion.py).
"""

from __future__ import annotations

import hashlib
import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Request, Response
from sqlalchemy import select

from app.config import settings
from app.db.models import Benutzer, Sitzung
from app.db.session import get_sessionmaker
from app.vorgang.basis import Abgelehnt

COOKIE = "tli_sitzung"
VORSCHAU_COOKIE = "tli_vorschau"
LEERLAUF = timedelta(hours=8)
HOECHSTENS = timedelta(hours=12)
LESEN = {"GET", "HEAD", "OPTIONS"}


@dataclass(frozen=True)
class Ich:
    id: uuid.UUID | None
    name: str
    email: str
    rolle: str  # admin | buero


LOKAL = Ich(None, "Lokal (ohne Anmeldung)", "lokal", "admin")
VORSCHAU = Ich(None, "Vorschau", "vorschau", "admin")


def vorschau_aktiv() -> bool:
    return settings.umgebung == "vorschau"


def vorschau_token() -> str:
    """The preview cookie: a keyed hash of the shared password. Changing the password ends every preview session."""
    import hmac
    return hmac.new((settings.vorschau_passwort or "").encode(), b"tli-vorschau", "sha256").hexdigest()
_ich: ContextVar[Ich | None] = ContextVar("tli_ich", default=None)


def akteur() -> str:
    ich = _ich.get()
    return ich.name if ich else "System"


def akteur_email() -> str | None:
    ich = _ich.get()
    return ich.email if ich else None


def ist_admin() -> bool:
    ich = _ich.get()
    return ich is not None and ich.rolle == "admin"


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def anmeldung_aktiv() -> bool:
    return settings.entra() is not None


async def angemeldet(request: Request, response: Response) -> Ich:
    if vorschau_aktiv():
        import hmac
        if not hmac.compare_digest(request.cookies.get(VORSCHAU_COOKIE, ""), vorschau_token()):
            raise Abgelehnt("nicht_angemeldet", "Bitte das Vorschau-Passwort eingeben.", 401)
        if request.method not in LESEN and request.headers.get("X-TLI") != "1":
            raise Abgelehnt("csrf", "Diese Anfrage kam nicht aus der App.", 403)
        _ich.set(VORSCHAU)
        return VORSCHAU
    if not anmeldung_aktiv():
        # only reachable with umgebung=local; main.create_app refuses anything else
        ich = LOKAL if settings.lokal_rolle != "buero" else Ich(None, "Lokal (Büro-Ansicht)", "lokal", "buero")
    else:
        token = request.cookies.get(COOKIE)
        if not token:
            raise Abgelehnt("nicht_angemeldet", "Bitte anmelden.", 401)
        jetzt = datetime.now(timezone.utc)
        async with get_sessionmaker()() as s, s.begin():
            row = (await s.execute(select(Sitzung, Benutzer).join(Benutzer, Benutzer.id == Sitzung.benutzer_id)
                                   .where(Sitzung.token_hash == token_hash(token)).with_for_update(of=Sitzung))).first()
            if row is None:
                raise Abgelehnt("nicht_angemeldet", "Die Sitzung ist beendet. Bitte neu anmelden.", 401)
            sz, b = row
            if not b.aktiv or jetzt - sz.zuletzt_am > LEERLAUF or jetzt - sz.erstellt_am > HOECHSTENS:
                await s.delete(sz)
                raise Abgelehnt("nicht_angemeldet", "Die Sitzung ist abgelaufen. Bitte neu anmelden.", 401)
            if jetzt - sz.zuletzt_am > timedelta(minutes=5):
                sz.zuletzt_am = jetzt
            ich = Ich(b.id, b.name, b.email, b.rolle)
            # audit 06 wave 4: the app warns five minutes before the session ends
            leer, hoechst = sz.zuletzt_am + LEERLAUF, sz.erstellt_am + HOECHSTENS
            response.headers["X-Sitzung-Ablauf"] = min(leer, hoechst).isoformat()
            response.headers["X-Sitzung-Grenze"] = "leerlauf" if leer < hoechst else "hoechstens"
        if request.method not in LESEN and request.headers.get("X-TLI") != "1":
            raise Abgelehnt("csrf", "Diese Anfrage kam nicht aus der App.", 403)
    _ich.set(ich)
    return ich


async def nur_admin(ich: Ich = Depends(angemeldet)) -> Ich:
    if ich.rolle != "admin":
        raise Abgelehnt("nur_admin", "Das dürfen nur Admins. Bitte einen Admin von TLI fragen.", 403)
    return ich
