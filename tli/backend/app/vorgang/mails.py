"""Build a mail from its template and put it in the Postausgang.

Nothing leaves the system yet (M365 comes last): a queued row is the mail. `versand_tick` later marks
rows as `simuliert` inside the send window; the Graph adapter will replace that one step.
A template that is unapproved or fails its check blocks the mail with a reason instead of sending
something broken (Cockpit sent `{{objektliste}}` mid-sentence to every owner).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Kontakt, Logo, Objekt, Postausgang, PostausgangObjekt, Vorlage
from app.domain.mailhtml import render_html
from app.domain.vorlagen import MailKontext, ObjektKontext, pruefe, render
from app.vorgang.basis import referenz, termin_text

# Mails the owner triggered (or that undo something) are sent at once, even outside the window.
# Gone out or on its way out. `sendet`/`unbestaetigt` (stage 4) count as out: the mailbox may already have
# sent them, so limits and "already contacted" must not offer a second one.
RAUS = ("simuliert", "gesendet", "sendet", "unbestaetigt")

SOFORT = {"tageslink_aenderung", "erkundung_bestaetigung", "erkundung_storno", "bestaetigung", "storno", "tageslink", "erkunder_abendmail", "antwort", "support_meldung", "support_antwort"}
# Counted against the daily limit.
LIMITIERT = {"erkundung_anfrage", "erkundung_erinnerung_1", "erkundung_erinnerung_2", "erkundung_zweite_runde",
             "erkundung_ersatz", "erstanschreiben", "erinnerung_1", "erinnerung_2", "ersatz"}


@dataclass(frozen=True)
class MailObjekt:
    objekt: Objekt
    buchungslink: str
    vorschlag_text: str | None = None
    bestaetigungslink: str | None = None


async def empfaenger(s: AsyncSession, objekt_id: uuid.UUID) -> tuple[str | None, str | None]:
    """(e-mail, name) of the main contact."""
    k = (await s.execute(select(Kontakt).where(Kontakt.objekt_id == objekt_id, Kontakt.rolle == "haupt"))).scalar_one_or_none()
    if k is None:
        return None, None
    return (k.email or None), (k.name or k.firma)


def _fusszeilen(werte: dict) -> tuple[str, ...]:
    a = werte["absender"]
    zeilen = []
    if a.get("kennzeichnung"):
        zeilen.append(a["kennzeichnung"])
    if a.get("kontakt_name"):
        teile = [f"Ihr Ansprechpartner: {a['kontakt_name']}"]
        if a.get("kontakt_telefon"):
            teile.append(f"Tel. {a['kontakt_telefon']}")
        if a.get("kontakt_email"):
            teile.append(f"E-Mail {a['kontakt_email']}")
        zeilen.append(", ".join(teile))
    impressum = " · ".join(x for x in (a.get("firma"), a.get("anschrift"), a.get("registergericht"),
                                         f"Geschäftsführung: {a['geschaeftsfuehrung']}" if a.get("geschaeftsfuehrung") else "") if x)
    if impressum:
        zeilen.append(impressum)
    links = " · ".join(f"{t}: {a[k]}" for k, t in (("impressum_url", "Impressum"), ("datenschutz_url", "Datenschutz")) if a.get(k))
    if links:
        zeilen.append(links)
    return tuple(zeilen) or ("Fragen? Antworten Sie einfach auf diese E-Mail.",)


MAIL_LOGO_MAX = 300 * 1024  # bigger PNGs and SVGs stay on the documents (spec 05 R8)


async def mail_logos(s: AsyncSession) -> list[str]:
    """Positions whose logo goes into the mail head: PNG up to 300 kB, left before right."""
    rows = (await s.execute(select(Logo.pos, Logo.content_type, func.length(Logo.daten)))).all()
    da = {pos for pos, ct, n in rows if ct == "image/png" and n <= MAIL_LOGO_MAX}
    return [p for p in ("links", "rechts") if p in da]


async def einreihen(
    s: AsyncSession, art: str, objekte: list[MailObjekt], werte: dict, jetzt: datetime, *, schluessel: str,
    termin: tuple[datetime, datetime] | None = None, frist: datetime | None = None, ics: str | None = None,
    faellig_am: datetime | None = None, anhaenge: list[dict] | None = None, dauer_text: str | None = None,
    zeitraum_text: str | None = None,
) -> Postausgang:
    """Queue one mail for one or more objects of the same contact. Idempotent by `schluessel`."""
    alt = (await s.execute(select(Postausgang).where(Postausgang.schluessel == schluessel))).scalar_one_or_none()
    if alt is not None:
        return alt
    tz = ZoneInfo(werte["zeitzone"])
    erstes = objekte[0].objekt
    adresse, name = await empfaenger(s, erstes.id)
    v = await s.get(Vorlage, art)
    status, grund, betreff, text = "wartet", None, None, None
    dauer = werte["terminart"]["erkundung"]["dauer_minuten"] if art.startswith("erkundung") else None
    vorlage_ok = False
    if v is None:
        status, grund = "blockiert", f"Es gibt keine Vorlage „{art}“."
    elif not v.freigegeben:
        status, grund = "blockiert", f"Die Vorlage „{art}“ ist nicht freigegeben."
    elif not (p := pruefe(art, v.betreff, v.text, dauer)).ok:
        status, grund = "blockiert", "Die Vorlage hat Fehler: " + " ".join(p.fehler)
    else:
        vorlage_ok = True
        if not adresse:
            status, grund = "blockiert", "Für dieses Objekt ist keine Mail-Adresse hinterlegt."
    html = None
    if vorlage_ok:
        kontext = MailKontext(
            objekte=[ObjektKontext(
                adresse=f"{m.objekt.strasse}, {m.objekt.plz} {m.objekt.ort}", strasse=m.objekt.strasse,
                plz_ort=f"{m.objekt.plz} {m.objekt.ort}", we=m.objekt.we, referenz=referenz(m.objekt.id),
                buchungslink=m.buchungslink, vorschlag_text=m.vorschlag_text, bestaetigungslink=m.bestaetigungslink,
            ) for m in objekte],
            kontaktname=name or "", anrede=werte["anrede"],
            termin_text=termin_text(*termin, tz) if termin else None, frist=frist,
            dauer_text=dauer_text or (f"{dauer} Minuten" if dauer else None), zeitraum_text=zeitraum_text,
            fallback=werte["fallback_ohne_vorschlag"], fusszeilen=_fusszeilen(werte),
        )
        betreff, text = render(v.betreff, v.text, kontext)
        html = render_html(v.betreff, v.text, kontext, logos=await mail_logos(s))
    pid = uuid.uuid4()
    await s.execute(insert(Postausgang).values(
        id=pid, art=art, objekt_id=erstes.id, empfaenger=adresse, betreff=betreff, text=text, status=status,
        grund=grund, erstellt_am=jetzt, faellig_am=faellig_am or jetzt, schluessel=schluessel, quelle="tli",
        anhang_ics=ics, html=html, anhaenge=anhaenge or None,
    ))
    await s.execute(insert(PostausgangObjekt), [{"postausgang_id": pid, "objekt_id": m.objekt.id} for m in objekte])
    return await s.get(Postausgang, pid)
