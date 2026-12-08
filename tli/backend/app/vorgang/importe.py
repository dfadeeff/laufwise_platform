"""Import an object list (.xlsx): read → propose a column mapping → preview what would change → confirm.

Nothing is written before the confirmation, and the confirmation is bound to the exact file that was
checked (SHA-256) and to the preview it saw (`stand`). Fixes against Cockpit (docs/paritaet/04 §10–12):
- a row needs *a way to reach someone* (e-mail or phone), not a name and a „Kontaktweg“ column: Cockpit
  dropped 95 Duisburg rows only because „Ansprechpartner“ was empty;
- one column cannot feed two fields (Cockpit allowed it silently);
- a re-import only fills empty fields; a different value in the list is reported, never written over
  what the office may have corrected by hand;
- every run stays in the history with all its findings (Korrekturliste), searchable and exportable;
- new objects that match the contact block list are locked during the import, not afterwards.
"""
from __future__ import annotations

import hashlib
import io
import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from sqlalchemy import String, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ImportBefund, ImportLauf, Kontakt, KontaktSperrliste, Objekt, Projekt
from app.vorgang import aktionen, sperren
from app.vorgang.aktionen import Feldfehler
from app.domain.listenstand import auswerten
from app.vorgang.basis import Abgelehnt, protokolliere
from app.vorgang.zustand import aktualisiere_lage

MAX_BYTES = 64 * 1024 * 1024  # Cockpit lists reached 37.5 MB (Duisburg)
MAX_ZEILEN = 50_000
SUCH_ZEILEN = 15  # the header is searched in the first rows


@dataclass(frozen=True)
class Feld:
    key: str
    label: str
    pflicht: bool
    namen: tuple[str, ...]  # normalised header names that mean this field


FELDER: tuple[Feld, ...] = (
    Feld("strasse", "Straße (mit oder ohne Hausnummer)", True, ("strasse", "str", "street", "strassenname", "adresse", "address", "objektadresse")),
    Feld("hausnummer", "Hausnummer", False, ("hausnummer", "hausnr", "hnr", "nr", "housenumber", "hausnummerzusatz")),
    Feld("plz", "PLZ", True, ("plz", "postleitzahl", "postalcode", "zip", "zipcode")),
    Feld("ort", "Ort", True, ("ort", "stadt", "city", "gemeinde", "wohnort")),
    Feld("we", "Wohneinheiten", True, ("we", "wohneinheiten", "units", "anzahlwe", "homes", "anzahlwohneinheiten", "wohnungen")),
    Feld("extern_id", "OXG-Objekt-ID", False, ("oxgobjectid", "oxgid", "objectid", "objektid", "oxgobjektid", "id")),
    Feld("kontakt_name", "Ansprechpartner", False, ("ansprechpartner", "kontakt", "kontaktname", "name", "eigentuemer", "eigentumer", "contactname", "contact")),
    Feld("kontakt_firma", "Firma / Verwaltung", False, ("firma", "unternehmen", "company", "hausverwaltung", "verwaltung", "eigentuemerfirma")),
    Feld("email", "E-Mail", False, ("email", "mail", "emailadresse", "mailadresse", "kontaktadresse", "contactaddress", "eigentuemeremail")),
    Feld("telefon", "Telefon", False, ("telefon", "tel", "phone", "telefonnummer", "mobil", "handy", "contactphone", "eigentuemertelefon")),
    # extra contacts (audit 06 #25): the list's representative, and a separate owner when the main contact is someone else
    Feld("vertreter_name", "Vertreter: Name", False, ("vertreter", "vertretername", "bevollmaechtigter", "bevollmaechtigtername")),
    Feld("vertreter_firma", "Vertreter: Firma", False, ("vertreterfirma", "bevollmaechtigterfirma")),
    Feld("vertreter_email", "Vertreter: E-Mail", False, ("vertreteremail", "vertretermail", "bevollmaechtigteremail")),
    Feld("vertreter_telefon", "Vertreter: Telefon", False, ("vertretertelefon", "vertretertel", "bevollmaechtigtertelefon")),
    Feld("eigentuemer2_name", "Weiterer Eigentümer: Name", False, ()),
    Feld("eigentuemer2_email", "Weiterer Eigentümer: E-Mail", False, ()),
    Feld("eigentuemer2_telefon", "Weiterer Eigentümer: Telefon", False, ()),
    Feld("eigentuemer_art", "Eigentümer-Art", False, ("eigentuemerart", "eigentuemertyp", "ownertype", "eigentumsart", "kundentyp", "eigentuemerkategorie")),
)
ZUSATZ = {"vertreter": "vertreter", "eigentuemer2": "eigentuemer"}  # field prefix → contact role


