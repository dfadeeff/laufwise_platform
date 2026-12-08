import { useMemo, useState } from "react";
import { EIGENTUEMER, LEITUNGSWEG } from "../lib/format";

// Only a rough hint for the placeholder; the server decides with the settings and the experience table.
const FAKTOR: Record<string, number> = { schacht: 1, leerrohr: 1, treppenhaus: 2.5, sonstiges: 2.5, wohnungssteiger: 3, fassade: 3 };
const faustformel = (we: number, weg: string) => Math.round((2 + we * (FAKTOR[weg] ?? 0)) * 10) / 10;

export type Befund = {
  leitungsweg: string; geschosse: number; we_bestaetigt: number; aufwand_stunden: number | null; zugang_keller: boolean;
  zugang_treppenhaus: boolean; zugang_wohnung: boolean; eigentuemer_art: string; notiz: string | null;
};

const feld = "w-full rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 focus:ring-2 focus:ring-champagne-400/15 sm:text-sm";

/** `start`: the recorded result, when the office corrects it ("Im Büro ändern"). A correction is a new record;
 * the newest one counts everywhere (installation estimate, Tagesreport), the old one stays in the history. */
export default function BefundFormular({ we, fehler, sendet, absenden, abbrechen, start }: {
  we: number; fehler: Record<string, string>; sendet: boolean;
  absenden: (b: Befund) => void; abbrechen?: () => void; start?: Partial<Befund> | null;
}) {
  const t = (x: number | null | undefined) => (x == null ? "" : String(x));
  const [weg, setWeg] = useState(start?.leitungsweg ?? "");
  const [geschosse, setGeschosse] = useState(t(start?.geschosse));
  const [weBest, setWeBest] = useState(start?.we_bestaetigt != null ? String(start.we_bestaetigt) : String(we));
  const [stunden, setStunden] = useState(t(start?.aufwand_stunden));
  const [zugang, setZugang] = useState({ keller: !!start?.zugang_keller, treppenhaus: !!start?.zugang_treppenhaus, wohnung: !!start?.zugang_wohnung });
  const [art, setArt] = useState(start?.eigentuemer_art ?? "unbekannt");
  const [notiz, setNotiz] = useState(start?.notiz ?? "");
  const zahl = (s: string) => Number(s.replace(",", "."));
  const vorschlag = useMemo(() => (weg && weBest ? faustformel(zahl(weBest), weg) : null), [weg, weBest]);

  return (
    <form className="grid gap-4" onSubmit={(e) => {
      e.preventDefault();
      absenden({
        leitungsweg: weg, geschosse: zahl(geschosse || "0"), we_bestaetigt: zahl(weBest || "0"),
        aufwand_stunden: stunden.trim() ? zahl(stunden) : null,  // empty: the server uses its suggestion
        zugang_keller: zugang.keller, zugang_treppenhaus: zugang.treppenhaus, zugang_wohnung: zugang.wohnung,
        eigentuemer_art: art, notiz: notiz.trim() || null,
      });
    }}>
      <Feld label="Leitungsweg" fehler={fehler.leitungsweg}>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {Object.entries(LEITUNGSWEG).map(([k, v]) => (
            <button type="button" key={k} onClick={() => setWeg(k)} aria-pressed={weg === k}
              className={`rounded-xl border px-3 py-2.5 text-left text-sm transition ${weg === k ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:border-white/20"}`}>
              {v}
            </button>
          ))}
        </div>
      </Feld>
      <div className="grid grid-cols-2 gap-3">
        <Feld label="Geschosse" fehler={fehler.geschosse}>
          <input inputMode="numeric" value={geschosse} onChange={(e) => setGeschosse(e.target.value)} className={feld} placeholder="z. B. 4" />
        </Feld>
        <Feld label="Wohneinheiten bestätigt" fehler={fehler.we_bestaetigt}>
          <input inputMode="numeric" value={weBest} onChange={(e) => setWeBest(e.target.value)} className={feld} />
        </Feld>
      </div>
      <Feld label="Zugang möglich" fehler={undefined}>
        <div className="flex flex-wrap gap-2">
          {(["keller", "treppenhaus", "wohnung"] as const).map((k) => (
            <label key={k} className={`inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-2 text-sm ${zugang[k] ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2"}`}>
              <input type="checkbox" className="sr-only" checked={zugang[k]} onChange={(e) => setZugang({ ...zugang, [k]: e.target.checked })} />
              <span aria-hidden>{zugang[k] ? "✓" : "○"}</span>{k === "keller" ? "Keller" : k === "treppenhaus" ? "Treppenhaus" : "Wohnungen"}
            </label>
          ))}
        </div>
      </Feld>
      <Feld label="Eigentümer" fehler={fehler.eigentuemer_art}>
        <select value={art} onChange={(e) => setArt(e.target.value)} className={feld}>
          {Object.entries(EIGENTUEMER).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </Feld>
      <Feld label="Aufwand in Personenstunden" fehler={fehler.aufwand_stunden}
        hilfe={vorschlag != null ? `Leer lassen: das System setzt seinen Vorschlag ein – aus der Erfahrungstabelle, sonst nach Faustformel (etwa ${String(vorschlag).replace(".", ",")} h).` : "Erst den Leitungsweg wählen, dann erscheint ein Vorschlag."}>
        <input inputMode="decimal" value={stunden} onChange={(e) => setStunden(e.target.value)} className={feld}
          placeholder={vorschlag != null ? String(vorschlag).replace(".", ",") : "z. B. 6,5"} />
      </Feld>
      <Feld label="Notiz (freiwillig)" fehler={fehler.notiz}>
        <textarea value={notiz} onChange={(e) => setNotiz(e.target.value)} rows={3} maxLength={2000} className={feld} />
      </Feld>
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        {abbrechen && <button type="button" onClick={abbrechen} className="rounded-full border border-line px-5 py-2.5 text-sm text-text-2">Abbrechen</button>}
        <button disabled={sendet} className="rounded-full bg-champagne-300 px-5 py-2.5 text-sm font-medium text-ink-950 hover:bg-champagne-200 disabled:opacity-50">
          {sendet ? "Speichert …" : "Erkundung speichern"}
        </button>
      </div>
    </form>
  );
}

function Feld({ label, fehler, hilfe, children }: { label: string; fehler?: string; hilfe?: string; children: React.ReactNode }) {
  return (
    <div className="grid gap-1.5">
      <div className="text-xs font-medium text-text-2">{label}</div>
      {children}
      {fehler ? <div className="text-xs text-[#ff8a8a]" role="alert">{fehler}</div> : hilfe && <div className="text-xs text-text-3">{hilfe}</div>}
    </div>
  );
}
