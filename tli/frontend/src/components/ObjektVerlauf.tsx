import { useState } from "react";
import { ArrowDownLeft, ArrowUpRight, PhoneCall } from "lucide-react";
import { useDaten } from "../lib/api";
import { MAILART, MAILSTATUS, datum, uhr } from "../lib/format";

type Eintrag = { zeit: string; richtung: "ein" | "aus" | "anruf"; art: string; titel: string; wer: string | null; text: string | null; id: string; status?: string };

/** Mails in, mails out and calls of one object, newest first; a text opens on click. */
export default function ObjektVerlauf({ objektId, neu = 0 }: { objektId: string; neu?: number }) {
  const { daten } = useDaten<Eintrag[]>(`objekte/${objektId}/verlauf`, neu);
  const [offen, setOffen] = useState<string | null>(null);
  const [alle, setAlle] = useState(false);
  if (!daten) return <div className="h-16 animate-pulse rounded-xl bg-white/[0.03]" />;
  if (daten.length === 0) return <p className="text-sm text-text-3">Noch keine Mail und kein Anruf.</p>;
  const Icon = { ein: ArrowDownLeft, aus: ArrowUpRight, anruf: PhoneCall };
  return (
    <ul className="grid grid-cols-[minmax(0,1fr)] gap-2">
      {(alle ? daten : daten.slice(0, 8)).map((e) => {
        const I = Icon[e.richtung];
        return (
          <li key={`${e.richtung}-${e.id}`} className="rounded-xl border border-line bg-white/[0.02]">
            <button onClick={() => setOffen(offen === e.id ? null : e.id)} disabled={!e.text} aria-expanded={offen === e.id}
              className="flex w-full min-w-0 items-start gap-3 px-3.5 py-2.5 text-left text-sm disabled:cursor-default">
              <I className={`mt-0.5 size-4 shrink-0 ${e.richtung === "ein" ? "text-st-angefragt" : e.richtung === "anruf" ? "text-champagne-300" : "text-text-3"}`} />
              <span className="min-w-0 flex-1">
                <span className="block truncate">{e.richtung === "aus" ? MAILART[e.art] ?? e.titel : e.titel}</span>
                <span className="block truncate text-xs text-text-3">{datum(e.zeit)} {uhr(e.zeit)}{e.wer ? ` · ${e.wer}` : ""}{e.status ? ` · ${MAILSTATUS[e.status]?.label ?? e.status}` : ""}</span>
              </span>
            </button>
            {offen === e.id && e.text && <pre className="mx-3.5 mb-3 max-h-80 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-ink-900 p-3 font-sans text-xs leading-relaxed text-text-2">{e.text}</pre>}
          </li>
        );
      })}
      {!alle && daten.length > 8 && <button onClick={() => setAlle(true)} className="text-left text-sm text-champagne-200">Alle {daten.length} zeigen</button>}
    </ul>
  );
}
