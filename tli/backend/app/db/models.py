"""Tables (ARCHITECTURE.md §6).

An object's state is four independent dimensions (Erkundung, Vorgang, Kontaktsperre, Klärfall) plus
its bookings. `status` and `lage` are *derived* from them by `domain.lage.leite_ab` and stored only so
lists can filter fast; every write path recomputes them (docs/paritaet/02 §2b)."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _id() -> uuid.UUID:
    return uuid.uuid4()


class Projekt(Base):
    __tablename__ = "projekt"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    gebiet: Mapped[str] = mapped_column(String(100))  # Stadt: Duisburg, Krefeld, Oberhausen
    haupt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projekt.id"))
    frist: Mapped[date | None] = mapped_column(Date)  # „Terminiert bis“ (moves to the import list in block C)
    status: Mapped[str] = mapped_column(String(20), default="aktiv", server_default="aktiv")  # aktiv | abgeschlossen | archiviert
    ruht_seit: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # set while not aktiv
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class Objekt(Base):
    __tablename__ = "objekt"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    projekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("projekt.id"), index=True)
    import_lauf_id: Mapped[uuid.UUID | None] = mapped_column(index=True)  # the import run that brought it in (no FK: runs may go)
    strasse: Mapped[str] = mapped_column(String(200))
    plz: Mapped[str] = mapped_column(String(10), index=True)
    ort: Mapped[str] = mapped_column(String(100))
    we: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(40), index=True)  # abgeleitet, grob (Pipeline)
    status_grund: Mapped[str | None] = mapped_column(Text)
    lage: Mapped[str] = mapped_column(String(40), index=True, default="noch_nicht_angeschrieben")  # abgeleitet, fein
    lage_seit: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lage_durch: Mapped[str | None] = mapped_column(String(120))
    # --- die Zustandsdimensionen (Wahrheit) ---
    erkundung_status: Mapped[str] = mapped_column(String(20), default="offen")  # offen|in_terminierung|terminiert|erkundet|nicht_noetig
    # gesperrt (wartet auf Freigabe) | offen | in_terminierung | terminiert | erledigt | zugang_gescheitert
    installation_status: Mapped[str] = mapped_column(String(20), default="gesperrt", index=True)
    installation_freigegeben_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    erkundung_ergebnis: Mapped[str] = mapped_column(String(20), default="offen")  # offen|erfasst|kein_zugang|nicht_noetig
    vorgang_status: Mapped[str] = mapped_column(String(30), default="neu")  # neu|kontakt_ungueltig|abgelehnt|eskaliert|…
    sperre: Mapped[str | None] = mapped_column(String(30))  # Kontaktsperre-Grund, None = frei
    sperre_text: Mapped[str | None] = mapped_column(Text)
    sperre_quelle: Mapped[str | None] = mapped_column(String(10))  # hand | liste | abgleich
    mail_unzustellbar: Mapped[bool] = mapped_column(Boolean, default=False)
    version: Mapped[int] = mapped_column(Integer, default=1)
    eigentuemer_art: Mapped[str] = mapped_column(String(30), default="unbekannt")
    extern_id: Mapped[str | None] = mapped_column(String(50), index=True)  # OXG-Objekt-ID
    extern_felder: Mapped[dict] = mapped_column(JSON, default=dict)  # Zeile der OXG-Liste, unverändert
    quelle_blatt: Mapped[str | None] = mapped_column(String(200))
    geaendert_am: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    kontakte: Mapped[list[Kontakt]] = relationship(back_populates="objekt", cascade="all, delete-orphan")


class Kontakt(Base):
    __tablename__ = "kontakt"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), index=True)
    rolle: Mapped[str] = mapped_column(String(40))  # haupt, eigentuemer, verwalter, …
    name: Mapped[str | None] = mapped_column(String(300))
    firma: Mapped[str | None] = mapped_column(String(300))
    email: Mapped[str | None] = mapped_column(String(320), index=True)
    telefon: Mapped[str | None] = mapped_column(String(60))

    objekt: Mapped[Objekt] = relationship(back_populates="kontakte")


class Ressource(Base):
    """Ein Erkunder oder ein Trupp — mit eigenem Kalender (ADR-0002)."""

    __tablename__ = "ressource"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    art: Mapped[str] = mapped_column(String(20))  # erkunder | trupp
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320))
    mobil: Mapped[str | None] = mapped_column(String(40))  # optional, for the office to reach the Erkunder
    m365_kalender: Mapped[str | None] = mapped_column(String(320))  # set once TLI grants access
    arbeitstage: Mapped[list] = mapped_column(JSON, default=lambda: [1, 2, 3, 4, 5])
    beginn_minute: Mapped[int] = mapped_column(Integer, default=540)
    stunden_je_tag: Mapped[int] = mapped_column(Integer, default=9)
    zeitplan: Mapped[list | None] = mapped_column(JSON)  # [{tag, von, bis, pausen}] per weekday; None = start + hours
    aktiv: Mapped[bool] = mapped_column(default=True)


class Abwesenheit(Base):
    __tablename__ = "abwesenheit"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    ressource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ressource.id"), index=True)
    von: Mapped[date] = mapped_column(Date)
    bis: Mapped[date] = mapped_column(Date)
    grund: Mapped[str | None] = mapped_column(String(200))


class Buchung(Base):
    """Ein Termin. Truth lives here; Outlook mirrors it (ADR-0002 D2)."""

    __tablename__ = "buchung"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), index=True)
    ressource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ressource.id"), index=True)
    art: Mapped[str] = mapped_column(String(20))  # erkundung | installation | vorbau
    beginnt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    endet: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20))  # vorgeschlagen | bestaetigt | abgesagt | erledigt | konflikt
    outlook_event_id: Mapped[str | None] = mapped_column(String(300))
    version: Mapped[int] = mapped_column(Integer, default=1)
    reserviert_bis: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # Antwortfrist eines Vorschlags
    abgesagt_grund: Mapped[str | None] = mapped_column(String(200))
    status_vor_konflikt: Mapped[str | None] = mapped_column(String(20))
    # the calendar event this appointment continues after a move (the first booking's id); None: its own id
    kalender_uid: Mapped[str | None] = mapped_column(String(80))
    tage: Mapped[list | None] = mapped_column(JSON)  # installation: ISO dates of the working days it covers
    personenstunden: Mapped[float | None] = mapped_column(Float)
    zugang_bestaetigt_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # Optimierung §15
    zugang_bestaetigt_von: Mapped[str | None] = mapped_column(String(120))
    rueckmeldung: Mapped[dict | None] = mapped_column(JSON)  # erledigt / zugang_gescheitert, from the Trupp
    ausgehaengt_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Double booking is impossible by construction: an exclusion constraint over the live statuses
    # (migration 0002). `konflikt` marks overlaps inherited from Cockpit; they sit outside it.
    __table_args__ = (Index("ix_buchung_ressource_beginnt", "ressource_id", "beginnt"),)


LIVE_BUCHUNG = ("vorgeschlagen", "bestaetigt", "erledigt")


class AufwandTabelle(Base):
    """An experience table (audit 06 #18). A proposal counts only once released; releasing retires the previous one."""
    __tablename__ = "aufwand_tabelle"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    nummer: Mapped[int] = mapped_column(Integer, unique=True)
    status: Mapped[str] = mapped_column(String(20))  # vorschlag | freigegeben | abgeloest | verworfen
    zeilen_gelesen: Mapped[int] = mapped_column(Integer)
    tatsaechlich: Mapped[int] = mapped_column(Integer)  # objects with hours reported back by the Trupp
    geschaetzt: Mapped[int] = mapped_column(Integer)  # objects with the surveyor's estimate only
    zellen: Mapped[list] = mapped_column(JSON)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    erstellt_von: Mapped[str] = mapped_column(String(120))
    entschieden_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entschieden_von: Mapped[str | None] = mapped_column(String(120))


class Erkundung(Base):
    """Was der Erkunder vor Ort festgestellt hat."""

    __tablename__ = "erkundung"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), index=True)
    erfasst_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    leitungsweg: Mapped[str | None] = mapped_column(String(30))
    geschosse: Mapped[int | None] = mapped_column(Integer)
    we_bestaetigt: Mapped[int | None] = mapped_column(Integer)
    aufwand_stunden: Mapped[float | None]
    notiz: Mapped[str | None] = mapped_column(Text)
    zugang_keller: Mapped[bool | None] = mapped_column(Boolean)
    zugang_treppenhaus: Mapped[bool | None] = mapped_column(Boolean)
    zugang_wohnung: Mapped[bool | None] = mapped_column(Boolean)
    eigentuemer_art: Mapped[str | None] = mapped_column(String(30))
    aufwand_vorschlag: Mapped[float | None] = mapped_column(Float)
    aufwand_vorschlag_quelle: Mapped[str | None] = mapped_column(String(20))
    erfasst_ueber: Mapped[str | None] = mapped_column(String(20))  # tageslink | buero | cockpit
    erfasst_von: Mapped[str | None] = mapped_column(String(120))


