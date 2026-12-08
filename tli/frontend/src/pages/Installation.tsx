import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, HardHat, Layers } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { useDaten } from "../lib/api";
import { BUCHUNG, anz, isoTag } from "../lib/format";

type Objekt = {
  buchung_id: string; objekt_id: string; adresse: string; we: number; status: string; halb: number | null; tag: number; tage: number;
  personenstunden: number | null;
};
type Tag = { tag: string; frei_grund: string | null; objekte: Objekt[]; we: number; personenstunden: number; auslastung: "frei" | "teil" | "voll"; unter_min: boolean };
type Plan = {
  von: string; bis: string; trupps: { id: string; name: string; tage: Tag[] }[];
  regeln: { halbtage: string[]; max_we: number; min_we: number; max_objekte: number; alleine_ab_we: number; tag_personenstunden: number };
};

const GRUND: Record<string, string> = { wochenende: "Wochenende", feiertag: "Feiertag", abwesend: "Trupp fällt aus" };
const HALB = ["Vormittag", "Nachmittag"];

function montagVon(d: Date) { const m = new Date(d); m.setHours(0, 0, 0, 0); m.setDate(m.getDate() - ((m.getDay() + 6) % 7)); return m; }
function plus(d: Date, t: number) { const x = new Date(d); x.setDate(x.getDate() + t); return x; }
const kurz = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" });

/** The Trupp plan: every Trupp-Tag of a week with its two half days, WE and hours used. */
export default function Installation() {
  const [params] = useSearchParams();
  const [montag, setMontag] = useState(() => montagVon(params.get("woche") ? new Date(`${params.get("woche")}T12:00:00`) : new Date()));
  const { daten, fehler, laedt } = useDaten<Plan>(`installation/plan?von=${isoTag(montag)}&bis=${isoTag(plus(montag, 4))}`);
  return (
    <>
      <Seitenkopf eyebrow="Planung" titel="Installation"
        unter="Die Trupp-Tage einer Woche. Zwei Objekte am Tag in festen Zeitfenstern; große Objekte bekommen den ganzen Tag oder mehrere Tage."
        rechts={
          <div className="flex items-center gap-2">
            <button onClick={() => setMontag(plus(montag, -7))} className="rounded-full border border-line p-2 text-text-2 hover:text-text" aria-label="Vorige Woche"><ChevronLeft className="size-4" /></button>
            <button onClick={() => setMontag(montagVon(new Date()))} className="rounded-full border border-line px-4 py-1.5 text-sm text-text-2 hover:text-text">Heute</button>
            <button onClick={() => setMontag(plus(montag, 7))} className="rounded-full border border-line p-2 text-text-2 hover:text-text" aria-label="Nächste Woche"><ChevronRight className="size-4" /></button>
          </div>
        } />
      {fehler && <Fehler text={fehler} />}
      {!daten ? !fehler && <Laden /> : (
        <div className={`grid gap-6 ${laedt ? "opacity-60" : ""}`}>
          <div className="flex flex-wrap gap-2 text-xs text-text-2">
            {[`Zeitfenster ${daten.regeln.halbtage.join(" · ")}`, `höchstens ${daten.regeln.max_objekte} Objekte und ${daten.regeln.max_we} WE je Trupp-Tag`,
              `ab ${daten.regeln.alleine_ab_we} WE ein Tag allein`, `${String(daten.regeln.tag_personenstunden).replace(".", ",")} Personenstunden je Trupp-Tag`].map((t) => (
              <span key={t} className="rounded-full border border-line px-3 py-1">{t}</span>
            ))}
            <Link to="/einstellungen/installation" className="rounded-full px-3 py-1 text-champagne-300 hover:text-champagne-100">Ändern</Link>
          </div>

          {daten.trupps.length === 0 && (
            <div className="glass p-8 text-center text-sm text-text-2"><HardHat className="mx-auto mb-2 size-6 text-text-3" />Kein Trupp im Einsatz. <Link to="/team" className="text-champagne-300">Trupp anlegen</Link></div>
          )}

          {daten.trupps.map((t) => (
            <section key={t.id} className="min-w-0">
              <div className="mb-3 flex items-center gap-2"><HardHat className="size-4 text-champagne-300" /><h2 className="font-semibold">{t.name}</h2>
                <span className="text-xs text-text-3">{anz(t.tage.reduce((a, d) => a + d.objekte.length, 0), "Termin", "Termine")} diese Woche</span></div>
              <div className="grid grid-cols-[minmax(0,1fr)] gap-3 sm:grid-cols-2 lg:grid-cols-5">
                {t.tage.map((d) => <TagKarte key={d.tag} d={d} max={daten.regeln.max_we} minWe={daten.regeln.min_we} />)}
              </div>
            </section>
          ))}

          <div className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-text-2">
            {["vorgeschlagen", "bestaetigt", "erledigt"].map((k) => (
              <span key={k} className="inline-flex items-center gap-1.5"><span className="size-2 rounded-sm" style={{ background: BUCHUNG[k]?.farbe }} />{BUCHUNG[k]?.label ?? k}</span>
            ))}
            <span className="inline-flex items-center gap-1.5"><Layers className="size-3.5" />mehrtägiger Termin</span>
          </div>
        </div>
      )}
    </>
  );
}

