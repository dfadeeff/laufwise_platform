import { useState } from "react";
import { Table2 } from "lucide-react";
import { ApiFehler, sende, useDaten } from "../lib/api";
import { datum } from "../lib/format";
import { useIstAdmin } from "../lib/rolle";

type Zelle = { leitungsweg: string; we_klasse: string; geschoss_klasse: string; median: number; p25: number; p75: number; anzahl: number; alt_median: number | null; abweichung: number | null };
type Tabelle = { id: string; nummer: number; status: string; zeilen_gelesen: number; tatsaechlich: number; geschaetzt: number; erstellt_am: string; entschieden_am: string | null; entschieden_von: string | null; zellen: Zelle[] };
const STATUS: Record<string, string> = { vorschlag: "Vorschlag", freigegeben: "Freigegeben", abgeloest: "Abgelöst", verworfen: "Verworfen" };
const h = (x: number) => `${String(x).replace(".", ",")} h`;
const WEG = (w: string) => w.charAt(0).toUpperCase() + w.slice(1);

/** Experience tables (audit 06 #18): median person-hours per Leitungsweg × WE × storeys from what was measured.
 * A cell counts from `mindest` objects on, a proposal only after release. */
export default function Erfahrungstabellen() {
  const [neu, setNeu] = useState(0);
  const { daten } = useDaten<{ mindest: number; tabellen: Tabelle[] }>("aufwand/tabellen", neu);
  const [offen, setOffen] = useState<string | null>(null);
  const [text, setText] = useState<string | null>(null);
  const admin = useIstAdmin();

  async function los(pfad: string, ok: (r: { nummer: number }) => string) {
    setText(null);
    try { const r = await sende<{ nummer: number }>("POST", pfad); setText(ok(r)); setNeu((x) => x + 1); }
    catch (e) { setText(e instanceof ApiFehler ? e.message : "Fehler"); }
  }
  const mindest = daten?.mindest ?? 5;
  return (
    <div className="glass mb-5 p-5 sm:p-6">
      <div className="flex flex-wrap items-center gap-3">
        <Table2 className="size-4 text-champagne-300" />
        <h3 className="font-medium">Erfahrungstabellen</h3>
        {admin && <button onClick={() => los("aufwand/tabellen", (r) => `Tabelle ${r.nummer} ist als Vorschlag berechnet. Sie wirkt erst nach der Freigabe.`)}
          className="ml-auto rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text">Vorschlag aus den Daten berechnen</button>}
      </div>
      <p className="mt-2 text-sm text-text-2">Median der Personenstunden je Leitungsweg, Wohneinheiten und Geschossen – aus den Stunden, die Trupps zurückmelden, sonst aus der Erkundung. Eine Zelle gilt ab {mindest} Vergleichsobjekten, ein Vorschlag erst nach der Freigabe. Sonst gilt die Faustformel.</p>
      {text && <p className="mt-3 text-sm text-text">{text}</p>}
      {daten && daten.tabellen.length === 0 && <p className="mt-3 text-sm text-text-3">Noch keine Tabelle.</p>}
      <ul className="mt-3 grid gap-2">
        {daten?.tabellen.map((t) => (
          <li key={t.id} className="rounded-xl border border-line">
            <button onClick={() => setOffen(offen === t.id ? null : t.id)} className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 text-left text-sm">
              <span className="font-medium">Tabelle {t.nummer}</span>
              <span className={`rounded-full px-2 py-0.5 text-[11px] ${t.status === "freigegeben" ? "bg-st-installation/15 text-st-installation" : t.status === "vorschlag" ? "bg-champagne-400/15 text-champagne-200" : "bg-white/5 text-text-3"}`}>{STATUS[t.status]}</span>
              <span className="text-xs text-text-3">{t.tatsaechlich} mit tatsächlichen, {t.geschaetzt} mit geschätzten Stunden · {t.tatsaechlich + t.geschaetzt} von {t.zeilen_gelesen} Erkundungen · {t.zellen.length} Zellen · {datum(t.erstellt_am)}</span>
            </button>
            {offen === t.id && (
              <div className="border-t border-line px-4 py-3">
                <div className="hidden md:block">
                  <table className="w-full text-sm tabular">
                    <thead className="text-left text-xs text-text-3"><tr><th className="py-1 font-normal">Leitungsweg</th><th className="font-normal">WE</th><th className="font-normal">Geschosse</th><th className="font-normal">Objekte</th><th className="font-normal">Median</th><th className="font-normal">Streuung (p25–p75)</th><th className="font-normal">Abweichung</th></tr></thead>
                    <tbody>
                      {t.zellen.map((z) => (
                        <tr key={`${z.leitungsweg}${z.we_klasse}${z.geschoss_klasse}`} className={`border-t border-line ${z.anzahl < mindest ? "text-text-3" : ""}`}>
                          <td className="py-1.5">{WEG(z.leitungsweg)}</td><td>{z.we_klasse}</td><td>{z.geschoss_klasse}</td>
                          <td>{z.anzahl}{z.anzahl < mindest && " (zu wenige, gilt nicht)"}</td><td>{h(z.median)}</td><td>{h(z.p25)} – {h(z.p75)}</td>
                          <td>{t.status === "freigegeben" ? "—" : z.abweichung == null ? "neu" : `${z.abweichung > 0 ? "+" : ""}${z.abweichung} %`}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <ul className="grid gap-2 md:hidden">
                  {t.zellen.map((z) => (
                    <li key={`${z.leitungsweg}${z.we_klasse}${z.geschoss_klasse}`} className={`rounded-lg border border-line p-2.5 text-xs ${z.anzahl < mindest ? "text-text-3" : ""}`}>
                      <div className="font-medium">{WEG(z.leitungsweg)} · {z.we_klasse} WE · {z.geschoss_klasse} Geschosse</div>
                      <div>{h(z.median)} ({h(z.p25)} – {h(z.p75)}) · {z.anzahl} Objekte{z.anzahl < mindest && ", zu wenige"}{t.status !== "freigegeben" && ` · ${z.abweichung == null ? "neu" : `${z.abweichung > 0 ? "+" : ""}${z.abweichung} %`}`}</div>
                    </li>
                  ))}
                </ul>
                {t.status === "vorschlag" && admin && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button onClick={() => los(`aufwand/tabellen/${t.id}/freigeben`, (r) => `Tabelle ${r.nummer} ist freigegeben. Die bisherige gilt nicht mehr.`)}
                      className="rounded-full bg-champagne-300 px-3 py-1.5 text-xs font-medium text-ink-950">Tabelle {t.nummer} freigeben</button>
                    <button onClick={() => los(`aufwand/tabellen/${t.id}/verwerfen`, (r) => `Tabelle ${r.nummer} ist verworfen.`)}
                      className="rounded-full border border-line px-3 py-1.5 text-xs text-text-2">Verwerfen</button>
                  </div>
                )}
                {t.entschieden_am && <p className="mt-2 text-xs text-text-3">{STATUS[t.status]} am {datum(t.entschieden_am)} von {t.entschieden_von}</p>}
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
