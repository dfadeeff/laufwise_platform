"""Wire contracts of the API."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel


class StatusZahl(BaseModel):
    status: str
    label: str
    phase: str
    anzahl: int


class Ereignis(BaseModel):
    zeit: datetime
    art: str
    akteur: str
    objekt_id: uuid.UUID | None
    adresse: str | None


class AufwandZeile(BaseModel):
    leitungsweg: str
    anzahl: int
    aufwand_stunden_mittel: float | None
    we_mittel: float | None


class Uebersicht(BaseModel):
    stand: datetime
    objekte_gesamt: int
    we_gesamt: int
    status: list[StatusZahl]
    termine_heute: int
    woche: dict[str, int]  # buchungs-status → anzahl, diese Woche
    erkundungen_ohne_ergebnis: int
    aufwand: list[AufwandZeile]
    ereignisse: list[Ereignis]


class ProjektKarte(BaseModel):
    id: uuid.UUID
    name: str
    gebiet: str
    haupt_id: uuid.UUID | None
    frist: date | None = None
    objekte: int
    we: int
    status: dict[str, int]
    projekt_status: str = "aktiv"


class ObjektZeile(BaseModel):
    id: uuid.UUID
    projekt_id: uuid.UUID
    strasse: str
    plz: str
    ort: str
    we: int
    status: str
    status_grund: str | None
    kontakt: str | None
    eigentuemer_art: str
    # list extras (audit 06 #12); empty in places that do not compute them
    lage_text: str | None = None
    erkundung_status: str | None = None
    sperre: str | None = None
    sperre_text: str | None = None
    termin: dict | None = None  # next live appointment: art, status, beginnt, ressource
    aufwand_stunden: float | None = None


class ObjektSeite(BaseModel):
    gesamt: int
    items: list[ObjektZeile]
    zaehler: dict[str, int] = {}


class KontaktOut(BaseModel):
    rolle: str
    name: str | None
    firma: str | None
    email: str | None
    telefon: str | None


class BuchungOut(BaseModel):
    id: uuid.UUID
    art: str
    status: str
    beginnt: datetime
    endet: datetime
    ressource: str
    status_vor_konflikt: str | None = None


class ErkundungOut(BaseModel):
    erfasst_am: datetime
    leitungsweg: str | None
    geschosse: int | None
    we_bestaetigt: int | None
    aufwand_stunden: float | None
    notiz: str | None
    zugang_keller: bool | None = None
    zugang_treppenhaus: bool | None = None
    zugang_wohnung: bool | None = None
    eigentuemer_art: str | None = None
    aufwand_vorschlag: float | None = None
    aufwand_vorschlag_quelle: str | None = None
    erfasst_ueber: str | None = None
    erfasst_von: str | None = None


class KlaerfallOut(BaseModel):
    id: uuid.UUID
    grund: str
    text: str | None
    offen: bool
    erstellt_am: datetime
    erledigt_am: datetime | None
    erledigt_durch: str | None


class MailOut(BaseModel):
    id: uuid.UUID
    art: str
    empfaenger: str | None
    betreff: str | None
    text: str | None
    status: str
    grund: str | None
    erstellt_am: datetime
    faellig_am: datetime | None
    gesendet_am: datetime | None
    quelle: str
    hat_ics: bool = False
    hat_html: bool = False
    anhaenge: list[str] = []


class VerlaufOut(BaseModel):
    zeit: datetime
    art: str
    akteur: str
    vorher: str | None
    nachher: str | None
    quelle: str


class ObjektDetail(ObjektZeile):
    projekt: str
    extern_id: str | None
    extern_felder: dict
    quelle_blatt: str | None
    kontakte: list[KontaktOut]
    buchungen: list[BuchungOut]
    erkundungen: list[ErkundungOut]
    verlauf: list[VerlaufOut]
    version: int
    lage: str
    lage_text: str
    lage_seit: datetime | None
    lage_durch: str | None
    erkundung_status: str
    vorgang_status: str = "neu"
    erkundung_ergebnis: str
    sperre: str | None
    sperre_text: str | None
    sperre_quelle: str | None
    mail_unzustellbar: bool
    klaerfaelle: list[KlaerfallOut]
    mails: list[MailOut]
    installation_status: str = "gesperrt"
    warum: str | None = None  # why nothing happens to this object (audit 06 #30)
    gleicher_kontakt: dict = {}  # other objects with the same main mail address


class RessourceOut(BaseModel):
    id: uuid.UUID
    art: str
    name: str
    email: str | None
    kalender_verbunden: bool
    m365_kalender: str | None = None
    mobil: str | None = None
    arbeitstage: list[int]
    beginn_minute: int
    stunden_je_tag: int
    aktiv: bool
    zeitplan: list[dict] | None = None
    arbeitszeit: str = ""


