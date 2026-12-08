import { SitzungenDialog, SitzungsHinweis } from "./Sitzung";
import { Fehlergrenze } from "./Fehlergrenze";
import { useCallback, useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useSearchParams } from "react-router-dom";
import {
  BarChart3, Building2, KeyRound, LogOut, ClipboardList, HardHat, LifeBuoy, Route, Settings, History, ShieldOff, FileUp, FileSpreadsheet, FileBarChart, CalendarDays, CalendarRange, Inbox, LayoutGrid, ListChecks, Map, MoreHorizontal, PhoneCall, Search, Send, Sparkles, Sun, Users, X,
} from "lucide-react";
import ObjektPanel from "./ObjektPanel";
import Suchpalette from "./Suchpalette";
import { GEAENDERT, sende, useDaten, type Ich } from "../lib/api";
import { ProjektWahl, useGlobalesProjekt } from "../lib/projekt";

type Punkt = { to: string; label: string; icon: typeof Sun; zahl?: "heute" | "klaerfaelle" | "anrufe" | "posteingang"; admin?: boolean };
const GRUPPEN: { titel: string; punkte: Punkt[] }[] = [
  { titel: "Arbeit", punkte: [
    { to: "/", label: "Heute", icon: Sun, zahl: "heute" },
    { to: "/klaerfaelle", label: "Klärfälle", icon: ListChecks, zahl: "klaerfaelle" },
    { to: "/anrufliste", label: "Anrufliste", icon: PhoneCall, zahl: "anrufe" },
    { to: "/posteingang", label: "Posteingang", icon: Inbox, zahl: "posteingang" },
    { to: "/assistent", label: "Assistent", icon: Sparkles },
  ] },
  { titel: "Planung", punkte: [
    { to: "/objekte", label: "Objekte", icon: Building2 },
    { to: "/kalender", label: "Kalender", icon: CalendarDays },
    { to: "/installation", label: "Installation", icon: HardHat },
    { to: "/aushang", label: "Aushänge", icon: ClipboardList },
    { to: "/playbook", label: "Playbook", icon: Route },
    { to: "/terminplan", label: "Terminplan", icon: CalendarRange },
    { to: "/postausgang", label: "Postausgang", icon: Send },
  ] },
  { titel: "Stammdaten", punkte: [
    { to: "/projekte", label: "Projekte", icon: Map },
    { to: "/team", label: "Team", icon: Users },
    { to: "/uebersicht", label: "Übersicht", icon: BarChart3 },
  ] },
  { titel: "Daten", punkte: [
    { to: "/tagesreport", label: "Tagesreport", icon: FileBarChart },
    { to: "/import", label: "Import", icon: FileUp },
    { to: "/excel", label: "Excel-Listen", icon: FileSpreadsheet },
    { to: "/sperren", label: "Sperren & Pausen", icon: ShieldOff },
    { to: "/protokoll", label: "Protokoll", icon: History },
  ] },
  { titel: "System", punkte: [
    { to: "/einstellungen", label: "Einstellungen", icon: Settings },
    { to: "/support", label: "Support", icon: LifeBuoy },
    { to: "/benutzer", label: "Zugänge", icon: KeyRound, admin: true },
  ] },
];
const ALLE = GRUPPEN.flatMap((g) => g.punkte);
const MOBIL = ["/", "/klaerfaelle", "/anrufliste", "/objekte"];

type Zaehler = { antworten_gesamt: number; anrufe_gesamt: number; unzugeordnet: number; klaerfaelle_offen: number };

function Logo() {
  return (
    <div className="flex items-center gap-3">
      <svg viewBox="0 0 64 64" className="size-9 shrink-0" aria-hidden>
        <defs>
          <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#f3dfb3" />
            <stop offset="1" stopColor="#b8925a" />
          </linearGradient>
        </defs>
        <rect width="64" height="64" rx="16" fill="#0e1526" stroke="rgb(255 255 255 / 0.08)" />
        <path d="M12 40 C 24 40, 26 22, 38 22 S 52 30, 52 30" fill="none" stroke="url(#lg)" strokeWidth="4" strokeLinecap="round" />
        <circle cx="12" cy="40" r="4" fill="#7dd3fc" />
        <circle cx="52" cy="30" r="4" fill="#f3dfb3" />
      </svg>
      <div className="leading-tight">
        <div className="text-[15px] font-semibold tracking-tight">TLI <span className="gold-text">Terminierung</span></div>
        <div className="text-[11px] text-text-3">NE4 · OXG Glasfaser</div>
      </div>
    </div>
  );
}

