import { useEffect, useState } from "react";

export type StatusZahl = { status: string; label: string; phase: string; anzahl: number };
export type Ereignis = { zeit: string; art: string; akteur: string; objekt_id: string | null; adresse: string | null };
export type AufwandZeile = { leitungsweg: string; anzahl: number; aufwand_stunden_mittel: number | null; we_mittel: number | null };
export type Uebersicht = {
  stand: string; objekte_gesamt: number; we_gesamt: number; status: StatusZahl[]; termine_heute: number;
  woche: Record<string, number>; erkundungen_ohne_ergebnis: number; aufwand: AufwandZeile[]; ereignisse: Ereignis[];
};
export type ProjektKarte = { id: string; name: string; gebiet: string; haupt_id: string | null; frist: string | null; objekte: number; we: number; status: Record<string, number>; projekt_status?: string };
export type ObjektZeile = {
  id: string; projekt_id: string; strasse: string; plz: string; ort: string; we: number; status: string;
  status_grund: string | null; kontakt: string | null; eigentuemer_art: string;
  lage_text?: string | null; erkundung_status?: string | null; sperre?: string | null; sperre_text?: string | null;
  termin?: { art: string; status: string; beginnt: string; ressource: string } | null; aufwand_stunden?: number | null;
};
export type ObjektSeite = { gesamt: number; items: ObjektZeile[]; zaehler: Record<string, number> };
export type Kontakt = { rolle: string; name: string | null; firma: string | null; email: string | null; telefon: string | null };
export type BuchungOut = { id: string; art: string; status: string; beginnt: string; endet: string; ressource: string; status_vor_konflikt?: string | null };
export type ErkundungOut = {
  erfasst_am: string; leitungsweg: string | null; geschosse: number | null; we_bestaetigt: number | null; aufwand_stunden: number | null;
  notiz: string | null; zugang_keller: boolean | null; zugang_treppenhaus: boolean | null; zugang_wohnung: boolean | null;
  eigentuemer_art: string | null; aufwand_vorschlag: number | null; aufwand_vorschlag_quelle: string | null;
  erfasst_ueber: string | null; erfasst_von: string | null;
};
export type Klaerfall = { id: string; grund: string; text: string | null; offen: boolean; erstellt_am: string; erledigt_am: string | null; erledigt_durch: string | null };
export type Mail = {
  id: string; art: string; empfaenger: string | null; betreff: string | null; text: string | null; status: string; grund: string | null;
  erstellt_am: string; faellig_am: string | null; gesendet_am: string | null; quelle: string; hat_ics: boolean; hat_html?: boolean; anhaenge?: string[];
};
export type PostausgangZeile = Mail & { objekt_id: string | null; adresse: string | null; referenz: string | null };
export type PostausgangSeite = { gesamt: number; zaehler: Record<string, number>; items: PostausgangZeile[] };
export type Slot = { ressource_id: string; ressource: string; beginnt: string; endet: string; grund: string };
export type Vorschau = {
  moeglich: boolean; satz: string; empfaenger: string | null; vorschlag: Slot | null; bisher: string | null;
  hinweise: string[]; bestaetigung: string | null; version: number;
};
export type Tageslink = { id: string; tag: string; gueltig_ab: string; gueltig_bis: string; gesperrt_am: string | null; gesendet_am: string | null; aenderungen?: number; aktiv: boolean; termine: number; link: string | null };
export type VerlaufOut = { zeit: string; art: string; akteur: string; vorher: string | null; nachher: string | null; quelle: string };
export type ObjektDetail = ObjektZeile & {
  vorgang_status?: string;
  projekt: string; extern_id: string | null; extern_felder: Record<string, string>; quelle_blatt: string | null;
  kontakte: Kontakt[]; buchungen: BuchungOut[]; erkundungen: ErkundungOut[]; verlauf: VerlaufOut[];
  version: number; lage: string; lage_text: string; lage_seit: string | null; lage_durch: string | null;
  erkundung_status: string; erkundung_ergebnis: string; sperre: string | null; sperre_text: string | null;
  sperre_quelle: string | null; mail_unzustellbar: boolean; klaerfaelle: Klaerfall[]; mails: Mail[];
  installation_status?: string; warum?: string | null;
  gleicher_kontakt?: { email: string | null; gesamt: number; objekte: { id: string; adresse: string; we: number; status: string }[] };
};
export type Ressource = { id: string; art: string; name: string; email: string | null; kalender_verbunden: boolean; m365_kalender?: string | null; mobil?: string | null; arbeitstage: number[]; beginn_minute: number; stunden_je_tag: number; aktiv: boolean; zeitplan?: Tag[] | null; arbeitszeit?: string };
export type Tag = { tag: number; von: number; bis: number; pausen: [number, number][] };
export type KalenderEintrag = { id: string; art: string; status: string; beginnt: string; endet: string; ressource_id: string; ressource: string; objekt_id: string; adresse: string; ort: string; we: number;
  plz?: string; projekt?: string; tage?: string[]; personenstunden?: number | null; erledigt?: boolean };
