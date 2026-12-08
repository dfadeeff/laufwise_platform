import { Link } from "react-router-dom";
import { ArrowUpRight, CalendarClock, MailCheck, MessageSquareReply, Repeat2, ScanSearch, ShieldCheck } from "lucide-react";
import { useState } from "react";
import FiberPipeline from "../components/FiberPipeline";
import StatusBar, { StatusLegende } from "../components/StatusBar";
import { BuchungChip, Fehler, Karte, Laden, Seitenkopf, StatTile } from "../components/ui";
import { useDaten, type KalenderEintrag, type ProjektKarte, type Uebersicht as U } from "../lib/api";
import { EREIGNIS, LEITUNGSWEG, isoTag, n, relativ, tagLang, uhr, anz } from "../lib/format";

const ICON: Record<string, typeof MailCheck> = {
  buchung_bestaetigt: CalendarClock, erkundung_erfasst: ScanSearch, inbound_reply: MessageSquareReply,
  erkundung_angefragt: MailCheck, buchung_umgebucht: Repeat2, klaerfall_freigegeben: ShieldCheck,
};

function gruss(d: Date) {
  const h = d.getHours();
  return h < 11 ? "Guten Morgen" : h < 18 ? "Guten Tag" : "Guten Abend";
}

export default function Uebersicht() {
  const heute = new Date();
  const tag = isoTag(heute);
  const { daten: u, fehler } = useDaten<U>("uebersicht");
  const { daten: kal } = useDaten<{ eintraege: KalenderEintrag[] }>(`kalender?von=${tag}&bis=${tag}`);
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");

  return (
    <>
      <Seitenkopf eyebrow={tagLang(heute)} titel={<>{gruss(heute)}, <span className="gold-text">TLI</span></>}
        unter="Erkundung und NE4-Installation in Duisburg, Krefeld und Oberhausen — auf einen Blick." />
      {fehler && <Fehler text={fehler} />}
      {!u ? <Laden /> : (
        <div className="grid gap-5">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <StatTile titel="Objekte" wert={u.objekte_gesamt} unter={<>{n(u.we_gesamt)} Wohneinheiten</>} akzent />
            <StatTile titel="Termine heute" wert={u.termine_heute} unter="Erkundungen und Einsätze" />
            <StatTile titel="Diese Woche bestätigt" wert={(u.woche.bestaetigt ?? 0) + (u.woche.erledigt ?? 0)}
              unter={<>{n(u.woche.vorgeschlagen ?? 0)} Vorschläge offen · {n(u.woche.abgesagt ?? 0)} abgesagt</>} />
            <StatTile titel="Ergebnis fehlt" wert={u.erkundungen_ohne_ergebnis} unter="vergangene Erkundungen ohne Eintrag" />
          </div>

          <FiberPipeline status={u.status} />

          <div className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
            <HeuteImEinsatz eintraege={kal?.eintraege ?? null} />
            <Karte titel="Zuletzt passiert">
              <ul className="divide-y divide-line">
                {u.ereignisse.map((e, i) => {
                  const Icon = ICON[e.art] ?? MailCheck;
                  return (
                    <li key={i} className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
                      <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg border border-line bg-white/[0.03]">
                        <Icon className="size-4 text-champagne-300" strokeWidth={1.75} />
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="text-sm">{EREIGNIS[e.art] ?? e.art}</div>
                        {e.objekt_id ? (
                          <Link to={`?objekt=${e.objekt_id}`} className="block truncate text-xs text-text-2 hover:text-champagne-200">{e.adresse}</Link>
                        ) : <div className="text-xs text-text-3">{e.akteur}</div>}
                      </div>
                      <span className="shrink-0 text-[11px] text-text-3">{relativ(e.zeit)}</span>
                    </li>
                  );
                })}
              </ul>
            </Karte>
          </div>

          <div className="grid gap-5 xl:grid-cols-2">
            <AufwandKarte aufwand={u.aufwand} />
            <Karte titel="Gebiete" aktion={<Link to="/projekte" className="inline-flex items-center gap-1 text-xs text-text-2 hover:text-champagne-200">Alle <ArrowUpRight className="size-3.5" /></Link>}>
              <div className="grid gap-5">
                {projekte ? staedte(projekte).map((s) => (
                  <div key={s.stadt}>
                    <div className="mb-2 flex items-baseline justify-between text-sm">
                      <span>{s.stadt}</span>
                      <span className="tabular text-xs text-text-3">{anz(s.objekte, "Objekt", "Objekte")} · {n(s.we)} WE</span>
                    </div>
                    <StatusBar status={s.status} gesamt={s.objekte} legende={false} />
                  </div>
                )) : <div className="h-40 animate-pulse rounded-xl bg-white/[0.03]" />}
                {projekte && <StatusLegende />}
              </div>
            </Karte>
          </div>
        </div>
      )}
    </>
  );
}