class Protokoll(Base):
    """Append-only. There is no update or delete path for this table anywhere in the code."""

    __tablename__ = "protokoll"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    zeit: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    art: Mapped[str] = mapped_column(String(60), index=True)
    akteur: Mapped[str] = mapped_column(String(100))
    objekt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("objekt.id"), index=True)
    vorher: Mapped[str | None] = mapped_column(Text)
    nachher: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    quelle: Mapped[str] = mapped_column(String(20), default="tli")  # tli | cockpit (Archiv-Import)


class Einsatzfenster(Base):
    """Wann ein Erkunder für welche Projekte buchbar ist. Ein Hauptprojekt schließt Teilprojekte ein."""

    __tablename__ = "einsatzfenster"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    ressource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ressource.id"), index=True)
    gueltig_von: Mapped[date] = mapped_column(Date)
    gueltig_bis: Mapped[date | None] = mapped_column(Date)
    wochentage: Mapped[list] = mapped_column(JSON)  # ISO 1=Mo … 7=So (Cockpit mischte 0=So und 1=Mo)
    beginn_minute: Mapped[int] = mapped_column(Integer)
    ende_minute: Mapped[int] = mapped_column(Integer)
    projekt_ids: Mapped[list] = mapped_column(JSON, default=list)
    aktiv: Mapped[bool] = mapped_column(Boolean, default=True)