def eigentuemer_art(text: str) -> str:
    """The list's owner type in words → privat | weg | hausverwaltung | unternehmen | unbekannt."""
    t = _norm_kopf(text)
    if not t:
        return "unbekannt"
    if "weg" == t or "gemeinschaft" in t or t.startswith("weg"):
        return "weg"
    if "verwalt" in t:
        return "hausverwaltung"
    if "privat" in t or "natuerlich" in t:
        return "privat"
    if any(x in t for x in ("gmbh", "ag", "unternehmen", "gesellschaft", "firma", "kg", "genossenschaft", "eg", "juristisch")):
        return "unternehmen"
    return "unbekannt"
FELD = {f.key: f for f in FELDER}
IMPORT_FELD = {"name": "kontakt_name", "firma": "kontakt_firma"}  # contact attribute → labelled import field


def _norm_kopf(x: object) -> str:
    t = str(x or "").lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]", "", t)


def _text(x: object) -> str:
    if x is None:
        return ""
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    if isinstance(x, datetime):
        return x.date().isoformat() if x.time() == datetime.min.time() else x.isoformat(sep=" ", timespec="minutes")
    if isinstance(x, date):
        return x.isoformat()
    return " ".join(str(x).split())


def adress_schluessel(strasse: str, plz: str, ort: str) -> str:
    s = strasse.lower().replace("straße", "str").replace("strasse", "str").replace("str.", "str")
    return re.sub(r"[^a-z0-9äöü]", "", s) + "|" + plz.strip() + "|" + re.sub(r"[^a-zäöü]", "", ort.lower())


# ------------------------------------------------------------------ reading ---

@dataclass
class Tabelle:
    sha256: str
    dateiname: str
    blaetter: list[dict]
    blatt: str
    kopfzeile: int
    kopf: list[str]
    zeilen: list[tuple[int, list[object]]]  # (excel row number, values)


def lesen(daten: bytes, dateiname: str, blatt: str | None = None, kopfzeile: int | None = None) -> Tabelle:
    if len(daten) > MAX_BYTES:
        raise Abgelehnt("zu_gross", "Die Datei ist größer als 64 MB. Bitte nur das Blatt mit den Objekten speichern.", 413)
    try:
        wb = load_workbook(io.BytesIO(daten), read_only=True, data_only=True)
    except Exception:  # noqa: BLE001 - any unreadable file is the same answer for the office
        raise Abgelehnt("datei_unlesbar", "Die Datei lässt sich nicht als Excel-Tabelle (.xlsx) lesen.", 422) from None
    try:
        blaetter, inhalte = [], {}
        for ws in wb.worksheets:
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            while rows and not any(v not in (None, "") for v in rows[-1]):
                rows.pop()
            inhalte[ws.title] = rows
            blaetter.append({"name": ws.title, "zeilen": len(rows)})
    finally:
        wb.close()
    if blatt is None:
        blatt = max(blaetter, key=lambda b: b["zeilen"])["name"] if blaetter else ""
    if blatt not in inhalte:
        raise Feldfehler({"blatt": "Dieses Blatt gibt es in der Datei nicht."})
    rows = inhalte[blatt]
    if not rows:
        raise Abgelehnt("leer", f"Das Blatt „{blatt}“ ist leer.", 422)
    if kopfzeile is None:
        kopfzeile = _kopfzeile_finden(rows)
    if not 1 <= kopfzeile <= len(rows):
        raise Feldfehler({"kopfzeile": "Diese Zeile gibt es im Blatt nicht."})
    kopf = [_text(v) for v in rows[kopfzeile - 1]]
    daten_zeilen = [(i + 1, r) for i, r in enumerate(rows) if i >= kopfzeile and any(v not in (None, "") for v in r)]
    if len(daten_zeilen) > MAX_ZEILEN:
        raise Abgelehnt("zu_gross", f"Mehr als {MAX_ZEILEN:,} Zeilen – bitte die Liste teilen.".replace(",", "."), 413)
    return Tabelle(hashlib.sha256(daten).hexdigest(), dateiname, blaetter, blatt, kopfzeile, kopf, daten_zeilen)


