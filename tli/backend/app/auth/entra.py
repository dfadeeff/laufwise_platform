"""Sign-in with TLI's Entra ID: OpenID Connect, authorization code with PKCE, confidential client (ADR-0003 D1).

The ID token comes straight from the token endpoint over TLS, so its claims are checked and its signature is
not (OIDC Core 3.1.3.7) — no JWT library needed. Synchronous; runs in a worker thread.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx

SCOPE = "openid profile email"


class AnmeldungFehler(Exception):
    """A sign-in that must be refused; the message is shown to the person."""


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def neue_anmeldung() -> tuple[str, str, str]:
    """(state, nonce, PKCE verifier) — random, one use each."""
    return secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(64)


def anmelde_url(tenant: str, client_id: str, redirect: str, state: str, nonce: str, verifier: str) -> str:
    challenge = _b64(hashlib.sha256(verifier.encode()).digest())
    return f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize?" + urlencode({
        "client_id": client_id, "response_type": "code", "redirect_uri": redirect, "response_mode": "query",
        "scope": SCOPE, "state": state, "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256",
        "prompt": "select_account"})


@dataclass(frozen=True)
class Identitaet:
    oid: str
    email: str
    name: str
    mfa: bool


def _claims(id_token: str) -> dict:
    try:
        teil = id_token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(teil + "=" * (-len(teil) % 4)))
    except (IndexError, ValueError) as e:
        raise AnmeldungFehler("Microsoft hat keine lesbare Anmeldung geschickt.") from e


def pruefe(claims: dict, tenant: str, client_id: str, nonce: str, jetzt: float | None = None) -> Identitaet:
    jetzt = time.time() if jetzt is None else jetzt
    if claims.get("tid") != tenant or claims.get("iss") != f"https://login.microsoftonline.com/{tenant}/v2.0":
        raise AnmeldungFehler("Dieses Microsoft-Konto gehört nicht zu TLI.")
    if claims.get("aud") != client_id:
        raise AnmeldungFehler("Die Anmeldung war nicht für diese App bestimmt.")
    if claims.get("nonce") != nonce:
        raise AnmeldungFehler("Die Anmeldung passt nicht zu diesem Browser. Bitte neu anmelden.")
    if not claims.get("exp") or claims["exp"] < jetzt - 60:
        raise AnmeldungFehler("Die Anmeldung ist abgelaufen. Bitte neu anmelden.")
    email = (claims.get("email") or claims.get("preferred_username") or "").strip().lower()
    if not claims.get("oid") or "@" not in email:
        raise AnmeldungFehler("Microsoft hat keine E-Mail-Adresse zu diesem Konto geschickt.")
    return Identitaet(claims["oid"], email, claims.get("name") or email, "mfa" in (claims.get("amr") or []))


def code_einloesen(tenant: str, client_id: str, secret: str, redirect: str, code: str, verifier: str, nonce: str,
                   *, transport: httpx.BaseTransport | None = None) -> Identitaet:
    with httpx.Client(timeout=20.0, transport=transport) as c:
        try:
            r = c.post(f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token", data={
                "client_id": client_id, "client_secret": secret, "grant_type": "authorization_code", "code": code,
                "redirect_uri": redirect, "code_verifier": verifier, "scope": SCOPE})
        except httpx.HTTPError as e:
            raise AnmeldungFehler("Microsoft ist gerade nicht erreichbar. Bitte gleich noch einmal.") from e
    if r.status_code != 200:
        raise AnmeldungFehler("Microsoft hat die Anmeldung nicht bestätigt. Bitte neu anmelden.")
    return pruefe(_claims(r.json().get("id_token", "")), tenant, client_id, nonce)