class Feiertag(Base):
    __tablename__ = "feiertag"
    datum: Mapped[date] = mapped_column(Date, primary_key=True)
    bezeichnung: Mapped[str] = mapped_column(String(100))


class Einstellungen(Base):
    """Eine Zeile je Mandant (hier: TLI). Werte als JSON, Schlüssel siehe domain/einstellungen.py."""

    __tablename__ = "einstellungen"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    werte: Mapped[dict] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, default=1)


class Vorlage(Base):
    __tablename__ = "vorlage"
    art: Mapped[str] = mapped_column(String(40), primary_key=True)  # erkundung_anfrage, …
    betreff: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    freigegeben: Mapped[bool] = mapped_column(Boolean, default=False)
    freigegeben_von: Mapped[str | None] = mapped_column(String(120))
    geaendert_am: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VorlageVersion(Base):
    """Every saved text of a template. A change always withdraws the approval (Cockpit F13)."""
    __tablename__ = "vorlage_version"
    art: Mapped[str] = mapped_column(String(40), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    betreff: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    gespeichert_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    gespeichert_von: Mapped[str] = mapped_column(String(120))
    freigegeben_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    freigegeben_von: Mapped[str | None] = mapped_column(String(120))


class Buchungslink(Base):
    """The owner's link. Only the SHA-256 of the token is stored; the token itself exists only in the mail."""

    __tablename__ = "buchungslink"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    gueltig_bis: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    entwertet_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    art: Mapped[str] = mapped_column(String(20), default="erkundung")  # erkundung | installation


class Leiter(Base):
    """Where an object's mail ladder stands. One row per object and Terminart."""

    __tablename__ = "leiter"
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), primary_key=True)
    art: Mapped[str] = mapped_column(String(20), primary_key=True)  # erkundung | installation
    runde: Mapped[int] = mapped_column(Integer, default=1)  # 1 = erste Anfrage, 2 = nach Erneuerung …
    stufe: Mapped[int] = mapped_column(Integer, default=0)  # 0 Anfrage, 1 Erinnerung 1, 2 Erinnerung 2
    naechste_faellig: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    beendet: Mapped[str | None] = mapped_column(String(40))  # gebucht|antwort|sperre|gestoppt|am_limit|…
    lauf: Mapped[str | None] = mapped_column(String(40), index=True)  # Terminplan run, "einzeln-<id>" for one-offs
    aktualisiert_am: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Postausgang(Base):
    """Every mail the system would send. Until M365 is connected nothing leaves: the row *is* the mail."""

    __tablename__ = "postausgang"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    art: Mapped[str] = mapped_column(String(40), index=True)
    objekt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("objekt.id"), index=True)
    empfaenger: Mapped[str | None] = mapped_column(String(320))
    betreff: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), index=True)  # wartet|zurueckgestellt|simuliert|gesendet|ueberholt|blockiert
    grund: Mapped[str | None] = mapped_column(Text)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    faellig_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gesendet_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    schluessel: Mapped[str | None] = mapped_column(String(200), unique=True)  # Idempotenz
    quelle: Mapped[str] = mapped_column(String(20), default="tli")
    anhang_ics: Mapped[str | None] = mapped_column(Text)
    anhaenge: Mapped[list | None] = mapped_column(JSON)  # [{name, content_type, daten (base64)}], made when queued
    # Stage 4: the draft in termin@ and its Internet-Message-ID — stored before sending, so a crash can only
    # ever re-check, never send twice. `sendet`/`unbestaetigt` are in flight; see app/vorgang/versand_m365.py.
    graph_entwurf_id: Mapped[str | None] = mapped_column(Text)
    internet_message_id: Mapped[str | None] = mapped_column(Text, unique=True)
    sendeversuche: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    html: Mapped[str | None] = mapped_column(Text)  # the same mail laid out (audit 06 #7); text stays the record
    # objekt_id is the first object; a Sammelmail lists all of them in postausgang_objekt.


