import { useEffect, useRef } from "react";
import { useLocation, useSearchParams } from "react-router-dom";
import { useDaten, type ProjektKarte } from "./api";

/** One project choice for the whole app (audit 06 #11). It lives in the URL as `?projekt=` – so every page that
 * already filters by it follows, links stay shareable – and is remembered across pages and visits. */
const KEY = "tli.projekt";

export function useGlobalesProjekt(): void {
  const [params, setParams] = useSearchParams();
  const ort = useLocation();
  const url = params.get("projekt");
  const vorher = useRef<{ pfad: string; url: string | null } | null>(null);
  useEffect(() => {
    const v = vorher.current;
    vorher.current = { pfad: ort.pathname, url };
    if (url !== null) { localStorage.setItem(KEY, url); return; }
    if (v && v.pfad === ort.pathname && v.url !== null) { localStorage.setItem(KEY, ""); return; }  // the page chose „alle“
    const gemerkt = localStorage.getItem(KEY);
    if (gemerkt) setParams((p) => { const n = new URLSearchParams(p); n.set("projekt", gemerkt); return n; }, { replace: true });
  }, [ort.pathname, url, setParams]);
}

export function ProjektWahl({ className = "" }: { className?: string }) {
  const [params, setParams] = useSearchParams();
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");
  const wert = params.get("projekt") ?? "";
  const haupt = (projekte ?? []).filter((p) => !p.haupt_id);
  return (
    <select aria-label="Projekt für alle Seiten" value={wert} className={className}
      onChange={(e) => setParams((p) => { const n = new URLSearchParams(p); if (e.target.value) n.set("projekt", e.target.value); else n.delete("projekt"); return n; })}>
      <option value="">Alle Projekte</option>
      {haupt.map((h) => [
        <option key={h.id} value={h.id}>{h.name.replaceAll("_", " ")}</option>,
        ...(projekte ?? []).filter((t) => t.haupt_id === h.id).map((t) => <option key={t.id} value={t.id}>{" "}{t.name.replaceAll("_", " ")}</option>),
      ])}
    </select>
  );
}
