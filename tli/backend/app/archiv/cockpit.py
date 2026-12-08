"""Turn the TLI Cockpit archive (read-only export, 07.12.2026) into our rows.

Pure functions over the archive's JSON — no database here. The loader in
`scripts/import_cockpit_archive.py` writes what these return. Cockpit ids are kept as our ids, so the
import is traceable back to the archive and can be re-run.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path

from app.domain.status import aus_cockpit

BUCHUNG_STATUS = {"proposed": "vorgeschlagen", "confirmed": "bestaetigt", "cancelled": "abgesagt", "rejected": "abgesagt"}


def bereinige_name(name: str | None) -> str | None:
    """Cockpit wrote a missing first name as the literal word `null` ("null Özdemir Immobilien")."""
    if name is None:
        return None
    name = re.sub(r"^(null\s+)+", "", name.strip())
    return name if name and name.lower() != "null" else None


def bereinige_telefon(tel: str | None) -> str | None:
    """Also used for e-mail: blank or the literal `null` means missing."""
    tel = (tel or "").strip()
    return tel if tel and tel.lower() != "null" else None


class Archiv:
    def __init__(self, wurzel: Path) -> None:
        self.daten = wurzel / "daten"
        if not (self.daten / "merged" / "objekte_alle.json").exists():
            raise FileNotFoundError(f"kein Cockpit-Archiv unter {wurzel}")

    def _lies(self, *teile: str):
        return json.loads((self.daten.joinpath(*teile)).read_text(encoding="utf-8"))

    # --- Projekte -----------------------------------------------------------------------------
    def projekte(self) -> list[dict]:
        items = self._lies("dump", "api_v1_projekte.json")["items"]
        # parents first, so the self-reference resolves on insert
        items.sort(key=lambda p: p["haupt_id"] is not None)
        return [
            {"id": uuid.UUID(p["id"]), "name": p["name"], "gebiet": p["gebiet"] or p["name"],
             "haupt_id": uuid.UUID(p["haupt_id"]) if p["haupt_id"] else None}
            for p in items
        ]

    # --- Objekte + Kontakte -------------------------------------------------------------------
    def _haupt_emails(self) -> dict[str, str]:
        """The main contact's e-mail is not in the object detail; Cockpit's Zusagen lists carry it."""
        emails: dict[str, str] = {}
        for f in list((self.daten / "projekte").rglob("*zusagen*.json")) + [self.daten / "dump" / "api_v1_zusagen.json"]:
            for g in json.loads(f.read_text(encoding="utf-8")).get("gruppen", []):
                for o in g["objekte"]:
                    if o.get("email"):
                        emails[o["id"]] = o["email"].strip()
        return emails

    def objekte_und_kontakte(self) -> tuple[list[dict], list[dict]]:
        liste = self._lies("merged", "objekte_alle.json")
        details = {d["id"]: d.get("detail") or {} for d in self._lies("merged", "objekte_details.json")}
        emails = self._haupt_emails()
        objekte, kontakte = [], []
        for o in liste:
            d = details.get(o["id"], {})
            lage = o["lage"]
            dim = self._dimensionen(d, lage)
            objekte.append({
                **dim,
                "id": uuid.UUID(o["id"]), "projekt_id": uuid.UUID(o["projekt_id"]),
                "strasse": o["address"]["street"], "plz": o["address"]["postal_code"], "ort": o["address"]["city"],
                "we": o["we_count"], "status": aus_cockpit(lage["code"]).value,
                "status_grund": lage.get("warum") or lage.get("text"),
                "eigentuemer_art": o.get("eigentuemer_art") or "unbekannt",
                "extern_id": d.get("extern_id"), "extern_felder": d.get("extern_felder") or {},
                "quelle_blatt": d.get("quelle_blatt"),
                "geaendert_am": datetime.fromisoformat(o["updated_at"]),
            })
            c = d.get("contact") or o.get("contact") or {}
            kontakte.append({
                "id": uuid.uuid5(uuid.NAMESPACE_URL, f"haupt:{o['id']}"), "objekt_id": uuid.UUID(o["id"]),
                "rolle": "haupt", "name": bereinige_name(c.get("display_name")), "firma": None,
                "email": emails.get(o["id"]), "telefon": bereinige_telefon(c.get("phone")),
            })
            for i, z in enumerate(d.get("zusatzkontakte") or []):
                felder = {"name": bereinige_name(z.get("name")), "firma": bereinige_name(z.get("firma")),
                          "email": bereinige_telefon(z.get("email")), "telefon": bereinige_telefon(z.get("telefon"))}
                if not any(felder.values()):  # judged after cleaning: "null"/blank is not a contact
                    continue
                kontakte.append({
                    "id": uuid.uuid5(uuid.NAMESPACE_URL, f"zusatz:{o['id']}:{i}"), "objekt_id": uuid.UUID(o["id"]),
                    "rolle": z.get("rolle") or "weitere", **felder,
                })
        return objekte, kontakte

    _erkundung_letzte: dict[str, tuple[str, str]] | None = None

    def _erkundung_status(self, objekt_id: str) -> str:
        """Cockpit hid the survey state behind the lage; the last survey transition in the log holds it."""
        if self._erkundung_letzte is None:
            letzte: dict[str, tuple[str, str]] = {}
            for e in self._protokoll_roh():
                # `listenabgleich` moves the survey state too (offen ↔ erkundet, terminiert → erkundet)
                bewegt = e["art"].startswith("erkundung_") and e["art"] != "erkundung_eingeschaltet" or e["art"] == "listenabgleich"
                if bewegt and e.get("nachher") and e.get("objekt_id"):
                    if e["objekt_id"] not in letzte or e["zeit"] >= letzte[e["objekt_id"]][0]:
                        letzte[e["objekt_id"]] = (e["zeit"], e["nachher"])
            self._erkundung_letzte = letzte
        return self._erkundung_letzte.get(objekt_id, ("", "offen"))[1]

    _sperre_events: set[str] | None = None

    def _sperre_spaeter(self, objekt_id: str) -> bool:
        if self._sperre_events is None:
            self._sperre_events = {e["objekt_id"] for e in self._protokoll_roh()
                                   if e["art"] == "kontakt_sperre_gesetzt" and e.get("objekt_id")}
        return objekt_id in self._sperre_events

    def _dimensionen(self, d: dict, lage: dict) -> dict:
        code = lage["code"]
        sperre = d.get("kontakt_sperre")
        status = self._erkundung_status(d.get("id", ""))
        return {
            "erkundung_status": status,
            "erkundung_ergebnis": "kein_zugang" if code == "erkundung_kein_zugang" else ("erfasst" if status == "erkundet" else "offen"),
            "vorgang_status": d.get("status") or "neu",
            "sperre": sperre,
            "sperre_text": d.get("kontakt_sperre_grund") or (lage.get("warum") if sperre else None),
            "sperre_quelle": (("hand" if sperre == "von_hand" else "abgleich" if self._sperre_spaeter(d.get("id", "")) else "liste")
                              if sperre else None),
            "mail_unzustellbar": code == "erkundung_mail_zurueck",
            "lage": code,  # Cockpit's own value; recomputed after the import and compared
            "lage_seit": datetime.fromisoformat(lage["seit"]) if lage.get("seit") else None,
            "lage_durch": lage.get("durch"),
        }

    # --- Ressourcen ---------------------------------------------------------------------------
    def ressourcen(self) -> list[dict]:
        erkunder = [
            {"id": uuid.UUID(e["id"]), "art": "erkunder", "name": e["name"], "email": e.get("email"),
             "arbeitstage": e["arbeitstage"], "beginn_minute": e["start_minute"],
             "stunden_je_tag": e["stunden_je_tag"], "aktiv": e["aktiv"]}
            for e in self._lies("dump", "api_v1_erkunder.json")["items"]
        ]
        # Cockpit had only abstract capacity lanes for Trupps (`trupp-standard-1/2`), no people.
        trupps = [
            {"id": uuid.uuid5(uuid.NAMESPACE_URL, f"trupp:{t['spur']}"), "art": "trupp",
             "name": f"Trupp {i}", "email": None, "arbeitstage": [1, 2, 3, 4, 5], "beginn_minute": 540,
             "stunden_je_tag": 9, "aktiv": True}
            for i, t in enumerate(self._lies("dump", "api_v1_kapazitaet_trupps.json")["trupps"], start=1)
        ]
        return erkunder + trupps

    def abwesenheiten(self) -> list[dict]:
        return [
            {"id": uuid.UUID(a["id"]), "ressource_id": uuid.UUID(a["erkunder_id"]),
             "von": date.fromisoformat(a["von"]), "bis": date.fromisoformat(a["bis"]), "grund": a.get("grund")}
            for a in self._lies("dump", "api_v1_erkunder-abwesenheiten.json")["items"]
        ]

    # --- Buchungen (Erkundung) ----------------------------------------------------------------
    def erkundungs_buchungen(self) -> list[dict]:
        seen: dict[str, dict] = {}
        for f in sorted((self.daten / "kalender_erkundung").glob("api_v1_kalender_von=*projekt_id=alle.json")):
            if "erkunder_id" in f.name:
                continue
            for tag in json.loads(f.read_text(encoding="utf-8"))["tage"]:
                for e in tag["eintraege"]:
                    status = "erledigt" if e.get("erledigt") else BUCHUNG_STATUS[e["status"]]
                    seen[e["buchung_id"]] = {
                        "id": uuid.UUID(e["buchung_id"]), "objekt_id": uuid.UUID(e["objekt"]["id"]),
                        "ressource_id": uuid.UUID(e["erkunder_id"]), "art": "erkundung",
                        "beginnt": datetime.fromisoformat(e["beginnt"]), "endet": datetime.fromisoformat(e["endet"]),
                        "status": status, "outlook_event_id": None,
                    }
        return list(seen.values())

    # --- Protokoll + Erkundungsergebnisse -----------------------------------------------------
    def _protokoll_roh(self) -> list[dict]:
        return self._lies("merged", "protokoll_alle.json")

    def erkundungen(self) -> list[dict]:
        out = []
        for e in self._protokoll_roh():
            if e["art"] != "erkundung_erfasst":
                continue
            d = e["details"] or {}
            out.append({
                "id": uuid.UUID(e["id"]), "objekt_id": uuid.UUID(e["objekt_id"]),
                "erfasst_am": datetime.fromisoformat(e["zeit"]), "leitungsweg": d.get("leitungsweg"),
                "geschosse": d.get("geschosse"), "we_bestaetigt": d.get("we_bestaetigt"),
                "aufwand_stunden": d.get("aufwand_personenstunden"), "notiz": d.get("notiz"),
                "eigentuemer_art": d.get("eigentuemer_art"), "aufwand_vorschlag": d.get("aufwand_vorschlag"),
                "aufwand_vorschlag_quelle": d.get("aufwand_vorschlag_quelle"),
                "erfasst_ueber": d.get("erfasst_ueber") or "cockpit", "erfasst_von": e.get("person") or e.get("akteur"),
            })
        return out

    def protokoll(self, bekannte_objekte: set[uuid.UUID]) -> Iterator[dict]:
        """Cockpit also logged system events against its tenant id and against objects it later
        purged; those keep the original id in `details`, not as a foreign key."""
        for e in self._protokoll_roh():
            oid = uuid.UUID(e["objekt_id"]) if e.get("objekt_id") else None
            details = e.get("details") or {}
            if oid is not None and oid not in bekannte_objekte:
                details = {**details, "cockpit_objekt_id": str(oid), "cockpit_objekt": e.get("objekt")}
                oid = None
            yield {
                "id": uuid.UUID(e["id"]), "zeit": datetime.fromisoformat(e["zeit"]), "art": e["art"],
                "akteur": e.get("person") or e.get("akteur") or "system",
                "objekt_id": oid,
                "vorher": e.get("vorher"), "nachher": e.get("nachher"), "details": details,
                "quelle": "cockpit",
            }

    # --- Planung, Vorlagen, Einstellungen -----------------------------------------------------
    def einsatzfenster(self) -> list[dict]:
        projekte = self.projekte()
        kinder: dict[uuid.UUID, set[uuid.UUID]] = {}
        for p in projekte:
            if p["haupt_id"]:
                kinder.setdefault(p["haupt_id"], set()).add(p["id"])
        out = []
        for f in self._lies("dump", "api_v1_einsatzfenster.json")["items"]:
            ids: set[uuid.UUID] = set()
            for p in f["projekte"]:
                pid = uuid.UUID(p["id"])
                ids |= {pid} | kinder.get(pid, set())
            out.append({
                "id": uuid.UUID(f["id"]), "ressource_id": uuid.UUID(f["erkunder_id"]),
                "gueltig_von": date.fromisoformat(f["gueltig_von"]),
                "gueltig_bis": date.fromisoformat(f["gueltig_bis"]) if f["gueltig_bis"] else None,
                "wochentage": sorted({7 if t == 0 else t for t in f["wochentage"]}),
                "beginn_minute": f["beginn_minute"], "ende_minute": f["ende_minute"],
                "projekt_ids": sorted(str(i) for i in ids), "aktiv": f["aktiv"],
            })
        return out

    def feiertage(self) -> list[dict]:
        s = self._lies("dump", "api_v1_einstellungen.json")["settings"]
        return [{"datum": date.fromisoformat(f["datum"]), "bezeichnung": f["bezeichnung"]} for f in s["feiertage"]]

    def einstellungen(self) -> dict:
        s = self._lies("dump", "api_v1_einstellungen.json")["settings"]
        t = {x["art"]: x["wirksam"] for x in self._lies("dump", "api_v1_terminarten.json")["items"]}
        tage = lambda iso: int(iso.strip("PD")) if iso and iso.startswith("P") and iso.endswith("D") else 0  # noqa: E731
        v = self._lies("dump", "api_v1_vorlagen.json")
        a = s["absender"]
        terminart = {}
        for art, w in t.items():
            terminart[art] = {
                "dauer_minuten": w["termin_dauer_minuten"]["wert"],
                "stufen_abstand_tage": tage(w["stufen_abstand"]["wert"]),
                "link_gueltig_tage": tage(w["link_gueltigkeit"]["wert"]),
                "antwortfrist_tage": tage(w["antwortfrist"]["wert"]),
            }
        return {
            "zeitzone": s["zeitzone"], "erstkontakt_ab_we": s["erstkontakt_ab_we"],
            "fruehester_termin_werktage": s["fruehester_termin_werktage"], "vorschlag_erneuern_max": s["vorschlag_erneuern_max"],
            "anruf_vorlauf_tage": s["anruf_vorlauf_tage"], "buchungsseite_horizont_tage": s["buchungsseite_horizont_tage"],
            "terminart": terminart, "we_regel": s["we_regel"], "kapazitaet": s["kapazitaet"], "dokumente": s["dokumente"],
            "eigentuemer": s["eigentuemer"],
            "absender": {"absendername": a.get("absendername", ""), "firma": "", "kontakt_name": a.get("kontakt_name", ""),
                         "kontakt_telefon": a.get("kontakt_telefon", ""), "kontakt_email": a.get("kontakt_email", ""),
                         "kennzeichnung": a.get("kennzeichnung", "")},
            "fallback_ohne_vorschlag": v["fallback_without_proposal"],
        }

    def vorlagen(self) -> list[dict]:
        """TLI's texts, verbatim. Approval carries over except where the text fails our checks; those
        arrive unapproved so nothing broken goes out until a human has looked (see domain/vorlagen.py)."""
        from app.domain.vorlagen import pruefe

        out = []
        for i in self._lies("dump", "api_v1_vorlagen.json")["items"]:
            ok = pruefe(i["kind"], i["subject"], i["body"]).ok
            out.append({
                "art": i["kind"], "betreff": i["subject"], "text": i["body"], "version": int(i["version"]),
                "freigegeben": bool(i["approved"]) and ok, "freigegeben_von": "Cockpit" if ok else None,
                "geaendert_am": datetime.fromisoformat(i["updated_at"]),
            })
        return out

    # --- Mails, Klärfälle, Leiter -------------------------------------------------------------
    _OUTBOX_STATUS = {"send_submitted": "gesendet", "sent": "gesendet", "superseded": "ueberholt", "failed": "blockiert",
                      "pending": "ueberholt", "draft_created": "ueberholt"}

    def postausgang(self) -> tuple[list[dict], list[dict]]:
        """One row per mail; a Sammelmail appears under each of its objects in Cockpit's data, so it
        is kept once and linked to every object."""
        out: dict[str, dict] = {}
        links: list[dict] = []
        for e in self._lies("merged", "objekte_details.json"):
            for m in (e.get("messages") or {}).get("outbox", []):
                links.append({"postausgang_id": uuid.UUID(m["id"]), "objekt_id": uuid.UUID(e["id"])})
                if m["id"] in out:
                    continue
                zeit = datetime.fromisoformat(m["created_at"])
                out[m["id"]] = ({
                    "id": uuid.UUID(m["id"]), "art": m["operation"], "objekt_id": uuid.UUID(e["id"]),
                    "status": self._OUTBOX_STATUS[m["state"]],
                    "grund": "Beim Umzug aus Cockpit nicht übernommen (war noch nicht gesendet)." if m["state"] in ("pending", "draft_created") else None,
                    "erstellt_am": zeit, "gesendet_am": zeit if m["state"] in ("send_submitted", "sent") else None,
                    "quelle": "cockpit", "schluessel": f"cockpit:{m['id']}",
                })
        return list(out.values()), links

    @staticmethod
    def _klaerfall_grund(reason: str) -> tuple[str, str | None]:
        if re.fullmatch(r"[a-z_]+", reason):
            return reason, None
        if reason.startswith("Antwort auf Sammelmail"):
            return "sammelantwort_zuordnen", reason
        if "bitte lesen" in reason:
            return "antwort_lesen", reason
        if "zurückrufen" in reason:
            return "rueckruf", reason
        if "Kalender abgelehnt" in reason:
            return "kalender_abgelehnt", reason
        return "sonstiges", reason

    _KLASSE = {"reply": "reply", "calendar_reply": "calendar_reply", "auto_reply": "auto_reply", "bounce": "bounce",
               "intern": "intern", "quarantined": "quarantaene"}

    def eingang(self, bekannte_objekte: set[uuid.UUID]) -> list[dict]:
        """Inbound mail with its text where Cockpit served one (302 of 340)."""
        texte: dict[str, dict] = {}
        for e in self._lies("merged", "objekte_details.json"):
            t = e.get("nachrichten_text") or {}
            for x in (t.values() if isinstance(t, dict) else t):
                if isinstance(x, dict) and x.get("id") and x.get("verfuegbar"):
                    texte[x["id"]] = x
        out = []
        for m in self._lies("merged", "posteingang_alle.json"):
            oid = uuid.UUID(m["objekt"]["id"]) if m.get("objekt") else None
            t = texte.get(m["id"], {})
            if m["klassifikation"] not in self._KLASSE:
                raise ValueError(f"Unbekannte Klassifikation im Archiv: {m['klassifikation']}")
            out.append({
                "id": uuid.UUID(m["id"]), "empfangen_am": datetime.fromisoformat(m["empfangen_am"]),
                "absender": m.get("absender"), "betreff": m.get("betreff"),
                "klassifikation": self._KLASSE[m["klassifikation"]], "zuordnung": m.get("zuordnung") or "none",
                "objekt_id": oid if oid in bekannte_objekte else None,
                "sichtung": "kein_objekt" if m.get("gruppe") == "kein_objekt" else None,
                "quarantaene_grund": m.get("quarantaene_grund"), "text": t.get("text"), "zitat": t.get("zitat"),
                "version": 1, "quelle": "cockpit",
            })
        return out

    def klaerfaelle(self, bekannte_objekte: set[uuid.UUID], eingang_ids: set[uuid.UUID]) -> list[dict]:
        out = []
        for e in self._lies("merged", "eskalationen_alle.json"):
            grund, text = self._klaerfall_grund(e["reason"])
            oid = uuid.UUID(e["objekt_id"]) if e.get("objekt_id") else None
            ref = e.get("antwortnachricht_id") or e.get("nachricht_id") or e.get("quellnachricht_id")
            nid = uuid.UUID(ref) if ref else None
            details = {"cockpit_reason": e["reason"]}
            if e.get("sammel_objekte"):
                details["sammel_objekte"] = e["sammel_objekte"]
            if e.get("termin_am"):
                details["termin_am"] = e["termin_am"]
            out.append({
                "id": uuid.UUID(e["id"]), "objekt_id": oid if oid in bekannte_objekte else None, "grund": grund,
                "text": text, "offen": not e["resolved"], "erstellt_am": datetime.fromisoformat(e["created_at"]),
                "details": details, "quelle": "cockpit", "version": 1, "zurueck_bis": None,
                "nachricht_id": nid if nid in eingang_ids else None,
            })
        return out

    def leitern(self, objekte: list[dict], postausgang: list[dict], links: list[dict], abstand_tage: int) -> list[dict]:
        """Rebuild where each in-flight object's ladder stands from the mails Cockpit sent."""
        from datetime import timedelta

        stufe_von = {"erkundung_anfrage": 0, "erkundung_erinnerung_1": 1, "erkundung_erinnerung_2": 2}
        nach_id = {m["id"]: m for m in postausgang}
        mails: dict[uuid.UUID, list[dict]] = {}
        for link in links:
            m = nach_id[link["postausgang_id"]]
            if m["art"] in stufe_von and m["status"] == "gesendet":
                mails.setdefault(link["objekt_id"], []).append(m)
        out = []
        for o in objekte:
            liste = sorted(mails.get(o["id"], []), key=lambda m: m["erstellt_am"])
            if not liste:
                continue
            letzte = liste[-1]
            stufe = stufe_von[letzte["art"]]
            beendet = None
            if o["erkundung_status"] in ("terminiert", "erkundet", "nicht_noetig"):
                beendet = "gebucht"
            elif o["sperre"]:
                beendet = "sperre"
            elif o["mail_unzustellbar"]:
                beendet = "unzustellbar"
            elif o["lage"] in ("erkundung_antwort", "wartet_auf_klaerung"):
                beendet = "antwort"
            elif o["erkundung_status"] != "in_terminierung":
                beendet = "abgebrochen"
            out.append({
                "objekt_id": o["id"], "art": "erkundung",
                "runde": sum(1 for m in liste if m["art"] == "erkundung_anfrage") or 1, "stufe": stufe,
                "naechste_faellig": None if beendet or stufe >= 2 else letzte["erstellt_am"] + timedelta(days=abstand_tage),
                "beendet": beendet if beendet or stufe < 2 else "erinnerungen_durch",
                "aktualisiert_am": letzte["erstellt_am"],
            })
        return out