class Logo(Base):
    """Left: network operator, right: company. PNG up to 300 kB goes into the mail head; SVG only on documents."""
    __tablename__ = "logo"
    pos: Mapped[str] = mapped_column(String(10), primary_key=True)
    content_type: Mapped[str] = mapped_column(String(40))
    daten: Mapped[bytes] = mapped_column(LargeBinary)
    sha256: Mapped[str] = mapped_column(String(64))
    geaendert_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    geaendert_von: Mapped[str] = mapped_column(String(120))


class PostausgangObjekt(Base):
    __tablename__ = "postausgang_objekt"
    postausgang_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("postausgang.id", ondelete="CASCADE"), primary_key=True)
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), primary_key=True, index=True)


class Klaerfall(Base):
    __tablename__ = "klaerfall"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    objekt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("objekt.id"), index=True)
    grund: Mapped[str] = mapped_column(String(60), index=True)
    text: Mapped[str | None] = mapped_column(Text)
    offen: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    erledigt_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    erledigt_durch: Mapped[str | None] = mapped_column(String(120))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    quelle: Mapped[str] = mapped_column(String(20), default="tli")
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    zurueck_bis: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # snoozed: off the lists until then
    nachricht_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("eingang.id"), index=True)  # the reply that opened it


class Eingang(Base):
    """A mail that arrived in termin@. Until M365 is connected only the Cockpit archive fills this."""

    __tablename__ = "eingang"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    empfangen_am: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    absender: Mapped[str | None] = mapped_column(String(320))
    betreff: Mapped[str | None] = mapped_column(Text)
    klassifikation: Mapped[str] = mapped_column(String(20), index=True)  # reply|calendar_reply|auto_reply|bounce|intern|quarantaene
    zuordnung: Mapped[str] = mapped_column(String(20))  # in_reply_to|references|booking_token|calendar_uid|dsn|referenz|none|von_hand
    objekt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("objekt.id"), index=True)
    sichtung: Mapped[str | None] = mapped_column(String(20))  # None | zugeordnet | kein_objekt (by hand)
    gesichtet_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gesichtet_durch: Mapped[str | None] = mapped_column(String(120))
    quarantaene_grund: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    zitat: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    quelle: Mapped[str] = mapped_column(String(20), default="tli")
    # Stage 4: read from termin@ — the Internet-Message-ID makes reading the same mail twice a no-op.
    internet_message_id: Mapped[str | None] = mapped_column(Text, unique=True)


