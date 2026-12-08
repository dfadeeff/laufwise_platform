import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, Download, SlidersHorizontal, X } from "lucide-react";
import { BuchungChip, Seitenkopf } from "../components/ui";
import { type KalenderAntwort, type KalenderEintrag, type KapTag, useDaten } from "../lib/api";
import { BUCHUNG, isoTag, n } from "../lib/format";

type Ansicht = "monat" | "woche" | "tag";
const WT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const PX_H = 96;  // a 30-minute visit needs room for two lines
const TZ = "Europe/Berlin";

function plus(d: Date, tage: number) { const x = new Date(d); x.setDate(x.getDate() + tage); return x; }
function montagVon(d: Date) { const m = new Date(d); m.setHours(0, 0, 0, 0); return plus(m, -((m.getDay() + 6) % 7)); }
/** Berlin calendar day and minutes of an instant: the calendar is in Berlin wherever the browser is. */
function berlin(iso: string): { tag: string; min: number } {
  const t = new Date(iso);
  const tag = t.toLocaleDateString("sv-SE", { timeZone: TZ });
  const [h, m] = t.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit", timeZone: TZ }).split(":").map(Number);
  return { tag, min: h * 60 + m };
}
function zeitraum(ansicht: Ansicht, anker: Date): [Date, Date] {
  if (ansicht === "tag") return [anker, anker];
  if (ansicht === "woche") { const m = montagVon(anker); return [m, plus(m, 6)]; }
  const erster = new Date(anker.getFullYear(), anker.getMonth(), 1);
  const start = montagVon(erster);
  const letzter = new Date(anker.getFullYear(), anker.getMonth() + 1, 0);
  return [start, plus(montagVon(letzter), 6)];
}

/** One block per day an entry covers; a multi-day installation shows on each of its days as „Tag x/y“. */
type Block = { e: KalenderEintrag; tag: string; von: number; bis: number; teil: number; teile: number };
function bloecke(liste: KalenderEintrag[]): Block[] {
  const out: Block[] = [];
  for (const e of liste) {
    const a = berlin(e.beginnt), z = berlin(e.endet);
    const tage = e.tage?.length ? e.tage : [a.tag];
    tage.forEach((tag, i) => {
      const bis = i === tage.length - 1 ? z.min : 19 * 60;  // a chain runs to the end of the Trupp day until its last day
      out.push({ e, tag, von: a.min, bis: Math.max(bis, a.min + 15), teil: i + 1, teile: tage.length });
    });
  }
  return out;
}
/** Overlapping blocks (e.g. a cancelled booking and its replacement) sit side by side, not on top. */
function spalten(liste: Block[]): Map<Block, { spalte: number; von: number }> {
  const out = new Map<Block, { spalte: number; von: number }>();
  const sortiert = [...liste].sort((a, b) => a.von - b.von || (a.e.status === "abgesagt" ? 1 : -1));
  let gruppe: Block[] = [], ende = -1;
  const fertig = () => {
    const enden: number[] = [];
    const idx = gruppe.map((b) => { let i = enden.findIndex((x) => x <= b.von); if (i < 0) { i = enden.length; enden.push(0); } enden[i] = b.bis; return i; });
    gruppe.forEach((b, k) => out.set(b, { spalte: idx[k], von: enden.length }));
  };
  for (const b of sortiert) {
    if (gruppe.length && b.von >= ende) { fertig(); gruppe = []; ende = -1; }
    gruppe.push(b); ende = Math.max(ende, b.bis);
  }
  if (gruppe.length) fertig();
  return out;
}
const hhmm = (m: number) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;

