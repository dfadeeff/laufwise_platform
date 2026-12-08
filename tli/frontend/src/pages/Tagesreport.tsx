import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CalendarX2, ChevronDown, Download, RefreshCw, Search } from "lucide-react";
import StatusBar from "../components/StatusBar";
import { Fehler, Laden, Seitenkopf, StatTile } from "../components/ui";
import { ApiFehler, sende, useDaten, type ProjektKarte } from "../lib/api";
import { STATUS, datum, n, uhr, anz } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";

type Zeile = {
  id: string; oxg_id: string | null; projekt: string; strasse: string; plz: string; ort: string; we: number; kontakt: string | null;
  status: string; status_text: string; erkundung_text: string; termin: string | null; termin_status: string | null; erkunder: string | null;
  we_bestaetigt: number | null; aufwand: number | null; zugang: string | null; naechster_schritt: string; klaerfall: string | null; sperre: string | null;
};
type Report = {
  datum: string; version: number; erzeugt_am: string; erzeugt_von: string;
  kennzahlen: { objekte: number; status: Record<string, number>; erkundung: Record<string, number> };
  braucht_dich: { satz: string; ziel: string | null }[]; erledigt: string[];
  leistung?: { tage: number; strassen_je_erkunder_tag: number | null; auslastung: number | null; zusage_binnen_6_tagen: number | null; mails_je_zusage: number | null } | null; gesamt: number; zeilen: Zeile[];
};
type Tag = { datum: string; version: number; erzeugt_am: string; erzeugt_von: string };

const SEITE = 100;
const feld = "min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";
const ANSICHT = [["", "Alle Objekte"], ["handeln", "Braucht Handeln"], ["termine", "Mit Termin"]] as const;
const TS: Record<string, string> = { vorgeschlagen: "vorgeschlagen", bestaetigt: "bestätigt", erledigt: "erledigt", abgelaufen: "Frist abgelaufen" };

