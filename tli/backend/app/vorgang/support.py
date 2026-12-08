"""Support reports (block D). Fixes Cockpit F22: a thread with every message, „gelöst“ only with a comment,
the reporter can reopen, and the 8-working-hour deadline skips holidays (Cockpit R36 did not)."""

from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Feiertag, Postausgang, SupportMeldung, SupportNachricht
from app.vorgang.aktionen import Feldfehler
from app.vorgang.basis import Abgelehnt, protokolliere

ARTEN = {"stoerung": "Störung", "fehler": "Fehler", "frage": "Frage", "wunsch": "Wunsch"}
BEREICHE = {"datenuebernahme": "Datenübernahme", "versand": "Versand", "buchungsseite": "Buchungsseite",
            "tagesuebersicht": "Tagesreport & Excel", "oberflaeche": "Diese Oberfläche", "sonstiges": "Sonstiges"}
STATUS = {"offen": "Offen", "in_arbeit": "In Arbeit", "geloest": "Gelöst"}
ARBEITSZEIT = (time(8), time(18))


def frist(eingang: datetime, stunden: int, feiertage: set, tz: ZoneInfo) -> datetime:
    """`stunden` working hours after `eingang`, Mo–Fr 08–18 local time, holidays excluded."""
    t = eingang.astimezone(tz)
    rest = timedelta(hours=stunden)
    while True:
        tag = t.date()
        if t.isoweekday() <= 5 and tag not in feiertage:
            a = datetime.combine(tag, ARBEITSZEIT[0], tz)
            e = datetime.combine(tag, ARBEITSZEIT[1], tz)
            start = max(t, a)
            if start < e:
                if start + rest <= e:
                    return start + rest
                rest -= e - start
        t = datetime.combine(tag + timedelta(days=1), time.min, tz)


def _out(m: SupportMeldung, nachrichten: list[SupportNachricht]) -> dict:
    return {"id": m.id, "art": m.art, "art_text": ARTEN.get(m.art, m.art), "bereich": m.bereich, "bereich_text": BEREICHE.get(m.bereich, m.bereich),
            "beschreibung": m.beschreibung, "beispiel": m.beispiel, "seite": m.seite, "status": m.status, "status_text": STATUS[m.status],
            "eingegangen_am": m.eingegangen_am, "frist_bis": m.frist_bis if m.status != "geloest" else None, "geloest_am": m.geloest_am,
            "gemeldet_von": m.gemeldet_von, "version": m.version,
            "nachrichten": [{"zeit": n.zeit, "von": n.von, "text": n.text, "status_nachher": n.status_nachher} for n in nachrichten]}


async def _mail(s: AsyncSession, art: str, an: str, betreff: str, text: str, schluessel: str, jetzt: datetime) -> None:
    """Into the Postausgang like every mail; with M365 it leaves from termin@. Internal: no window, no daily limit."""
    await s.execute(insert(Postausgang).values(id=uuid.uuid4(), art=art, objekt_id=None, empfaenger=an, betreff=betreff[:300],
                                               text=text, status="wartet", erstellt_am=jetzt, faellig_am=jetzt,
                                               schluessel=schluessel, quelle="tli"))


def _kopf(m: SupportMeldung) -> str:
    return f"{ARTEN[m.art]} · {BEREICHE.get(m.bereich, m.bereich)}"


async def liste(s: AsyncSession) -> list[dict]:
    ms = (await s.execute(select(SupportMeldung).order_by(SupportMeldung.eingegangen_am.desc()))).scalars().all()
    ns = (await s.execute(select(SupportNachricht).order_by(SupportNachricht.zeit))).scalars().all()
    return [_out(m, [n for n in ns if n.meldung_id == m.id]) for m in ms]


