"""Microsoft Graph over HTTPS, app-only (client credentials). Synchronous on purpose: the laufwise engine and
its state providers are synchronous, and they run in a worker thread — never on the event loop.

Errors are typed so the callers can tell "the source said no" (GraphFehler, e.g. 404) from "we could not
ask" (GraphNichtErreichbar). A state read that cannot ask must never look like "absent".
"""

from __future__ import annotations

import threading
import time

import httpx

GRAPH = "https://graph.microsoft.com/v1.0"
MAX_WARTEN = 30.0  # seconds; a longer Retry-After is treated as unavailable


class GraphNichtErreichbar(Exception):
    """Network down, timeout, throttled beyond MAX_WARTEN, 5xx after retries, token refused."""


class GraphFehler(Exception):
    def __init__(self, status: int, code: str, nachricht: str):
        super().__init__(f"{status} {code}: {nachricht}")
        self.status, self.code, self.nachricht = status, code, nachricht


class Graph:
    def __init__(self, tenant: str, client_id: str, secret: str, *, transport: httpx.BaseTransport | None = None,
                 schlafen=time.sleep):
        self._tenant, self._client_id, self._secret = tenant, client_id, secret
        self._http = httpx.Client(timeout=30.0, transport=transport)
        self._schlafen = schlafen
        self._token: tuple[str, float] | None = None
        self._lock = threading.Lock()

    def _bearer(self) -> str:
        with self._lock:
            if self._token and self._token[1] > time.monotonic() + 60:
                return self._token[0]
            try:
                r = self._http.post(f"https://login.microsoftonline.com/{self._tenant}/oauth2/v2.0/token", data={
                    "client_id": self._client_id, "client_secret": self._secret, "grant_type": "client_credentials",
                    "scope": "https://graph.microsoft.com/.default"})
            except httpx.HTTPError as e:
                raise GraphNichtErreichbar(f"Anmeldung bei Microsoft nicht erreichbar: {type(e).__name__}") from None
            if r.status_code != 200:
                raise GraphNichtErreichbar(f"Anmeldung bei Microsoft abgelehnt ({r.status_code}). App-Registrierung prüfen.")
            d = r.json()
            self._token = (d["access_token"], time.monotonic() + float(d.get("expires_in", 3600)))
            return self._token[0]

    def anfrage(self, methode: str, pfad: str, *, json: dict | None = None, params: dict | None = None,
                kopf: dict | None = None) -> dict | None:
        """One Graph call. Retries 429/503/504 (Retry-After honoured) and connection errors — only for reads
        and for calls Graph documents as safe to repeat; the caller decides by `wiederholbar`."""
        return self._rufen(methode, pfad, json=json, params=params, wiederholbar=methode == "GET", kopf=kopf)

    def herunterladen(self, pfad: str) -> bytes:
        """A file's bytes (GET …/content). Graph answers with a redirect to a pre-signed URL; httpx drops
        our bearer token when it follows it to another host."""
        url = f"{GRAPH}{pfad}"
        for versuch in range(4):
            try:
                r = self._http.get(url, headers={"Authorization": f"Bearer {self._bearer()}"}, follow_redirects=True, timeout=180.0)
            except httpx.HTTPError as e:
                if versuch < 3:
                    self._schlafen(2 ** versuch)
                    continue
                raise GraphNichtErreichbar(f"Datei nicht ladbar: {type(e).__name__}") from None
            if r.status_code in (429, 503, 504) and versuch < 3:
                self._schlafen(min(float(r.headers.get("Retry-After", 2 ** versuch)), MAX_WARTEN))
                continue
            if r.status_code >= 500 or r.status_code in (429, 503, 504):
                raise GraphNichtErreichbar(f"Microsoft Graph Fehler {r.status_code}.")
            if r.status_code >= 400:
                raise GraphFehler(r.status_code, "download", "Die Datei ließ sich nicht laden.")
            return r.content
        raise GraphNichtErreichbar("Microsoft Graph antwortet nicht.")

    def schreiben(self, methode: str, pfad: str, *, json: dict | None = None) -> dict | None:
        """A write is sent once. If the answer is lost, the runbook's postcondition finds out what happened."""
        return self._rufen(methode, pfad, json=json, params=None, wiederholbar=False)

    def _rufen(self, methode: str, pfad: str, *, json, params, wiederholbar: bool, kopf: dict | None = None) -> dict | None:
        url = pfad if pfad.startswith("https://") else f"{GRAPH}{pfad}"
        for versuch in range(4):
            try:
                r = self._http.request(methode, url, json=json, params=params, headers={**(kopf or {}), "Authorization": f"Bearer {self._bearer()}"})
            except httpx.HTTPError as e:
                if wiederholbar and versuch < 3:
                    self._schlafen(2 ** versuch)
                    continue
                raise GraphNichtErreichbar(f"Microsoft Graph nicht erreichbar: {type(e).__name__}") from None
            if r.status_code == 401 and versuch == 0:
                self._token = None  # expired early; one fresh token
                continue
            if r.status_code in (429, 503, 504):
                warten = float(r.headers.get("Retry-After", 2 ** versuch))
                if (wiederholbar or r.status_code == 429) and versuch < 3 and warten <= MAX_WARTEN:
                    self._schlafen(warten)  # a 429 was refused before it ran, so even a write may go again
                    continue
                raise GraphNichtErreichbar(f"Microsoft Graph ausgelastet ({r.status_code}).")
            if r.status_code >= 500:
                raise GraphNichtErreichbar(f"Microsoft Graph Fehler {r.status_code}.")
            if r.status_code >= 400:
                try:
                    e = r.json().get("error", {})
                except ValueError:
                    e = {}
                raise GraphFehler(r.status_code, e.get("code", "unbekannt"), e.get("message", ""))
            return r.json() if r.content else None
        raise GraphNichtErreichbar("Microsoft Graph antwortet nicht.")

    def close(self) -> None:
        self._http.close()


_graph: Graph | None = None


def graph() -> Graph | None:
    """The configured client, or None when M365 is not set up (then mail stays `simuliert`)."""
    global _graph
    from app.config import settings
    if not (settings.m365_tenant_id and settings.m365_client_id and settings.m365_client_secret and settings.m365_postfach):
        return None
    if _graph is None:
        _graph = Graph(settings.m365_tenant_id, settings.m365_client_id, settings.m365_client_secret)
    return _graph
