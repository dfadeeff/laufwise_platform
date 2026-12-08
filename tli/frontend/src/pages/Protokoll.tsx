import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ChevronDown, Download, Search } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { hole, useDaten, type ProjektKarte } from "../lib/api";
import { n, tagVoll, uhr } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";

type Eintrag = {
  id: string; zeit: string; art: string; label: string; gruppe: string; akteur: string; akteur_typ: string;
  objekt_id: string | null; objekt: string | null; zusammenfassung: string | null; vorher: string | null; nachher: string | null;
  details: Record<string, unknown>; quelle: string;
};
type Seite = { eintraege: Eintrag[]; gesamt: number | null; next_cursor: string | null };
type Katalog = {
  gruppen: { code: string; text: string }[];
  arten: { art: string; label: string; gruppe: string; anzahl: number; routine: boolean }[];
  akteure: { code: string; text: string }[]; personen: string[];
};

const FILTER = ["gruppe", "art", "akteur_typ", "person", "projekt_id", "von", "bis", "q", "routine"] as const;
const PUNKT: Record<string, string> = {
  termine: "var(--color-st-erkundung)", mails: "var(--color-st-angefragt)", klaerung: "var(--color-st-klaerung)",
  plan: "var(--color-champagne-300)", liste: "var(--color-st-neutral)", excel: "var(--color-st-neutral)",
  stamm: "var(--color-st-neutral)", assistent: "var(--color-st-neutral)", betrieb: "var(--color-st-neutral)",
};

