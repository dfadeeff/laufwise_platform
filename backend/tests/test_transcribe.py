"""A scanned document is copied out by a vision model, and quotes are checked against that copy.

Seen on NK-05, the first real case: both leases were image-only scans, so their text was empty,
every quote from them was "not in it, word for word" and the assessment failed. What is proved:
which documents need a transcript, that the transcriber sends the document alone (no case, no
question) and says when it cannot, and that a quote from a scan is checked against its transcript:
found when the scan says it, refused when it does not.
"""

from __future__ import annotations

import asyncio
import io
import json

import httpx
import pytest
from PIL import Image, ImageDraw

from app.assess.service import AssessmentRefused, assess_case
from app.extraction.reader import Document
from app.extraction.text import needs_transcript, text_of
from app.extraction.transcribe import OpenAITranscriber, TranscriptionUnavailable
from app.kernel.definitions import bundles_dir, workflow_from
from tests.test_assess import _content

TRANSCRIPT = "--- Seite 1 ---\nDie Grundmiete beträgt monatlich € 670,-\nVorauszahlung Heizung € [gestrichen: 90,-] 70,-"


def scanned_pdf() -> bytes:
    """A PDF that is one picture of a page: what a scanner makes, with no text layer."""
    page = Image.new("RGB", (600, 800), "white")
    ImageDraw.Draw(page).text((40, 40), "Die Grundmiete betraegt monatlich 670", fill="black")
    out = io.BytesIO()
    page.save(out, "PDF")
    return out.getvalue()


def text_pdf() -> bytes:
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(300, 300)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 20 200 Td (Grundmiete 670) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_a_document_without_a_text_layer_needs_a_transcript_and_one_with_text_does_not() -> None:
    assert text_of(Document("scan.pdf", "application/pdf", scanned_pdf())) == ""
    assert needs_transcript(Document("scan.pdf", "application/pdf", scanned_pdf()))
    assert needs_transcript(Document("foto.jpg", "image/jpeg", b"\xff\xd8\xff"))
    assert "Grundmiete 670" in text_of(Document("typed.pdf", "application/pdf", text_pdf()))
    assert not needs_transcript(Document("typed.pdf", "application/pdf", text_pdf()))
    assert not needs_transcript(Document("note.txt", "text/plain", b"Grundmiete 670"))


def test_a_transcript_is_the_text_of_its_document() -> None:
    scan = Document("scan.pdf", "application/pdf", scanned_pdf(), text=TRANSCRIPT)
    assert text_of(scan) == TRANSCRIPT
    assert not needs_transcript(scan)


class Quoting:
    """An assessor that quotes the lease, the way the real one did on NK-05."""

    model = "scripted"

    def __init__(self, quote: str) -> None:
        self.quote = quote

    async def assess(self, system, text, documents, tools, form, call):
        return {"total": "3.00", "basis": [{"source": "Mietvertrag.pdf", "quote": self.quote}]}, []


def test_a_quote_from_a_scanned_lease_is_checked_against_its_transcript() -> None:
    workflow = workflow_from(_content(), bundles_dir())

    def run(quote: str, text: str | None):
        lease = Document("Mietvertrag.pdf", "application/pdf", scanned_pdf(), text=text)
        return asyncio.run(assess_case(Quoting(quote), workflow, "assess", {}, {}, [lease]))

    # Without a transcript nothing on a scan can be quoted: what failed NK-05.
    with pytest.raises(AssessmentRefused, match="not in it, word for word"):
        run("Die Grundmiete beträgt monatlich € 670,-", None)
    # With one, what the scan says is found, and what it does not say is still refused.
    assert run("Die Grundmiete beträgt monatlich € 670,-", TRANSCRIPT)[0]["total"] == "3.00"
    with pytest.raises(AssessmentRefused, match="not in it, word for word"):
        run("Die Grundmiete beträgt monatlich € 700,-", TRANSCRIPT)