export type KalenderAntwort = { art: string | null; von: string; bis: string; eintraege: KalenderEintrag[]; zaehler: Record<string, number>; plz: string[];
  tage: KapTag[]; personen: { id: string; name: string; aktiv: boolean }[] };

export async function hole<T>(pfad: string): Promise<T> {
  return antwort<T>(await fetch(`/api/v1/${pfad}`, { headers: { Accept: "application/json" } }));
}

/** A refusal from the server: `message` is a German sentence meant for the user. */
export class ApiFehler extends Error {
  code: string;
  status: number;
  felder: Record<string, string>;
  constructor(status: number, code: string, message: string, felder: Record<string, string> = {}) {
    super(message);
    this.status = status; this.code = code; this.felder = felder;
  }
}

export type Ich = { name: string; email: string; rolle: "admin" | "buero"; anmeldung: boolean; vier_augen: boolean; vorschau?: boolean };

/** When the session ends, from the server's headers (audit 06 wave 4); the shell warns five minutes before. */
export type SitzungsEnde = { ablauf: Date; grenze: "leerlauf" | "hoechstens" };
let sitzungsEnde: SitzungsEnde | null = null;
const beobachter = new Set<(s: SitzungsEnde) => void>();
export function beobachteSitzung(f: (s: SitzungsEnde) => void): () => void {
  beobachter.add(f);
  if (sitzungsEnde) f(sitzungsEnde);
  return () => { beobachter.delete(f); };
}

async function antwort<T>(r: Response): Promise<T> {
  const ablauf = r.headers.get("X-Sitzung-Ablauf");
  if (ablauf) {
    sitzungsEnde = { ablauf: new Date(ablauf), grenze: r.headers.get("X-Sitzung-Grenze") === "hoechstens" ? "hoechstens" : "leerlauf" };
    beobachter.forEach((f) => f(sitzungsEnde!));
  }
  if (r.status === 401 && r.url.includes("/api/v1/")) {
    // session over: to Microsoft and back to this page
    window.location.href = `/anmelden?ziel=${encodeURIComponent(window.location.pathname + window.location.search)}`;
    return new Promise<T>(() => {});
  }
  if (r.status === 204) return undefined as T;
  const body = await r.json().catch(() => null);
  if (!r.ok) {
    const e = body?.error;
    if (e) throw new ApiFehler(r.status, e.code, e.message, e.felder ?? {});
    throw new ApiFehler(r.status, "fehler", typeof body?.detail === "string" ? body.detail : "Das hat nicht geklappt. Bitte noch einmal versuchen.");
  }
  return body as T;
}

