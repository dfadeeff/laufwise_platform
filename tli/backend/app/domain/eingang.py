"""What an incoming mail is, and which clues point to our objects. Pure: no database, no network.

Classification (docs/paritaet/01 „Taxonomie“): bounce, auto_reply, calendar_reply, intern, reply.
Clues, strongest first: our Internet-Message-IDs in In-Reply-To/References (or quoted in a bounce),
our X-TLI-Mail header (bounces carry the original headers), a booking-link token, a TLI-reference in the
subject. Which clue actually matches an object is decided against the database by the caller.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field

BOUNCE_BETREFF = re.compile(r"^\s*(unzustellbar|undeliverable|delivery status notification|mail delivery failed|"
                            r"returned mail|nicht zustellbar|undelivered mail)", re.I)
BOUNCE_ABSENDER = re.compile(r"^(mailer-daemon|postmaster|microsoftexchange[0-9a-f]*)@", re.I)
AUTO_BETREFF = re.compile(r"^\s*(automatische antwort|automatic reply|abwesenheitsnotiz|out of office|auto:|autoreply|"
                          r"abwesend)", re.I)
KALENDER_BETREFF = re.compile(r"^\s*(angenommen|accepted|abgelehnt|declined|mit vorbehalt angenommen|tentative|vorläufig)\s*:", re.I)
MESSAGE_ID = re.compile(r"<[^<>\s@]+@[^<>\s]+>")
TLI_MAIL = re.compile(r"X-TLI-Mail:\s*([0-9a-f-]{36})", re.I)
TOKEN = re.compile(r"/b/([A-Za-z0-9_-]{40,})")
REFERENZ = re.compile(r"\bTLI-([0-9A-F]{8})\b")


@dataclass(frozen=True)
class Nachricht:
    """The parts of a Graph message we read."""

    absender: str | None
    betreff: str
    text: str
    kopf: dict[str, str]  # header names lower-cased
    odata_typ: str = "#microsoft.graph.message"


@dataclass
class Hinweise:
    message_ids: list[str] = field(default_factory=list)
    mail_ids: list[uuid.UUID] = field(default_factory=list)
    tokens: list[str] = field(default_factory=list)
    referenzen: list[str] = field(default_factory=list)


def klassifizieren(n: Nachricht, eigene_domain: str) -> str:
    absender = (n.absender or "").lower()
    if n.odata_typ.startswith("#microsoft.graph.eventMessage") or KALENDER_BETREFF.match(n.betreff):
        return "calendar_reply"
    if BOUNCE_ABSENDER.match(absender) or BOUNCE_BETREFF.match(n.betreff) or "report-type=delivery-status" in n.kopf.get("content-type", "").lower():
        return "bounce"
    if n.kopf.get("auto-submitted", "no").lower() not in ("", "no") or "x-autoreply" in n.kopf or AUTO_BETREFF.match(n.betreff):
        return "auto_reply"  # after bounce: a bounce is auto-submitted too
    if eigene_domain and absender.endswith("@" + eigene_domain.lower()):
        return "intern"
    return "reply"


def hinweise(n: Nachricht, klassifikation: str) -> Hinweise:
    h = Hinweise()
    for k in ("in-reply-to", "references"):
        h.message_ids += MESSAGE_ID.findall(n.kopf.get(k, ""))
    if klassifikation == "bounce":  # the bounced original is quoted in the body
        h.message_ids += MESSAGE_ID.findall(n.text)
        h.mail_ids += [uuid.UUID(x) for x in TLI_MAIL.findall(n.text)]
    h.tokens = TOKEN.findall(n.text)
    h.referenzen = REFERENZ.findall(n.betreff) + REFERENZ.findall(n.text)
    for f in ("message_ids", "tokens", "referenzen"):
        setattr(h, f, list(dict.fromkeys(getattr(h, f))))
    return h


def ohne_zitat(text: str) -> tuple[str, str | None]:
    """The new part of a reply and the quoted rest (German and English Outlook/Gmail markers)."""
    m = re.search(r"^(-{2,}\s*(Ursprüngliche Nachricht|Original Message)\s*-{2,}|Von:\s.+|From:\s.+|Am .+ schrieb .+:|On .+ wrote:)\s*$",
                  text, re.M | re.I)
    if not m:
        return text.strip(), None
    return text[:m.start()].strip(), text[m.start():].strip() or None