function staedte(projekte: ProjektKarte[]) {
  const m = new Map<string, { stadt: string; objekte: number; we: number; status: Record<string, number> }>();
  for (const p of projekte) {
    const s = m.get(p.gebiet) ?? { stadt: p.gebiet, objekte: 0, we: 0, status: {} };
    s.objekte += p.objekte; s.we += p.we;
    for (const [k, v] of Object.entries(p.status)) s.status[k] = (s.status[k] ?? 0) + v;
    m.set(p.gebiet, s);
  }
  return [...m.values()].filter((s) => s.objekte > 0).sort((a, b) => b.objekte - a.objekte);
}

function HeuteImEinsatz({ eintraege }: { eintraege: KalenderEintrag[] | null }) {
  const gruppen = new Map<string, KalenderEintrag[]>();
  for (const e of (eintraege ?? []).filter((e) => e.status !== "abgesagt")) {
    gruppen.set(e.ressource, [...(gruppen.get(e.ressource) ?? []), e]);
  }
  return (
    <Karte titel="Heute im Einsatz" aktion={<Link to="/kalender" className="inline-flex items-center gap-1 text-xs text-text-2 hover:text-champagne-200">Kalender <ArrowUpRight className="size-3.5" /></Link>}>
      {eintraege === null ? <div className="h-40 animate-pulse rounded-xl bg-white/[0.03]" /> :
        gruppen.size === 0 ? <p className="text-sm text-text-2">Heute keine Termine.</p> : (
          <div className="grid gap-6">
            {[...gruppen].map(([name, liste]) => (
              <div key={name}>
                <div className="mb-3 flex items-center gap-3">
                  <span className="grid size-8 place-items-center rounded-full bg-gradient-to-br from-champagne-200 to-champagne-500 text-xs font-semibold text-ink-900">
                    {name.split(" ").map((t) => t[0]).join("").slice(0, 2)}
                  </span>
                  <div>
                    <div className="text-sm font-medium">{name}</div>
                    <div className="text-[11px] text-text-3">{liste.length} Termine · {n(liste.reduce((a, e) => a + e.we, 0))} WE</div>
                  </div>
                </div>
                <ol className="relative ml-4 border-l border-line pl-5">
                  {liste.map((e) => (
                    <li key={e.id} className="relative pb-3 last:pb-0">
                      <span className="absolute -left-[25px] top-1.5 size-2 rounded-full bg-champagne-300 shadow-[0_0_10px_#e5c88f]" />
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                        <span className="tabular w-11 text-xs text-text-2">{uhr(e.beginnt)}</span>
                        <Link to={`?objekt=${e.objekt_id}`} className="text-sm hover:text-champagne-200">{e.adresse}</Link>
                        <span className="text-xs text-text-3">{e.we} WE</span>
                        <BuchungChip status={e.status} />
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
            ))}
          </div>
        )}
    </Karte>
  );
}

function AufwandKarte({ aufwand }: { aufwand: U["aufwand"] }) {
  const [hover, setHover] = useState<string | null>(null);
  const max = Math.max(1, ...aufwand.map((a) => a.aufwand_stunden_mittel ?? 0));
  return (
    <Karte titel="Ø Aufwand je Leitungsweg (Personenstunden)">
      <p className="-mt-2 mb-4 text-xs text-text-3">Aus {n(aufwand.reduce((a, x) => a + x.anzahl, 0))} erfassten Erkundungen — Grundlage für die Planung der Trupp-Tage.</p>
      <div className="grid gap-3">
        {aufwand.map((a) => (
          <div key={a.leitungsweg} className="grid grid-cols-[minmax(0,9rem)_1fr_auto] items-center gap-3 text-sm sm:grid-cols-[12rem_1fr_auto]"
            onMouseEnter={() => setHover(a.leitungsweg)} onMouseLeave={() => setHover(null)}>
            <span className="truncate text-text-2">{LEITUNGSWEG[a.leitungsweg] ?? a.leitungsweg}</span>
            <div className="relative h-2.5 rounded-full bg-white/[0.04]">
              <div className="h-full rounded-full bg-[var(--color-st-angefragt)] transition-opacity"
                style={{ width: `${((a.aufwand_stunden_mittel ?? 0) / max) * 100}%`, opacity: hover && hover !== a.leitungsweg ? 0.4 : 1 }} />
              {hover === a.leitungsweg && (
                <div className="pointer-events-none absolute -top-9 left-0 z-10 whitespace-nowrap rounded-lg border border-line bg-ink-800 px-2.5 py-1 text-xs shadow-xl">
                  {a.anzahl} Objekte · Ø {(a.we_mittel ?? 0).toFixed(1)} WE · Ø {(a.aufwand_stunden_mittel ?? 0).toFixed(1)} h
                </div>
              )}
            </div>
            <span className="tabular w-14 text-right text-text">{(a.aufwand_stunden_mittel ?? 0).toFixed(1)} h</span>
          </div>
        ))}
      </div>
    </Karte>
  );
}