def _kopfzeile_finden(rows: list[list[object]]) -> int:
    bekannt = {n for f in FELDER for n in f.namen}
    beste, punkte = 1, -1
    for i, r in enumerate(rows[:SUCH_ZEILEN]):
        p = sum(3 if _norm_kopf(v) in bekannt else (1 if isinstance(v, str) and v.strip() else 0) for v in r)
        if p > punkte:
            beste, punkte = i + 1, p
    return beste


def vorschlag(kopf: list[str]) -> dict[str, dict]:
    """Field → {spalte, sicherheit}. Exact name 100 %, a known name inside the header 70 %. One column, one field."""
    kandidaten = []
    for f in FELDER:
        for nr, k in enumerate(kopf, start=1):
            n = _norm_kopf(k)
            if not n:
                continue
            if n in f.namen:
                kandidaten.append((1.0, f.key, nr))
            elif any(len(name) >= 4 and name in n for name in f.namen):
                kandidaten.append((0.7, f.key, nr))
    out, belegt = {}, set()
    for sicher, key, nr in sorted(kandidaten, key=lambda x: (-x[0], [f.key for f in FELDER].index(x[1]), x[2])):
        if key not in out and nr not in belegt:
            out[key] = {"spalte": nr, "sicherheit": sicher}
            belegt.add(nr)
    return out


def analyse(t: Tabelle) -> dict:
    spalten = []
    for nr, k in enumerate(t.kopf, start=1):
        beispiele: list[str] = []
        for _, r in t.zeilen:
            v = _text(r[nr - 1]) if nr - 1 < len(r) else ""
            if v and v not in beispiele:
                beispiele.append(v[:60])
            if len(beispiele) == 3:
                break
        spalten.append({"nummer": nr, "buchstabe": get_column_letter(nr), "ueberschrift": k, "beispiele": beispiele})
    return {"sha256": t.sha256, "dateiname": t.dateiname, "blaetter": t.blaetter, "blatt": t.blatt, "kopfzeile": t.kopfzeile,
            "datenzeilen": len(t.zeilen), "spalten": spalten,
            "felder": [{"key": f.key, "label": f.label, "pflicht": f.pflicht} for f in FELDER],
            "vorschlag": vorschlag(t.kopf)}


# ---------------------------------------------------------------- checking ---

@dataclass
class Befund:
    zeile: int
    feld: str
    code: str
    meldung: str
    wert: str | None = None
    objekt_id: uuid.UUID | None = None
    art: str = "fehler"  # fehler: row not imported | hinweis: imported, with a remark


@dataclass
class Zeile:
    nr: int
    strasse: str
    plz: str
    ort: str
    we: int
    extern_id: str | None
    name: str | None
    firma: str | None
    email: str | None
    telefon: str | None
    extern: dict[str, str]
    zusatz: tuple[tuple[str, str | None, str | None, str | None, str | None], ...] = ()  # (rolle, name, firma, email, telefon)
    eigentuemer_art: str | None = None


@dataclass
class Pruefung:
    gelesen: int = 0
    neu: list[Zeile] = field(default_factory=list)
    ergaenzt: list[tuple[uuid.UUID, Zeile, dict[str, str]]] = field(default_factory=list)
    unveraendert: int = 0
    befunde: list[Befund] = field(default_factory=list)
    gesperrt_neu: int = 0

    @property
    def fehlerzeilen(self) -> int:
        return len({b.zeile for b in self.befunde if b.art == "fehler"})


def zuordnung_pruefen(z: dict[str, int | None], ausgeschlossen: list[int], kopf: list[str]) -> dict[str, int]:
    z = {k: v for k, v in z.items() if v}
    unbekannt = set(z) - set(FELD)
    if unbekannt:
        raise Feldfehler({"zuordnung": f"Unbekanntes Feld: {', '.join(sorted(unbekannt))}."})
    fehler = {}
    for k, nr in z.items():
        if not 1 <= nr <= len(kopf):
            fehler[k] = "Diese Spalte gibt es nicht."
    doppelt = {nr for nr in z.values() if list(z.values()).count(nr) > 1}
    for k, nr in z.items():
        if nr in doppelt:
            fehler[k] = f"Spalte {get_column_letter(nr)} ist mehreren Feldern zugeordnet. Eine Spalte, ein Feld."
    for f in FELDER:
        if f.pflicht and f.key not in z:
            fehler[f.key] = "Pflichtfeld – bitte eine Spalte wählen."
    if "email" not in z and "telefon" not in z:
        fehler["email"] = "Ohne E-Mail- oder Telefonspalte erreicht niemand die Eigentümer."
    if set(ausgeschlossen) & set(z.values()):
        fehler["zuordnung"] = "Eine ausgeschlossene Spalte ist zugleich zugeordnet."
    if fehler:
        raise Feldfehler(fehler)
    return z