function TagKarte({ d, max, minWe }: { d: Tag; max: number; minWe: number }) {
  const heute = d.tag === isoTag(new Date());
  if (d.frei_grund) {
    return (
      <div className="rounded-2xl border border-dashed border-line p-3 text-xs text-text-3">
        <div className="font-medium text-text-2">{kurz(d.tag)}</div><div className="mt-1">{GRUND[d.frei_grund] ?? d.frei_grund}</div>
      </div>
    );
  }
  const ganz = d.objekte.filter((o) => o.halb === null);
  const anteil = Math.min(1, d.we / max);
  return (
    <div className={`glass min-w-0 p-3 ${heute ? "ring-1 ring-champagne-400/40" : ""}`}>
      <div className="flex items-baseline justify-between gap-2">
        <div className={`text-sm font-medium ${heute ? "gold-text" : ""}`}>{kurz(d.tag)}</div>
        <div className="tabular text-[11px] text-text-3">{d.we}/{max} WE</div>
      </div>
      <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-white/[0.06]" aria-hidden>
        <div className="h-full rounded-full bg-champagne-300/80" style={{ width: `${(ganz.length ? 1 : anteil) * 100}%` }} />
      </div>
      <div className="mt-3 grid gap-2">
        {ganz.length > 0 ? ganz.map((o) => <Chip key={o.buchung_id} o={o} />) : [0, 1].map((h) => {
          const o = d.objekte.find((x) => x.halb === h);
          return o ? <Chip key={h} o={o} /> : (
            <div key={h} className="rounded-xl border border-dashed border-line/70 px-2.5 py-2 text-[11px] text-text-3">{HALB[h]} frei</div>
          );
        })}
      </div>
      {d.unter_min && <p className="mt-2 text-[11px] text-[#f3c26b]">Nur {d.we} WE – unter dem Ziel von {minWe}.</p>}
    </div>
  );
}

function Chip({ o }: { o: Objekt }) {
  const farbe = BUCHUNG[o.status]?.farbe ?? "var(--color-st-neutral)";
  return (
    <Link to={`?objekt=${o.objekt_id}`} title={`${o.adresse} · ${o.we} WE · ${BUCHUNG[o.status]?.label ?? o.status}`}
      className="block rounded-xl border px-2.5 py-2 text-[11px] leading-tight transition hover:scale-[1.02]"
      style={{ borderColor: `color-mix(in oklab, ${farbe} 45%, transparent)`, background: `linear-gradient(180deg, color-mix(in oklab, ${farbe} 20%, #0e1526), color-mix(in oklab, ${farbe} 8%, #0e1526))` }}>
      <div className="truncate font-medium text-text">{o.adresse.split(",")[0]}</div>
      <div className="mt-0.5 flex flex-wrap items-center gap-x-2 text-text-2">
        <span>{o.halb === null ? (o.tage > 1 ? `Tag ${o.tag}/${o.tage}` : "ganzer Tag") : HALB[o.halb]}</span>
        <span className="tabular">{o.we} WE</span>
        {o.personenstunden != null && <span className="tabular">{String(o.personenstunden).replace(".", ",")} Ph</span>}
        {o.tage > 1 && <Layers className="size-3" />}
      </div>
    </Link>
  );
}