export default function Kalender() {
  const [params, setParams] = useSearchParams();
  const mobil = typeof window !== "undefined" && window.matchMedia("(max-width: 767px)").matches;
  const art = (params.get("art") === "installation" ? "installation" : "erkundung") as "erkundung" | "installation";
  const ansicht = (["monat", "woche", "tag"].includes(params.get("ansicht") ?? "") ? params.get("ansicht") : mobil ? "tag" : "woche") as Ansicht;
  const anker = useMemo(() => { const d = params.get("datum"); const x = d ? new Date(`${d}T12:00:00`) : new Date(); x.setHours(12, 0, 0, 0); return x; }, [params]);
  const person = params.get("person") ?? "";
  const projekt = params.get("projekt") ?? "";
  const [filterOffen, setFilterOffen] = useState(false);
  const [q, setQ] = useState("");
  const [plz, setPlz] = useState<string[]>([]);
  const [status, setStatus] = useState<string[]>([]);

  const setze = (k: Record<string, string | null>) => {
    const p = new URLSearchParams(params);
    for (const [a, b] of Object.entries(k)) { if (b === null || b === "") p.delete(a); else p.set(a, b); }
    setParams(p, { replace: true });
  };
  const [von, bis] = zeitraum(ansicht, anker);
  const abfrage = new URLSearchParams({ von: isoTag(von), bis: isoTag(bis), art });
  if (person) abfrage.set("ressource_id", person);
  if (projekt) abfrage.set("projekt_id", projekt);
  if (q.trim()) abfrage.set("q", q.trim());
  plz.forEach((p) => abfrage.append("plz", p));
  status.forEach((s) => abfrage.append("status", s));
  const { daten: kal, laedt, fehler } = useDaten<KalenderAntwort>(`kalender?${abfrage}`);

  const eintraege = kal?.eintraege ?? [];
  const alle = bloecke(eintraege);
  const personen = kal?.personen ?? [];
  const wort = art === "erkundung" ? "Erkunder" : "Trupps";
  const filterAn = !!(q.trim() || plz.length || status.length);
  const schritt = ansicht === "monat" ? 0 : ansicht === "woche" ? 7 : 1;
  const springe = (r: number) => {
    const d = schritt ? plus(anker, r * schritt) : new Date(anker.getFullYear(), anker.getMonth() + r, 1, 12);
    setze({ datum: isoTag(d) });
  };
  const titel = ansicht === "monat" ? anker.toLocaleDateString("de-DE", { month: "long", year: "numeric" })
    : ansicht === "woche" ? `${von.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit" })} – ${bis.toLocaleDateString("de-DE", { day: "2-digit", month: "2-digit", year: "numeric" })}`
    : anker.toLocaleDateString("de-DE", { weekday: mobil ? "short" : "long", day: "2-digit", month: mobil ? "2-digit" : "long", year: "numeric" });
  const kap = new Map((kal?.tage ?? []).map((t) => [t.datum, t]));
  const zahl = new Set(eintraege.map((e) => e.id)).size;
  const knopf = (an: boolean) => `rounded-full px-3.5 py-1.5 text-sm transition ${an ? "bg-champagne-300 text-ink-900" : "text-text-2 hover:text-text"}`;

  return (
    <>
      <Seitenkopf eyebrow="Planung" titel="Kalender" unter="Jeder Erkunder und jeder Trupp hat seinen eigenen Kalender. Mit Microsoft 365 spiegelt er sich in sein Outlook." />

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex rounded-full border border-line p-1" role="group" aria-label="Terminart">
          {(["erkundung", "installation"] as const).map((a) => <button key={a} aria-pressed={art === a} onClick={() => setze({ art: a, person: null })} className={knopf(art === a)}>{a === "erkundung" ? "Erkundung" : "Installation"}</button>)}
        </div>
        <div className="flex rounded-full border border-line p-1" role="group" aria-label="Ansicht">
          {(["monat", "woche", "tag"] as const).map((a) => <button key={a} aria-pressed={ansicht === a} onClick={() => setze({ ansicht: a })} className={knopf(ansicht === a)}>{a[0].toUpperCase() + a.slice(1)}</button>)}
        </div>
        <div className="ml-auto flex gap-2">
          {(["csv", "ics"] as const).map((f) => (
            <a key={f} href={`/api/v1/kalender.${f}?${abfrage}`} download title={f === "ics" ? "Bestätigte Termine für Outlook, Google oder Apple" : "Alle Termine dieser Ansicht für Excel"}
              className="inline-flex items-center gap-1.5 rounded-full border border-line px-3.5 py-1.5 text-sm text-text-2 hover:text-text"><Download className="size-3.5" />{f === "ics" ? "Kalenderdatei (ICS)" : "CSV"}</a>))}
        </div>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <button onClick={() => springe(-1)} className="rounded-full border border-line p-2 text-text-2 hover:text-text" aria-label="Zurück"><ChevronLeft className="size-4" /></button>
        <button onClick={() => setze({ datum: null })} className="rounded-full border border-line px-4 py-1.5 text-sm text-text-2 hover:text-text">Heute</button>
        <button onClick={() => springe(1)} className="rounded-full border border-line p-2 text-text-2 hover:text-text" aria-label="Vor"><ChevronRight className="size-4" /></button>
        <span className="mx-1 text-sm font-medium capitalize">{titel}</span>
        <select value={person} onChange={(e) => setze({ person: e.target.value })} aria-label={wort}
          className="rounded-full border border-line bg-ink-900 px-3 py-1.5 text-sm text-text">
          <option value="">Alle {wort}</option>
          {personen.map((p) => <option key={p.id} value={p.id}>{p.name}{p.aktiv ? "" : " (ausgeschieden)"}</option>)}
        </select>
        <span className="tabular text-sm text-text-3">{n(zahl)} {zahl === 1 ? "Termin" : "Termine"}</span>
        <button onClick={() => setFilterOffen((x) => !x)} aria-expanded={filterOffen}
          className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-sm ${filterAn ? "border-champagne-400/50 text-champagne-200" : "border-line text-text-2 hover:text-text"}`}>
          <SlidersHorizontal className="size-3.5" />Weitere Filter{filterAn ? " ·" : ""}</button>
        {laedt && <span className="text-xs text-text-3">Wird geladen …</span>}
      </div>

      {filterOffen && (
        <div className="glass mb-4 grid gap-4 p-4 text-sm">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Adresse, PLZ oder Ort – z. B. Bergiusstraße"
            className="w-full rounded-xl border border-line bg-ink-900 px-3 py-2 text-sm text-text sm:max-w-md" />
          <Facette titel="Status" werte={Object.keys(BUCHUNG)} label={(k) => `${BUCHUNG[k].label} ${kal?.zaehler[k] ? `(${kal.zaehler[k]})` : ""}`} an={status} setze={setStatus} />
          {(kal?.plz.length ?? 0) > 1 && <Facette titel="PLZ" werte={kal!.plz} label={(k) => k} an={plz} setze={setPlz} />}
          {filterAn && <button onClick={() => { setQ(""); setPlz([]); setStatus([]); }} className="inline-flex w-fit items-center gap-1 text-xs text-text-2 hover:text-text"><X className="size-3" />Filter zurücksetzen</button>}
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-text-2">
        {Object.entries(BUCHUNG).map(([k, v]) => <span key={k} className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: v.farbe }} />{v.label} <span className="tabular text-text-3">{n(kal?.zaehler[k] ?? 0)}</span></span>)}
      </div>

      {fehler && <div className="glass mb-4 p-4 text-sm text-[#ff9d9d]">{fehler}</div>}
      <div className={laedt ? "opacity-60 transition" : "transition"}>
        {ansicht === "monat" && <Monat anker={anker} von={von} bloecke={alle} kap={kap} mitPerson={!person} zumTag={(t) => setze({ ansicht: "tag", datum: t })} />}
        {ansicht !== "monat" && (alle.length === 0
          ? <div className="glass p-6 text-sm text-text-2">In diesem Zeitraum ist mit dieser Auswahl kein Termin gebucht.</div>
          : <Raster tage={ansicht === "woche" ? Array.from({ length: 7 }, (_, i) => isoTag(plus(von, i))) : [isoTag(anker)]}
              bloecke={alle} kap={kap} personen={ansicht === "tag" && !person ? personen.filter((p) => alle.some((b) => b.e.ressource_id === p.id)) : null}
              mitPerson={!person} />)}
      </div>
    </>
  );
}

function Facette({ titel, werte, label, an, setze }: { titel: string; werte: string[]; label: (k: string) => string; an: string[]; setze: (x: string[]) => void }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="w-14 text-xs text-text-3">{titel}</span>
      {werte.map((w) => <button key={w} aria-pressed={an.includes(w)} onClick={() => setze(an.includes(w) ? an.filter((x) => x !== w) : [...an, w])}
        className={`rounded-full border px-3 py-1 text-xs ${an.includes(w) ? "border-champagne-400/50 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2"}`}>{label(w)}</button>)}
    </div>
  );
}

function KapText({ k }: { k?: KapTag }) {
  if (!k || !k.kapazitaet_we) return null;
  // a day is full by flats or by objects (at most one object per half day and crew), whichever comes first
  const voll = k.belegt_objekte >= k.kapazitaet_objekte;
  const frei = voll ? 0 : Math.max(0, k.kapazitaet_we - k.belegt_we);
  return <span className={`tabular text-[10px] ${frei ? "text-text-3" : "text-[#f3c26b]"}`}
    title={`${k.belegt_objekte} von ${k.kapazitaet_objekte} Objekten, ${k.belegt_we} von ${k.kapazitaet_we} WE`}>{voll ? "voll" : `${frei}/${k.kapazitaet_we} WE frei`}</span>;
}

function Monat({ anker, von, bloecke, kap, mitPerson, zumTag }: { anker: Date; von: Date; bloecke: Block[]; kap: Map<string, KapTag>; mitPerson: boolean; zumTag: (t: string) => void }) {
  const anzahl = Math.round((zeitraum("monat", anker)[1].getTime() - von.getTime()) / 864e5) + 1;
  const tage = Array.from({ length: anzahl }, (_, i) => plus(von, i));
  const heute = isoTag(new Date());
  return (
    <div className="glass overflow-x-auto">
      <div className="grid min-w-[760px] grid-cols-7">
        {WT.map((w) => <div key={w} className="border-b border-line px-3 py-2 text-[11px] uppercase tracking-wider text-text-3">{w}</div>)}
        {tage.map((d) => {
          const t = isoTag(d), fremd = d.getMonth() !== anker.getMonth();
          const liste = bloecke.filter((b) => b.tag === t).sort((a, b) => a.von - b.von);
          return (
            <div key={t} className={`min-h-28 border-b border-l border-line p-1.5 first:border-l-0 [&:nth-child(7n+1)]:border-l-0 ${fremd ? "bg-black/20 opacity-60" : ""}`}>
              <div className="mb-1 flex items-baseline justify-between gap-1 px-1">
                <button onClick={() => zumTag(t)} className={`text-sm font-semibold ${t === heute ? "gold-text" : ""}`}>{d.getDate()}</button>
                <KapText k={kap.get(t)} />
              </div>
              <div className="grid gap-1">
                {liste.slice(0, 4).map((b) => <Karte key={b.e.id + b.tag} b={b} mitPerson={mitPerson} klein />)}
                {liste.length > 4 && <button onClick={() => zumTag(t)} className="px-1 text-left text-[11px] text-champagne-200">+ {liste.length - 4} weitere</button>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/** Open an object in the panel and keep the calendar's own view (art, ansicht, datum, person, projekt). */
function mitObjekt(id: string) {
  const p = new URLSearchParams(window.location.search);
  p.set("objekt", id);
  return `?${p}`;
}

function Karte({ b, mitPerson, klein = false }: { b: Block; mitPerson: boolean; klein?: boolean }) {
  const farbe = BUCHUNG[b.e.status]?.farbe ?? "var(--color-st-neutral)";
  const ab = b.e.status === "abgesagt";
  return (
    <Link to={mitObjekt(b.e.objekt_id)} title={`${b.e.adresse}, ${b.e.plz ?? ""} ${b.e.ort} · ${hhmm(b.von)}–${hhmm(b.bis)} · ${b.e.ressource}${b.teile > 1 ? ` · Tag ${b.teil}/${b.teile}` : ""}`}
      className={`block overflow-hidden rounded-md border-l-[3px] bg-white/[0.04] px-1.5 py-1 leading-tight hover:bg-white/[0.08] ${ab ? "opacity-50" : ""} ${klein ? "text-[11px]" : "text-xs"}`}
      style={{ borderColor: farbe }}>
      <div className={`truncate font-medium ${ab ? "line-through" : ""}`}>{b.e.adresse} <span className="text-text-3">· {b.e.we} WE</span></div>
      <div className="truncate text-text-3">{hhmm(b.von)}{b.teile > 1 ? ` · Tag ${b.teil}/${b.teile}` : ""}{mitPerson ? ` · ${b.e.ressource}` : ""}</div>
    </Link>
  );
}

/** Week (7 days, one column per day) or day (one column per person). The hours follow the appointments. */
function Raster({ tage, bloecke, kap, personen, mitPerson }: { tage: string[]; bloecke: Block[]; kap: Map<string, KapTag>; personen: { id: string; name: string }[] | null; mitPerson: boolean }) {
  const sichtbar = bloecke.filter((b) => tage.includes(b.tag));
  const start = Math.min(8 * 60, ...sichtbar.map((b) => b.von)), ende = Math.max(18 * 60, ...sichtbar.map((b) => b.bis));
  const h0 = Math.floor(start / 60), h1 = Math.ceil(ende / 60);
  const spaltenDef = personen ? personen.map((p) => ({ key: p.id, kopf: p.name, liste: sichtbar.filter((b) => b.e.ressource_id === p.id), tag: tage[0] }))
    : tage.map((t) => ({ key: t, kopf: t, liste: sichtbar.filter((b) => b.tag === t), tag: t }));
  const heute = isoTag(new Date());
  return (
    <>
      <div className="glass hidden overflow-x-auto md:block">
        <div style={{ minWidth: 56 + spaltenDef.length * (personen ? 180 : 120) }}>
          <div className="grid border-b border-line" style={{ gridTemplateColumns: `56px repeat(${spaltenDef.length}, minmax(0,1fr))` }}>
            <div />
            {spaltenDef.map((sp) => {
              const d = new Date(`${sp.tag}T12:00:00`);
              return (
                <div key={sp.key} className="border-l border-line px-3 py-2.5">
                  {personen ? <div className="truncate text-sm font-medium">{sp.kopf}</div> : <>
                    <div className={`text-[11px] uppercase tracking-wider ${sp.tag === heute ? "text-champagne-300" : "text-text-3"}`}>{WT[(d.getDay() + 6) % 7]}</div>
                    <div className={`text-lg font-semibold ${sp.tag === heute ? "gold-text" : ""}`}>{d.getDate()}</div></>}
                  {!personen && <KapText k={kap.get(sp.tag)} />}
                </div>
              );
            })}
          </div>
          <div className="relative grid" style={{ gridTemplateColumns: `56px repeat(${spaltenDef.length}, minmax(0,1fr))`, height: (h1 - h0) * PX_H }}>
            <div className="relative">
              {Array.from({ length: h1 - h0 }, (_, h) => <div key={h} className="absolute right-2 text-[10px] tabular text-text-3" style={{ top: h * PX_H - 6 }}>{String(h0 + h).padStart(2, "0")}:00</div>)}
            </div>
            {spaltenDef.map((sp) => {
              const lage = spalten(sp.liste);
              return (
                <div key={sp.key} className="relative border-l border-line">
                  {Array.from({ length: h1 - h0 }, (_, h) => <div key={h} className="absolute inset-x-0 border-t border-line/50" style={{ top: h * PX_H }} />)}
                  {sp.liste.map((b) => {
                    const { spalte, von } = lage.get(b)!;
                    return (
                      <div key={b.e.id + b.tag} className="absolute hover:z-10" style={{ top: ((b.von - h0 * 60) / 60) * PX_H + 1, height: Math.max(26, ((b.bis - b.von) / 60) * PX_H - 3), left: `calc(${(spalte / von) * 100}% + 3px)`, width: `calc(${100 / von}% - 6px)` }}>
                        <div className="h-full [&>a]:h-full"><Karte b={b} mitPerson={mitPerson && !personen} /></div>
                      </div>
                    );
                  })}
                </div>
              );
            })}
          </div>
        </div>
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 md:hidden">
        {tage.map((t) => {
          const liste = sichtbar.filter((b) => b.tag === t).sort((a, b) => a.von - b.von);
          if (!liste.length) return null;
          return (
            <div key={t}>
              <div className="eyebrow mb-2 flex items-center justify-between gap-2">{new Date(`${t}T12:00:00`).toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long" })}<KapText k={kap.get(t)} /></div>
              <div className="grid grid-cols-[minmax(0,1fr)] gap-2">
                {liste.map((b) => (
                  <Link key={b.e.id + t} to={mitObjekt(b.e.objekt_id)} className={`glass flex items-center gap-3 p-3 ${b.e.status === "abgesagt" ? "opacity-50" : ""}`}>
                    <span className="tabular w-11 text-sm text-text-2">{hhmm(b.von)}</span>
                    <div className="min-w-0 flex-1"><div className="truncate text-sm">{b.e.adresse}</div>
                      <div className="truncate text-xs text-text-3">{b.e.we} WE · {b.e.ort}{mitPerson ? ` · ${b.e.ressource}` : ""}{b.teile > 1 ? ` · Tag ${b.teil}/${b.teile}` : ""}</div></div>
                    <BuchungChip status={b.e.status} />
                  </Link>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </>
  );
}