export default function Shell() {
  const [params, setParams] = useSearchParams();
  const ort = useLocation();
  // the support form says which page someone came from
  useEffect(() => { if (ort.pathname !== "/support") sessionStorage.setItem("letzte_seite", ort.pathname); }, [ort.pathname]);
  const objekt = params.get("objekt");
  useGlobalesProjekt();
  const projekt = params.get("projekt");
  const [suche, setSuche] = useState(false);
  const [mehr, setMehr] = useState(false);
  // counters refresh on every navigation; a page that changes something navigates or reloads itself
  const [neu, setNeu] = useState(0);
  useEffect(() => {
    const f = () => setNeu((x) => x + 1);
    window.addEventListener(GEAENDERT, f);
    return () => window.removeEventListener(GEAENDERT, f);
  }, []);
  const { daten: z } = useDaten<Zaehler>(`heute?_=${encodeURIComponent(ort.pathname)}${projekt ? `&projekt_id=${projekt}` : ""}`, neu);
  const { daten: ich } = useDaten<Ich>("me");
  const gruppen = GRUPPEN.map((g) => ({ ...g, punkte: g.punkte.filter((p) => !p.admin || ich?.rolle === "admin") }));
  const zahl = (k?: Punkt["zahl"]) => !z || !k ? 0 : k === "heute" ? z.antworten_gesamt + z.anrufe_gesamt
    : k === "klaerfaelle" ? z.klaerfaelle_offen : k === "anrufe" ? z.anrufe_gesamt : z.unzugeordnet;
  const schliessen = useCallback(() => setParams((p) => { const n = new URLSearchParams(p); n.delete("objekt"); return n; }), [setParams]);

  useEffect(() => {
    const k = (e: KeyboardEvent) => { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setSuche((x) => !x); } };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, []);
  useEffect(() => setMehr(false), [ort.pathname]);

  const link = (p: Punkt, klein = false) => (
    <NavLink key={p.to} to={p.to} end={p.to === "/"}
      className={({ isActive }) => `group flex items-center gap-3 rounded-xl px-3 ${klein ? "py-3" : "py-2"} text-sm transition ${
        isActive ? "bg-white/[0.06] text-text shadow-[inset_0_0_0_1px_rgb(255_255_255/0.06)]" : "text-text-2 hover:bg-white/[0.03] hover:text-text"}`}>
      {({ isActive }) => (
        <>
          <p.icon className={`size-[18px] ${isActive ? "text-champagne-300" : "text-text-3 group-hover:text-text-2"}`} strokeWidth={1.75} />
          <span className="flex-1">{p.label}</span>
          {zahl(p.zahl) > 0 && <span className="tabular rounded-full bg-white/[0.06] px-2 py-0.5 text-[11px] text-text-2">{zahl(p.zahl)}</span>}
        </>
      )}
    </NavLink>
  );

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[260px_1fr]">
      <aside className="sticky top-0 hidden h-dvh flex-col overflow-y-auto border-r border-line px-5 py-6 lg:flex">
        <Logo />
        <button onClick={() => setSuche(true)} className="mt-8 flex items-center gap-2.5 rounded-xl border border-line bg-white/[0.02] px-3 py-2.5 text-sm text-text-3 hover:text-text-2">
          <Search className="size-4" /><span className="flex-1 text-left">Objekt suchen</span><kbd className="rounded border border-line px-1.5 text-[10px]">⌘K</kbd>
        </button>
        <ProjektWahl className="mt-3 w-full rounded-xl border border-line bg-ink-850 px-3 py-2.5 text-sm text-text-2 outline-none focus:border-champagne-400/50" />
        {gruppen.map((g) => (
          <nav key={g.titel} className="mt-6 flex flex-col gap-0.5">
            <div className="eyebrow mb-1.5 px-3">{g.titel}</div>
            {g.punkte.map((p) => link(p))}
          </nav>
        ))}
        <div className="mt-auto pt-6">{ich && <Konto ich={ich} />}</div>
      </aside>

      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-line bg-ink-900/80 px-4 py-3 backdrop-blur-xl lg:hidden">
        <Logo />
        <div className="flex min-w-0 items-center gap-2">
          <ProjektWahl className="min-w-0 max-w-[9.5rem] truncate rounded-full border border-line bg-ink-850 px-3 py-2 text-xs text-text-2 outline-none" />
          <button onClick={() => setSuche(true)} aria-label="Objekt suchen" className="shrink-0 rounded-full border border-line p-2.5 text-text-2"><Search className="size-4" /></button>
        </div>
      </header>

      <main className="min-w-0 px-4 pb-28 pt-6 sm:px-6 lg:px-10 lg:pb-12 lg:pt-10">
        {ich?.vorschau && (
          <div className="mx-auto mb-5 max-w-[1400px] rounded-2xl border border-champagne-400/30 bg-champagne-400/[0.06] px-4 py-2.5 text-sm text-text-2">
            <span className="font-medium text-champagne-200">Vorschau</span> · alle Objekte, Namen und Adressen sind erfunden. Es wird nichts verschickt, nichts geht an Outlook oder Excel.
          </div>
        )}
        <SitzungsHinweis />
        <div className="mx-auto max-w-[1400px]"><Fehlergrenze key={ort.pathname} bereich={ort.pathname}><Outlet /></Fehlergrenze></div>
      </main>

      <nav className="fixed inset-x-3 bottom-3 z-30 grid grid-cols-5 rounded-2xl border border-line bg-ink-850/90 p-1.5 backdrop-blur-xl lg:hidden"
        style={{ paddingBottom: "max(0.375rem, env(safe-area-inset-bottom))" }}>
        {ALLE.filter((p) => MOBIL.includes(p.to)).map((p) => (
          <NavLink key={p.to} to={p.to} end={p.to === "/"} aria-label={p.label}
            className={({ isActive }) => `relative flex min-w-0 flex-col items-center gap-1 rounded-xl py-2 text-[10px] ${isActive ? "bg-white/[0.07] text-champagne-200" : "text-text-3"}`}>
            <p.icon className="size-5" strokeWidth={1.75} />
            <span className="max-w-full truncate">{p.label}</span>
            {zahl(p.zahl) > 0 && <span className="tabular absolute right-1.5 top-1 rounded-full bg-champagne-300 px-1.5 text-[9px] font-semibold text-ink-950">{zahl(p.zahl)}</span>}
          </NavLink>
        ))}
        <button onClick={() => setMehr(true)} className="flex flex-col items-center gap-1 rounded-xl py-2 text-[10px] text-text-3" aria-label="Weitere Bereiche">
          <MoreHorizontal className="size-5" strokeWidth={1.75} />Mehr
        </button>
      </nav>

      {mehr && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal aria-label="Weitere Bereiche">
          <div className="absolute inset-0 bg-ink-950/70 backdrop-blur-sm" onClick={() => setMehr(false)} />
          <div className="absolute inset-x-0 bottom-0 max-h-[85dvh] overflow-y-auto rounded-t-3xl border-t border-line bg-ink-850 p-5" style={{ animation: "rise .3s ease both" }}>
            <div className="mb-3 flex items-center justify-between">
              <span className="inline-flex items-center gap-2 text-sm font-medium"><LayoutGrid className="size-4 text-champagne-300" />Alle Bereiche</span>
              <button onClick={() => setMehr(false)} aria-label="Schließen" className="rounded-full border border-line p-2 text-text-2"><X className="size-4" /></button>
            </div>
            {gruppen.map((g) => (
              <div key={g.titel} className="mt-4"><div className="eyebrow mb-1 px-3">{g.titel}</div><div className="grid gap-0.5">{g.punkte.map((p) => link(p, true))}</div></div>
            ))}
            {ich && <div className="mt-5"><Konto ich={ich} /></div>}
          </div>
        </div>
      )}

      {suche && <Suchpalette schliessen={() => setSuche(false)} waehle={(id) => { setSuche(false); setParams((p) => { const n = new URLSearchParams(p); n.set("objekt", id); return n; }); }} />}
      {objekt && <ObjektPanel key={objekt} id={objekt} schliessen={schliessen} />}
    </div>
  );
}

