"""iCalendar for one appointment (RFC 5545). UID is stable per booking and SEQUENCE follows its version,
so a moved or cancelled appointment updates the owner's calendar entry instead of adding a second one."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone


def _esc(t: str) -> str:
    return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _utc(d: datetime) -> str:
    return d.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def termin_ics(buchung_id: uuid.UUID, version: int, beginnt: datetime, endet: datetime, titel: str, ort: str,
               beschreibung: str, absage: bool = False, organisator: str | None = None) -> str:
    zeilen = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TLI Terminierung//DE",
        f"METHOD:{'CANCEL' if absage else 'REQUEST'}",
        "BEGIN:VEVENT", f"UID:{buchung_id}@tli-terminierung", f"SEQUENCE:{version}",
        f"DTSTAMP:{_utc(datetime.now(timezone.utc))}", f"DTSTART:{_utc(beginnt)}", f"DTEND:{_utc(endet)}",
        f"SUMMARY:{_esc(titel)}", f"LOCATION:{_esc(ort)}", f"DESCRIPTION:{_esc(beschreibung)}",
        f"STATUS:{'CANCELLED' if absage else 'CONFIRMED'}",
    ]
    if organisator:
        zeilen.append(f"ORGANIZER:mailto:{organisator}")
    zeilen += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(zeilen) + "\r\n"