def _zeilen(t: Tabelle, z: dict[str, int], ausgeschlossen: list[int], p: Pruefung) -> list[Zeile]:
    def wert(r: list[object], key: str) -> str:
        nr = z.get(key)
        return _text(r[nr - 1]) if nr and nr - 1 < len(r) else ""
    belegt = set(z.values()) | set(ausgeschlossen)
    out = []
    for nr, r in t.zeilen:
        p.gelesen += 1
        strasse = " ".join(x for x in (wert(r, "strasse"), wert(r, "hausnummer")) if x)
        plz, ort, we_roh = wert(r, "plz"), wert(r, "ort"), wert(r, "we")
        email, telefon = wert(r, "email").lower() or None, wert(r, "telefon") or None
        fehlt = [k for k, v in (("strasse", strasse), ("plz", plz), ("ort", ort), ("we", we_roh)) if not v]
        for k in fehlt:
            p.befunde.append(Befund(nr, k, "pflicht_fehlt", f"{FELD[k].label}: Zelle ist leer."))
        if fehlt:
            continue
        if plz.isdigit() and len(plz) == 4:
            plz = "0" + plz  # Excel ate the leading zero
        if not re.fullmatch(r"\d{5}", plz):
            p.befunde.append(Befund(nr, "plz", "ungueltig", "Eine PLZ hat fünf Ziffern.", plz))
            continue
        try:
            we = int(float(we_roh.replace(",", ".")))
            if we < 1:
                raise ValueError
        except ValueError:
            p.befunde.append(Befund(nr, "we", "ungueltig", "Wohneinheiten: keine ganze Zahl ab 1.", we_roh))
            continue
        if email and ("@" not in email or " " in email or "." not in email.split("@")[-1]):
            p.befunde.append(Befund(nr, "email", "ungueltig", "Keine gültige Mail-Adresse – die Zeile kommt ohne Mail, nur mit Telefon.",
                                    email, art="hinweis"))
            email = None
        if not email and not telefon:
            p.befunde.append(Befund(nr, "email", "kein_kontakt", "Weder E-Mail noch Telefon – niemand wäre erreichbar."))
            continue
        extern = {t.kopf[i] or get_column_letter(i + 1): _text(v) for i, v in enumerate(r)
                  if (i + 1) not in belegt and i < len(t.kopf) and _text(v)}
        zusatz = []
        for prefix, rolle in ZUSATZ.items():
            zn, zf, zt = wert(r, f"{prefix}_name") or None, wert(r, f"{prefix}_firma") or None, wert(r, f"{prefix}_telefon") or None
            ze = wert(r, f"{prefix}_email").lower() or None
            if ze and ("@" not in ze or " " in ze or "." not in ze.split("@")[-1]):
                p.befunde.append(Befund(nr, f"{prefix}_email", "ungueltig", f"{FELD[f'{prefix}_email'].label}: keine gültige Mail-Adresse – ohne Mail übernommen.",
                                        ze, art="hinweis"))
                ze = None
            if zn or zf or ze or zt:
                zusatz.append((rolle, zn and zn[:300], zf and zf[:300], ze and ze[:320], zt and zt[:60]))
        art_roh = wert(r, "eigentuemer_art")
        out.append(Zeile(nr, strasse[:200], plz, ort[:100], we, wert(r, "extern_id") or None, wert(r, "kontakt_name") or None,
                         wert(r, "kontakt_firma") or None, email, telefon[:60] if telefon else None, extern, tuple(zusatz),
                         eigentuemer_art(art_roh) if art_roh else None))
    return out