def _openai(response: dict | None, seen: list[dict], status: int = 200) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(status, json={"status": "completed", **response} if response else {"error": "down"})

    return httpx.MockTransport(handler)


def test_the_transcriber_sends_the_document_alone_and_returns_its_text() -> None:
    seen: list[dict] = []
    answer = {"output": [{"content": [{"type": "output_text", "text": TRANSCRIPT}]}]}
    transcriber = OpenAITranscriber("key", "vision-model", _openai(answer, seen))

    text = asyncio.run(transcriber.transcribe(Document("Mietvertrag.pdf", "application/pdf", scanned_pdf())))

    assert text == TRANSCRIPT
    body = seen[0]
    assert body["model"] == "vision-model"
    user = body["input"][1]["content"]
    assert [p["type"] for p in user] == ["input_file", "input_text"]  # the file, and the instruction only
    assert user[0]["filename"] == "Mietvertrag.pdf"
    system = body["input"][0]["content"][0]["text"]
    assert "word for word" in system and "handwrit" in system and "crossed out" in system


@pytest.mark.parametrize(
    ("response", "status", "match"),
    [
        (None, 500, "refused"),
        ({"output": [{"content": [{"type": "refusal", "refusal": "no"}]}]}, 200, "declined"),
        ({"output": [{"content": [{"type": "output_text", "text": "  "}]}]}, 200, "no text"),
    ],
)
def test_a_transcriber_that_cannot_read_says_so(response, status, match) -> None:
    transcriber = OpenAITranscriber("key", "m", _openai(response, [], status))
    with pytest.raises(TranscriptionUnavailable, match=match):
        asyncio.run(transcriber.transcribe(Document("scan.pdf", "application/pdf", scanned_pdf())))


@pytest.mark.parametrize(
    ("response_status", "content", "match"),
    [
        ("incomplete", TRANSCRIPT, "incomplete"),
        ("completed", "--- Seite 2 ---\nText", "page coverage"),
    ],
)
def test_a_partial_transcript_is_never_accepted(response_status, content, match) -> None:
    response = {"status": response_status, "output": [{"content": [{"type": "output_text", "text": content}]}]}
    using = OpenAITranscriber("key", "m", _openai(response, []))
    with pytest.raises(TranscriptionUnavailable, match=match):
        asyncio.run(using.transcribe(Document("scan.pdf", "application/pdf", scanned_pdf())))


def test_mixed_pdf_with_a_scanned_page_needs_transcription() -> None:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.append(io.BytesIO(text_pdf()))
    writer.append(io.BytesIO(scanned_pdf()))
    output = io.BytesIO()
    writer.write(output)

    assert needs_transcript(Document("Mietvertrag.pdf", "application/pdf", output.getvalue()))


def _answers(*texts: str) -> tuple[httpx.MockTransport, list[dict]]:
    """A model that answers each call with the next text, completed."""
    seen: list[dict] = []
    replies = iter(texts)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"status": "completed",
                                         "output": [{"content": [{"type": "output_text", "text": next(replies)}]}]})

    return httpx.MockTransport(handler), seen


def test_a_short_copy_is_asked_for_once_more_before_the_case_fails() -> None:
    # NK-05 run 1: one short copy of "Mietvertrag Karlstraße.pdf" aborted the whole case.
    transport, seen = _answers("--- Seite 2 ---\nText", TRANSCRIPT)
    text = asyncio.run(OpenAITranscriber("key", "m", transport).transcribe(
        Document("Mietvertrag Karlstraße.pdf", "application/pdf", scanned_pdf())))
    assert text == TRANSCRIPT
    assert len(seen) == 2


def test_a_copy_short_twice_is_refused_and_not_asked_a_third_time() -> None:
    transport, seen = _answers("--- Seite 2 ---\nText", "kein Seitenkopf")
    with pytest.raises(TranscriptionUnavailable, match="page coverage"):
        asyncio.run(OpenAITranscriber("key", "m", transport).transcribe(
            Document("scan.pdf", "application/pdf", scanned_pdf())))
    assert len(seen) == 2
