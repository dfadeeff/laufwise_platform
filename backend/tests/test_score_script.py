"""scripts/score.py keeps what costs time and money to make, so a failed run can be run again.

Seen on NK-05: three end-to-end runs failed after the reader, each at a different step, and each
rerun spent ~5.5 minutes copying out the same 24 scanned pages again. What is proved, without a
model: the reader's input is saved per case beside the report, a saved input replays without the
reader, and a scan's copy is kept by the hash of its bytes and not asked for twice.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from dataclasses import replace

import pytest

from scripts import score

SCAN = b"%PDF-1.7 a scanned lease"


@pytest.fixture
def platform(monkeypatch):
    """The model calls and the run replaced by fakes that count what they were asked."""
    seen = {"copied": [], "read": [], "run": []}

    async def with_transcripts(docs, using=None):
        seen["copied"] += [d.name for d in docs]
        return [replace(d, text="--- Seite 1 ---\nKOPIE") for d in docs]

    class Reader:
        def __init__(self, *args) -> None:
            pass

        async def read(self, schema, guide, docs, about=""):
            seen["read"].append(about)
            return {"unit": about}

    async def end_to_end(workflow, data, docs):
        seen["run"].append((data, [d.text for d in docs]))
        return {"status": "ready", "result": data}

    monkeypatch.setattr(score, "with_transcripts", with_transcripts)
    monkeypatch.setattr(score, "OpenAIReader", Reader)
    monkeypatch.setattr(score, "_end_to_end", end_to_end)
    monkeypatch.setattr(score, "_definition", lambda args: {"forms": {"input": {"type": "object", "properties": {}}}, "guide": ""})
    monkeypatch.setattr(score, "workflow_from", lambda content, bundles: None)
    return seen


def _args(tmp_path, *extra: str):
    (tmp_path / "Mietvertrag.pdf").write_bytes(SCAN)
    return score.parser().parse_args([
        "--sheet", "nk05.sheet.yaml", "--template", "umlage", "--doc", str(tmp_path / "Mietvertrag.pdf"),
        "--about", "Wohnung A", "--about", "Wohnung B", "--out", str(tmp_path / "report.json"), *extra,
    ])


def test_the_reader_s_input_is_saved_per_case_beside_the_report(tmp_path, platform) -> None:
    asyncio.run(score._answer(_args(tmp_path)))

    saved = json.loads((tmp_path / "report.input.json").read_text(encoding="utf-8"))
    assert saved == {"Wohnung A": {"unit": "Wohnung A"}, "Wohnung B": {"unit": "Wohnung B"}}


def test_a_saved_input_runs_again_without_the_reader(tmp_path, platform) -> None:
    (tmp_path / "saved.json").write_text(json.dumps({"Wohnung A": {"unit": "korrigiert"}}), encoding="utf-8")

    answer = asyncio.run(score._answer(_args(tmp_path, "--input", str(tmp_path / "saved.json"))))

    assert platform["read"] == []
    assert [data for data, _ in platform["run"]] == [{"unit": "korrigiert"}]
    assert "=== Fall: Wohnung A ===" in answer and "Wohnung B" not in answer
    # the assessment still gets the documents, each scan with its copy
    assert platform["run"][0][1] == ["--- Seite 1 ---\nKOPIE"]


def test_a_scan_is_copied_out_once_and_kept_by_the_hash_of_its_bytes(tmp_path, platform) -> None:
    asyncio.run(score._answer(_args(tmp_path)))
    asyncio.run(score._answer(_args(tmp_path)))

    assert platform["copied"] == ["Mietvertrag.pdf"]  # the second run used the kept copy
    kept = tmp_path / "transcripts" / f"{hashlib.sha256(SCAN).hexdigest()}.txt"
    assert kept.read_text(encoding="utf-8") == "--- Seite 1 ---\nKOPIE"
    assert [texts for _, texts in platform["run"]][-1] == ["--- Seite 1 ---\nKOPIE"]


def test_the_transcript_cache_can_be_named(tmp_path, platform) -> None:
    asyncio.run(score._answer(_args(tmp_path, "--transcript-cache", str(tmp_path / "kept"))))

    assert (tmp_path / "kept" / f"{hashlib.sha256(SCAN).hexdigest()}.txt").exists()
