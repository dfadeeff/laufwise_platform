"""Gather the facts `domain.lage.leite_ab` needs and write the derived lage/status back.

Every write path that changes an object's dimensions, bookings, mails or Klärfälle calls
`aktualisiere_lage` for the touched objects. It works in bulk (a few aggregate queries), so the
archive import can recompute all 9 157 objects at once.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Buchung, Klaerfall, Objekt, Postausgang, PostausgangObjekt
from app.domain.lage import LAGE_STATUS, LAGE_TEXT, Fakten, leite_ab
from app.vorgang.mails import RAUS

# Klärfall reasons that mean "an owner wrote back and a human must read it".
# A call-back request (`rueckruf`) goes to the Anrufliste instead and does not change the lage.
ANTWORT_GRUENDE = {"antwort_lesen", "sammelantwort_zuordnen", "kalender_abgelehnt"}


async def aktualisiere_lage(
    s: AsyncSession, ids: list[uuid.UUID] | None, jetzt: datetime, erstkontakt_ab_we: int, durch: str | None = None,
) -> dict[uuid.UUID, str]:
    """Recompute lage + status for `ids` (None = all). Returns {id: lage} for objects whose lage changed."""
    filt = (lambda col: col.in_(ids)) if ids is not None else (lambda col: True)  # noqa: E731
    objekte = (await s.execute(select(
        Objekt.id, Objekt.we, Objekt.vorgang_status, Objekt.sperre, Objekt.sperre_quelle, Objekt.erkundung_status,
        Objekt.erkundung_ergebnis, Objekt.mail_unzustellbar, Objekt.lage, Objekt.installation_status,
    ).where(filt(Objekt.id)))).all()
    if not objekte:
        return {}

    async def menge(q) -> set:
        return set((await s.execute(q)).scalars())

    mit_mail = await menge(select(PostausgangObjekt.objekt_id).where(filt(PostausgangObjekt.objekt_id)).distinct())
    mit_buchung = await menge(select(Buchung.objekt_id).where(filt(Buchung.objekt_id)).distinct())
    bestaetigt = await menge(select(Buchung.objekt_id).where(
        filt(Buchung.objekt_id), Buchung.art == "erkundung", Buchung.status == "bestaetigt"))
    wartet = await menge(select(PostausgangObjekt.objekt_id).join(Postausgang).where(
        filt(PostausgangObjekt.objekt_id), Postausgang.art == "erkundung_anfrage",
        Postausgang.status.in_(("wartet", "zurueckgestellt"))))
    antwort = await menge(select(Klaerfall.objekt_id).where(
        filt(Klaerfall.objekt_id), Klaerfall.offen.is_(True), Klaerfall.grund.in_(ANTWORT_GRUENDE)))
    angeschrieben = await menge(select(PostausgangObjekt.objekt_id).join(Postausgang).where(
        filt(PostausgangObjekt.objekt_id), Postausgang.status.in_(RAUS)).distinct())
    klaerfall = await menge(select(Klaerfall.objekt_id).where(filt(Klaerfall.objekt_id), Klaerfall.offen.is_(True)).distinct())
    ohne_mail = await menge(select(Klaerfall.objekt_id).where(
        filt(Klaerfall.objekt_id), Klaerfall.offen.is_(True), Klaerfall.grund == "kein_mailkontakt").distinct())
    # An open proposal: a proposed survey slot that has not passed yet. A proposal parked as `konflikt`
    # (double-booked in Cockpit) is still open from the owner's side until a human resolves it.
    vorschlag = await menge(select(Buchung.objekt_id).where(
        filt(Buchung.objekt_id), Buchung.art == "erkundung", Buchung.status.in_(("vorgeschlagen", "konflikt")),
        Buchung.beginnt > jetzt))

    geaendert: dict[uuid.UUID, str] = {}
    for o in objekte:
        lage = leite_ab(Fakten(
            we=o.we, erstkontakt_ab_we=erstkontakt_ab_we, vorgang_status=o.vorgang_status, sperre=o.sperre,
            sperre_quelle=o.sperre_quelle, hatte_vorgang=o.id in mit_mail or o.id in mit_buchung,
            erkundung_status=o.erkundung_status, erkundung_ergebnis=o.erkundung_ergebnis,
            bestaetigte_erkundung=o.id in bestaetigt, mail_unzustellbar=o.mail_unzustellbar,
            offene_antwort=o.id in antwort, mail_wartet=o.id in wartet,
            offener_vorschlag=o.id in vorschlag, angeschrieben=o.id in angeschrieben, offener_klaerfall=o.id in klaerfall,
            ohne_mailkontakt=o.id in ohne_mail, installation_status=o.installation_status,
        ))
        if lage != o.lage:
            geaendert[o.id] = lage
    for lage in set(geaendert.values()):
        betroffen = [i for i, l in geaendert.items() if l == lage]
        werte = {"lage": lage, "status": LAGE_STATUS[lage].value, "status_grund": LAGE_TEXT[lage], "lage_seit": jetzt}
        if durch:
            werte["lage_durch"] = durch
        await s.execute(update(Objekt).where(Objekt.id.in_(betroffen)).values(**werte))
    return geaendert