async def melden(s: AsyncSession, art: str, bereich: str, beschreibung: str, beispiel: str | None, seite: str | None,
                 schluessel: str, werte: dict, jetzt: datetime, akteur: str, *, email: str | None = None) -> SupportMeldung:
    alt = (await s.execute(select(SupportMeldung).where(SupportMeldung.schluessel == schluessel))).scalar_one_or_none()
    if alt is not None:
        return alt
    f = {}
    if art not in ARTEN:
        f["art"] = "Bitte wählen Sie, was passiert ist."
    if bereich not in BEREICHE:
        f["bereich"] = "Bitte wählen Sie den Bereich."
    if len(beschreibung.strip()) < 10:
        f["beschreibung"] = "Bitte beschreiben Sie es in mindestens 10 Zeichen."
    elif len(beschreibung) > 4000:
        f["beschreibung"] = "Höchstens 4.000 Zeichen."
    if beispiel and len(beispiel) > 1000:
        f["beispiel"] = "Höchstens 1.000 Zeichen."
    if f:
        raise Feldfehler(f)
    ft = set((await s.execute(select(Feiertag.datum))).scalars())
    m = SupportMeldung(id=uuid.uuid4(), art=art, bereich=bereich, beschreibung=beschreibung.strip(), beispiel=(beispiel or "").strip() or None,
                       seite=(seite or "")[:200] or None, status="offen", eingegangen_am=jetzt,
                       frist_bis=frist(jetzt, 8, ft, ZoneInfo(werte["zeitzone"])) if art == "stoerung" else None,
                       gemeldet_von=akteur, gemeldet_email=email, schluessel=schluessel[:64], version=1)
    s.add(m)
    await s.flush()
    an = (werte.get("support") or {}).get("email")
    if an:
        tz = ZoneInfo(werte["zeitzone"])
        frist_satz = f"Erste Rückmeldung spätestens {m.frist_bis.astimezone(tz):%d.%m. %H:%M} Uhr.\n" if m.frist_bis else ""
        await _mail(s, "support_meldung", an, f"TLI Terminierung – neue Meldung: {_kopf(m)}",
                    f"{_kopf(m)} von {akteur}{f' ({email})' if email else ''}, eingegangen {jetzt.astimezone(tz):%d.%m.%Y %H:%M}.\n"
                    f"{frist_satz}\n{m.beschreibung}\n"
                    f"{f'{chr(10)}Beispiel: {m.beispiel}{chr(10)}' if m.beispiel else ''}"
                    f"{f'Seite: {m.seite}{chr(10)}' if m.seite else ''}\n"
                    f"Antworten bitte in der App unter Support – die Antwort geht dem Melder per Mail zu.",
                    f"support:{m.id}", jetzt)
    await protokolliere(s, jetzt, "support_meldung", akteur, None, nachher="offen", art_der_meldung=art, bereich=bereich)
    return m


async def schreiben(s: AsyncSession, mid: uuid.UUID, text: str, status: str | None, erwartet: int, jetzt: datetime, akteur: str,
                    *, werte: dict | None = None) -> dict:
    """A message in the thread, optionally with a status change. „Gelöst“ needs a message saying what was done."""
    m = (await s.execute(select(SupportMeldung).where(SupportMeldung.id == mid).with_for_update())).scalar_one_or_none()
    if m is None:
        raise Abgelehnt("nicht_gefunden", "Diese Meldung gibt es nicht.", 404)
    if m.version != erwartet:
        raise Abgelehnt("veraltet", "Die Meldung hat sich inzwischen geändert. Bitte neu laden.")
    text = text.strip()
    if status is not None and status not in STATUS:
        raise Feldfehler({"status": "Unbekannter Status."})
    if not text:
        raise Feldfehler({"text": "Bitte schreiben Sie, was erledigt wurde." if status == "geloest" else "Bitte eine Nachricht eingeben."})
    if len(text) > 4000:
        raise Feldfehler({"text": "Höchstens 4.000 Zeichen."})
    neu = status if status and status != m.status else None
    s.add(SupportNachricht(id=uuid.uuid4(), meldung_id=m.id, zeit=jetzt, von=akteur, text=text, status_nachher=neu))
    vorher = m.status
    if neu:
        m.status = neu
        m.geloest_am = jetzt if neu == "geloest" else None
    m.version += 1
    await protokolliere(s, jetzt, "support_nachricht", akteur, None, vorher=vorher, nachher=m.status)
    await s.flush()
    if m.gemeldet_email and akteur != m.gemeldet_von:  # an answer, not the reporter's own follow-up
        zahl = (await s.execute(select(SupportNachricht.id).where(SupportNachricht.meldung_id == m.id))).all()
        await _mail(s, "support_antwort", m.gemeldet_email, f"Ihre Meldung: {_kopf(m)} – {STATUS[m.status]}",
                    f"{akteur} hat auf Ihre Meldung geantwortet:\n\n{text}\n\nStand: {STATUS[m.status]}. "
                    f"Den ganzen Verlauf sehen Sie in der App unter Support.\n\nIhre Meldung:\n{m.beschreibung}",
                    f"support:{m.id}:{len(zahl)}", jetzt)
    ns = (await s.execute(select(SupportNachricht).where(SupportNachricht.meldung_id == m.id).order_by(SupportNachricht.zeit))).scalars().all()
    return _out(m, list(ns))