async def pruefen(s: AsyncSession, t: Tabelle, z: dict[str, int], ausgeschlossen: list[int]) -> Pruefung:
    p = Pruefung()
    zeilen = _zeilen(t, z, ausgeschlossen, p)
    # inside the file: the first row wins
    gesehen_adresse: dict[str, int] = {}
    gesehen_id: dict[str, int] = {}
    eindeutig = []
    for r in zeilen:
        k = adress_schluessel(r.strasse, r.plz, r.ort)
        if k in gesehen_adresse:
            p.befunde.append(Befund(r.nr, "strasse", "doppelt", f"Doppelte Objektadresse (wie Zeile {gesehen_adresse[k]}).", f"{r.strasse}, {r.plz} {r.ort}"))
            continue
        if r.extern_id and r.extern_id in gesehen_id:
            p.befunde.append(Befund(r.nr, "extern_id", "doppelt", f"Doppelte OXG-ID (wie Zeile {gesehen_id[r.extern_id]}).", r.extern_id))
            continue
        gesehen_adresse[k] = r.nr
        if r.extern_id:
            gesehen_id[r.extern_id] = r.nr
        eindeutig.append(r)

    # against the stock: OXG-ID first, then the address
    bestand = (await s.execute(select(Objekt.id, Objekt.strasse, Objekt.plz, Objekt.ort, Objekt.we, Objekt.extern_id))).all()
    nach_id = {e: oid for oid, _, _, _, _, e in bestand if e}
    nach_adresse = {adress_schluessel(st, pl, o): (oid, we, e) for oid, st, pl, o, we, e in bestand}
    haupt = {k.objekt_id: k for k in (await s.execute(select(Kontakt).where(Kontakt.rolle == "haupt"))).scalars()}
    rollen = set((await s.execute(select(Kontakt.objekt_id, Kontakt.rolle).where(Kontakt.rolle.in_(tuple(ZUSATZ.values()))))).all())
    arten = dict((await s.execute(select(Objekt.id, Objekt.eigentuemer_art))).all())
    id_von = {oid: e for oid, _, _, _, _, e in bestand}
    we_von = {oid: we for oid, _, _, _, we, _ in bestand}
    for r in eindeutig:
        oid = nach_id.get(r.extern_id) if r.extern_id else None
        if oid is None:
            treffer = nach_adresse.get(adress_schluessel(r.strasse, r.plz, r.ort))
            if treffer:
                oid = treffer[0]
                if r.extern_id and treffer[2] and treffer[2] != r.extern_id:
                    p.befunde.append(Befund(r.nr, "extern_id", "abweichend",
                                            f"Gleiche Adresse, andere OXG-ID als im Bestand ({treffer[2]}). Nichts geändert.",
                                            r.extern_id, oid, "hinweis"))
                    p.unveraendert += 1
                    continue
        if oid is None:
            p.neu.append(r)
            continue
        k = haupt.get(oid)
        fuellen: dict[str, object] = {}
        if r.extern_id and not id_von.get(oid):
            fuellen["extern_id"] = r.extern_id
        for feld_, neu_wert in (("email", r.email), ("telefon", r.telefon), ("name", r.name), ("firma", r.firma)):
            alt = getattr(k, feld_, None) if k else None
            if neu_wert and not alt:
                fuellen[feld_] = neu_wert
            elif neu_wert and alt and _norm_kopf(alt) != _norm_kopf(neu_wert):
                p.befunde.append(Befund(r.nr, IMPORT_FELD.get(feld_, feld_), "abweichend", f"Die Liste nennt einen anderen Wert als der Bestand ({alt}). Der Bestand bleibt.",
                                        neu_wert, oid, "hinweis"))
        neue_zusatz = [z for z in r.zusatz if (oid, z[0]) not in rollen]
        if neue_zusatz:
            fuellen["zusatz"] = neue_zusatz
        if r.eigentuemer_art and r.eigentuemer_art != "unbekannt" and arten.get(oid) in (None, "unbekannt"):
            fuellen["eigentuemer_art"] = r.eigentuemer_art
        if r.we != we_von.get(oid):
            p.befunde.append(Befund(r.nr, "we", "abweichend", f"Die Liste nennt {r.we} WE, im Bestand stehen {we_von.get(oid)}. Der Bestand bleibt.",
                                    str(r.we), oid, "hinweis"))
        if fuellen:
            p.ergaenzt.append((oid, r, fuellen))
        else:
            p.unveraendert += 1

    eintraege = (await s.execute(select(KontaktSperrliste))).scalars().all()
    p.gesperrt_neu = sum(1 for r in p.neu if any(_auf_sperrliste(r, e) for e in eintraege))
    return p


@dataclass
class ProjektPlan:
    """Project per row from one column (Cockpit: `polygon`). Existing projects match by name, case ignored;
    missing ones become sub-projects of the chosen project. An empty cell keeps the chosen project."""
    spalte: str
    vorhanden: dict[str, uuid.UUID]  # lower-case name -> project
    neu: list[str]                   # names to create, as written in the list

    def name(self, r: Zeile) -> str:
        return " ".join((r.extern.get(self.spalte) or "").split())[:200]