/** Write call. `basis` is "/api/v1" for the office, "/api/public" for the link pages. */
export async function sende<T>(methode: "POST" | "PUT" | "DELETE", pfad: string, body?: unknown, basis = "/api/v1"): Promise<T> {
  const r = await fetch(`${basis}/${pfad}`, {
    method: methode, headers: { "Content-Type": "application/json", Accept: "application/json", "X-TLI": "1" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const out = await antwort<T>(r);
  window.dispatchEvent(new Event(GEAENDERT));  // counters in the shell follow every successful write
  return out;
}

export const GEAENDERT = "tli:geaendert";

export async function holeOeffentlich<T>(pfad: string): Promise<T> {
  return antwort<T>(await fetch(`/api/public/${pfad}`, { headers: { Accept: "application/json" } }));
}

export function useDaten<T>(pfad: string | null, neu = 0): { daten: T | null; fehler: string | null; laedt: boolean } {
  const [stand, setStand] = useState<{ daten: T | null; fehler: string | null; pfad: string | null }>({ daten: null, fehler: null, pfad: null });
  useEffect(() => {
    if (pfad === null) return;
    let aktiv = true;
    hole<T>(pfad).then(
      (daten) => aktiv && setStand({ daten, fehler: null, pfad }),
      (e: Error) => aktiv && setStand({ daten: null, fehler: e.message, pfad }),
    );
    return () => { aktiv = false; };
  }, [pfad, neu]);
  return { daten: stand.daten, fehler: stand.fehler, laedt: pfad !== null && stand.pfad !== pfad };
}

export type PlanZeile = { objekt_id: string; adresse: string; we: number; empfaenger: string; beginnt: string; erkunder: string; grund: string };
export type Entwurf = {
  projekt: string; kandidaten: number; geplant: number; mails: number; anrufliste: number;
  uebersprungen: { grund: string; anzahl: number; satz: string }[]; je_tag: Record<string, number>;
  empfaenger_spitze: { empfaenger: string; objekte: number }[]; erste_mail: string; frist: string | null;
  plan_hash: string; gebuendelt: boolean; hinweise: string[]; plan: PlanZeile[];
};
export type Lauf = { lauf: string; nr: string; terminart: string; titel: string; objekte: number; aktiv: number; seit: string; freigegeben_von: string | null;
  gestoppt: number; gestoppt_am: string | null; offene_vorschlaege: number; mails_draussen: number };
export type Dauerlauf = Record<string, { max_je_tag: number; horizont_tage: number; freigegeben_von: string; seit: string; letzter_lauf: string | null;
  gueltig?: boolean; statistik?: { tage: number; objekte: number; laufen: number; gebucht: number; antwort: number; gestoppt: number } }>;
export type Abwesenheit = { id: string; von: string; bis: string; grund: string | null };

export type Fall = {
  id: string; version: number; objekt_id: string | null; grund: string; grund_text: string; text: string | null;
  erstellt_am: string; wartet_stunden: number; ueberfaellig: boolean; zurueck_bis: string | null; adresse: string | null;
  we: number | null; lage_text: string | null; sperre: string | null; kontakt: string | null; telefon: string | null;
  email: string | null; nachricht_id: string | null; antwort_auszug: string | null; sammel_objekte: { id: string; adresse?: string }[]; wiederholt?: number;
};
export type FallSeite = { gesamt: number; items: Fall[]; zaehler: Record<string, number> };
export type AnrufEintrag = {
  objekt_id: string; adresse: string; we: number; aufgabe: string; prioritaet: number; termin_am: string | null;
  wartet_stunden: number; lage_text: string | null; versuche: number; letzter_versuch: string | null; letztes_ergebnis: string | null;
};
export type AnrufGruppe = { telefon: string | null; kontakt: string | null; eintraege: AnrufEintrag[] };
export type Heute = {
  datum: string; stand: string; antworten: Fall[]; antworten_gesamt: number; anrufe: AnrufGruppe[]; anrufe_gesamt: number; excel_fragen: number; assistent_offen: number;
  anrufe_ohne_telefon: number; klaerfaelle_offen: number; klaerfaelle_gesperrt: number; klaerfaelle_zurueckgestellt: number;
  erkundungen_heute: { objekt_id: string; beginnt: string; endet: string; adresse: string; we: number; erkunder: string; mobil?: string | null; ergebnis: string }[];
  installationen_heute: { objekt_id: string; beginnt: string; endet: string; adresse: string; we: number; trupp: string; erledigt: boolean }[];
  erkundungen_morgen: number; ergebnisse_fehlen: number; unzugeordnet: number; unzugeordnet_aelteste_tage: number | null;
  unzugeordnet_aelter_drei_tage: number; fehlt: { code: string; satz: string; ziel: string | null }[]; postausgang_wartet: number; zusagen_woche: number; support_offen: number;
};
export type EingangZeile = {
  id: string; version: number; empfangen_am: string; absender: string | null; betreff: string | null; klassifikation: string;
  klassifikation_text: string; zuordnung: string; zuordnung_text: string; sichtung: string | null; quarantaene_grund: string | null;
  hat_text: boolean; objekt_id: string | null; adresse: string | null;
};
export type EingangSeite = { gesamt: number; zaehler: Record<string, number>; items: EingangZeile[] };
export type NachrichtText = { verfuegbar: boolean; text: string | null; zitat: string | null; hinweis: string | null };

export type ProjektVoll = {
  id: string; name: string; gebiet: string; haupt_id: string | null; status: "aktiv" | "abgeschlossen" | "archiviert"; status_text: string;
  ruht_seit: string | null; version: number; frist: string | null; unterprojekte: number; erkunder: string[]; objekte: number; we: number;
  status_zahlen: Record<string, number>; erkundung: Record<string, number>; installation: Record<string, number>; warten_auf_termin: number; termine_kommend: number;
  vorschlaege_offen: number; klaerfaelle_offen: number; gesperrt?: Record<string, number>;
};
export type HauptFolgen = { projekt: string; ziel: string | null; vorschlaege: number; termine: number; erkunder_vorher: string[]; erkunder_nachher: string[]; stand: string };
export type StatusFolgen = {
  projekt: string; von: string; nach: string; unterprojekte: number; warten_auf_termin: number; laufende_erinnerungen: number;
  vorschlaege: number; termine: number; klaerfaelle_offen: number; stand: string;
};

export type KapTag = { datum: string; kapazitaet_we: number; belegt_we: number; kapazitaet_objekte: number; belegt_objekte: number };