/** A frozen picture per day and version. Any day can be opened and downloaded; the project filter applies on reading. */
export default function Tagesreport() {
  const [params, setParams] = useSearchParams();
  const tag = params.get("datum") ?? "";
  const version = params.get("version") ?? "";
  const projekt = params.get("projekt") ?? "";
  const ansicht = params.get("ansicht") ?? "";
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(SEITE);
  const [neu, setNeu] = useState(0);
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  const [erzeugt, setErzeugt] = useState(false);
  const setze = (werte: Record<string, string>) => {
    setParams((p) => { const x = new URLSearchParams(p); for (const [k, v] of Object.entries(werte)) { if (v) x.set(k, v); else x.delete(k); } return x; }, { replace: true });
    setLimit(SEITE);
  };
  useEffect(() => { setLimit(SEITE); }, [q]);

  const { daten: tage } = useDaten<Tag[]>("tagesreport/tage", neu);
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");
  const abfrage = new URLSearchParams({ limit: String(limit), ...(tag ? { datum: tag } : {}), ...(version ? { version } : {}),
    ...(projekt ? { projekt_id: projekt } : {}), ...(ansicht ? { ansicht } : {}), ...(q.trim() ? { q: q.trim() } : {}) });
  const { daten: r, fehler } = useDaten<Report>(`tagesreport?${abfrage}`, neu);
  const kein = fehler && /noch kein Tagesreport/.test(fehler);

  const tageListe = useMemo(() => [...new Set((tage ?? []).map((t) => t.datum))], [tage]);
  const versionen = (tage ?? []).filter((t) => t.datum === (r?.datum ?? tag));
  const heute = new Date().toISOString().slice(0, 10);
  const xlsx = r ? `/api/v1/tagesreport.xlsx?${new URLSearchParams({ datum: r.datum, version: String(r.version), ...(projekt ? { projekt_id: projekt } : {}) })}` : "";
  const alt = r && Date.now() - new Date(r.erzeugt_am).getTime() > 60 * 60 * 1000 && r.datum === heute;

  async function erzeugen() {
    setErzeugt(true); setMeldung(null);
    const letzte = (tage ?? []).filter((t) => t.datum === heute).reduce((m, t) => Math.max(m, t.version), 0);
    try {
      const x = await sende<{ datum: string; version: number }>("POST", "tagesreport", { erwartet_version: letzte + 1 });
      setze({ datum: "", version: "" }); setNeu((v) => v + 1);
      setMeldung({ text: `Version ${x.version} vom ${datum(x.datum)} ist erzeugt.`, gut: true });
    } catch (e) {
      setNeu((v) => v + 1);
      setMeldung({ text: e instanceof ApiFehler ? e.message : "Das hat nicht geklappt.", gut: false });
    } finally { setErzeugt(false); }
  }

  return (
    <>
      <Seitenkopf eyebrow="Daten" titel={r ? `Tagesreport ${datum(r.datum)}` : "Tagesreport"}
        unter={r ? <>Version {r.version} · Stand {uhr(r.erzeugt_am)} Uhr · {r.erzeugt_von === "System" ? "automatisch um 05:00" : `von ${r.erzeugt_von}`}. Jeder Stand bleibt unverändert abrufbar.</> : "Ein eingefrorenes Bild aller Objekte je Tag – automatisch um 05:00 Uhr, jederzeit neu als weitere Version."}
        rechts={<button disabled={erzeugt} onClick={erzeugen} className="inline-flex items-center gap-2 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-50"><RefreshCw className={`size-4 ${erzeugt ? "animate-spin" : ""}`} />Jetzt erzeugen</button>} />
      {meldung && <div role="status" className={`mb-5 rounded-xl border px-4 py-3 text-sm ${meldung.gut ? "border-st-installation/30 bg-st-installation/[0.07]" : "border-st-kritisch/30 bg-st-kritisch/[0.07]"}`}>{meldung.text}</div>}

      <div className="mb-6 grid gap-3 sm:grid-cols-[repeat(3,minmax(0,1fr))_auto] sm:items-end">
        <label className="grid gap-1 text-xs text-text-3">Tag
          <select value={r?.datum ?? tag} onChange={(e) => setze({ datum: e.target.value, version: "" })} className={feld} disabled={!tageListe.length}>
            {tageListe.map((d) => <option key={d} value={d}>{datum(d)}{d === heute ? " (heute)" : ""}</option>)}
          </select>
        </label>
        <label className="grid gap-1 text-xs text-text-3">Version
          <select value={r ? String(r.version) : version} onChange={(e) => setze({ datum: r?.datum ?? tag, version: e.target.value })} className={feld} disabled={versionen.length < 2}>
            {versionen.map((v) => <option key={v.version} value={v.version}>Version {v.version} · {uhr(v.erzeugt_am)} Uhr</option>)}
          </select>
        </label>
        <label className="grid gap-1 text-xs text-text-3">Projekt
          <select value={projekt} onChange={(e) => setze({ projekt: e.target.value })} className={feld}>
            <option value="">Alle Projekte</option>
            {projekte?.filter((p) => !p.haupt_id).map((h) => (
              <optgroup key={h.id} label={h.name}>
                <option value={h.id}>{h.name} (alle)</option>
                {projekte.filter((p) => p.haupt_id === h.id).map((p) => <option key={p.id} value={p.id}>{p.name.replaceAll("_", " ")}</option>)}
              </optgroup>
            ))}
          </select>
        </label>
        {r && <a href={xlsx} className="inline-flex items-center justify-center gap-2 rounded-full border border-champagne-400/50 bg-champagne-400/10 px-4 py-2.5 text-sm text-champagne-100 hover:bg-champagne-400/15"><Download className="size-4" />Excel</a>}
      </div>

      {alt && <p className="mb-4 rounded-xl border border-[#f3c26b]/30 bg-[#f3c26b]/[0.05] px-4 py-3 text-sm">Stand von {uhr(r!.erzeugt_am)} Uhr – mit „Jetzt erzeugen“ aktualisieren.</p>}
      {kein && <div className="glass p-10 text-center text-sm text-text-2"><CalendarX2 className="mx-auto mb-2 size-6 text-text-3" />Für diesen Tag wurde noch kein Tagesreport erzeugt. „Jetzt erzeugen“ macht den ersten.</div>}
      {fehler && !kein && <Fehler text={fehler} />}
      {!r && !fehler && <Laden />}
      {r && (
        <>
          {r.braucht_dich.length > 0 && (
            <section className="mb-6 rounded-2xl border border-[#f3c26b]/30 bg-[#f3c26b]/[0.05] p-5">
              <h2 className="mb-2 font-semibold">Braucht dich</h2>
              <ul className="grid gap-1.5 text-sm">
                {r.braucht_dich.map((b) => <li key={b.satz}>{b.satz}{b.ziel && <> <Link to={b.ziel} className="text-champagne-300 hover:text-champagne-100">Öffnen →</Link></>}</li>)}
              </ul>
            </section>
          )}
          {r.leistung && <Leistung l={r.leistung} />}
          {r.erledigt.length > 0 && (
            <details className="glass mb-6 p-5 text-sm">
              <summary className="flex cursor-pointer items-center gap-2 font-semibold"><ChevronDown className="size-4" />Am Vortag automatisch erledigt ({r.erledigt.length})</summary>
              <ul className="mt-3 grid gap-1 text-text-2">{r.erledigt.map((x) => <li key={x}>{x}</li>)}</ul>
              <p className="mt-2 text-xs text-text-3">Über alle Projekte.</p>
            </details>
          )}

          <section className="mb-8 grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <div className="glass min-w-0 p-5">
              <h2 className="mb-4 font-semibold">Erkundung</h2>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <StatTile titel="Angeschrieben" wert={n(r.kennzahlen.erkundung.angeschrieben)} />
                <StatTile titel="Zugesagt" wert={n(r.kennzahlen.erkundung.zugesagt)} />
                <StatTile titel="Erkundet mit Termin" wert={n(r.kennzahlen.erkundung.erkundet_termin)} akzent />
                <StatTile titel="Erkundet laut Liste" wert={n(r.kennzahlen.erkundung.erkundet_liste)} unter="ohne Termin bei uns" />
                <StatTile titel="Ohne Zugang" wert={n(r.kennzahlen.erkundung.ohne_zugang)} />
                <StatTile titel="Ergebnis fehlt" wert={n(r.kennzahlen.erkundung.ergebnisse_fehlen)} />
              </div>
            </div>
            <div className="glass min-w-0 p-5">
              <h2 className="mb-1 font-semibold">Stand aller Objekte</h2>
              <p className="mb-4 text-sm text-text-2">{anz(r.kennzahlen.objekte, "Objekt", "Objekte")}</p>
              <StatusBar status={r.kennzahlen.status} gesamt={r.kennzahlen.objekte} />
              <p className="mt-3 text-xs text-text-3">Installation: noch keine Termine (Etappe 2).</p>
            </div>
          </section>

          <section>
            <div className="mb-3 flex flex-col gap-3 sm:flex-row sm:items-center">
              <div className="-mx-1 flex gap-2 overflow-x-auto px-1" role="group" aria-label="Ansicht">
                {ANSICHT.map(([k, v]) => (
                  <button key={k} onClick={() => setze({ ansicht: k })} aria-pressed={ansicht === k}
                    className={`shrink-0 rounded-full border px-4 py-2 text-sm ${ansicht === k ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:text-text"}`}>{v}</button>
                ))}
              </div>
              <div className="relative sm:ml-auto sm:w-80">
                <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-text-3" />
                <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Adresse, Kontakt, Erkunder, OXG-ID" className={`${feld} w-full pl-10`} />
              </div>
            </div>
            <p className="mb-2 text-xs text-text-3">{anz(r.gesamt, "Objekt", "Objekte")} · alle stehen in der Excel</p>
            <Tabelle zeilen={r.zeilen} />
            {r.zeilen.length < r.gesamt && (
              <button onClick={() => setLimit((l) => l + SEITE)} className="mt-4 w-full rounded-full border border-line py-3 text-sm text-text-2 hover:text-text">
                Weitere {n(Math.min(SEITE, r.gesamt - r.zeilen.length))} von {n(r.gesamt - r.zeilen.length)} anzeigen
              </button>
            )}
          </section>
        </>
      )}
    </>
  );
}

