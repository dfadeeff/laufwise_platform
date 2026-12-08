import { useState } from "react";
import { AKTIVE_STATUS, STATUS, n } from "../lib/format";

// One stacked bar per area: active statuses as validated colours with 2px gaps; offen + ruhend form
// the neutral track (not a series). Legend always present; hover shows the exact figure.
export default function StatusBar({ status, gesamt, legende = true }: { status: Record<string, number>; gesamt: number; legende?: boolean }) {
  const [hover, setHover] = useState<string | null>(null);
  const teile = AKTIVE_STATUS.map((k) => ({ k, v: status[k] ?? 0 })).filter((t) => t.v > 0);
  const rest = gesamt - teile.reduce((a, t) => a + t.v, 0);
  if (gesamt === 0) return <div className="h-2.5 rounded-full bg-white/[0.04]" />;
  return (
    <div>
      <div className="relative">
        <div className="flex h-2.5 gap-[2px] overflow-hidden rounded-full bg-white/[0.05]" role="img"
          aria-label={teile.map((t) => `${STATUS[t.k].label} ${t.v}`).join(", ") + `, offen oder ruhend ${rest}`}>
          {teile.map((t) => (
            <div key={t.k} onMouseEnter={() => setHover(t.k)} onMouseLeave={() => setHover(null)}
              className="h-full transition-opacity first:rounded-l-full" style={{
                width: `${(t.v / gesamt) * 100}%`, minWidth: 4, background: STATUS[t.k].farbe,
                opacity: hover && hover !== t.k ? 0.35 : 1,
              }} />
          ))}
        </div>
        {hover && (
          <div className="pointer-events-none absolute -top-9 left-0 rounded-lg border border-line bg-ink-800 px-2.5 py-1 text-xs shadow-xl">
            {STATUS[hover].label}: <span className="tabular font-medium">{n(status[hover] ?? 0)}</span> von {n(gesamt)}
          </div>
        )}
      </div>
      {legende && (
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-[11px] text-text-2">
          {teile.map((t) => (
            <span key={t.k} className="inline-flex items-center gap-1.5">
              <span className="size-2 rounded-sm" style={{ background: STATUS[t.k].farbe }} />
              {STATUS[t.k].label} <span className="tabular text-text-3">{n(t.v)}</span>
            </span>
          ))}
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2 rounded-sm bg-white/[0.12]" />offen / ruhend <span className="tabular text-text-3">{n(rest)}</span>
          </span>
        </div>
      )}
    </div>
  );
}

/** Shared legend when several bars are shown without their own. */
export function StatusLegende() {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1.5 border-t border-line pt-4 text-[11px] text-text-2">
      {AKTIVE_STATUS.map((k) => (
        <span key={k} className="inline-flex items-center gap-1.5">
          <span className="size-2 rounded-sm" style={{ background: STATUS[k].farbe }} />{STATUS[k].label}
        </span>
      ))}
      <span className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm bg-white/[0.12]" />offen / ruhend</span>
    </div>
  );
}