_RANG = {"vorgeschlagen": 1, "bestaetigt": 2, "erledigt": 3}


def markiere_konflikte(buchungen: list[dict]) -> list[dict]:
    """Cockpit double-booked slots; our database refuses that. The weaker of each overlapping pair
    (erledigt > bestaetigt > vorgeschlagen, then lower id) becomes `konflikt` — kept, not dropped,
    so a human can resolve it. Same rule as migration 56626ca694ba."""
    live = [b for b in buchungen if b["status"] in _RANG]
    konflikt: set[uuid.UUID] = set()
    for b in live:
        for o in live:
            if o["id"] == b["id"] or o["ressource_id"] != b["ressource_id"]:
                continue
            if o["beginnt"] < b["endet"] and b["beginnt"] < o["endet"]:
                if _RANG[o["status"]] > _RANG[b["status"]] or (o["status"] == b["status"] and str(o["id"]) < str(b["id"])):
                    konflikt.add(b["id"])
                    break
    return [{**b, "status": "konflikt", "status_vor_konflikt": b["status"]} if b["id"] in konflikt
            else {**b, "status_vor_konflikt": None} for b in buchungen]


def problem_klaerfaelle(buchungen: list[dict], abwesenheiten: list[dict], feiertage: set[date], jetzt: datetime) -> list[dict]:
    """Open Klärfälle for inherited bookings that cannot stand: double bookings, bookings while the
    Erkunder is absent, bookings on a holiday. Only future ones — the past cannot be rebooked."""
    out = []
    for b in buchungen:
        if b["beginnt"] < jetzt:
            continue
        tag = b["beginnt"].date()
        grund = None
        if b["status"] == "konflikt":
            grund, text = "doppelbuchung", "Doppelt belegt (aus Cockpit übernommen) – bitte umbuchen oder absagen."
        elif b["status"] in ("vorgeschlagen", "bestaetigt"):
            if any(a["ressource_id"] == b["ressource_id"] and a["von"] <= tag <= a["bis"] for a in abwesenheiten):
                grund, text = "erkunder_abwesend", "Der Erkunder ist an diesem Tag abwesend – bitte umbuchen."
            elif tag in feiertage:
                grund, text = "feiertag", "Termin liegt auf einem Feiertag – bitte umbuchen."
        if grund:
            out.append({
                "id": uuid.uuid5(uuid.NAMESPACE_URL, f"import-klaerfall:{grund}:{b['id']}"), "objekt_id": b["objekt_id"],
                "grund": grund, "text": text, "offen": True, "erstellt_am": jetzt,
                "details": {"buchung_id": str(b["id"])}, "quelle": "import",
            })
    return out
