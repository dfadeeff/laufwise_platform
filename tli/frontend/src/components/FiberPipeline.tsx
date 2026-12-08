import { Link } from "react-router-dom";
import type { StatusZahl } from "../lib/api";
import { n } from "../lib/format";

// The hero: the actual process as a lit fibre — every object travels Offen → Abgeschlossen.
// Counts come straight from the API; the line is decoration only around real numbers.
type Stufe = { key: string; label: string; status: string[]; farbe: string; hinweis: string };

const STUFEN: Stufe[] = [
  { key: "offen", label: "Offen", status: ["offen"], farbe: "#9aa6bd", hinweis: "noch nicht angeschrieben" },
  { key: "anfrage", label: "Angefragt", status: ["angefragt", "klaerung"], farbe: "var(--color-st-angefragt)", hinweis: "Mail raus · Antwort offen" },
  { key: "erkundung", label: "Erkundung", status: ["erkundung_bestaetigt"], farbe: "var(--color-st-erkundung)", hinweis: "Termin bestätigt" },
  { key: "erkundet", label: "Erkundet", status: ["erkundet"], farbe: "var(--color-st-erkundet)", hinweis: "bereit für Installation" },
  { key: "installation", label: "Installation", status: ["installation_bestaetigt"], farbe: "var(--color-st-installation)", hinweis: "Trupp eingeplant" },
  { key: "fertig", label: "Abgeschlossen", status: ["abgeschlossen"], farbe: "var(--color-st-abgeschlossen)", hinweis: "100 % ausgebaut" },
];

export default function FiberPipeline({ status }: { status: StatusZahl[] }) {
  const zahl = (keys: string[]) => status.filter((s) => keys.includes(s.status)).reduce((a, s) => a + s.anzahl, 0);
  return (
    <div className="glass rise relative overflow-hidden p-5 sm:p-8">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(600px_200px_at_50%_0%,rgb(229_200_143/0.08),transparent)]" />
      <div className="relative flex items-baseline justify-between">
        <div>
          <div className="eyebrow">Durchlauf</div>
          <h2 className="mt-1 text-lg font-medium tracking-tight">Vom Objekt bis zum Anschluss</h2>
        </div>
        <span className="hidden text-xs text-text-3 sm:block">ruhende Objekte stehen unten bei den Status</span>
      </div>

      <div className="relative mt-8">
        {/* the fibre: horizontal on md+, vertical on phones */}
        <svg className="pointer-events-none absolute left-0 right-0 top-[22px] hidden h-6 w-full md:block" viewBox="0 0 1000 24" preserveAspectRatio="none" aria-hidden>
          <defs>
            <linearGradient id="fiber" x1="0" x2="1">
              <stop offset="0" stopColor="#7dd3fc" stopOpacity="0.2" />
              <stop offset="0.5" stopColor="#e5c88f" stopOpacity="0.9" />
              <stop offset="1" stopColor="#e24d8b" stopOpacity="0.35" />
            </linearGradient>
            <filter id="glow"><feGaussianBlur stdDeviation="3" /></filter>
          </defs>
          <path d="M40 12 C 250 2, 350 22, 500 12 S 800 2, 960 12" stroke="url(#fiber)" strokeWidth="6" fill="none" filter="url(#glow)" opacity="0.6" />
          <path d="M40 12 C 250 2, 350 22, 500 12 S 800 2, 960 12" stroke="url(#fiber)" strokeWidth="1.5" fill="none" />
          <path className="fiber-pulse" d="M40 12 C 250 2, 350 22, 500 12 S 800 2, 960 12" stroke="#fff" strokeWidth="1.5" fill="none"
            strokeDasharray="6 194" style={{ animation: "fiber-flow 6s linear infinite" }} opacity="0.8" />
        </svg>
        <div className="absolute bottom-6 left-[21px] top-6 w-px bg-gradient-to-b from-fiber/30 via-champagne-300/70 to-st-abgeschlossen/40 md:hidden" aria-hidden />

        <ol className="relative grid gap-5 md:grid-cols-6 md:gap-2">
          {STUFEN.map((s) => {
            const wert = zahl(s.status);
            return (
              <li key={s.key} className="flex items-center gap-4 md:flex-col md:items-center md:text-center">
                <Link to={`/objekte?status=${s.status.join(",")}`}
                  className="relative grid size-11 shrink-0 place-items-center rounded-full border border-line bg-ink-800 transition hover:scale-105"
                  aria-label={`${s.label}: ${wert} Objekte anzeigen`}>
                  <span className="size-3 rounded-full" style={{ background: s.farbe, boxShadow: `0 0 18px 2px ${s.farbe}` }} />
                </Link>
                <div className="md:mt-3">
                  <div className="text-2xl font-semibold tracking-tight tabular sm:text-3xl">{n(wert)}</div>
                  <div className="text-sm text-text">{s.label}</div>
                  <div className="text-xs text-text-3">{s.hinweis}</div>
                </div>
              </li>
            );
          })}
        </ol>
      </div>
    </div>
  );
}