async def projekt_plan(s: AsyncSession, t: Tabelle, spalte: int | None, projekt_id: uuid.UUID | None, p: Pruefung) -> ProjektPlan | None:
    if not spalte:
        return None
    if not 1 <= spalte <= len(t.kopf):
        raise Feldfehler({"projekt_spalte": "Diese Spalte gibt es nicht."})
    haupt = await s.get(Projekt, projekt_id) if projekt_id else None
    if haupt is None or haupt.haupt_id is not None:
        raise Feldfehler({"projekt_spalte": "Bitte ein Hauptprojekt wählen – neue Gebiete werden seine Teilprojekte."})
    alle = {pr.name.lower(): pr for pr in (await s.execute(select(Projekt))).scalars()}
    plan = ProjektPlan(t.kopf[spalte - 1] or get_column_letter(spalte), {}, [])
    for r in p.neu:
        n = plan.name(r)
        if not n or n.lower() in plan.vorhanden or n in plan.neu:
            continue
        pr = alle.get(n.lower())
        if pr is None:
            plan.neu.append(n)
        else:
            plan.vorhanden[n.lower()] = pr.id
            if pr.status != "aktiv":
                p.befunde.append(Befund(r.nr, "projekt", "projekt_ruht", f"Das Projekt „{pr.name}“ ist nicht aktiv. Die Zeile kommt trotzdem dorthin.",
                                        n, art="hinweis"))
    return plan


def _auf_sperrliste(r: Zeile, e: KontaktSperrliste) -> bool:
    if e.art == "domain":
        return bool(r.email and r.email.endswith(e.eintrag))
    if e.art == "email":
        return r.email == e.eintrag
    n = " ".join(e.eintrag.lower().split())
    return any(x and " ".join(x.lower().split()) == n for x in (r.name, r.firma))


def _stand(t: Tabelle, z: dict[str, int], ausgeschlossen: list[int], projekt_id: uuid.UUID | None, p: Pruefung,
           plan: ProjektPlan | None = None) -> str:
    teile = (t.sha256, t.blatt, t.kopfzeile, sorted(z.items()), sorted(ausgeschlossen), projekt_id, len(p.neu),
             sorted(str(o) for o, _, _ in p.ergaenzt), p.unveraendert, len(p.befunde), p.gesperrt_neu,
             plan and (plan.spalte, sorted(plan.neu), sorted((k, str(v)) for k, v in plan.vorhanden.items())))
    return hashlib.sha256(repr(teile).encode()).hexdigest()[:16]


def vorschau(t: Tabelle, z: dict[str, int], ausgeschlossen: list[int], projekt_id: uuid.UUID | None, p: Pruefung,
             plan: ProjektPlan | None = None) -> dict:
    befunde = sorted(p.befunde, key=lambda b: (b.zeile, b.feld))
    ohne_mail = sum(1 for r in p.neu if not r.email)
    return {"gelesen": p.gelesen, "neu": len(p.neu), "ergaenzt": len(p.ergaenzt), "unveraendert": p.unveraendert,
            "zur_korrektur": p.fehlerzeilen, "hinweise": sum(1 for b in p.befunde if b.art == "hinweis"),
            "neu_ohne_mail": ohne_mail, "gesperrt_neu": p.gesperrt_neu,
            "erkundet_laut_liste": sum(1 for r in p.neu if auswerten(r.extern, r.we).erkundet),
            "gesperrt_laut_liste": sum(1 for r in p.neu if auswerten(r.extern, r.we).sperre),
            "zusatzspalten": len([k for nr, k in enumerate(t.kopf, start=1) if nr not in set(z.values()) | set(ausgeschlossen)]),
            "befunde": [dict(b.__dict__, feld_text=FELD[b.feld].label if b.feld in FELD else b.feld) for b in befunde[:200]], "befunde_gesamt": len(befunde),
            "beispiele_neu": [f"{r.strasse}, {r.plz} {r.ort}" for r in p.neu[:5]],
            "projekte_neu": plan.neu if plan else [], "projekte_vorhanden": len(plan.vorhanden) if plan else 0,
            "stand": _stand(t, z, ausgeschlossen, projekt_id, p, plan)}


# ---------------------------------------------------------------- writing ---