class KalenderBelegt(Base):
    """Busy time in a resource's Outlook calendar that is not one of our bookings (holiday, doctor, other work).
    A snapshot, replaced on every calendar sync; the planner treats it like a booking (ADR-0002 D2 inbound)."""

    __tablename__ = "kalender_belegt"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    ressource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ressource.id"), index=True)
    beginnt: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    endet: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExcelZiel(Base):
    """One sheet of a customer Excel list in SharePoint that we write status into (stage 4d)."""

    __tablename__ = "excel_ziel"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    name: Mapped[str] = mapped_column(String(300))
    web_url: Mapped[str] = mapped_column(Text)
    drive_id: Mapped[str] = mapped_column(String(200))
    item_id: Mapped[str] = mapped_column(String(200))
    blatt: Mapped[str] = mapped_column(String(200))
    anker_spalte: Mapped[str] = mapped_column(String(200), default="OXG Object ID")
    regeln: Mapped[list] = mapped_column(JSON, default=list)  # [{spalte, feld, format, eigen}]
    farben: Mapped[dict] = mapped_column(JSON, default=dict)  # bedeutung → hex
    farben_aktiv: Mapped[bool] = mapped_column(Boolean, default=False)
    aktiv: Mapped[bool] = mapped_column(Boolean, default=False)
    regeln_stand: Mapped[int] = mapped_column(Integer, default=1)  # bumped by every rule change
    vorschau_stand: Mapped[int | None] = mapped_column(Integer)  # the rules the last preview was made for
    vorschau_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    vorschau: Mapped[dict | None] = mapped_column(JSON)
    gelesen_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    geschrieben_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    letzter_fehler: Mapped[str | None] = mapped_column(Text)
    fehler_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, default=1)


class ExcelZelle(Base):
    """What we last wrote into a cell (feld = rule field or `zeilenfarbe`): a value still equal to it is ours."""

    __tablename__ = "excel_zelle"
    ziel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("excel_ziel.id"), primary_key=True)
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), primary_key=True)
    feld: Mapped[str] = mapped_column(String(40), primary_key=True)
    wert: Mapped[str | None] = mapped_column(Text)
    geschrieben_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExcelKonflikt(Base):
    """A cell or row colour a person set differently. Waits for the office: keep Excel, or overwrite."""

    __tablename__ = "excel_konflikt"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    ziel_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("excel_ziel.id"), index=True)
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), index=True)
    feld: Mapped[str] = mapped_column(String(40))
    spalte: Mapped[str] = mapped_column(String(200))
    zelle: Mapped[str] = mapped_column(String(200))
    ist: Mapped[str | None] = mapped_column(Text)
    soll: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="offen")  # offen | excel_behalten | ueberschreiben | erledigt
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    entschieden_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entschieden_durch: Mapped[str | None] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer, default=1)


class Benutzer(Base):
    """Who may sign in (ADR-0003 D2). Invited by e-mail; the Entra object id is bound on first sign-in."""

    __tablename__ = "benutzer"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    email: Mapped[str] = mapped_column(String(320), unique=True)  # lower case
    oid: Mapped[str | None] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    rolle: Mapped[str] = mapped_column(String(20))  # admin | buero
    aktiv: Mapped[bool] = mapped_column(Boolean, default=True)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    angelegt_von: Mapped[str] = mapped_column(String(200))
    zuletzt_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, default=1)


class Sitzung(Base):
    """A signed-in browser. Only the hash of the cookie is stored."""

    __tablename__ = "sitzung"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    benutzer_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("benutzer.id"), index=True)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    zuletzt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    geraet: Mapped[str | None] = mapped_column(String(300))


