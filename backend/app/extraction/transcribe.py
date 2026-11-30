"""A scan copied out word for word by a vision model, so what is quoted from it can be checked.

An assessment's quotes are held to the text of their source (app.assess.service). A scanned PDF or
a photo has no text, so nothing on it could be quoted: on NK-05, the first real case, both leases
were scans and the assessment failed. This copies such a document out once, and the copy is its
text from then on.

The copy is made by its own call that sees the document and nothing else: no case, no question,
no form. It has nothing to argue for, so the model that assesses cannot vouch for itself. What
the copy says about handwriting a person confirms (ADR-0033: values from a scan are listed for
checking); the copy makes that a comparison of lines instead of a reading of pages.
"""

from __future__ import annotations

import asyncio
import io
import re
from dataclasses import replace
from typing import Protocol

import httpx
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.config import settings
from app.extraction.reader import Document, _part
from app.extraction.text import needs_transcript

SYSTEM = (
    "You copy out a document word for word, nothing else.\n"
    "- Every page, in order, each starting with a line '--- Seite N ---'.\n"
    "- Every word, number, amount and date exactly as printed or written, in its language and "
    "spelling: never correct, translate, summarise, explain or complete anything.\n"
    "- Printed and handwritten text alike. Where handwriting fills in a form field, write it where "
    "the field stands, on the field's line.\n"
    "- Text crossed out stays, marked [gestrichen: ...], before what replaced it.\n"
    "- A ticked box is [x], an empty one [ ]. A signature is [Unterschrift].\n"
    "- What you cannot read is [unleserlich]; never guess it.\n"
)


class TranscriptionUnavailable(Exception):
    """No model is configured, or it did not copy the document out. Nothing was stored."""


class Transcriber(Protocol):
    model: str

    async def transcribe(self, doc: Document) -> str: ...


class OpenAITranscriber:
    def __init__(self, api_key: str, model: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._key = api_key
        self.model = model
        self._transport = transport

    async def transcribe(self, doc: Document) -> str:
        """The copy, every page of it. A copy that stops short is asked for once more (NK-05: one
        short copy of a lease aborted the whole case); short twice, it is refused."""
        try:
            page_count = len(PdfReader(io.BytesIO(doc.data)).pages) if doc.media_type == "application/pdf" else 1
        except PdfReadError as exc:
            raise TranscriptionUnavailable(f"{doc.name}: could not verify the PDF page count.") from exc
        expected = [str(number) for number in range(1, page_count + 1)]
        for _ in range(2):
            text = await self._copy(doc)
            if re.findall(r"^--- Seite ([1-9][0-9]*) ---[ \t]*\r?$", text, re.MULTILINE) == expected:
                return text
        raise TranscriptionUnavailable(f"{doc.name}: the transcript has incomplete page coverage.")

    async def _copy(self, doc: Document) -> str:
        body = {
            "model": self.model,
            "store": False,
            "input": [
                {"role": "system", "content": [{"type": "input_text", "text": SYSTEM}]},
                {"role": "user", "content": [
                    _part(doc),
                    {"type": "input_text", "text": "Copy out this document word for word."},
                ]},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=300, transport=self._transport) as client:
                res = await client.post(
                    "https://api.openai.com/v1/responses",
                    json=body,
                    headers={"Authorization": f"Bearer {self._key}"},
                )
        except httpx.HTTPError as exc:
            raise TranscriptionUnavailable(f"{doc.name}: the model did not answer: {exc}") from exc
        if res.status_code != 200:
            raise TranscriptionUnavailable(f"{doc.name}: the model refused: {res.status_code} {res.text[:300]}")
        payload = res.json()
        if payload.get("status") != "completed":
            raise TranscriptionUnavailable(f"{doc.name}: the transcript response is incomplete.")
        text = ""
        for item in payload.get("output", []):
            for part in item.get("content") or []:
                if part.get("type") == "refusal":
                    raise TranscriptionUnavailable(f"{doc.name}: the model declined: {part.get('refusal')}")
                if part.get("type") == "output_text":
                    text += part["text"]
        if not text.strip():
            raise TranscriptionUnavailable(f"{doc.name}: the model returned no text")
        return text


def transcriber() -> Transcriber:
    if not settings.openai_api_key:
        raise TranscriptionUnavailable("copying out a scan needs OPENAI_API_KEY")
    return OpenAITranscriber(settings.openai_api_key, settings.extraction_model)


async def with_transcripts(docs: list[Document], using: Transcriber | None = None) -> list[Document]:
    """The documents, each scan among them carrying its copy. A model is asked only when one needs it."""
    todo = [i for i, d in enumerate(docs) if needs_transcript(d)]
    if not todo:
        return list(docs)
    using = using or transcriber()
    texts = await asyncio.gather(*(using.transcribe(docs[i]) for i in todo))
    out = list(docs)
    for i, text in zip(todo, texts):
        out[i] = replace(docs[i], text=text)
    return out
