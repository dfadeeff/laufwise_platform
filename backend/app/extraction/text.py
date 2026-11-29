"""The text of a stored document, for checking what a model read against it (ADR-0033).

Only for the check: the model reads the original file. A scanned PDF or an image has no text
layer, so nothing it read can be confirmed and every value is listed for checking. Its transcript,
when one was made (`Document.text`), is its text: an assessment's quotes are checked against it.
"""

from __future__ import annotations

import io

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.extraction.reader import Document


def text_of(doc: Document) -> str:
    if doc.text is not None:
        return doc.text
    if doc.media_type == "application/pdf":
        try:
            return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(doc.data)).pages)
        except PdfReadError:
            return ""
    if doc.media_type.startswith("text/"):
        return doc.data.decode("utf-8", errors="replace")
    return ""


def needs_transcript(doc: Document) -> bool:
    """Find image scans, including image-only pages in otherwise searchable PDFs."""
    if doc.text is not None:
        return False
    if doc.media_type.startswith("image/"):
        return True
    if doc.media_type != "application/pdf":
        return False
    try:
        reader = PdfReader(io.BytesIO(doc.data))
        pages_with_text = False
        for page in reader.pages:
            if (page.extract_text() or "").strip():
                pages_with_text = True
            elif len(page.images):
                return True
        return not pages_with_text
    except PdfReadError:
        return True
