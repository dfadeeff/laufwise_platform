"""An owner's reply, read by the language model; the suggestion, and what a person makes of it.

Three steps, so no database lock is held while the model thinks:
1. `kontext` reads the case, the reply and the object's facts;
2. the route asks the model (outside any transaction);
3. `speichern` stores the answer if the case is still open.
`uebernehmen` runs the suggested action through the same governed functions the buttons use, after re-deriving
the action from the object's state *now* — a suggestion from yesterday cannot book a proposal that is gone.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Buchung, Eingang, Klaerfall, KiVorschlag, Objekt, Postausgang, PostausgangObjekt
from app.domain import antwort as dom
from app.domain.lage import LAGE_TEXT
from app.ki.modell import Antwort
from app.vorgang import aktionen, installation, klaerung, mails
from app.vorgang.basis import Abgelehnt, protokolliere, termin_text

# Reasons whose case holds an owner's reply worth reading.
LESBAR = {"antwort_lesen", "kalender_abgelehnt", "absage_nachfass", "sammelantwort_zuordnen", "zusaetzliche_kontaktmail"}
MAX_TEXT = 12000


@dataclass(frozen=True)
class Kontext:
    fall_id: uuid.UUID
    eingang_id: uuid.UUID
    objekt_id: uuid.UUID
    fakten: dom.Fakten
    nutzer: str


async def _fakten(s: AsyncSession, o: Objekt, werte: dict) -> dom.Fakten:
    tz = ZoneInfo(werte["zeitzone"])
    art = "installation" if o.installation_status not in ("gesperrt",) else "erkundung"
    live = (await s.execute(select(Buchung).where(Buchung.objekt_id == o.id, Buchung.art == art,
                                                 Buchung.status.in_(("vorgeschlagen", "bestaetigt")))
                            .order_by(Buchung.beginnt))).scalars().all()
    text = (lambda b: installation._text(b, tz)) if art == "installation" else (lambda b: termin_text(b.beginnt, b.endet, tz))
    vorschlag = next((text(b) for b in live if b.status == "vorgeschlagen"), None)
    termin = next((text(b) for b in live if b.status == "bestaetigt"), None)
    zugang = False
    if art == "installation":
        zugang = installation.zugang_noetig(await installation.letzte_erkundung(s, o.id))
    return dom.Fakten(adresse=f"{o.strasse}, {o.plz} {o.ort}", we=o.we, art=art, lage=LAGE_TEXT.get(o.lage, o.lage or ""),
                      vorschlag=vorschlag, termin=termin, zugang_noetig=zugang)


async def kontext(s: AsyncSession, fall_id: uuid.UUID, werte: dict) -> Kontext:
    if not werte["ki"]["antwortauswertung"]:
        raise Abgelehnt("ki_aus", "Die KI-Auswertung ist ausgeschaltet (Einstellungen → Versand).")
    k = await s.get(Klaerfall, fall_id)
    if k is None:
        raise Abgelehnt("nicht_gefunden", "Diesen Klärfall gibt es nicht.", 404)
    if not k.offen:
        raise Abgelehnt("erledigt", "Dieser Klärfall ist schon erledigt.")
    if k.grund not in LESBAR or k.nachricht_id is None:
        raise Abgelehnt("keine_antwort", "Zu diesem Klärfall gibt es keine Antwort zum Auswerten.")
    if k.objekt_id is None:
        raise Abgelehnt("kein_objekt", "Bitte erst die Objekte zuordnen; dann lässt sich die Antwort je Objekt auswerten.")
    e = await s.get(Eingang, k.nachricht_id)
    if e is None or not (e.text or "").strip():
        raise Abgelehnt("kein_text", "Der Text dieser Antwort liegt nicht vor. Bitte im Postfach lesen.")
    o = await s.get(Objekt, k.objekt_id)
    f = await _fakten(s, o, werte)
    return Kontext(k.id, e.id, o.id, f, dom.nutzer_text(f, e.betreff, e.text[:MAX_TEXT], e.zitat))


def pruefen(daten: dict) -> dict:
    """The schema already holds the model to its shape; this catches what a schema cannot (empty texts)."""
    if daten.get("absicht") not in dom.ABSICHTEN:
        raise Abgelehnt("ki_unlesbar", "Die Auswertung nannte keine bekannte Absicht. Bitte selbst lesen.", 502)
    if daten.get("antwort_noetig") and not (daten.get("antwort_text") or "").strip():
        daten = {**daten, "antwort_noetig": False, "antwort_betreff": None, "antwort_text": None}
    return daten


async def speichern(s: AsyncSession, ctx: Kontext, a: Antwort, jetzt: datetime) -> KiVorschlag:
    k = (await s.execute(select(Klaerfall).where(Klaerfall.id == ctx.fall_id).with_for_update())).scalar_one()
    if not k.offen or k.nachricht_id != ctx.eingang_id:
        raise Abgelehnt("veraltet", "Der Klärfall hat sich während der Auswertung geändert. Bitte neu laden.")
    daten = pruefen(a.daten)
    await s.execute(update(KiVorschlag).where(KiVorschlag.klaerfall_id == k.id, KiVorschlag.status == "offen")
                    .values(status="veraltet", version=KiVorschlag.version + 1))
    vid = uuid.uuid4()
    await s.execute(insert(KiVorschlag).values(
        id=vid, klaerfall_id=k.id, eingang_id=ctx.eingang_id, objekt_id=ctx.objekt_id, erstellt_am=jetzt, modell=a.modell,
        prompt_version=dom.PROMPT_VERSION, absicht=daten["absicht"], eindeutig=bool(daten["eindeutig"]), ergebnis=daten,
        status="offen", version=1,
    ))
    await protokolliere(s, jetzt, "ki_ausgewertet", "Assistent", ctx.objekt_id, None, daten["absicht"], klaerfall_id=k.id,
                        modell=a.modell)
    return await s.get(KiVorschlag, vid)


async def lesen(s: AsyncSession, fall_id: uuid.UUID, werte: dict) -> dict | None:
    """The newest suggestion of a case, with the action our rules allow *now*."""
    v = (await s.execute(select(KiVorschlag).where(KiVorschlag.klaerfall_id == fall_id, KiVorschlag.status != "veraltet")
                         .order_by(KiVorschlag.erstellt_am.desc()).limit(1))).scalar_one_or_none()
    if v is None:
        return None
    aktion = None
    if v.status == "offen" and v.objekt_id:
        aktion = dom.aktion_fuer(v.ergebnis, await _fakten(s, await s.get(Objekt, v.objekt_id), werte))
    return {"id": v.id, "version": v.version, "status": v.status, "erstellt_am": v.erstellt_am, "modell": v.modell,
            "absicht": v.absicht, "absicht_text": dom.ABSICHTEN[v.absicht], "eindeutig": v.eindeutig, **{
                k: v.ergebnis.get(k) for k in ("begruendung", "zusammenfassung", "zeitwunsch", "neue_email", "neuer_kontakt",
                                               "telefon", "antwort_noetig", "antwort_betreff", "antwort_text")},
            "aktion": aktion.__dict__ if aktion else None, "entscheidung": v.entscheidung, "entschieden_am": v.entschieden_am}


async def _vorschlag_sperren(s: AsyncSession, vid: uuid.UUID, version: int) -> KiVorschlag:
    v = (await s.execute(select(KiVorschlag).where(KiVorschlag.id == vid).with_for_update())).scalar_one_or_none()
    if v is None:
        raise Abgelehnt("nicht_gefunden", "Diesen Vorschlag gibt es nicht.", 404)
    if v.status != "offen":
        raise Abgelehnt("entschieden", "Über diesen Vorschlag ist schon entschieden.")
    if v.version != version:
        raise Abgelehnt("veraltet", "Der Vorschlag hat sich geändert. Bitte neu laden.")
    return v


async def antwort_einreihen(s: AsyncSession, e: Eingang, objekt_id: uuid.UUID, betreff: str, text: str, werte: dict,
                            jetzt: datetime, akteur: str, schluessel: str) -> Postausgang:
    """A reply a person wrote or approved: to the address the mail came from, with the usual signature."""
    betreff, text = betreff.strip(), text.strip()
    if not betreff or not text:
        raise aktionen.Feldfehler({"antwort_text" if betreff else "antwort_betreff": "Bitte Betreff und Text ausfüllen."})
    if len(betreff) > 200 or len(text) > 4000:
        raise aktionen.Feldfehler({"antwort_text": "Höchstens 200 Zeichen Betreff und 4000 Zeichen Text."})
    if not e.absender or "@" not in e.absender:
        raise Abgelehnt("kein_absender", "Die Antwort hat keine Absenderadresse; bitte anrufen.")
    gruss = "\n".join(("", "Mit freundlichen Grüßen", werte["absender"].get("absendername") or werte["absender"].get("firma") or "Ihr Terminteam",
                       "", *mails._fusszeilen(werte)))
    pid = uuid.uuid4()
    await s.execute(insert(Postausgang).values(
        id=pid, art="antwort", objekt_id=objekt_id, empfaenger=e.absender, betreff=betreff, text=f"{text}\n{gruss}",
        status="wartet", erstellt_am=jetzt, faellig_am=jetzt, schluessel=schluessel, quelle="tli",
    ))
    await s.execute(insert(PostausgangObjekt).values(postausgang_id=pid, objekt_id=objekt_id))
    await protokolliere(s, jetzt, "antwort_geschrieben", akteur, objekt_id, betreff=betreff)
    return await s.get(Postausgang, pid)


async def uebernehmen(s: AsyncSession, vid: uuid.UUID, version: int, aktion: str | None, antwort: tuple[str, str] | None,
                      werte: dict, jetzt: datetime, akteur: str) -> str:
    """Run the suggested action (if the rules still allow it) and/or send the reply; then close the case."""
    v = await _vorschlag_sperren(s, vid, version)
    if aktion is None and antwort is None:
        raise Abgelehnt("nichts", "Bitte eine Aktion oder die Antwort wählen.", 422)
    k = (await s.execute(select(Klaerfall).where(Klaerfall.id == v.klaerfall_id).with_for_update())).scalar_one()
    o = await s.get(Objekt, v.objekt_id)
    erlaubt = dom.aktion_fuer(v.ergebnis, await _fakten(s, o, werte))
    if aktion is not None and (erlaubt is None or erlaubt.code != aktion or aktion == "objekt_oeffnen"):
        raise Abgelehnt("aktion_veraltet", "Diese Aktion passt nicht mehr zum Stand des Objekts. Bitte im Objekt entscheiden.")
    saetze = []
    if aktion == "termin_bestaetigen":
        if o.installation_status != "gesperrt":
            await installation.buchen(s, o.id, werte, jetzt, akteur, quelle="mail")
        else:
            await aktionen.buchen(s, o.id, werte, jetzt, akteur, quelle="mail")
        saetze.append("Termin bestätigt")
    elif aktion == "vorgang_ablehnen":
        await klaerung.vorgang_ablehnen(s, o.id, f"Laut Antwort vom {k.erstellt_am.astimezone(ZoneInfo(werte['zeitzone'])):%d.%m.%Y}: "
                                        + (v.ergebnis.get("zusammenfassung") or "abgelehnt"), werte, jetzt, akteur, None)
        saetze.append("Vorgang abgelehnt")
    elif aktion == "mail_adresse_aendern":
        await aktionen.mail_adresse_aendern(s, o.id, v.ergebnis["neue_email"], werte, jetzt, akteur)
        saetze.append(f"Neue Adresse {v.ergebnis['neue_email']}")
    elif aktion == "rueckruf":
        await aktionen.rueckruf(s, o.id, werte, jetzt, v.ergebnis.get("telefon"))
        saetze.append("Auf die Anrufliste")
    if antwort is not None:
        e = await s.get(Eingang, v.eingang_id)
        await antwort_einreihen(s, e, o.id, antwort[0], antwort[1], werte, jetzt, akteur, schluessel=f"antwort:{v.id}")
        saetze.append("Antwort im Postausgang")
    await s.refresh(k)
    if k.offen:
        await klaerung.erledigen(s, {k.id: k.version}, "KI-Vorschlag übernommen: " + ", ".join(saetze), werte, jetzt, akteur)
    v.status, v.entschieden_am, v.entschieden_von, v.version = "uebernommen", jetzt, akteur, v.version + 1
    v.entscheidung = {"aktion": aktion, "antwort": bool(antwort), "antwort_geaendert": bool(antwort) and (
        antwort[0].strip() != (v.ergebnis.get("antwort_betreff") or "").strip()
        or antwort[1].strip() != (v.ergebnis.get("antwort_text") or "").strip())}
    await protokolliere(s, jetzt, "ki_uebernommen", akteur, o.id, v.absicht, aktion or "antwort", klaerfall_id=k.id)
    return ", ".join(saetze) + "."


async def verwerfen(s: AsyncSession, vid: uuid.UUID, version: int, richtig: str | None, korrektur: str | None,
                    jetzt: datetime, akteur: str) -> None:
    """The suggestion was wrong. The case stays open; what would have been right is kept to measure the model."""
    v = await _vorschlag_sperren(s, vid, version)
    if richtig is not None and richtig not in dom.ABSICHTEN:
        raise aktionen.Feldfehler({"richtig": "Unbekannte Absicht."})
    v.status, v.entschieden_am, v.entschieden_von, v.version = "verworfen", jetzt, akteur, v.version + 1
    v.entscheidung = {"richtig": richtig, "korrektur": (korrektur or "").strip()[:2000] or None}
    await protokolliere(s, jetzt, "ki_verworfen", akteur, v.objekt_id, v.absicht, richtig, klaerfall_id=v.klaerfall_id)


async def offene_faelle(s: AsyncSession, limit: int) -> list[uuid.UUID]:
    """Cases with a readable reply and no suggestion yet — for the clock, oldest first."""
    schon = select(KiVorschlag.klaerfall_id).where(KiVorschlag.status != "veraltet")
    return list((await s.execute(select(Klaerfall.id).join(Eingang, Eingang.id == Klaerfall.nachricht_id).where(
        Klaerfall.offen.is_(True), Klaerfall.grund.in_(LESBAR), Klaerfall.objekt_id.is_not(None), Eingang.text.is_not(None),
        Klaerfall.id.not_in(schon)).order_by(Klaerfall.erstellt_am).limit(limit))).scalars())


async def auswerten(s: AsyncSession, fall_id: uuid.UUID, modell, werte: dict, jetzt: datetime) -> KiVorschlag:
    """Read (short transaction) → ask the model (no transaction, no lock) → store (short transaction).
    `modell` is a `Sprachmodell`; a `KiNichtVerfuegbar` from it leaves the case exactly as it was."""
    from app.db.session import transaktion

    async with transaktion(s):
        ctx = await kontext(s, fall_id, werte)
    a = await modell.json(system=dom.SYSTEM, nutzer=ctx.nutzer, schema=dom.SCHEMA, aufwand="low")
    async with transaktion(s):
        return await speichern(s, ctx, a, jetzt)


async def ki_tick(sm, modell, werte: dict, jetzt: datetime, limit: int = 10) -> dict:
    """The clock: suggestions for new replies, a few per pass. Off unless the switch is on and a key is set."""
    if modell is None or not werte["ki"]["antwortauswertung"]:
        return {"aus": True}
    from app.ki.modell import KiNichtVerfuegbar

    async with sm() as s:
        ids = await offene_faelle(s, limit)
    fertig, fehler = 0, 0
    for fid in ids:
        async with sm() as s:
            try:
                await auswerten(s, fid, modell, werte, jetzt)
                fertig += 1
            except (KiNichtVerfuegbar, Abgelehnt):
                fehler += 1
    return {"ausgewertet": fertig, "fehler": fehler}