/** Everything that happened, newest first, with every kind labelled. Filters live in the URL, so a view can be shared. */
export default function Protokoll() {
  const [params, setParams] = useSearchParams();
  const { daten: katalog } = useDaten<Katalog>("protokoll/katalog");
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");
  const [eingabe, setEingabe] = useState(params.get("q") ?? "");
  const [eintraege, setEintraege] = useState<Eintrag[]>([]);
  const [gesamt, setGesamt] = useState<number | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [laedt, setLaedt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const [filterAuf, setFilterAuf] = useState(false);

  const abfrage = useMemo(() => {
    const a = new URLSearchParams();
    for (const k of FILTER) { const v = params.get(k); if (v) a.set(k, v); }
    return a;
  }, [params]);
  const setze = (k: string, v: string | null) =>
    setParams((p) => { const x = new URLSearchParams(p); if (v) x.set(k, v); else x.delete(k); if (k === "gruppe") x.delete("art"); return x; }, { replace: true });

  // only when the text really changed: a write on mount would rewrite the URL and drop the global project
  useEffect(() => { const t = setTimeout(() => { if ((new URLSearchParams(window.location.search).get("q") ?? "") !== eingabe.trim()) setze("q", eingabe.trim() || null); }, 300); return () => clearTimeout(t); }, [eingabe]); // eslint-disable-line react-hooks/exhaustive-deps

  async function laden(weiter: string | null) {
    setLaedt(true); setFehler(null);
    try {
      const a = new URLSearchParams(abfrage); a.set("limit", "100"); if (weiter) a.set("cursor", weiter);
      const r = await hole<Seite>(`protokoll?${a}`);
      setEintraege((alt) => weiter ? [...alt, ...r.eintraege] : r.eintraege);
      if (!weiter) setGesamt(r.gesamt);
      setCursor(r.next_cursor);
    } catch (e) { setFehler(e instanceof Error ? e.message : "Das Protokoll konnte nicht geladen werden."); }
    finally { setLaedt(false); }
  }
  useEffect(() => { laden(null); }, [abfrage]); // eslint-disable-line react-hooks/exhaustive-deps

  const tage = useMemo(() => {
    const m = new Map<string, Eintrag[]>();
    for (const e of eintraege) {
      const k = new Date(e.zeit).toLocaleDateString("sv-SE", { timeZone: "Europe/Berlin" });
      m.set(k, [...(m.get(k) ?? []), e]);
    }
    return [...m];
  }, [eintraege]);
  const gruppe = params.get("gruppe");
  const arten = katalog?.arten.filter((a) => (!gruppe || a.gruppe === gruppe) && a.anzahl > 0) ?? [];
  const sel = "min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";

  return (
    <>
      <Seitenkopf eyebrow="Revision" titel="Protokoll"
        unter="Wer hat wann was getan – jede Art benannt, jede Seite bis zum ersten Eintrag erreichbar. Nur lesen: Einträge lassen sich nicht ändern oder löschen."
        rechts={<a href={`/api/v1/protokoll.csv?${abfrage}`} className="inline-flex items-center gap-2 rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text"><Download className="size-4" />Als CSV</a>} />

      <div className="glass mb-6 grid gap-3 p-4">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-text-3" />
          <input value={eingabe} onChange={(e) => setEingabe(e.target.value)} placeholder="Suchen: Straße, OXG-ID, Name, Text"
            className="w-full rounded-xl border border-line bg-ink-900 py-2.5 pl-10 pr-3 text-base outline-none focus:border-champagne-400/50 sm:text-sm" />
        </div>
        <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1" role="group" aria-label="Bereich">
          <button onClick={() => setze("gruppe", null)} aria-pressed={!gruppe}
            className={`shrink-0 rounded-full border px-3 py-1.5 text-xs ${!gruppe ? "border-white/25 bg-white/[0.06] text-text" : "border-line text-text-2"}`}>Alles</button>
          {katalog?.gruppen.map((g) => (
            <button key={g.code} onClick={() => setze("gruppe", g.code === gruppe ? null : g.code)} aria-pressed={g.code === gruppe}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs ${g.code === gruppe ? "border-white/25 bg-white/[0.06] text-text" : "border-line text-text-2"}`}>
              <span className="size-1.5 rounded-full" style={{ background: PUNKT[g.code] }} />{g.text}
            </button>
          ))}
        </div>
        {(() => { const aktiv = ["art", "akteur_typ", "person", "projekt_id", "von", "bis", "routine"].filter((k) => params.get(k)).length; return (
          <button onClick={() => setFilterAuf(!filterAuf)} aria-expanded={filterAuf} className="inline-flex items-center justify-between rounded-xl border border-line px-3 py-2.5 text-sm text-text-2 sm:hidden">
            Weitere Filter{aktiv ? ` · ${aktiv} aktiv` : ""}<ChevronDown className={`size-4 transition ${filterAuf ? "rotate-180" : ""}`} />
          </button>); })()}
        <div className={`${filterAuf ? "grid" : "hidden"} grid-cols-2 gap-3 sm:grid lg:grid-cols-6`}>
          <label className="col-span-2 grid gap-1 text-xs text-text-3">Art
            <select value={params.get("art") ?? ""} onChange={(e) => setze("art", e.target.value || null)} className={sel}>
              <option value="">Alle Arten</option>
              {arten.map((a) => <option key={a.art} value={a.art}>{a.label} ({n(a.anzahl)})</option>)}
            </select>
          </label>
          <label className="col-span-2 grid gap-1 text-xs text-text-3 sm:col-span-1">Wer
            <select value={params.get("person") ? `p:${params.get("person")}` : params.get("akteur_typ") ?? ""} className={sel}
              onChange={(e) => {
                const v = e.target.value;
                setParams((p) => { const x = new URLSearchParams(p); x.delete("person"); x.delete("akteur_typ");
                  if (v.startsWith("p:")) x.set("person", v.slice(2)); else if (v) x.set("akteur_typ", v); return x; }, { replace: true });
              }}>
              <option value="">Alle</option>
              {katalog?.akteure.map((a) => <option key={a.code} value={a.code}>{a.text}</option>)}
              {katalog && katalog.personen.length > 0 && <optgroup label="Personen">{katalog.personen.map((p) => <option key={p} value={`p:${p}`}>{p}</option>)}</optgroup>}
            </select>
          </label>
          <label className="col-span-2 grid gap-1 text-xs text-text-3 sm:col-span-1">Projekt
            <select value={params.get("projekt_id") ?? ""} onChange={(e) => setze("projekt_id", e.target.value || null)} className={sel}>
              <option value="">Alle Projekte</option>
              {projekte?.filter((p) => !p.haupt_id).map((h) => (
                <optgroup key={h.id} label={h.name}>
                  <option value={h.id}>{h.name} (alles)</option>
                  {projekte.filter((p) => p.haupt_id === h.id).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </optgroup>
              ))}
            </select>
          </label>
          <label className="grid gap-1 text-xs text-text-3">Von
            <input type="date" value={params.get("von") ?? ""} onChange={(e) => setze("von", e.target.value || null)} className={sel} />
          </label>
          <label className="grid gap-1 text-xs text-text-3">Bis
            <input type="date" value={params.get("bis") ?? ""} onChange={(e) => setze("bis", e.target.value || null)} className={sel} />
          </label>
        </div>
        <label className={`${filterAuf ? "flex" : "hidden"} items-start gap-2 text-sm text-text-2 sm:flex`}>
          <input type="checkbox" checked={params.get("routine") === "true"} onChange={(e) => setze("routine", e.target.checked ? "true" : null)} className="size-4 accent-[#e6c88f]" />
          Routine zeigen <span className="text-xs text-text-3">(Excel-Rückschreiben, Mailversand, Listenabgleich – zehntausende gleichartige Einträge)</span>
        </label>
      </div>

      {fehler && <Fehler text={fehler} />}
      {gesamt !== null && <div className="mb-3 text-xs text-text-3">{n(gesamt)} {gesamt === 1 ? "Eintrag" : "Einträge"}</div>}
      {laedt && eintraege.length === 0 && <Laden />}
      {!laedt && !fehler && eintraege.length === 0 && <div className="glass p-8 text-center text-sm text-text-2">Mit dieser Auswahl steht nichts im Protokoll.</div>}

      <div className="grid gap-6">
        {tage.map(([tag, liste]) => (
          <section key={tag}>
            <h2 className="eyebrow sticky top-14 z-10 -mx-1 mb-2 bg-ink-950/80 px-1 py-1.5 backdrop-blur lg:top-0">{tagVoll(`${tag}T12:00:00`)}</h2>
            <ol className="glass divide-y divide-line">{liste.map((e) => <Zeile key={e.id} e={e} />)}</ol>
          </section>
        ))}
      </div>
      {cursor && (
        <button disabled={laedt} onClick={() => laden(cursor)} className="mt-5 w-full rounded-full border border-line py-3 text-sm text-text-2 hover:text-text disabled:opacity-50">
          {laedt ? "Lädt …" : "Ältere Einträge laden"}
        </button>
      )}
    </>
  );
}

function Zeile({ e }: { e: Eintrag }) {
  const oeffne = useOeffneObjekt();
  const [auf, setAuf] = useState(false);
  const details = Object.entries(e.details).filter(([, v]) => v !== null && v !== "" && !(Array.isArray(v) && v.length === 0));
  return (
    <li className="grid gap-1 p-3.5 sm:grid-cols-[4rem_minmax(0,1fr)_minmax(0,14rem)] sm:gap-4">
      <span className="tabular text-xs text-text-3 sm:pt-0.5">{uhr(e.zeit)}</span>
      <div className="min-w-0">
        <div className="flex items-center gap-2 text-sm">
          <span className="size-1.5 shrink-0 rounded-full" style={{ background: PUNKT[e.gruppe] }} />
          <span className="font-medium">{e.label}</span>
          {e.quelle === "cockpit" && <span className="rounded-full border border-line px-1.5 text-[10px] text-text-3">Cockpit</span>}
        </div>
        {e.zusammenfassung && <div className="mt-0.5 break-words text-xs text-text-2">{e.zusammenfassung}</div>}
        {details.length > 0 && (
          <button onClick={() => setAuf(!auf)} aria-expanded={auf} className="mt-1 inline-flex items-center gap-1 text-[11px] text-text-3 hover:text-text-2">
            <ChevronDown className={`size-3 transition ${auf ? "rotate-180" : ""}`} />Details
          </button>
        )}
        {auf && (
          <dl className="mt-2 grid gap-x-3 gap-y-1 rounded-lg border border-line bg-white/[0.02] p-2.5 text-[11px] sm:grid-cols-[minmax(0,10rem)_minmax(0,1fr)]">
            {(e.vorher || e.nachher) && <><dt className="text-text-3">vorher → nachher</dt><dd className="break-words font-mono">{e.vorher ?? "—"} → {e.nachher ?? "—"}</dd></>}
            {details.map(([k, v]) => <div key={k} className="contents"><dt className="text-text-3">{k}</dt><dd className="break-words font-mono">{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd></div>)}
          </dl>
        )}
      </div>
      <div className="min-w-0 text-xs sm:text-right">
        <div className="text-text-2">{e.akteur}</div>
        {e.objekt_id && <button onClick={() => oeffne(e.objekt_id!)} className="block max-w-full truncate text-text-3 hover:text-champagne-200 sm:ml-auto">{e.objekt}</button>}
      </div>
    </li>
  );
}
