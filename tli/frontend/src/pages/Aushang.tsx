import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, FileText, Printer } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten } from "../lib/api";
import { EIGENTUEMER, datum, isoTag, uhr } from "../lib/format";

type Zeile = {
  buchung_id: string; objekt_id: string; adresse: string; we: number; beginnt: string; endet: string; tage: string[]; trupp: string;
  eigentuemer_art: string; eigentuemer_quelle: string; zugang: { keller: boolean | null; treppenhaus: boolean | null; wohnung: boolean | null } | null;
  leitungsweg: string | null; ausgehaengt_am: string | null; version: number; faellig: boolean; tage_bis: number;
};
type Daten = { von: string; bis: string; vorlauf_tage: number; items: Zeile[] };

const QUELLE: Record<string, string> = { erkundung: "laut Erkundung", liste: "laut Objektliste", regel: "angenommen nach WE-Zahl", unbekannt: "keine Angabe" };
const plus = (t: number) => isoTag(new Date(Date.now() + t * 864e5));

function zugangText(z: Zeile["zugang"]) {
  if (!z) return "Zugang: noch nicht erkundet";
  if (z.keller == null && z.treppenhaus == null && z.wohnung == null) return "Zugang: keine Angabe";
  const teile = [z.keller && "Keller", z.treppenhaus && "Treppenhaus", z.wohnung && "Wohnungen"].filter(Boolean);
  return teile.length ? `Zugang: ${teile.join(", ")}` : "Zugang: nur Hauseingang";
}

/** Every confirmed installation with its notice for the residents: print, put up, tick. Due 10 days before the date. */
export default function Aushang() {
  const [von, setVon] = useState(() => plus(0));
  const [bis, setBis] = useState(() => plus(14));
  const [neu, setNeu] = useState(0);
  const { daten, fehler } = useDaten<Daten>(`aushang-liste?von=${von}&bis=${bis}`, neu);
  const [text, setText] = useState<string | null>(null);
  const faellig = daten?.items.filter((z) => z.faellig) ?? [];

  async function haken(z: Zeile, an: boolean) {
    setText(null);
    try { await sende("POST", `aushang-liste/${z.buchung_id}/haken`, { ausgehaengt: an, erwartet_version: z.version }); }
    catch (e) { setText(e instanceof ApiFehler ? e.message : "Fehler"); }
    setNeu((x) => x + 1);
  }

  return (
    <>
      <Seitenkopf eyebrow="Installation" titel="Aushänge"
        unter="Für jede bestätigte Installation ein Aushang für die Bewohner – sortiert nach Adresse. Spätestens 10 Tage vor dem Termin aushängen und abhaken."
        rechts={daten && daten.items.length > 0 && (
          <a href={`/api/v1/aushaenge.pdf?von=${von}&bis=${bis}`} target="_blank" rel="noreferrer"
            className="inline-flex items-center gap-2 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950"><Printer className="size-4" />Alle drucken</a>
        )} />
      <div className="mb-5 flex flex-wrap items-end gap-3 text-sm">
        <label className="grid gap-1 text-xs text-text-3">Von<input type="date" value={von} onChange={(e) => setVon(e.target.value)} className="rounded-lg border border-line bg-ink-900 px-2.5 py-1.5 text-base sm:text-sm" /></label>
        <label className="grid gap-1 text-xs text-text-3">Bis<input type="date" value={bis} min={von} onChange={(e) => setBis(e.target.value)} className="rounded-lg border border-line bg-ink-900 px-2.5 py-1.5 text-base sm:text-sm" /></label>
        {faellig.length > 0 && (
          <a href={`/api/v1/aushaenge.pdf?von=${von}&bis=${bis}&nur_offen=true`} target="_blank" rel="noreferrer"
            className="inline-flex items-center gap-2 rounded-full border border-line px-3.5 py-1.5 text-text-2 hover:text-text"><Printer className="size-4" />Nur fehlende drucken</a>
        )}
      </div>
      {fehler && <Fehler text={fehler} />}
      {text && <p role="status" className="mb-3 text-sm text-st-kritisch">{text}</p>}
      {!daten ? !fehler && <Laden /> : (
        <div className="grid gap-4">
          {faellig.length > 0 && (
            <div className="flex items-start gap-3 rounded-2xl border border-[#f3c26b]/40 bg-[#f3c26b]/[0.06] p-4 text-sm">
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-[#f3c26b]" />
              <div><div className="font-medium">{faellig.length === 1 ? "1 Aushang fehlt" : `${faellig.length} Aushänge fehlen`}</div>
                <div className="text-text-2">Der Termin ist in {daten.vorlauf_tage} Tagen oder früher. Bitte drucken, aushängen und abhaken.</div></div>
            </div>
          )}
          {daten.items.length === 0 ? (
            <div className="glass p-8 text-center text-sm text-text-2"><FileText className="mx-auto mb-2 size-6 text-text-3" />Keine bestätigte Installation in diesem Zeitraum.</div>
          ) : (
            <ul className="grid gap-2">
              {daten.items.map((z) => (
                <li key={z.buchung_id} className="glass grid min-w-0 gap-3 p-4 sm:grid-cols-[9rem_minmax(0,1fr)_auto] sm:items-center">
                  <div>
                    <div className="font-medium">{z.tage.length > 1 ? `${datum(z.beginnt)} bis ${datum(z.endet)}` : datum(z.beginnt)}</div>
                    <div className="tabular text-xs text-text-3">{uhr(z.beginnt)}–{uhr(z.endet)}{z.tage.length > 1 ? ` · ${z.tage.length} Arbeitstage` : ""}</div>
                  </div>
                  <div className="min-w-0">
                    <Link to={`?objekt=${z.objekt_id}`} className="block truncate font-medium hover:text-champagne-200">{z.adresse}</Link>
                    <div className="text-xs text-text-2">{z.we} WE · {z.trupp} · {zugangText(z.zugang)}</div>
                    <div className="text-xs text-text-3">{EIGENTUEMER[z.eigentuemer_art] ?? z.eigentuemer_art} · {QUELLE[z.eigentuemer_quelle]}</div>
                    {z.faellig && <span className="mt-1 inline-block rounded-full border border-[#f3c26b]/50 px-2 py-0.5 text-[11px] text-[#f3c26b]">fehlt, Termin {z.tage_bis <= 0 ? "heute" : `in ${z.tage_bis} Tagen`}</span>}
                  </div>
                  <div className="flex items-center gap-3">
                    <label className="inline-flex items-center gap-2 text-sm">
                      <input type="checkbox" checked={!!z.ausgehaengt_am} onChange={(e) => haken(z, e.target.checked)} className="size-4 accent-[#d4b07a]" />
                      ausgehängt{z.ausgehaengt_am && <span className="text-xs text-text-3">{datum(z.ausgehaengt_am)}</span>}
                    </label>
                    <a href={`/api/v1/buchungen/${z.buchung_id}/aushang.pdf`} target="_blank" rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text"><FileText className="size-3.5" />PDF</a>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <p className="text-xs text-text-3">Die Vorlage von TLI ersetzt dieses Layout, sobald sie vorliegt. Bis dahin steht auf dem Aushang: Adresse, Datum, Zeitfenster, was passiert, und dass für Mieter keine Verträge und Kosten entstehen.</p>
        </div>
      )}
    </>
  );
}
