import { useState } from "react";
import { Trash2 } from "lucide-react";
import { Fehler, Laden } from "../components/ui";
import { ApiFehler, sende, useDaten } from "../lib/api";
import { anz, datum, folgenKurz, folgenSatz } from "../lib/format";

type Tag = { datum: string; bezeichnung: string };
type Folgen = { neu: Tag[]; schon_da: number; vorschlaege: number; bestaetigte: number; stand: string };
const feld = "min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";

/** NRW holidays per year, or a single company day off. Adding shows first which appointments it hits. */
export default function Feiertage() {
  const [neu, setNeu] = useState(0);
  const { daten, fehler } = useDaten<Tag[]>("feiertage", neu);
  const jahr0 = new Date().getFullYear();
  const [jahr, setJahr] = useState(jahr0 + 1);
  const [betriebsfrei, setBetriebsfrei] = useState(true);
  const [einzeln, setEinzeln] = useState({ datum: "", bis: "", bezeichnung: "" });
  const [folgen, setFolgen] = useState<{ body: object; f: Folgen } | null>(null);
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);

  async function pruefen(body: object) {
    setMeldung(null);
    try { setFolgen({ body, f: await sende<Folgen>("POST", "feiertage/folgen", body) }); }
    catch (e) { setMeldung({ text: e instanceof ApiFehler ? Object.values(e.felder)[0] ?? e.message : "Fehler", gut: false }); }
  }
  async function eintragen() {
    if (!folgen) return;
    try {
      const r = await sende<{ eingetragen: number; vorschlaege: number; bestaetigte: number }>("POST", "feiertage", { ...folgen.body, stand: folgen.f.stand });
      setMeldung({ text: `${anz(r.eingetragen, "Tag", "Tage")} eingetragen.${r.vorschlaege + r.bestaetigte ? ` ${folgenKurz(r.vorschlaege, r.bestaetigte)}` : ""}`, gut: true });
      setFolgen(null); setEinzeln({ datum: "", bis: "", bezeichnung: "" }); setNeu((x) => x + 1);
    } catch (e) { setMeldung({ text: e instanceof ApiFehler ? e.message : "Fehler", gut: false }); setFolgen(null); }
  }
  async function loeschen(t: Tag) {
    if (!confirm(`${t.bezeichnung} am ${datum(t.datum)} entfernen? An diesem Tag sind danach wieder Termine möglich.`)) return;
    await sende("DELETE", `feiertage/${t.datum}`); setNeu((x) => x + 1);
  }

  if (fehler) return <Fehler text={fehler} />;
  if (!daten) return <Laden />;
  const heute = new Date().toISOString().slice(0, 10);
  const letzter = daten.at(-1)?.datum;
  const jahre = [...new Set(daten.map((t) => t.datum.slice(0, 4)))];
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <div className="grid content-start gap-5">
        <section className="glass p-5">
          <h2 className="font-semibold">Feiertage NRW eintragen</h2>
          <p className="mt-1 text-sm text-text-2">Alle drei Projekte liegen in Nordrhein-Westfalen. {letzter ? `Eingetragen bis ${datum(letzter)}.` : ""}</p>
          <div className="mt-4 flex flex-wrap items-end gap-3">
            <label className="grid gap-1 text-xs text-text-3">Jahr
              <select value={jahr} onChange={(e) => { setJahr(Number(e.target.value)); setFolgen(null); }} className={feld}>
                {[0, 1, 2, 3].map((d) => <option key={d}>{jahr0 + d}</option>)}
              </select>
            </label>
            <label className="inline-flex items-center gap-2 pb-2.5 text-sm text-text-2"><input type="checkbox" checked={betriebsfrei} onChange={(e) => { setBetriebsfrei(e.target.checked); setFolgen(null); }} />Heiligabend und Silvester frei</label>
            <button onClick={() => pruefen({ jahr, betriebsfrei })} className="rounded-full border border-line px-4 py-2.5 text-sm text-text-2 hover:text-text">Prüfen</button>
          </div>
        </section>
        <section className="glass p-5">
          <h2 className="font-semibold">Freier Tag oder Sperrzeit</h2>
          <p className="mt-1 text-sm text-text-2">Brückentag, Betriebsurlaub – gilt für alle Erkunder und Trupps. Für einen Zeitraum auch „bis“ ausfüllen (höchstens 62 Tage).</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-[auto_auto_minmax(0,1fr)_auto] sm:items-end">
            <label className="grid gap-1 text-xs text-text-3">Von<input type="date" min={heute} value={einzeln.datum} onChange={(e) => { setEinzeln({ ...einzeln, datum: e.target.value }); setFolgen(null); }} className={feld} /></label>
            <label className="grid gap-1 text-xs text-text-3">Bis (freiwillig)<input type="date" min={einzeln.datum || heute} value={einzeln.bis} onChange={(e) => { setEinzeln({ ...einzeln, bis: e.target.value }); setFolgen(null); }} className={feld} /></label>
            <input aria-label="Bezeichnung" placeholder="z. B. Betriebsausflug" maxLength={100} value={einzeln.bezeichnung} onChange={(e) => setEinzeln({ ...einzeln, bezeichnung: e.target.value })} className={feld} />
            <button disabled={!einzeln.datum || !einzeln.bezeichnung.trim()} onClick={() => pruefen({ datum: einzeln.datum, bezeichnung: einzeln.bezeichnung, ...(einzeln.bis ? { bis: einzeln.bis } : {}) })} className="rounded-full border border-line px-4 py-2.5 text-sm text-text-2 hover:text-text disabled:opacity-40">Prüfen</button>
          </div>
        </section>
        {folgen && (
          <section className="rounded-2xl border border-champagne-400/30 bg-champagne-400/[0.05] p-5 text-sm">
            {folgen.f.neu.length === 0 ? <p>Alle diese Tage sind schon eingetragen.</p> : <>
              <p className="font-medium">{anz(folgen.f.neu.length, "neuer Tag", "neue Tage")}{folgen.f.schon_da ? `, ${folgen.f.schon_da} schon vorhanden` : ""}.</p>
              {folgen.f.neu.length > 6
                ? <p className="mt-2 text-text-2">{datum(folgen.f.neu[0].datum)} bis {datum(folgen.f.neu[folgen.f.neu.length - 1].datum)} · {folgen.f.neu[0].bezeichnung}</p>
                : <ul className="mt-2 grid gap-0.5 text-text-2">{folgen.f.neu.map((t) => <li key={t.datum}>{datum(t.datum)} · {t.bezeichnung}</li>)}</ul>}
              <p className="mt-3">{folgen.f.vorschlaege + folgen.f.bestaetigte === 0 ? "An diesen Tagen steht kein Termin." :
                folgenSatz(folgen.f.vorschlaege, folgen.f.bestaetigte)}</p>
              <button onClick={eintragen} className="mt-3 rounded-full bg-champagne-300 px-4 py-2 font-medium text-ink-950">Eintragen</button>
            </>}
          </section>
        )}
        {meldung && <p role="status" className={`text-sm ${meldung.gut ? "text-st-installation" : "text-st-kritisch"}`}>{meldung.text}</p>}
      </div>
      <section className="glass min-w-0 p-5">
        <h2 className="mb-3 font-semibold">Eingetragene Tage</h2>
        {jahre.map((j) => (
          <div key={j} className="mb-4">
            <h3 className="mb-1 text-[11px] uppercase tracking-[0.14em] text-text-3">{j}</h3>
            <ul className="divide-y divide-line text-sm">
              {daten.filter((t) => t.datum.startsWith(j)).map((t) => (
                <li key={t.datum} className={`flex items-center gap-3 py-2 ${t.datum < heute ? "text-text-3" : ""}`}>
                  <span className="tabular w-24 shrink-0">{datum(t.datum)}</span>
                  <span className="min-w-0 flex-1 truncate">{t.bezeichnung}</span>
                  {t.datum >= heute && <button onClick={() => loeschen(t)} aria-label={`${t.bezeichnung} entfernen`} className="rounded-full p-1.5 text-text-3 hover:text-st-kritisch"><Trash2 className="size-4" /></button>}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </section>
    </div>
  );
}
