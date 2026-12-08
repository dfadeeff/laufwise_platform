"""Locks and pauses: which objects get no mail and why, lifting locks (one or a group), paused proposals,
and the contact block list.

Fixes against Cockpit (docs/paritaet/04 „Korrekturliste“ §2, §6; 05 rules):
- the block list really locks: Cockpit put a housing company on it and locked 0 objects,
  because its match never reached the imported contacts. Here an entry matches name, company, e-mail
  or a whole @domain, and the preview names how many objects it will lock before anything happens;
- no 500-object cut: the list pages and searches;
- lifting a group shows its consequences first and carries a `stand`: a changed group is refused;
- a paused proposal never expires by itself; the office frees its time or the lock goes.
"""
from __future__ import annotations

import hashlib
import uuid
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Abwesenheit, Buchung, Buchungslink, Feiertag, Kontakt, KontaktSperrliste, Objekt, Projekt, Ressource
from app.vorgang import aktionen
from app.vorgang.aktionen import Feldfehler
from app.vorgang.basis import Abgelehnt, einstellungen, protokolliere, sperre_objekt

SPERRGRUND = {
    "bereits_bearbeitet": "Laut Liste schon bearbeitet",
    "investorenbestand": "Investorenbestand",
    "kein_ausbau": "Kein Ausbau geplant",
    "kickoff_ausstehend": "Baukickoff ausstehend",
    "storniert": "Storniert",
    "unbekannt": "Unklare Freigabe",
    "nur_objektbetreuer": "Nur über den Objektbetreuer",
    "nur_ueber_cm": "Nur über das Construction Management",
    "von_hand": "Von Hand gestoppt",
    "sperrliste": "Kontakt auf der Sperrliste",
}
QUELLE = {"liste": "aus der Liste", "abgleich": "beim Listenabgleich", "hand": "von Hand", "sperrliste": "Sperrliste"}


def grund_text(code: str | None) -> str:
    return SPERRGRUND.get(code or "", (code or "").replace("_", " ").capitalize())


def _stand(*teile) -> str:
    return hashlib.sha256("|".join(map(str, teile)).encode()).hexdigest()[:16]


def _adresse(o: Objekt) -> str:
    return f"{o.strasse}, {o.plz} {o.ort}"


# ------------------------------------------------------------- gesperrte Objekte ---

def _filter(q, projekt_ids: list[uuid.UUID] | None, sperre: str | None, quelle: str | None):
    q = q.where(Objekt.sperre.is_not(None))
    if projekt_ids is not None:
        q = q.where(Objekt.projekt_id.in_(projekt_ids))
    if sperre:
        q = q.where(Objekt.sperre == sperre)
    if quelle:
        q = q.where(Objekt.sperre_quelle == quelle)
    return q


