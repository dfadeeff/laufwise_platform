"""Two answers the object panel gives (audit 06 #30): why nothing happens to this object, and which other objects
share its contact (they get one Sammelmail together). Reads only."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Kontakt, Objekt, Projekt, Vorlage

MAX_GLEICH = 20
FERTIG = {"erfasst", "kein_zugang"}


async def warum(s: AsyncSession, o: Objekt, werte: dict) -> str | None:
    """The first thing that stops mails or proposals for this object, in plain words; None when nothing does."""
    if o.sperre:
        return f"Der Kontakt ist gesperrt ({o.sperre_text or o.sperre}): es gehen keine Mails hinaus, offene Vorschläge ruhen."
    if o.vorgang_status in ("abgelehnt", "kontakt_ungueltig"):
        return "Der Vorgang ist abgelehnt: an diesen Kontakt gehen keine Mails mehr."
    p = await s.get(Projekt, o.projekt_id)
    if p and p.status != "aktiv":
        return "Das Projekt ruht: es gehen keine neuen Anfragen und Erinnerungen hinaus. Gebuchte Termine bleiben."
    if o.mail_unzustellbar:
        return "Die letzte Mail kam nicht an. Bitte die Mail-Adresse ändern oder anrufen."
    mails = (await s.execute(select(Kontakt.email).where(Kontakt.objekt_id == o.id, Kontakt.email.is_not(None)))).scalars().all()
    if not any(m and m.strip() for m in mails):
        return "Es gibt keine Mail-Adresse: das Objekt steht auf der Anrufliste."
    if o.erkundung_ergebnis not in FERTIG and o.erkundung_status not in ("nicht_noetig",):
        frei = (await s.execute(select(Vorlage.freigegeben).where(Vorlage.art == "erkundung_anfrage"))).scalar_one_or_none()
        if frei is False:
            return "Die Vorlage „Anfrage“ ist nicht freigegeben: Terminvorschläge zur Erkundung werden blockiert."
    return None


async def gleicher_kontakt(s: AsyncSession, o: Objekt) -> dict:
    """Other objects whose main contact has the same mail address (case ignored)."""
    mail = (await s.execute(select(Kontakt.email).where(Kontakt.objekt_id == o.id, Kontakt.rolle == "haupt"))).scalar_one_or_none()
    if not mail or not mail.strip():
        return {"email": None, "gesamt": 0, "objekte": []}
    q = (select(Objekt.id, Objekt.strasse, Objekt.plz, Objekt.ort, Objekt.we, Objekt.status)
         .join(Kontakt, Kontakt.objekt_id == Objekt.id)
         .where(Kontakt.rolle == "haupt", func.lower(Kontakt.email) == mail.strip().lower(), Objekt.id != o.id))
    gesamt = (await s.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    zeilen = (await s.execute(q.order_by(Objekt.strasse).limit(MAX_GLEICH))).all()
    return {"email": mail, "gesamt": gesamt,
            "objekte": [{"id": z.id, "adresse": f"{z.strasse}, {z.plz} {z.ort}", "we": z.we, "status": z.status} for z in zeilen]}
