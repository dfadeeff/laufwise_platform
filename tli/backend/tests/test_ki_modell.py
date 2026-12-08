"""The SDK seam: errors become one sentence for the office, never a stack trace; a decline is not a suggestion."""

from __future__ import annotations

from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.ki.modell import AnthropicModell, KiNichtVerfuegbar

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def _modell(antwort=None, fehler=None) -> AnthropicModell:
    m = AnthropicModell("claude-opus-5-5")

    async def create(**kw):
        m.kw = kw
        if fehler:
            raise fehler
        return antwort
    m._client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    return m


def _r(stop="end_turn", text='{"absicht": "frage"}'):
    return SimpleNamespace(stop_reason=stop, model="claude-opus-5-5", content=[SimpleNamespace(type="text", text=text)])


async def test_anfrage_mit_schema_fallback_und_wenig_aufwand():
    m = _modell(_r())
    a = await m.json(system="s", nutzer="n", schema={"type": "object"})
    assert a.daten == {"absicht": "frage"}
    assert m.kw["fallbacks"] == "default" and m.kw["betas"] == ["server-side-fallback-2026-07-01"]
    assert m.kw["output_config"] == {"effort": "low", "format": {"type": "json_schema", "schema": {"type": "object"}}}
    assert "temperature" not in m.kw and "thinking" not in m.kw


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
async def test_abbruch_ist_kein_vorschlag(stop):
    with pytest.raises(KiNichtVerfuegbar):
        await _modell(_r(stop=stop)).json(system="s", nutzer="n", schema={})


async def test_guthaben_leer_sagt_das():
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    resp = httpx2.Response(400, request=req)
    err = anthropic.BadRequestError("Your credit balance is too low to access the Anthropic API.", response=resp, body=None)
    with pytest.raises(KiNichtVerfuegbar) as e:
        await _modell(fehler=err).json(system="s", nutzer="n", schema={})
    assert "Guthaben" in e.value.satz