function Konto({ ich }: { ich: Ich }) {
  const [fehler, setFehler] = useState<string | null>(null);
  const [liste, setListe] = useState(false);
  const abmelden = async (ueberall: boolean) => {
    try { await sende("POST", "abmelden", { ueberall }); window.location.href = "/anmelden?abgemeldet=1"; } catch (e) { setFehler((e as Error).message); }
  };
  return (
    <div className="rounded-2xl border border-line bg-white/[0.02] p-4">
      <div className="truncate text-sm font-medium">{ich.name}</div>
      <div className="truncate text-xs text-text-3">{ich.anmeldung ? `${ich.email} · ${ich.rolle === "admin" ? "Admin" : "Büro"}` : "Lokal, ohne Anmeldung"}</div>
      {ich.anmeldung && (
        <div className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-xs">
          <button onClick={() => abmelden(false)} className="inline-flex items-center gap-1 text-text-2 hover:text-text"><LogOut className="size-3.5" />Abmelden</button>
          <button onClick={() => setListe(true)} className="text-text-3 hover:text-text-2">Sitzungen</button>
        </div>
      )}
      {liste && <SitzungenDialog schliessen={() => setListe(false)} ueberallAbmelden={() => abmelden(true)} />}
      {fehler && <p className="mt-2 text-xs text-[#ff9d9d]">{fehler}</p>}
    </div>
  );
}
