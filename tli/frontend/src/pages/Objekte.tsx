import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { Fehler, Seitenkopf, StatusChip } from "../components/ui";
import { useDaten, type ObjektSeite, type ObjektZeile, type ProjektKarte } from "../lib/api";
import { EIGENTUEMER, STATUS, n, tagKurz, uhr, anz } from "../lib/format";

const SEITE = 50;
// every status gets a chip (Cockpit lacked bestätigt/abgeschlossen/abgelehnt – audit 06 #12)
const FILTER = Object.keys(STATUS);
const ERK: Record<string, string> = { offen: "Erkundung offen", in_terminierung: "Erkundung angefragt", terminiert: "Erkundung terminiert",
  erkundet: "Erkundet", nicht_noetig: "Ohne Erkundung" };

function Termin({ t }: { t: NonNullable<ObjektZeile["termin"]> }) {
  return (
    <span className="text-text-2">
      <span className={t.art === "installation" ? "text-st-installation" : "text-st-erkundung"}>{t.art === "installation" ? "Installation" : "Erkundung"}</span>
      {" "}{tagKurz(t.beginnt)}, {uhr(t.beginnt)}{t.status === "vorgeschlagen" ? " · Vorschlag" : ""}
      <span className="block truncate text-xs text-text-3">{t.ressource}</span>
    </span>
  );
}

function Pillen({ o }: { o: ObjektZeile }) {
  return (
    <>
      {o.sperre && <span title={o.sperre_text ?? ""} className="mr-1 inline-block rounded-full border border-rose-400/30 px-2 py-0.5 text-[10px] text-rose-200">Gesperrt</span>}
      {o.eigentuemer_art && o.eigentuemer_art !== "unbekannt" && <span className="inline-block rounded-full border border-line px-2 py-0.5 text-[10px] text-text-3">{EIGENTUEMER[o.eigentuemer_art] ?? o.eigentuemer_art}</span>}
    </>
  );
}