async def uebersicht(s: AsyncSession, jetzt: datetime, *, projekt_ids: list[uuid.UUID] | None = None, sperre: str | None = None,
                     quelle: str | None = None, suche: str | None = None, offset: int = 0, limit: int = 100) -> dict:
    gruppen = [{"projekt_id": pid, "projekt": name, "sperre": sp, "sperre_text": grund_text(sp), "quelle": qu,
                "quelle_text": QUELLE.get(qu or "", qu), "objekte": n}
               for pid, name, sp, qu, n in (await s.execute(_filter(
                   select(Objekt.projekt_id, Projekt.name, Objekt.sperre, Objekt.sperre_quelle, func.count())
                   .join(Projekt, Projekt.id == Objekt.projekt_id), projekt_ids, None, None)
                   .group_by(Objekt.projekt_id, Projekt.name, Objekt.sperre, Objekt.sperre_quelle)
                   .order_by(Projekt.name, func.count().desc()))).all()]
    zaehler: dict[str, int] = {}
    for g in gruppen:
        zaehler[g["sperre"]] = zaehler.get(g["sperre"], 0) + g["objekte"]

    q = _filter(select(Objekt, Projekt.name, Kontakt.name, Kontakt.firma, Kontakt.email)
                .join(Projekt, Projekt.id == Objekt.projekt_id)
                .outerjoin(Kontakt, (Kontakt.objekt_id == Objekt.id) & (Kontakt.rolle == "haupt")), projekt_ids, sperre, quelle)
    if suche and suche.strip():
        t = f"%{suche.strip()}%"
        q = q.where(or_(Objekt.strasse.ilike(t), Objekt.ort.ilike(t), Objekt.plz.ilike(t), Objekt.sperre_text.ilike(t),
                        Kontakt.name.ilike(t), Kontakt.firma.ilike(t), Kontakt.email.ilike(t), Objekt.extern_id.ilike(t)))
    gesamt = (await s.execute(select(func.count()).select_from(q.subquery()))).scalar_one()
    rows = (await s.execute(q.order_by(Projekt.name, Objekt.strasse, Objekt.id).offset(offset).limit(limit))).all()
    objekte = [{"id": o.id, "version": o.version, "adresse": _adresse(o), "we": o.we, "projekt": pname, "blatt": o.quelle_blatt,
                "sperre": o.sperre, "sperre_text": grund_text(o.sperre), "grund": o.sperre_text, "quelle": o.sperre_quelle,
                "kontakt": kname or firma or email}
               for o, pname, kname, firma, email in rows]
    return {"gesamt_gesperrt": sum(zaehler.values()), "zaehler": zaehler, "gruppen": gruppen,
            "objekte": objekte, "objekte_gesamt": gesamt}


async def _auswahl_ids(s: AsyncSession, objekt_id: uuid.UUID | None, projekt_id: uuid.UUID | None, sperre: str | None,
                       quelle: str | None) -> list[tuple[uuid.UUID, int]]:
    if objekt_id:
        q = select(Objekt.id, Objekt.version).where(Objekt.id == objekt_id, Objekt.sperre.is_not(None))
    else:
        if not projekt_id or not sperre:
            raise Feldfehler({"auswahl": "Bitte ein Objekt oder eine Gruppe (Projekt und Grund) wählen."})
        q = _filter(select(Objekt.id, Objekt.version), [projekt_id], sperre, quelle)
    return sorted((await s.execute(q)).all())


async def _offene_buchungen(s: AsyncSession, ids: list[uuid.UUID], jetzt: datetime) -> tuple[int, int]:
    if not ids:
        return 0, 0
    rows = dict((await s.execute(select(Buchung.status, func.count()).where(
        Buchung.objekt_id.in_(ids), Buchung.beginnt > jetzt, Buchung.status.in_(("vorgeschlagen", "bestaetigt")))
        .group_by(Buchung.status))).all())
    return rows.get("vorgeschlagen", 0), rows.get("bestaetigt", 0)


HINDERNIS = {
    "zu_kurzfristig": "der Termin ist vorbei oder zu nah",
    "ressource_inaktiv": "Erkunder bzw. Trupp ist nicht mehr aktiv",
    "feiertag": "der Tag ist jetzt ein Feiertag",
    "abwesend": "Erkunder bzw. Trupp ist an dem Tag abwesend",
    "ausser_dienst": "die Zeit liegt nicht mehr in der Arbeitszeit",
    "belegt": "die Zeit ist inzwischen anders belegt",
    "link_abgelaufen": "der Link ist abgelaufen",
}