async def ausfuehren(s: AsyncSession, t: Tabelle, z: dict[str, int], ausgeschlossen: list[int], projekt_id: uuid.UUID | None,
                     stand: str, werte: dict, jetzt: datetime, akteur: str, *, projekt_spalte: int | None = None) -> ImportLauf:
    p = await pruefen(s, t, z, ausgeschlossen)
    plan = await projekt_plan(s, t, projekt_spalte, projekt_id, p)
    if _stand(t, z, ausgeschlossen, projekt_id, p, plan) != stand:
        raise Abgelehnt("folgen_geaendert", "Seit der Vorschau hat sich der Bestand oder die Zuordnung geändert. Bitte die Vorschau neu laden.")
    if p.neu:
        if projekt_id is None:
            raise Feldfehler({"projekt_id": "Neue Objekte brauchen ein Projekt."})
        pr = await s.get(Projekt, projekt_id)
        if pr is None:
            raise Feldfehler({"projekt_id": "Dieses Projekt gibt es nicht."})
        if pr.status != "aktiv":
            raise Feldfehler({"projekt_id": "Das Projekt ist abgeschlossen oder archiviert. Bitte ein aktives wählen."})

    lauf = ImportLauf(id=uuid.uuid4(), dateiname=t.dateiname[:300], sha256=t.sha256, blatt=t.blatt[:200], kopfzeile=t.kopfzeile,
                      projekt_id=projekt_id, zuordnung={"felder": z, "ausgeschlossen": sorted(ausgeschlossen), "projekt_spalte": projekt_spalte},
                      gestartet_am=jetzt, von=akteur, gelesen=p.gelesen, neu=len(p.neu), ergaenzt=len(p.ergaenzt),
                      unveraendert=p.unveraendert, zur_korrektur=p.fehlerzeilen, gesperrt=0, zusammenfassung={})
    s.add(lauf)
    await s.flush()

    ziel: dict[str, uuid.UUID] = dict(plan.vorhanden) if plan else {}
    if plan:
        from app.vorgang import projekte
        haupt = await s.get(Projekt, projekt_id)
        for n in plan.neu:
            pr = await projekte.anlegen(s, n, haupt.gebiet, haupt.id, jetzt, akteur)
            ziel[n.lower()] = pr.id
    neue_ids, laut_liste = [], []
    for r in p.neu:
        o = Objekt(id=uuid.uuid4(), import_lauf_id=lauf.id, projekt_id=ziel.get(plan.name(r).lower(), projekt_id) if plan else projekt_id, strasse=r.strasse, plz=r.plz, ort=r.ort, we=r.we, status="offen",
                   lage="noch_nicht_angeschrieben", extern_id=(r.extern_id or None) and r.extern_id[:50], extern_felder=r.extern,
                   quelle_blatt=f"{t.dateiname} · {t.blatt}"[:200], geaendert_am=jetzt, eigentuemer_art=r.eigentuemer_art or "unbekannt")
        s.add(o)
        for rolle, zn, zf, ze, zt in r.zusatz:
            s.add(Kontakt(id=uuid.uuid4(), objekt_id=o.id, rolle=rolle, name=zn, firma=zf, email=ze, telefon=zt))
        s.add(Kontakt(id=uuid.uuid4(), objekt_id=o.id, rolle="haupt", name=r.name and r.name[:300], firma=r.firma and r.firma[:300],
                      email=r.email and r.email[:320], telefon=r.telefon))
        neue_ids.append(o.id)
        laut_liste.append((o, auswerten(r.extern, r.we)))
    await s.flush()
    # what the list says already happened: no invitation for surveyed or built objects (audit 06 #2)
    liste_gesperrt = 0
    for o, st in laut_liste:
        if st.erkundet:
            o.erkundung_status = "erkundet"
            await protokolliere(s, jetzt, "erkundung_laut_liste", akteur, o.id, "offen", "erkundet",
                                grund="Erkundung laut Liste: " + " · ".join(st.erkundet), lauf_id=lauf.id)
        if st.sperre:
            await aktionen.sperren(s, o.id, st.grund, werte, jetzt, akteur, sperre=st.sperre, quelle="liste")
            liste_gesperrt += 1
    for oid, r, fuellen in p.ergaenzt:
        o = await s.get(Objekt, oid, with_for_update=True)
        if "extern_id" in fuellen:
            o.extern_id = fuellen["extern_id"][:50]
        if "eigentuemer_art" in fuellen:
            o.eigentuemer_art = fuellen["eigentuemer_art"]
        for rolle, zn, zf, ze, zt in fuellen.get("zusatz", []):
            s.add(Kontakt(id=uuid.uuid4(), objekt_id=oid, rolle=rolle, name=zn, firma=zf, email=ze, telefon=zt))
        k = (await s.execute(select(Kontakt).where(Kontakt.objekt_id == oid, Kontakt.rolle == "haupt"))).scalar_one_or_none()
        if k is None and set(fuellen) & {"email", "telefon", "name", "firma"}:
            k = Kontakt(id=uuid.uuid4(), objekt_id=oid, rolle="haupt")
            s.add(k)
        for f_ in ("email", "telefon", "name", "firma"):
            if f_ in fuellen:
                setattr(k, f_, fuellen[f_])
        o.extern_felder = {**r.extern, **(o.extern_felder or {})}  # never over what is there
        o.version += 1
        await protokolliere(s, jetzt, "objekt_ergaenzt_aus_liste", akteur, oid, vorher=None, nachher=None,
                            felder=sorted(fuellen), lauf_id=lauf.id, zeile=r.nr)
    for b in p.befunde:
        s.add(ImportBefund(id=uuid.uuid4(), lauf_id=lauf.id, zeile=b.zeile, feld=b.feld, art=b.art, code=b.code, meldung=b.meldung,
                           wert=b.wert, objekt_id=b.objekt_id))
    await s.flush()
    lauf.gesperrt = liste_gesperrt + (await sperren.anwenden(s, werte, jetzt, akteur, nur=neue_ids) if neue_ids else 0)
    geaendert = neue_ids + [oid for oid, _, _ in p.ergaenzt]
    if geaendert:
        await aktualisiere_lage(s, geaendert, jetzt, werte["erstkontakt_ab_we"], akteur)
    lauf.zusammenfassung = {"hinweise": sum(1 for b in p.befunde if b.art == "hinweis"),
                            "codes": dict(sorted({b.code: sum(1 for x in p.befunde if x.code == b.code) for b in p.befunde}.items()))}
    await protokolliere(s, jetzt, "import_lauf", akteur, None, vorher=None, nachher="abgeschlossen", lauf_id=lauf.id,
                        datei=t.dateiname, blatt=t.blatt, angenommen=len(p.neu) + len(p.ergaenzt), neu=len(p.neu),
                        ergaenzt=len(p.ergaenzt), fehler=p.fehlerzeilen, gesperrt=lauf.gesperrt, projekt_id=projekt_id)
    return lauf


