"""The assistant's tools. Reading tools read; proposing tools only *create a card* that a person approves.

A tool never writes domain state. The proposing tools check the preconditions now (so the assistant can tell
the operator at once that an object is already locked), and remember the object version they saw: on approval
the governed action runs with that version and refuses if anything changed in between.

Data sent to the model is kept to what the office needs to talk about the objects: addresses, numbers, states,
contact names. Mail addresses and phone numbers are not handed out — the model says "has a phone number", the
object card shows it.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import repo
from app.db.models import AssistentFreigabe, Kontakt, Objekt, Projekt
from app.domain.lage import LAGE_TEXT
from app.domain.status import LABEL, Status
from app.vorgang import aktionen, klaerung, projekte, sperren
from app.vorgang.basis import Abgelehnt, referenz

GILT_STUNDEN = 24
MAX_ZEICHEN = 20000


class WerkzeugFehler(Exception):
    """Goes back to the model as an error result; it then tells the operator in its own words."""


def _nullbar(t: str, **mehr) -> dict:
    return {"type": [t, "null"], **mehr}


def _werkzeug(name: str, beschreibung: str, eigenschaften: dict) -> dict:
    return {"name": name, "description": beschreibung, "strict": True, "input_schema": {
        "type": "object", "properties": eigenschaften, "required": list(eigenschaften), "additionalProperties": False}}


STATUS = [x.value for x in Status]
OBJEKT_ID = {"type": "string", "description": "Die id aus einem Ergebnis von objekte_suchen oder objekt_details."}

WERKZEUGE: list[dict] = [
    _werkzeug("objekte_suchen", "Sucht Objekte nach Adresse, PLZ, Ort, OXG-ID oder Kontaktname, optional nach Projekt und Status. "
              "Liefert höchstens `limit` Treffer und die Gesamtzahl.", {
                  "text": _nullbar("string"), "projekt": _nullbar("string", description="Teil des Projektnamens, z. B. Krefeld"),
                  "status": _nullbar("string", enum=STATUS + [None]), "limit": {"type": "integer", "description": "1 bis 25"}}),
    _werkzeug("objekt_details", "Alles zu einem Objekt: Stand, Termine, offene Klärfälle, letzte Mails, Erkundungsergebnis, Sperre.",
              {"objekt_id": OBJEKT_ID}),
    _werkzeug("stand_heute", "Was heute ansteht: offene Klärfälle, Anrufe, Erkundungen heute/morgen, fehlende Ergebnisse, Hinweise.", {}),
    _werkzeug("klaerfaelle", "Offene Klärfälle, die am längsten wartenden zuerst. Optional nur ein Grund (Code).", {
        "grund": _nullbar("string"), "limit": {"type": "integer", "description": "1 bis 25"}}),
    _werkzeug("termine", "Termine (Erkundung oder Installation) in einem Zeitraum, höchstens 62 Tage.", {
        "von": {"type": "string", "format": "date"}, "bis": {"type": "string", "format": "date"},
        "art": _nullbar("string", enum=["erkundung", "installation", None])}),
    _werkzeug("projekte", "Alle Projekte mit Zahlen: Objekte, WE, erkundet, offene Klärfälle, Erkunder.", {}),
    _werkzeug("objekt_sperren", "SCHLÄGT VOR, ein Objekt zu sperren (keine Mails mehr). Erzeugt nur eine Karte zur Freigabe.", {
        "objekt_id": OBJEKT_ID, "grund": {"type": "string"}}),
    _werkzeug("vorgang_ablehnen", "SCHLÄGT VOR, den Vorgang eines Objekts abzulehnen (Eigentümer will nicht). Nur eine Karte zur Freigabe.", {
        "objekt_id": OBJEKT_ID, "grund": {"type": "string"}}),
    _werkzeug("mail_adresse_aendern", "SCHLÄGT VOR, die Mail-Adresse des Hauptkontakts zu ändern. Nur eine Karte zur Freigabe.", {
        "objekt_id": OBJEKT_ID, "adresse": {"type": "string"}}),
    _werkzeug("kontakt_sperrliste", "SCHLÄGT VOR, einen Kontakt (Name, Firma, Mail-Adresse oder @domain) für alle Projekte und künftige "
              "Importe zu sperren. Nur eine Karte zur Freigabe; die Karte nennt, wie viele Objekte betroffen sind.", {
                  "eintrag": {"type": "string"}, "notiz": _nullbar("string")}),
    _werkzeug("regel_merken", "SCHLÄGT VOR, eine Arbeitsregel zu merken (gilt nach Freigabe als Hinweis für künftige Gespräche). "
              "Nur wenn der Mitarbeiter ausdrücklich sagt, dass du dir etwas merken sollst.", {
                  "text": {"type": "string"}, "projekt": _nullbar("string")}),
]
LESEN = {"objekte_suchen", "objekt_details", "stand_heute", "klaerfaelle", "termine", "projekte"}
VORSCHLAGEN = {w["name"] for w in WERKZEUGE} - LESEN


def _adresse(o: Objekt) -> str:
    return f"{o.strasse}, {o.plz} {o.ort}"


def _status(o: Objekt) -> str:
    return LABEL.get(Status(o.status), o.status) if o.status in STATUS else o.status


async def _projekt(s: AsyncSession, name: str | None) -> uuid.UUID | None:
    if not name:
        return None
    treffer = (await s.execute(select(Projekt.id, Projekt.name).where(Projekt.name.ilike(f"%{name.strip()}%")))).all()
    if not treffer:
        raise WerkzeugFehler(f"Kein Projekt passt zu „{name}“.")
    if len(treffer) > 1:
        raise WerkzeugFehler("Mehrere Projekte passen: " + ", ".join(n for _, n in treffer[:8]) + ". Bitte genauer.")
    return treffer[0][0]


def _limit(n: int) -> int:
    return max(1, min(25, int(n or 10)))


class Kontext:
    """What one run of the assistant knows: settings, clock, and the objects it has been shown."""

    def __init__(self, werte: dict, jetzt: datetime, bekannte: set[str], worker_an: bool):
        self.werte, self.jetzt, self.bekannte, self.worker_an = werte, jetzt, bekannte, worker_an
        self.tz = ZoneInfo(werte["zeitzone"])
        self.freigaben: list[uuid.UUID] = []

    def zeige(self, oid: uuid.UUID) -> str:
        self.bekannte.add(str(oid))
        return str(oid)


async def lesen(s: AsyncSession, name: str, e: dict, k: Kontext) -> dict:
    if name == "objekte_suchen":
        pid = await _projekt(s, e.get("projekt"))
        rows, total = await repo.objekte_suchen(s, text=(e.get("text") or None), projekt_id=pid,
                                                status=[e["status"]] if e.get("status") else None, limit=_limit(e.get("limit")), offset=0)
        return {"gesamt": total, "treffer": [{"id": k.zeige(o.id), "adresse": _adresse(o), "we": o.we, "status": _status(o),
                                             "lage": LAGE_TEXT.get(o.lage, o.lage), "kontakt": n} for o, n in rows]}
    if name == "objekt_details":
        oid = _objekt_id(e["objekt_id"], k)
        d = await repo.objekt_detail(s, oid)
        if d is None:
            raise WerkzeugFehler("Dieses Objekt gibt es nicht.")
        o, projekt, buchungen, erkundungen, _, faelle, mails = d
        haupt = next((x for x in o.kontakte if x.rolle == "haupt"), None)
        return {
            "id": k.zeige(o.id), "referenz": referenz(o.id), "adresse": _adresse(o), "we": o.we, "projekt": projekt.name,
            "status": _status(o), "lage": LAGE_TEXT.get(o.lage, o.lage), "erkundung": o.erkundung_status,
            "installation": o.installation_status, "vorgang": o.vorgang_status,
            "sperre": {"art": o.sperre, "grund": o.sperre_text} if o.sperre else None,
            "kontakt": {"name": (haupt.name or haupt.firma) if haupt else None, "hat_mail": bool(haupt and haupt.email),
                        "hat_telefon": bool(haupt and haupt.telefon)},
            "termine": [{"art": b.art, "status": b.status, "beginnt": b.beginnt.astimezone(k.tz).isoformat(timespec="minutes"),
                         "endet": b.endet.astimezone(k.tz).isoformat(timespec="minutes"), "wer": r} for b, r in buchungen[:8]],
            "erkundung_ergebnis": ({"leitungsweg": erkundungen[0].leitungsweg, "we_bestaetigt": erkundungen[0].we_bestaetigt,
                                    "aufwand_stunden": erkundungen[0].aufwand_stunden} if erkundungen else None),
            "offene_klaerfaelle": [{"grund": klaerung.grund_text(f.grund), "seit": f.erstellt_am.astimezone(k.tz).date().isoformat()}
                                   for f in faelle if f.offen],
            "letzte_mails": [{"art": m.art, "status": m.status, "am": m.erstellt_am.astimezone(k.tz).date().isoformat()} for m in mails[:6]],
        }
    if name == "stand_heute":
        h = await klaerung.heute(s, k.werte, k.jetzt, None, k.worker_an)
        return {x: h[x] for x in ("datum", "klaerfaelle_offen", "antworten_gesamt", "anrufe_gesamt", "anrufe_ohne_telefon",
                                  "erkundungen_heute", "erkundungen_morgen", "ergebnisse_fehlen", "unzugeordnet",
                                  "postausgang_wartet", "zusagen_woche")} | {
            "hinweise": [f["satz"] for f in h["fehlt"]],
            "erkundungen_heute": [{"objekt_id": k.zeige(x["objekt_id"]), "adresse": x["adresse"], "we": x["we"], "erkunder": x["erkunder"],
                                   "beginnt": x["beginnt"].astimezone(k.tz).strftime("%H:%M"), "ergebnis_da": bool(x["ergebnis"])}
                                  for x in h["erkundungen_heute"]]}
    if name == "klaerfaelle":
        faelle = await klaerung.faelle(s, k.jetzt, grund=e.get("grund") or None)
        return {"gesamt": len(faelle), "faelle": [{"objekt_id": k.zeige(f.objekt_id) if f.objekt_id else None, "adresse": f.adresse,
                                                   "grund": f.grund_text, "wartet_stunden": f.wartet_stunden, "ueberfaellig": f.ueberfaellig}
                                                  for f in faelle[:_limit(e.get("limit"))]]}
    if name == "termine":
        try:
            von, bis = date.fromisoformat(e["von"]), date.fromisoformat(e["bis"])
        except ValueError:
            raise WerkzeugFehler("Datum bitte als JJJJ-MM-TT.") from None
        if bis < von or (bis - von).days > 62:
            raise WerkzeugFehler("Zeitraum: von ≤ bis, höchstens 62 Tage.")
        a = datetime.combine(von, datetime.min.time(), k.tz)
        rows = await repo.buchungen_im_zeitraum(s, a, a + timedelta(days=(bis - von).days + 1), e.get("art"))
        live = [(b, o, r) for b, o, r in rows if b.status in ("vorgeschlagen", "bestaetigt", "erledigt")]
        return {"gesamt": len(live), "termine": [{"objekt_id": k.zeige(o.id), "adresse": _adresse(o), "art": b.art, "status": b.status,
                                                  "beginnt": b.beginnt.astimezone(k.tz).isoformat(timespec="minutes"), "wer": r}
                                                 for b, o, r in live[:60]]}
    if name == "projekte":
        return {"projekte": [{"name": p["name"], "gebiet": p["gebiet"], "status": p["status_text"], "objekte": p["objekte"], "we": p["we"],
                              "erkundet": (p.get("erkundung") or {}).get("erkundet", 0), "warten_auf_termin": p.get("warten_auf_termin"),
                              "klaerfaelle": p.get("klaerfaelle_offen"), "erkunder": p["erkunder"]}
                             for p in await projekte.uebersicht(s, k.jetzt)]}
    raise WerkzeugFehler(f"Unbekanntes Werkzeug {name}.")


def _objekt_id(roh: str, k: Kontext) -> uuid.UUID:
    """Only ids this conversation has seen: a made-up or misremembered id cannot reach an action."""
    if roh not in k.bekannte:
        raise WerkzeugFehler("Diese Objekt-ID kam in diesem Gespräch nicht vor. Bitte erst mit objekte_suchen finden.")
    return uuid.UUID(roh)


async def _karte(s: AsyncSession, k: Kontext, uid: uuid.UUID, art: str, parameter: dict, titel: str, zeilen: list, wirkung: str,
                 stand: str | None) -> dict:
    fid = uuid.uuid4()
    s.add(AssistentFreigabe(id=fid, unterhaltung_id=uid, art=art, parameter=parameter, titel=titel, zeilen=zeilen, wirkung=wirkung,
                            stand=stand, status="offen", erstellt_am=k.jetzt, gilt_bis=k.jetzt + timedelta(hours=GILT_STUNDEN), version=1))
    await s.flush()
    k.freigaben.append(fid)
    return {"karte": str(fid), "hinweis": "Die Karte wartet auf Freigabe durch den Mitarbeiter. Noch ist nichts passiert — sag das so."}


async def vorschlagen(s: AsyncSession, name: str, e: dict, k: Kontext, uid: uuid.UUID) -> dict:
    if name in ("objekt_sperren", "vorgang_ablehnen", "mail_adresse_aendern"):
        o = await s.get(Objekt, _objekt_id(e["objekt_id"], k))
        if o is None:
            raise WerkzeugFehler("Dieses Objekt gibt es nicht.")
        zeilen = [["Objekt", _adresse(o)], ["WE", str(o.we)], ["Stand", LAGE_TEXT.get(o.lage, o.lage)]]
        if name == "objekt_sperren":
            if o.sperre:
                raise WerkzeugFehler("Das Objekt ist schon gesperrt.")
            if not e["grund"].strip():
                raise WerkzeugFehler("Für eine Sperre braucht es einen Grund.")
            return await _karte(s, k, uid, name, {"objekt_id": str(o.id), "grund": e["grund"].strip()}, f"Objekt sperren: {_adresse(o)}",
                                zeilen + [["Grund", e["grund"].strip()]],
                                "Keine Mails mehr an diesen Kontakt für dieses Objekt. Offene Vorschläge bleiben reserviert; bestätigte Termine bleiben.",
                                str(o.version))
        if name == "vorgang_ablehnen":
            if o.vorgang_status in aktionen.ABGESCHLOSSEN:
                raise WerkzeugFehler("Der Vorgang ist schon abgeschlossen.")
            if not e["grund"].strip():
                raise WerkzeugFehler("Für eine Ablehnung braucht es einen Grund.")
            return await _karte(s, k, uid, name, {"objekt_id": str(o.id), "grund": e["grund"].strip()}, f"Vorgang ablehnen: {_adresse(o)}",
                                zeilen + [["Grund", e["grund"].strip()]],
                                "Keine Mails mehr; offene Vorschläge werden zurückgezogen, offene Klärfälle geschlossen. Steht ein bestätigter "
                                "Termin, wird die Freigabe abgewiesen – der muss erst abgesagt werden.", str(o.version))
        adresse = e["adresse"].strip()
        if "@" not in adresse or " " in adresse or "." not in adresse.split("@")[-1]:
            raise WerkzeugFehler("Das ist keine gültige Mail-Adresse.")
        alt = (await s.execute(select(Kontakt.email).where(Kontakt.objekt_id == o.id, Kontakt.rolle == "haupt"))).scalar_one_or_none()
        return await _karte(s, k, uid, name, {"objekt_id": str(o.id), "adresse": adresse}, f"Mail-Adresse ändern: {_adresse(o)}",
                            zeilen + [["Bisher", alt or "—"], ["Neu", adresse]],
                            "Die neue Adresse wird Hauptkontakt; die alte bleibt als früherer Kontakt sichtbar.", str(o.version))
    if name == "kontakt_sperrliste":
        try:
            f = await sperren.sperrliste_folgen(s, e["eintrag"], k.jetzt)
        except (aktionen.Feldfehler, Abgelehnt) as x:
            raise WerkzeugFehler(" ".join(x.felder.values()) if isinstance(x, aktionen.Feldfehler) else x.satz) from None
        zeilen = [["Eintrag", f["eintrag"]], ["Passende Objekte", str(f["treffer"])], ["Neu gesperrt", str(f["neu_gesperrt"])],
                  ["Offene Vorschläge, die pausieren", str(f["vorschlaege"])], ["Bestätigte Termine, die bleiben", str(f["termine"])]]
        if f["beispiele"]:
            zeilen.append(["Zum Beispiel", "; ".join(f["beispiele"])])
        return await _karte(s, k, uid, name, {"eintrag": f["eintrag"], "notiz": (e.get("notiz") or "").strip() or None},
                            f"Kontakt auf die Sperrliste: {f['eintrag']}", zeilen,
                            "Gilt für alle Projekte und künftige Importe. Lässt sich unter „Sperren & Pausen“ wieder entfernen.", f["stand"])
    if name == "regel_merken":
        text = e["text"].strip()
        if not text or len(text) > 500:
            raise WerkzeugFehler("Eine Regel braucht 1 bis 500 Zeichen.")
        pid = await _projekt(s, e.get("projekt"))
        pname = (await s.get(Projekt, pid)).name if pid else None
        return await _karte(s, k, uid, name, {"text": text, "projekt_id": str(pid) if pid else None}, "Als Regel merken",
                            [["Regel", text], ["Gilt für", pname or "Alle Projekte"]],
                            "Der Assistent liest sie in künftigen Gesprächen. Import, Terminplan und Versand ändert sie nicht – "
                            "dafür gibt es Sperren und die Sperrliste.", None)
    raise WerkzeugFehler(f"Unbekanntes Werkzeug {name}.")


def als_text(daten: dict) -> str:
    t = json.dumps(daten, ensure_ascii=False, default=str)
    return t if len(t) <= MAX_ZEICHEN else t[:MAX_ZEICHEN] + " … (gekürzt)"


async def anzahl_offene(s: AsyncSession) -> int:
    return (await s.execute(select(func.count()).select_from(AssistentFreigabe).where(AssistentFreigabe.status == "offen"))).scalar_one()