async def hindernis(s: AsyncSession, b: Buchung, jetzt: datetime, tz: ZoneInfo) -> str | None:
    """Can this proposal stand again as it is? The world moved on while it was paused or released."""
    from app.vorgang.team import _im_dienst

    if b.beginnt <= jetzt + timedelta(hours=2):
        return "zu_kurzfristig"
    r = await s.get(Ressource, b.ressource_id)
    if r is None or not r.aktiv:
        return "ressource_inaktiv"
    tag = b.beginnt.astimezone(tz).date()
    if await s.get(Feiertag, tag):
        return "feiertag"
    if (await s.execute(select(Abwesenheit.id).where(Abwesenheit.ressource_id == r.id, Abwesenheit.von <= tag,
                                                     Abwesenheit.bis >= tag).limit(1))).first():
        return "abwesend"
    if not _im_dienst(b, r.art, r.arbeitstage, r.beginn_minute, r.stunden_je_tag, r.zeitplan, tz):
        return "ausser_dienst"
    if (await s.execute(select(Buchung.id).where(Buchung.ressource_id == r.id, Buchung.id != b.id,
                                                 Buchung.status.in_(("vorgeschlagen", "bestaetigt", "konflikt")),
                                                 Buchung.beginnt < b.endet, Buchung.endet > b.beginnt).limit(1))).first():
        return "belegt"
    if not (await s.execute(select(Buchungslink.id).where(Buchungslink.objekt_id == b.objekt_id, Buchungslink.art == b.art,
                                                          Buchungslink.entwertet_am.is_(None), Buchungslink.gueltig_bis > jetzt).limit(1))).first():
        return "link_abgelaufen"
    return None


async def _pausierte_mit_hindernis(s: AsyncSession, ids: list[uuid.UUID], jetzt: datetime, tz: ZoneInfo) -> list[tuple[Buchung, str]]:
    if not ids:
        return []
    out = []
    for b in (await s.execute(select(Buchung).where(Buchung.objekt_id.in_(ids), Buchung.status == "vorgeschlagen"))).scalars():
        h = await hindernis(s, b, jetzt, tz)
        if h:
            out.append((b, h))
    return out


async def aufheben_folgen(s: AsyncSession, jetzt: datetime, *, objekt_id: uuid.UUID | None = None, projekt_id: uuid.UUID | None = None,
                          sperre: str | None = None, quelle: str | None = None) -> dict:
    auswahl = await _auswahl_ids(s, objekt_id, projekt_id, sperre, quelle)
    ids = [i for i, _ in auswahl]
    if not ids:
        raise Abgelehnt("nicht_gesperrt", "In dieser Auswahl ist kein Objekt (mehr) gesperrt.")
    vorschlaege, termine = await _offene_buchungen(s, ids, jetzt)
    ungueltig = await _pausierte_mit_hindernis(s, ids, jetzt, ZoneInfo((await einstellungen(s))["zeitzone"]))
    quellen = dict((await s.execute(select(Objekt.sperre_quelle, func.count()).where(Objekt.id.in_(ids))
                                    .group_by(Objekt.sperre_quelle))).all())
    adresse = None
    if objekt_id:
        adresse = _adresse(await s.get(Objekt, objekt_id))
    return {"objekte": len(ids), "adresse": adresse, "vorschlaege": vorschlaege, "termine": termine,
            "aus_liste": quellen.get("liste", 0) + quellen.get("abgleich", 0), "von_hand": quellen.get("hand", 0),
            "sperrliste": quellen.get("sperrliste", 0), "vorschlaege_ungueltig": len(ungueltig),
            "ungueltig_gruende": {HINDERNIS[h]: n for h, n in Counter(h for _, h in ungueltig).items()},
            "stand": _stand(auswahl, vorschlaege, termine, len(ungueltig))}


async def aufheben(s: AsyncSession, werte: dict, jetzt: datetime, akteur: str, stand: str, *, objekt_id: uuid.UUID | None = None,
                   projekt_id: uuid.UUID | None = None, sperre: str | None = None, quelle: str | None = None) -> int:
    f = await aufheben_folgen(s, jetzt, objekt_id=objekt_id, projekt_id=projekt_id, sperre=sperre, quelle=quelle)
    if f["stand"] != stand:
        raise Abgelehnt("folgen_geaendert", "Die Auswahl hat sich seit der Rückfrage geändert. Bitte die Folgen noch einmal ansehen.")
    if f["sperrliste"]:
        raise Abgelehnt("sperrliste", "Diese Sperre kommt von der Kontakt-Sperrliste. Nehmen Sie den Kontakt dort von der Liste.")
    ids = [i for i, _ in await _auswahl_ids(s, objekt_id, projekt_id, sperre, quelle)]
    await _ungueltige_stornieren(s, ids, werte, jetzt, akteur)
    for oid in ids:
        await aktionen.entsperren(s, oid, werte, jetzt, akteur)
    if len(ids) > 1:
        await protokolliere(s, jetzt, "kontakt_sperren_aufgehoben", akteur, None, vorher=sperre, nachher="frei",
                            anzahl=len(ids), projekt_id=projekt_id, quelle=quelle)
    return len(ids)


