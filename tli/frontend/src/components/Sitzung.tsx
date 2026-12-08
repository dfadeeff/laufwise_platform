import { useEffect, useState } from "react";
import { Clock, X } from "lucide-react";
import { beobachteSitzung, hole, type SitzungsEnde } from "../lib/api";
import { datum, uhr } from "../lib/format";

const VORLAUF_MS = 5 * 60_000;

/** Five minutes before the session ends: say when, and offer to stay (any request renews an idle session). */
export function SitzungsHinweis() {
  const [ende, setEnde] = useState<SitzungsEnde | null>(null);
  const [jetzt, setJetzt] = useState(Date.now());
  const [laeuft, setLaeuft] = useState(false);
  useEffect(() => beobachteSitzung(setEnde), []);
  useEffect(() => {
    const tick = () => setJetzt(Date.now());
    const t = window.setInterval(tick, 15_000);
    document.addEventListener("visibilitychange", tick);
    return () => { window.clearInterval(t); document.removeEventListener("visibilitychange", tick); };
  }, []);
  if (!ende || ende.ablauf.getTime() - jetzt > VORLAUF_MS) return null;
  const um = uhr(ende.ablauf.toISOString());
  async function bleiben() {
    setLaeuft(true);
    try { await hole("me"); } finally { setLaeuft(false); }
  }
  return (
    <div role="status" className="fixed inset-x-3 top-3 z-50 mx-auto flex max-w-xl flex-wrap items-center gap-3 rounded-2xl border border-[#f3c26b]/40 bg-ink-850/95 px-4 py-3 text-sm shadow-2xl backdrop-blur-xl">
      <Clock className="size-4 shrink-0 text-[#f3c26b]" />
      <span className="min-w-0 flex-1">{ende.grenze === "leerlauf" ? `Ohne Aktivität endet die Sitzung um ${um} Uhr.` : `Die Sitzung endet um ${um} Uhr. Danach bitte neu anmelden – offene Eingaben vorher speichern.`}</span>
      {ende.grenze === "leerlauf" && <button disabled={laeuft} onClick={bleiben} className="rounded-full bg-champagne-300 px-4 py-1.5 font-medium text-ink-950 disabled:opacity-50">Angemeldet bleiben</button>}
    </div>
  );
}

type SitzungZeile = { geraet: string; angemeldet_am: string; zuletzt_aktiv: string; aktuelle: boolean };

/** The person's own sessions; only „überall abmelden“ ends the others. */
export function SitzungenDialog({ schliessen, ueberallAbmelden }: { schliessen: () => void; ueberallAbmelden: () => void }) {
  const [liste, setListe] = useState<SitzungZeile[] | null>(null);
  const [fehler, setFehler] = useState(false);
  useEffect(() => { hole<SitzungZeile[]>("me/sitzungen").then(setListe).catch(() => setFehler(true)); }, []);
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-ink-950/70 p-4 backdrop-blur-sm" role="dialog" aria-modal aria-label="Sitzungen" onClick={schliessen}>
      <div className="glass w-full max-w-md p-5" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center justify-between"><h2 className="font-semibold">Sitzungen</h2>
          <button onClick={schliessen} aria-label="Schließen" className="rounded-full p-1.5 text-text-3 hover:text-text"><X className="size-4" /></button></div>
        <p className="mt-1 text-xs text-text-3">Eine Sitzung endet nach 8 Stunden ohne Aktivität, spätestens nach 12 Stunden.</p>
        {fehler && <p className="mt-3 text-sm text-[#ff9d9d]">Die Sitzungen konnten nicht geladen werden.</p>}
        <ul className="mt-3 grid gap-2 text-sm">
          {liste?.map((z, i) => (
            <li key={i} className="rounded-xl border border-line p-3">
              <div className="flex min-w-0 items-center gap-2"><span className="min-w-0 flex-1 truncate">{z.geraet}</span>
                {z.aktuelle && <span className="shrink-0 rounded-full bg-champagne-400/15 px-2 py-0.5 text-[11px] text-champagne-200">Dieses Gerät</span>}</div>
              <div className="mt-1 text-xs text-text-3">Angemeldet am {datum(z.angemeldet_am)} {uhr(z.angemeldet_am)} · zuletzt aktiv {uhr(z.zuletzt_aktiv)} Uhr</div>
            </li>
          ))}
        </ul>
        <button onClick={() => { if (confirm("Überall abmelden? Alle Sitzungen dieses Kontos enden, auch diese hier.")) ueberallAbmelden(); }}
          className="mt-4 rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text">Überall abmelden</button>
      </div>
    </div>
  );
}
