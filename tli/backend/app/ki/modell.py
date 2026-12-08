"""The one seam to the language model.

Callers depend on the `Sprachmodell` protocol, never on the SDK, so tests run with a fake and the rest of
the app cannot tell which provider answers. The model only ever returns JSON that matches a schema we
give it; what to *do* with that answer is decided by our own rules and a person (ARCHITECTURE §10).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol

import anthropic

from app.config import settings


class KiNichtVerfuegbar(Exception):
    """No key, switched off, the service failed, or the model declined. The case stays as it is."""

    def __init__(self, satz: str):
        super().__init__(satz)
        self.satz = satz


@dataclass(frozen=True)
class Antwort:
    daten: dict
    modell: str


@dataclass(frozen=True)
class Schritt:
    """One model turn in a tool loop. `inhalt` are the content blocks exactly as returned (thinking blocks
    included) — they go back into the history unchanged."""

    inhalt: list[dict]
    stop: str
    modell: str


class Sprachmodell(Protocol):
    async def json(self, *, system: str, nutzer: str, schema: dict, aufwand: str = "low") -> Antwort: ...

    async def schritt(self, *, system: str, nachrichten: list[dict], werkzeuge: list[dict], aufwand: str = "medium") -> Schritt: ...


class AnthropicModell:
    """Claude through the Messages API. Server-side fallback on a policy decline; structured output for the answer."""

    def __init__(self, modell: str):
        self.modell = modell
        self._client = anthropic.AsyncAnthropic(timeout=90.0)

    async def _aufruf(self, **kw):
        try:
            return await self._client.beta.messages.create(
                model=self.modell, betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kw)
        except anthropic.AuthenticationError:
            raise KiNichtVerfuegbar("Der Schlüssel für den Sprachdienst gilt nicht.") from None
        except anthropic.RateLimitError:
            raise KiNichtVerfuegbar("Der Sprachdienst ist gerade ausgelastet. Bitte später noch einmal.") from None
        except anthropic.BadRequestError as e:
            if "credit balance" in e.message:
                raise KiNichtVerfuegbar("Das Guthaben beim Sprachdienst ist aufgebraucht. Bitte in der Anthropic-Konsole aufladen.") from None
            raise KiNichtVerfuegbar("Der Sprachdienst hat die Anfrage abgewiesen (400).") from None
        except anthropic.APIStatusError as e:
            raise KiNichtVerfuegbar(f"Der Sprachdienst hat mit einem Fehler geantwortet ({e.status_code}).") from None
        except anthropic.APIConnectionError:
            raise KiNichtVerfuegbar("Der Sprachdienst ist nicht erreichbar.") from None

    async def schritt(self, *, system: str, nachrichten: list[dict], werkzeuge: list[dict], aufwand: str = "medium") -> Schritt:
        r = await self._aufruf(
            max_tokens=16000, output_config={"effort": aufwand},
            system=[{"type": "text", "text": system}], tools=werkzeuge, messages=nachrichten,
            cache_control={"type": "ephemeral"},  # the growing history is the same prefix every round
        )
        if r.stop_reason == "refusal":
            raise KiNichtVerfuegbar("Der Sprachdienst hat diese Frage nicht beantwortet.")
        return Schritt(inhalt=[b.model_dump(mode="json", exclude_none=True) for b in r.content], stop=r.stop_reason, modell=r.model)

    async def json(self, *, system: str, nutzer: str, schema: dict, aufwand: str = "low") -> Antwort:
        r = await self._aufruf(
            max_tokens=8000, output_config={"effort": aufwand, "format": {"type": "json_schema", "schema": schema}},
            system=system, messages=[{"role": "user", "content": nutzer}],
        )
        if r.stop_reason == "refusal":
            raise KiNichtVerfuegbar("Der Sprachdienst hat diese Nachricht nicht ausgewertet. Bitte selbst lesen.")
        if r.stop_reason == "max_tokens":
            raise KiNichtVerfuegbar("Die Auswertung wurde zu lang und ist abgebrochen. Bitte selbst lesen.")
        text = next((b.text for b in r.content if b.type == "text"), None)
        if text is None:
            raise KiNichtVerfuegbar("Der Sprachdienst hat keine Auswertung geliefert.")
        try:
            return Antwort(daten=json.loads(text), modell=r.model)
        except json.JSONDecodeError:
            raise KiNichtVerfuegbar("Die Auswertung war unlesbar. Bitte selbst lesen.") from None


def modell() -> Sprachmodell | None:
    """The configured model, or None when no key is set (then every KI button says why it is off)."""
    if not settings.anthropic_api_key:
        return None
    return AnthropicModell(settings.ki_modell)