async def _ungueltige_stornieren(s: AsyncSession, ids: list[uuid.UUID], werte: dict, jetzt: datetime, akteur: str) -> None:
    """Before a lock falls: a paused proposal that can no longer stand is cancelled, its link retired, and a person
    books a new time (Klärfall) — it must not come back to life on a holiday or an occupied slot."""
    tz = ZoneInfo(werte["zeitzone"])
    for b, h in await _pausierte_mit_hindernis(s, ids, jetzt, tz):
        b.status, b.abgesagt_grund, b.version = "abgesagt", "nach_sperre_ungueltig", b.version + 1
        await s.execute(update(Buchungslink).where(Buchungslink.objekt_id == b.objekt_id, Buchungslink.art == b.art,
                                                   Buchungslink.entwertet_am.is_(None)).values(entwertet_am=jetzt))
        await aktionen.klaerfall(s, b.objekt_id, "vorschlag_nicht_fortsetzbar",
                                 f"Der Vorschlag am {b.beginnt.astimezone(tz):%d.%m.%Y %H:%M} kann nach der Sperre nicht wieder gelten: "
                                 f"{HINDERNIS[h]}. Bitte einen neuen Termin vereinbaren.", jetzt, buchung_id=str(b.id))
        await protokolliere(s, jetzt, "vorschlag_nach_sperre_storniert", akteur, b.objekt_id, "vorgeschlagen", "abgesagt",
                            buchung_id=b.id, grund=HINDERNIS[h])


# ------------------------------------------------------------ pausierte Vorschläge ---

async def pausiert(s: AsyncSession, jetzt: datetime, projekt_ids: list[uuid.UUID] | None = None) -> dict:
    q = (select(Buchung, Objekt).join(Objekt, Objekt.id == Buchung.objekt_id)
         .where(Objekt.sperre.is_not(None), Buchung.beginnt > jetzt, Buchung.status.in_(("vorgeschlagen", "bestaetigt"))))
    if projekt_ids is not None:
        q = q.where(Objekt.projekt_id.in_(projekt_ids))
    items = [{"buchung_id": b.id, "version": b.version, "objekt_id": o.id, "adresse": _adresse(o), "beginnt": b.beginnt,
              "status": b.status, "sperre_text": grund_text(o.sperre), "grund": o.sperre_text}
             for b, o in (await s.execute(q.order_by(Buchung.beginnt))).all()]
    vorschlaege = [x for x in items if x["status"] == "vorgeschlagen"]
    return {"vorschlaege": vorschlaege, "termine": [x for x in items if x["status"] == "bestaetigt"],
            "stand": _stand(sorted((str(x["buchung_id"]), x["version"]) for x in vorschlaege))}