class Anmeldung(Base):
    """One started sign-in: state, nonce and PKCE verifier until Microsoft sends the user back (≤ 10 min)."""

    __tablename__ = "anmeldung"
    state: Mapped[str] = mapped_column(String(64), primary_key=True)
    nonce: Mapped[str] = mapped_column(String(64))
    verifier: Mapped[str] = mapped_column(String(128))
    ziel: Mapped[str] = mapped_column(String(500))
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SyncStand(Base):
    """Where a sync with Microsoft 365 left off (the delta link of the inbox, of a calendar …)."""

    __tablename__ = "sync_stand"
    name: Mapped[str] = mapped_column(String(120), primary_key=True)
    wert: Mapped[str] = mapped_column(Text)
    aktualisiert_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class KiVorschlag(Base):
    """What the language model read in an owner's reply. A proposal for a human, never a decision (ARCHITECTURE §10).

    The model's output is stored as it came; `aktion` is derived by our own rules from `absicht` and the
    object's state, and runs only through the governed actions when a person clicks it.
    """

    __tablename__ = "ki_vorschlag"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    klaerfall_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("klaerfall.id"), index=True)
    eingang_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("eingang.id"), index=True)
    objekt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("objekt.id"), index=True)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    modell: Mapped[str] = mapped_column(String(60))
    prompt_version: Mapped[str] = mapped_column(String(20))
    absicht: Mapped[str] = mapped_column(String(30), index=True)
    eindeutig: Mapped[bool] = mapped_column(Boolean)
    ergebnis: Mapped[dict] = mapped_column(JSON)  # the model's full answer: summary, wish, new address, draft, …
    status: Mapped[str] = mapped_column(String(20), default="offen", index=True)  # offen|uebernommen|verworfen|veraltet
    entschieden_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entschieden_von: Mapped[str | None] = mapped_column(String(120))
    entscheidung: Mapped[dict | None] = mapped_column(JSON)  # what the person did, and the correction if they rejected it
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class AssistentUnterhaltung(Base):
    """One chat with the assistant. `verlauf` is the exact message list sent to the model (append-only, thinking
    blocks included); `bekannte_ids` are the objects the tools showed in it — the only ones a proposal may name."""

    __tablename__ = "assistent_unterhaltung"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    titel: Mapped[str] = mapped_column(String(120))
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    aktualisiert_am: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    erstellt_von: Mapped[str] = mapped_column(String(120))
    verlauf: Mapped[list] = mapped_column(JSON, default=list)
    bekannte_ids: Mapped[list] = mapped_column(JSON, default=list)
    laeuft_seit: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class AssistentNachricht(Base):
    """What the chat shows: the operator's question, the assistant's answer, or an error."""

    __tablename__ = "assistent_nachricht"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    unterhaltung_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assistent_unterhaltung.id"), index=True)
    rolle: Mapped[str] = mapped_column(String(20))  # operator | assistent | fehler
    text: Mapped[str] = mapped_column(Text)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    werkzeuge: Mapped[list] = mapped_column(JSON, default=list)  # [{name, eingabe, ok}] — what it looked up
    modell: Mapped[str | None] = mapped_column(String(60))
    bewertung: Mapped[dict | None] = mapped_column(JSON)  # {hilfreich, korrektur, von, am} — the office's rating of an answer


class AssistentFreigabe(Base):
    """A change the assistant proposed. Nothing happens until a person approves; then the governed action runs
    with the object version seen at proposal time, so a change in between refuses instead of acting on stale facts."""

    __tablename__ = "assistent_freigabe"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    unterhaltung_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("assistent_unterhaltung.id"), index=True)
    nachricht_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assistent_nachricht.id"), index=True)
    art: Mapped[str] = mapped_column(String(40))
    parameter: Mapped[dict] = mapped_column(JSON)
    titel: Mapped[str] = mapped_column(Text)
    zeilen: Mapped[list] = mapped_column(JSON, default=list)  # [[Feld, Wert]]
    wirkung: Mapped[str] = mapped_column(Text)
    stand: Mapped[str | None] = mapped_column(String(80))  # object version or preview hash at proposal time
    status: Mapped[str] = mapped_column(String(20), default="offen", index=True)  # offen|freigegeben|abgelehnt|abgelaufen|fehlgeschlagen
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    gilt_bis: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    entschieden_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    entschieden_von: Mapped[str | None] = mapped_column(String(120))
    ergebnis: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")


class AssistentRegel(Base):
    """A working rule the office approved („Hausverwaltung X nur telefonisch“). A hint the assistant reads —
    it does not change the import, the plan or the sending; for that there are locks and the block list."""

    __tablename__ = "assistent_regel"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    text: Mapped[str] = mapped_column(Text)
    projekt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projekt.id"))
    aktiv: Mapped[bool] = mapped_column(Boolean, default=True)
    erstellt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    freigegeben_von: Mapped[str] = mapped_column(String(120))
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    versionen: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")  # earlier wordings [{version, text, bis, von}]


class Anruf(Base):
    """One call attempt. Cockpit only had „nicht erreicht“ for one day and kept no record (01 §5.18)."""

    __tablename__ = "anruf"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    objekt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objekt.id"), index=True)
    zeit: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    telefon: Mapped[str | None] = mapped_column(String(60))
    ergebnis: Mapped[str] = mapped_column(String(20))  # erreicht|nicht_erreicht|mailbox|falsche_nummer
    notiz: Mapped[str | None] = mapped_column(Text)
    akteur: Mapped[str] = mapped_column(String(120))