function Tabelle({ zeilen }: { zeilen: Zeile[] }) {
  const oeffne = useOeffneObjekt();
  if (zeilen.length === 0) return <div className="glass p-6 text-center text-sm text-text-2">Kein Objekt passt.</div>;
  return (
    <>
      {/* phone: cards */}
      <ul className="grid gap-2 md:hidden">
        {zeilen.map((z) => (
          <li key={z.id} className="glass min-w-0 px-4 py-3 text-sm">
            <button onClick={() => oeffne(z.id)} className="block max-w-full truncate text-left font-medium">{z.strasse}, {z.plz} {z.ort}</button>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-text-2">
              <Chip status={z.status} text={z.status_text} /><span>{z.we} WE</span>{z.termin && <span>· {datum(z.termin)} {uhr(z.termin)}{z.erkunder ? ` · ${z.erkunder}` : ""}</span>}
            </div>
            <div className="mt-1 text-xs text-text-3">{z.naechster_schritt}</div>
          </li>
        ))}
      </ul>
      {/* desktop: table */}
      <div className="glass hidden overflow-x-auto md:block">
        <table className="w-full min-w-[60rem] text-left text-sm">
          <thead className="text-[11px] uppercase tracking-[0.12em] text-text-3">
            <tr className="border-b border-line">
              {["Objekt", "Status", "Erkundung", "Termin", "Erkunder", "WE best.", "Aufwand", "Zugang", "Nächster Schritt"].map((h) => <th key={h} className="px-3 py-3 font-medium">{h}</th>)}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {zeilen.map((z) => (
              <tr key={z.id} className="align-top hover:bg-white/[0.02]">
                <td className="max-w-[18rem] px-3 py-2.5">
                  <button onClick={() => oeffne(z.id)} className="block max-w-full truncate text-left hover:text-champagne-200">{z.strasse}, {z.plz} {z.ort}</button>
                  <div className="truncate text-xs text-text-3">{z.we} WE · {z.projekt}{z.kontakt ? ` · ${z.kontakt}` : ""}</div>
                </td>
                <td className="px-3 py-2.5"><Chip status={z.status} text={z.status_text} /></td>
                <td className="px-3 py-2.5 text-text-2">{z.erkundung_text}</td>
                <td className="whitespace-nowrap px-3 py-2.5">{z.termin ? <>{datum(z.termin)} {uhr(z.termin)}<div className="text-xs text-text-3">{TS[z.termin_status ?? ""] ?? ""}</div></> : <span className="text-text-3">—</span>}</td>
                <td className="px-3 py-2.5 text-text-2">{z.erkunder ?? "—"}</td>
                <td className="tabular px-3 py-2.5">{z.we_bestaetigt ?? "—"}</td>
                <td className="tabular px-3 py-2.5">{z.aufwand != null ? `${n(Math.round(z.aufwand * 10) / 10)} h` : "—"}</td>
                <td className="px-3 py-2.5 text-text-2">{z.zugang ?? "—"}</td>
                <td className="max-w-[16rem] px-3 py-2.5 text-text-2">{z.naechster_schritt}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

function Chip({ status, text }: { status: string; text: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs">
      <span className="size-2 rounded-sm" style={{ background: STATUS[status]?.farbe ?? "var(--color-st-neutral)" }} />{text}
    </span>
  );
}

/** Four performance figures of the last 28 days (audit 06 wave 4); „–“ when there was nothing to measure. */
function Leistung({ l }: { l: NonNullable<Report["leistung"]> }) {
  const pz = (x: number | null) => (x === null ? "–" : `${Math.round(x * 100)} %`);
  const zahl = (x: number | null) => (x === null ? "–" : x.toLocaleString("de-DE", { maximumFractionDigits: 1 }));
  const kacheln: [string, string, string][] = [
    ["Straßen je Erkunder-Tag", zahl(l.strassen_je_erkunder_tag), "weniger ist besser: kurze Wege"],
    ["Auslastung der Erkunder", pz(l.auslastung), "gebuchte Zeit je Arbeitstag"],
    ["Zusage binnen 6 Tagen", pz(l.zusage_binnen_6_tagen), "nach der ersten Anfrage"],
    ["Mails je Zusage", zahl(l.mails_je_zusage), "verschickte Mails je bestätigtem Termin"],
  ];
  return (
    <section className="glass p-5">
      <h2 className="font-semibold">Leistung der letzten {l.tage} Tage</h2>
      <div className="mt-3 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {kacheln.map(([titel, wert, hilfe]) => (
          <div key={titel} className="rounded-xl border border-line p-3">
            <div className="text-xs text-text-3">{titel}</div>
            <div className="tabular mt-1 text-2xl font-semibold">{wert}</div>
            <div className="mt-1 text-[11px] text-text-3">{hilfe}</div>
          </div>
        ))}
      </div>
      {Object.values(l).some((x) => x === null) && <p className="mt-2 text-xs text-text-3">„–“: in diesem Zeitraum gab es dafür keine Daten.</p>}
    </section>
  );
}