async def freigeben(s: AsyncSession, werte: dict, jetzt: datetime, akteur: str, *, buchung_id: uuid.UUID | None = None,
                    alle_stand: str | None = None, projekt_ids: list[uuid.UUID] | None = None) -> int:
    """Cancel paused proposals so their time is free again. No mail goes out (the owner's link already says
    „zurzeit nicht buchbar“; after this it says the proposal is gone)."""
    if buchung_id:
        ziel = [buchung_id]
    else:
        p = await pausiert(s, jetzt, projekt_ids)
        if p["stand"] != alle_stand:
            raise Abgelehnt("folgen_geaendert", "Die pausierten Vorschläge haben sich geändert. Bitte die Liste neu ansehen.")
        ziel = [x["buchung_id"] for x in p["vorschlaege"]]
    n = 0
    for bid in ziel:
        b = await s.get(Buchung, bid, with_for_update=True, populate_existing=True)
        if b is None:
            raise Abgelehnt("nicht_gefunden", "Diesen Vorschlag gibt es nicht.", 404)
        o = await sperre_objekt(s, b.objekt_id)
        if b.status != "vorgeschlagen" or not o.sperre:
            if buchung_id:
                raise Abgelehnt("nicht_pausiert", "Dieser Vorschlag ist nicht (mehr) pausiert.")
            continue
        b.status, b.abgesagt_grund, b.version = "abgesagt", "sperre_freigegeben", b.version + 1
        await protokolliere(s, jetzt, "pausierter_vorschlag_freigegeben", akteur, o.id, vorher="vorgeschlagen", nachher="abgesagt",
                            buchung_id=b.id, termin=b.beginnt.isoformat())
        await aktionen._lage(s, o, werte, jetzt, akteur)
        n += 1
    return n


# ------------------------------------------- freigegebene Vorschläge zurückholen ---

async def zurueckholbar(s: AsyncSession, jetzt: datetime, projekt_ids: list[uuid.UUID] | None = None,
                        tz: ZoneInfo | None = None) -> dict:
    """Proposals whose time was released because of a lock that no longer stands. Those that can stand again come
    back; the rest stay cancelled, with the reason."""
    tz = tz or ZoneInfo((await einstellungen(s))["zeitzone"])
    q = (select(Buchung, Objekt).join(Objekt, Objekt.id == Buchung.objekt_id)
         .where(Buchung.status == "abgesagt", Buchung.abgesagt_grund == "sperre_freigegeben", Buchung.beginnt > jetzt,
                Objekt.sperre.is_(None)))
    if projekt_ids is not None:
        q = q.where(Objekt.projekt_id.in_(projekt_ids))
    gut, bleiben = [], Counter()
    for b, o in (await s.execute(q.order_by(Buchung.beginnt))).all():
        lebt = (await s.execute(select(Buchung.id).where(Buchung.objekt_id == o.id, Buchung.art == b.art, Buchung.id != b.id,
                                                         Buchung.status.in_(("vorgeschlagen", "bestaetigt", "konflikt"))).limit(1))).first()
        h = "neuer_termin" if lebt else await hindernis(s, b, jetzt, tz)
        if h:
            bleiben[HINDERNIS.get(h, "das Objekt hat inzwischen einen anderen Termin")] += 1
        else:
            gut.append({"buchung_id": b.id, "version": b.version, "objekt_id": o.id, "adresse": _adresse(o), "beginnt": b.beginnt})
    return {"vorschlaege": gut, "bleiben": dict(bleiben), "stand": _stand(sorted((str(x["buchung_id"]), x["version"]) for x in gut))}


async def zurueckholen(s: AsyncSession, werte: dict, jetzt: datetime, akteur: str, stand: str,
                       projekt_ids: list[uuid.UUID] | None = None) -> dict:
    """They count again with their time and link. No mail goes out and their reminders stay ended."""
    z = await zurueckholbar(s, jetzt, projekt_ids, ZoneInfo(werte["zeitzone"]))
    if z["stand"] != stand:
        raise Abgelehnt("folgen_geaendert", "Die Liste hat sich geändert. Bitte neu ansehen.")
    for x in z["vorschlaege"]:
        o = await sperre_objekt(s, x["objekt_id"])
        b = await s.get(Buchung, x["buchung_id"], with_for_update=True, populate_existing=True)
        b.status, b.abgesagt_grund, b.version = "vorgeschlagen", None, b.version + 1
        feld = "installation_status" if b.art == "installation" else "erkundung_status"
        if getattr(o, feld) == "offen":
            setattr(o, feld, "in_terminierung")
        await protokolliere(s, jetzt, "vorschlag_zurueckgeholt", akteur, o.id, "abgesagt", "vorgeschlagen", buchung_id=b.id,
                            termin=b.beginnt.isoformat())
        await aktionen._lage(s, o, werte, jetzt, akteur)
    return {"zurueckgeholt": len(z["vorschlaege"]), "bleiben": z["bleiben"]}