# ------------------------------------------------------------- history ---

def lauf_dict(l: ImportLauf, projekt: str | None) -> dict:
    return {"id": l.id, "dateiname": l.dateiname, "blatt": l.blatt, "gestartet_am": l.gestartet_am, "von": l.von, "projekt": projekt,
            "gelesen": l.gelesen, "neu": l.neu, "ergaenzt": l.ergaenzt, "unveraendert": l.unveraendert,
            "zur_korrektur": l.zur_korrektur, "gesperrt": l.gesperrt, "hinweise": (l.zusammenfassung or {}).get("hinweise", 0)}


async def laeufe(s: AsyncSession) -> list[dict]:
    rows = (await s.execute(select(ImportLauf, Projekt.name).outerjoin(Projekt, Projekt.id == ImportLauf.projekt_id)
                            .order_by(ImportLauf.gestartet_am.desc()))).all()
    return [lauf_dict(l, name) for l, name in rows]


async def befunde(s: AsyncSession, lauf_id: uuid.UUID, *, art: str | None = None, code: str | None = None, q: str | None = None,
                  offset: int = 0, limit: int = 200) -> dict:
    if await s.get(ImportLauf, lauf_id) is None:
        raise Abgelehnt("nicht_gefunden", "Diesen Import-Lauf gibt es nicht.", 404)
    qq = select(ImportBefund).where(ImportBefund.lauf_id == lauf_id)
    if art in ("fehler", "hinweis"):
        qq = qq.where(ImportBefund.art == art)
    if code:
        qq = qq.where(ImportBefund.code == code)
    if q and q.strip():
        t = f"%{q.strip()}%"
        qq = qq.where((ImportBefund.wert.ilike(t)) | (ImportBefund.meldung.ilike(t)) | (cast(ImportBefund.zeile, String).like(t)))
    gesamt = (await s.execute(select(func.count()).select_from(qq.subquery()))).scalar_one()
    rows = (await s.execute(qq.order_by(ImportBefund.zeile, ImportBefund.feld).offset(offset).limit(limit))).scalars().all()
    return {"gesamt": gesamt, "items": [{"zeile": b.zeile, "feld": b.feld, "feld_text": FELD[b.feld].label if b.feld in FELD else b.feld,
                                         "art": b.art, "code": b.code, "meldung": b.meldung, "wert": b.wert, "objekt_id": b.objekt_id} for b in rows]}