class KontaktSperrliste(Base):
    """A contact that must never be written to: all projects, future imports too. Matches the main contact's
    name or company (whitespace and case ignored), its e-mail, or every e-mail of a domain (`@example.de`)."""

    __tablename__ = "kontakt_sperrliste"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    eintrag: Mapped[str] = mapped_column(String(320))
    art: Mapped[str] = mapped_column(String(10))  # name | email | domain
    notiz: Mapped[str | None] = mapped_column(Text)
    angelegt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    angelegt_von: Mapped[str] = mapped_column(String(200))


class ImportLauf(Base):
    """One confirmed import of an object list. The file is not kept; its SHA-256 and the mapping are."""

    __tablename__ = "import_lauf"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    dateiname: Mapped[str] = mapped_column(String(300))
    sha256: Mapped[str] = mapped_column(String(64))
    blatt: Mapped[str] = mapped_column(String(200))
    kopfzeile: Mapped[int] = mapped_column(Integer)
    projekt_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("projekt.id"))
    zuordnung: Mapped[dict] = mapped_column(JSON)
    gestartet_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    von: Mapped[str] = mapped_column(String(200))
    gelesen: Mapped[int] = mapped_column(Integer)
    neu: Mapped[int] = mapped_column(Integer)
    ergaenzt: Mapped[int] = mapped_column(Integer)
    unveraendert: Mapped[int] = mapped_column(Integer)
    zur_korrektur: Mapped[int] = mapped_column(Integer)
    gesperrt: Mapped[int] = mapped_column(Integer)
    zusammenfassung: Mapped[dict] = mapped_column(JSON)


class ImportBefund(Base):
    """A row of the list that needs a look: not imported (fehler) or imported with a remark (hinweis)."""

    __tablename__ = "import_befund"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    lauf_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("import_lauf.id", ondelete="CASCADE"), index=True)
    zeile: Mapped[int] = mapped_column(Integer)
    feld: Mapped[str] = mapped_column(String(40))
    art: Mapped[str] = mapped_column(String(10))  # fehler | hinweis
    code: Mapped[str] = mapped_column(String(40))
    meldung: Mapped[str] = mapped_column(Text)
    wert: Mapped[str | None] = mapped_column(Text)
    objekt_id: Mapped[uuid.UUID | None] = mapped_column()


class Tagesreport(Base):
    """A frozen picture of every object on one day. A new run of the same day is a new version; none is changed."""

    __tablename__ = "tagesreport"
    __table_args__ = (UniqueConstraint("datum", "version", name="uq_tagesreport_datum_version"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    datum: Mapped[date] = mapped_column(Date)
    version: Mapped[int] = mapped_column(Integer)
    erzeugt_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    erzeugt_von: Mapped[str] = mapped_column(String(200))
    kopf: Mapped[dict] = mapped_column(JSON)
    zeilen: Mapped[bytes] = mapped_column(LargeBinary)


class Tageslink(Base):
    __tablename__ = "tageslink"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    ressource_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ressource.id"), index=True)
    tag: Mapped[date] = mapped_column(Date)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    gueltig_ab: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    gueltig_bis: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    gesperrt_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gesendet_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gesendeter_stand: Mapped[list | None] = mapped_column(JSON)  # [[buchung_id, beginnt]] the Erkunder last heard of
    aenderungen: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class SupportMeldung(Base):
    """A report to the operator. A thread, not one overwritable answer (Cockpit F22)."""
    __tablename__ = "support_meldung"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    art: Mapped[str] = mapped_column(String(20))  # stoerung | fehler | frage | wunsch
    bereich: Mapped[str] = mapped_column(String(30))
    beschreibung: Mapped[str] = mapped_column(Text)
    beispiel: Mapped[str | None] = mapped_column(Text)
    seite: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="offen")  # offen | in_arbeit | geloest
    eingegangen_am: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    frist_bis: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    geloest_am: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gemeldet_von: Mapped[str] = mapped_column(String(120))
    gemeldet_email: Mapped[str | None] = mapped_column(String(320))  # answers go there by mail (audit 06 #8)
    schluessel: Mapped[str] = mapped_column(String(64), unique=True)  # one report per submit, even on retry
    version: Mapped[int] = mapped_column(Integer, default=1)


class SupportNachricht(Base):
    __tablename__ = "support_nachricht"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=_id)
    meldung_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("support_meldung.id"), index=True)
    zeit: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    von: Mapped[str] = mapped_column(String(120))
    text: Mapped[str] = mapped_column(Text)
    status_nachher: Mapped[str | None] = mapped_column(String(20))