export default function Objekte() {
  const [params, setParams] = useSearchParams();
  const status = useMemo(() => (params.get("status") ?? "").split(",").filter(Boolean), [params]);
  const projekt = params.get("projekt") ?? "";
  const [eingabe, setEingabe] = useState(params.get("q") ?? "");
  const [seite, setSeite] = useState(0);

  useEffect(() => {
    const t = setTimeout(() => { if ((new URLSearchParams(window.location.search).get("q") ?? "") !== eingabe.trim()) setze("q", eingabe.trim() || null); }, 250);
    return () => clearTimeout(t);
  }, [eingabe]); // eslint-disable-line react-hooks/exhaustive-deps

  // the object panel is global (Shell renders it for ?objekt=), so every screen opens the same one
  const oeffne = (id: string) => setParams((p) => { const neu = new URLSearchParams(p); neu.set("objekt", id); return neu; });

  function setze(k: string, v: string | null) {
    setParams((p) => { const neu = new URLSearchParams(p); if (v) neu.set(k, v); else neu.delete(k); return neu; }, { replace: true });
    setSeite(0);
  }

  const abfrage = new URLSearchParams({ limit: String(SEITE), offset: String(seite * SEITE) });
  if (params.get("q")) abfrage.set("q", params.get("q")!);
  if (projekt) abfrage.set("projekt_id", projekt);
  status.forEach((s) => abfrage.append("status", s));
  const { daten, fehler, laedt } = useDaten<ObjektSeite>(`objekte?${abfrage}`);
  const export_ = new URLSearchParams(abfrage);
  export_.delete("limit");
  export_.delete("offset");
  const seiten = daten ? Math.max(1, Math.ceil(daten.gesamt / SEITE)) : 1;
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");

  const toggle = (s: string) => setze("status", (status.includes(s) ? status.filter((x) => x !== s) : [...status, s]).join(",") || null);

  return (
    <>
      <Seitenkopf eyebrow="Bestand" titel="Objekte" unter="Jedes Objekt ist eine Gesamtaufgabe — vom ersten Anschreiben bis zum 100 % Ausbau."
        rechts={<a href={`/api/v1/objekte.xlsx?${export_}`} title="Genau die gefilterte Liste, alle Seiten, aktueller Stand"
          className="inline-flex items-center gap-2 rounded-full border border-champagne-400/50 bg-champagne-400/10 px-4 py-2 text-sm text-champagne-100 hover:bg-champagne-400/15"><Download className="size-4" />Excel{daten ? ` (${daten.gesamt.toLocaleString("de-DE")})` : ""}</a>} />

      <div className="glass mb-5 grid grid-cols-[minmax(0,1fr)] gap-4 p-4 sm:p-5">
        <div className="flex flex-col gap-3 md:flex-row">
          <label className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-text-3" />
            <input value={eingabe} onChange={(e) => setEingabe(e.target.value)} placeholder="Straße, PLZ, Kontakt, E-Mail oder OXG-ID"
              className="w-full rounded-xl border border-line bg-ink-850 py-2.5 pl-10 pr-3 text-sm outline-none placeholder:text-text-3 focus:border-champagne-400/50 focus:ring-2 focus:ring-champagne-400/15" />
          </label>
          <select value={projekt} onChange={(e) => setze("projekt", e.target.value || null)}
            className="rounded-xl border border-line bg-ink-850 px-3 py-2.5 text-sm outline-none focus:border-champagne-400/50 md:w-72">
            <option value="">Alle Gebiete</option>
            {projekte?.map((p) => <option key={p.id} value={p.id}>{p.haupt_id ? `   ${p.name}` : p.name}</option>)}
          </select>
        </div>
        <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1 sm:flex-wrap">
          {FILTER.map((s) => (
            <button key={s} onClick={() => toggle(s)}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs transition ${
                status.includes(s) ? "border-champagne-400/40 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:border-white/15"}`}>
              <span className="size-1.5 rounded-full" style={{ background: STATUS[s].farbe }} />{STATUS[s].label}
              <span className="tabular text-text-3">{n(daten?.zaehler?.[s] ?? 0)}</span>
            </button>
          ))}
        </div>
      </div>

      {fehler && <Fehler text={fehler} />}
      <div className="mb-3 text-xs text-text-3">{daten ? `${anz(daten.gesamt, "Objekt", "Objekte")}` : "…"}</div>

      {/* Desktop table */}
      <div className="glass hidden overflow-hidden md:block">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-line text-left text-[11px] uppercase tracking-[0.12em] text-text-3">
              <th className="px-5 py-3 font-medium">Adresse</th><th className="px-3 py-3 font-medium">WE</th>
              <th className="px-3 py-3 font-medium">Stand</th><th className="px-3 py-3 font-medium">Nächster Termin</th>
              <th className="px-3 py-3 font-medium">Erkundung · Aufwand</th><th className="w-8" />
            </tr>
          </thead>
          <tbody className={laedt ? "opacity-50" : ""}>
            {daten?.items.map((o) => (
              <tr key={o.id} onClick={() => oeffne(o.id)} className="cursor-pointer border-b border-line/60 align-top transition last:border-0 hover:bg-white/[0.025]">
                <td className="px-5 py-3.5"><div className="font-medium">{o.strasse}</div>
                  <div className="text-xs text-text-3">{o.plz} {o.ort}{o.kontakt ? ` · ${o.kontakt}` : ""}</div>
                  <div className="mt-1"><Pillen o={o} /></div></td>
                <td className="tabular px-3 py-3.5 text-text-2">{o.we}</td>
                <td className="max-w-[15rem] px-3 py-3.5"><StatusChip status={o.status} klein />
                  {o.lage_text && <div className="mt-1 text-xs text-text-2" title={o.sperre_text ?? o.status_grund ?? ""}>{o.lage_text}</div>}</td>
                <td className="px-3 py-3.5 text-sm">{o.termin ? <Termin t={o.termin} /> : <span className="text-text-3">–</span>}</td>
                <td className="px-3 py-3.5 text-xs text-text-2">{ERK[o.erkundung_status ?? ""] ?? "–"}
                  {o.aufwand_stunden != null && <div className="tabular text-text-3">{o.aufwand_stunden.toLocaleString("de-DE")} Std. (Erkundung)</div>}</td>
                <td className="pr-4 pt-4 text-text-3"><ChevronRight className="size-4" /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile cards */}
      <div className={`grid grid-cols-[minmax(0,1fr)] gap-3 md:hidden ${laedt ? "opacity-50" : ""}`}>
        {daten?.items.map((o) => (
          <button key={o.id} onClick={() => oeffne(o.id)} className="glass flex min-w-0 items-center gap-3 p-4 text-left">
            <div className="min-w-0 flex-1">
              <div className="truncate font-medium">{o.strasse}</div>
              <div className="truncate text-xs text-text-3">{o.plz} {o.ort} · {o.we} WE · {o.kontakt ?? "—"}</div>
              <div className="mt-2 flex flex-wrap items-center gap-1"><StatusChip status={o.status} klein /><Pillen o={o} /></div>
              {o.lage_text && <div className="mt-1 truncate text-xs text-text-2">{o.lage_text}</div>}
              {o.termin && <div className="mt-1 text-xs"><Termin t={o.termin} /></div>}
            </div>
            <ChevronRight className="size-4 shrink-0 text-text-3" />
          </button>
        ))}
      </div>

      {daten && seiten > 1 && (
        <div className="mt-5 flex items-center justify-center gap-3 text-sm">
          <button onClick={() => setSeite((x) => Math.max(0, x - 1))} disabled={seite === 0} aria-label="Vorherige Seite"
            className="rounded-full border border-line p-2 text-text-2 hover:border-champagne-400/40 disabled:opacity-30"><ChevronLeft className="size-4" /></button>
          <span className="tabular text-text-2">Seite {n(seite + 1)} von {n(seiten)} · {n(seite * SEITE + 1)}–{n(Math.min(daten.gesamt, (seite + 1) * SEITE))}</span>
          <button onClick={() => setSeite((x) => Math.min(seiten - 1, x + 1))} disabled={seite >= seiten - 1} aria-label="Nächste Seite"
            className="rounded-full border border-line p-2 text-text-2 hover:border-champagne-400/40 disabled:opacity-30"><ChevronRight className="size-4" /></button>
        </div>
      )}

    </>
  );
}