# ------------------------------------------------------------------ Sperrliste ---

def eintrag_pruefen(eintrag: str) -> tuple[str, str]:
    e = " ".join((eintrag or "").split())
    if len(e) < 3:
        raise Feldfehler({"eintrag": "Bitte einen Namen, eine Firma, eine Mail-Adresse oder @domain eingeben (mindestens 3 Zeichen)."})
    if len(e) > 320:
        raise Feldfehler({"eintrag": "Höchstens 320 Zeichen."})
    if e.startswith("@"):
        if " " in e or "." not in e:
            raise Feldfehler({"eintrag": "Eine Domain sieht so aus: @beispiel.de"})
        return e.lower(), "domain"
    if "@" in e:
        if " " in e or "." not in e.split("@")[-1]:
            raise Feldfehler({"eintrag": "Das ist keine gültige Mail-Adresse."})
        return e.lower(), "email"
    return e, "name"


def _passt(eintrag: str, art: str):
    if art == "domain":
        return func.lower(Kontakt.email).like(f"%{eintrag}")
    if art == "email":
        return func.lower(Kontakt.email) == eintrag
    norm = " ".join(eintrag.lower().split())
    rein = lambda spalte: func.lower(func.btrim(func.regexp_replace(spalte, r"\s+", " ", "g")))  # noqa: E731
    return or_(rein(Kontakt.name) == norm, rein(Kontakt.firma) == norm)


async def _treffer(s: AsyncSession, eintrag: str, art: str, nur: list[uuid.UUID] | None = None) -> list[Objekt]:
    q = select(Objekt).where(Objekt.id.in_(select(Kontakt.objekt_id).where(_passt(eintrag, art))))
    if nur is not None:
        q = q.where(Objekt.id.in_(nur))
    return list((await s.execute(q.order_by(Objekt.strasse))).scalars())


async def sperrliste(s: AsyncSession) -> list[dict]:
    eintraege = (await s.execute(select(KontaktSperrliste).order_by(KontaktSperrliste.eintrag))).scalars().all()
    gesperrt = dict((await s.execute(select(Objekt.sperre_text, func.count()).where(Objekt.sperre_quelle == "sperrliste")
                                     .group_by(Objekt.sperre_text))).all())
    out = []
    for e in eintraege:
        treffer = len(await _treffer(s, e.eintrag, e.art))
        out.append({"id": e.id, "eintrag": e.eintrag, "art": e.art, "notiz": e.notiz, "angelegt_am": e.angelegt_am,
                    "angelegt_von": e.angelegt_von, "treffer": treffer, "durch_liste_gesperrt": gesperrt.get(e.eintrag, 0)})
    return out


async def sperrliste_folgen(s: AsyncSession, eintrag: str, jetzt: datetime) -> dict:
    e, art = eintrag_pruefen(eintrag)
    if (await s.execute(select(KontaktSperrliste.id).where(func.lower(KontaktSperrliste.eintrag) == e.lower()))).first():
        raise Feldfehler({"eintrag": "Dieser Kontakt steht schon auf der Sperrliste."})
    treffer = await _treffer(s, e, art)
    neu = [o for o in treffer if not o.sperre]
    vorschlaege, termine = await _offene_buchungen(s, [o.id for o in neu], jetzt)
    return {"eintrag": e, "art": art, "treffer": len(treffer), "neu_gesperrt": len(neu), "schon_gesperrt": len(treffer) - len(neu),
            "vorschlaege": vorschlaege, "termine": termine, "beispiele": [_adresse(o) for o in neu[:5]],
            "stand": _stand(e, sorted((str(o.id), o.version) for o in neu))}


async def anwenden(s: AsyncSession, werte: dict, jetzt: datetime, akteur: str, nur: list[uuid.UUID] | None = None) -> int:
    """Lock every free object a block-list entry matches. The import (block C4) calls this for its new rows."""
    n = 0
    for e in (await s.execute(select(KontaktSperrliste))).scalars():
        for o in await _treffer(s, e.eintrag, e.art, nur):
            if not o.sperre:
                await aktionen.sperren(s, o.id, e.eintrag, werte, jetzt, akteur, sperre="sperrliste", quelle="sperrliste")
                n += 1
    return n


async def sperrliste_setzen(s: AsyncSession, eintrag: str, notiz: str | None, stand: str, werte: dict, jetzt: datetime,
                            akteur: str) -> dict:
    f = await sperrliste_folgen(s, eintrag, jetzt)
    if f["stand"] != stand:
        raise Abgelehnt("folgen_geaendert", "Seit der Rückfrage hat sich etwas geändert. Bitte die Folgen noch einmal ansehen.")
    e = KontaktSperrliste(id=uuid.uuid4(), eintrag=f["eintrag"], art=f["art"], notiz=(notiz or "").strip() or None,
                          angelegt_am=jetzt, angelegt_von=akteur)
    s.add(e)
    await s.flush()
    n = 0
    for o in await _treffer(s, e.eintrag, e.art):
        if not o.sperre:
            await aktionen.sperren(s, o.id, e.eintrag, werte, jetzt, akteur, sperre="sperrliste", quelle="sperrliste")
            n += 1
    await protokolliere(s, jetzt, "sperrlistenkontakt_gesetzt", akteur, None, vorher=None, nachher=e.eintrag, eintrag_art=e.art,
                        anzahl=n, satz=f"Kontakt für alle Projekte und künftigen Importe gesperrt. {n} Objekte neu gesperrt.")
    return {"eintrag": e.eintrag, "neu_gesperrt": n}


async def sperrliste_entfernen_folgen(s: AsyncSession, eintrag_id: uuid.UUID, jetzt: datetime) -> dict:
    e = await s.get(KontaktSperrliste, eintrag_id)
    if e is None:
        raise Abgelehnt("nicht_gefunden", "Dieser Eintrag steht nicht (mehr) auf der Sperrliste.", 404)
    ids = sorted((await s.execute(select(Objekt.id, Objekt.version).where(
        Objekt.sperre_quelle == "sperrliste", Objekt.sperre_text == e.eintrag))).all())
    vorschlaege, termine = await _offene_buchungen(s, [i for i, _ in ids], jetzt)
    return {"eintrag": e.eintrag, "frei": len(ids), "vorschlaege": vorschlaege, "termine": termine,
            "stand": _stand(e.id, ids, vorschlaege)}


async def sperrliste_entfernen(s: AsyncSession, eintrag_id: uuid.UUID, stand: str, werte: dict, jetzt: datetime, akteur: str) -> int:
    f = await sperrliste_entfernen_folgen(s, eintrag_id, jetzt)
    if f["stand"] != stand:
        raise Abgelehnt("folgen_geaendert", "Seit der Rückfrage hat sich etwas geändert. Bitte die Folgen noch einmal ansehen.")
    e = await s.get(KontaktSperrliste, eintrag_id, with_for_update=True)
    ids = list((await s.execute(select(Objekt.id).where(Objekt.sperre_quelle == "sperrliste", Objekt.sperre_text == e.eintrag))).scalars())
    await _ungueltige_stornieren(s, ids, werte, jetzt, akteur)
    for oid in ids:
        await aktionen.entsperren(s, oid, werte, jetzt, akteur)
    await s.delete(e)
    await protokolliere(s, jetzt, "sperrlistenkontakt_entfernt", akteur, None, vorher=e.eintrag, nachher=None, anzahl=len(ids))
    return len(ids)

