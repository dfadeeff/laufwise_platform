import { Link, useSearchParams } from "react-router-dom";
import { ArrowRight, Ban, CalendarClock, CheckCircle2, Clock, FileText, ListChecks, MailCheck, Send, Users } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { useDaten, type ProjektKarte } from "../lib/api";

type Schritt = { nr: number; code: string; titel: string; status: "fertig" | "offen" | "blockiert"; satz: string; werte: { label: string; wert: string }[]; ziel: string; knopf: string };
type Regel = { name: string; wert: string; wirkung: string; ziel: string };
type Daten = { projekt: { id: string; name: string; gebiet: string; status: string }; schritte: Schritt[]; regeln: Regel[] };

const ICON = { objektliste: ListChecks, kapazitaet: Users, vorlagen: FileText, entwurf: CalendarClock, versand: Send, zusagen: MailCheck } as const;
const AMPEL = {
  fertig: { text: "Erledigt", Icon: CheckCircle2, klasse: "border-st-installation/40 text-st-installation" },
  offen: { text: "Offen", Icon: Clock, klasse: "border-[#f3c26b]/40 text-[#f3c26b]" },
  blockiert: { text: "Blockiert", Icon: Ban, klasse: "border-rose-400/50 text-rose-300" },
};

/** The six steps from the list to the confirmations, for one project. Everything is computed on the server; each step links to its screen. */
export default function Playbook() {
  const [params, setParams] = useSearchParams();
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");
  const haupt = (projekte ?? []).filter((p) => !p.haupt_id);
  const pid = params.get("projekt") ?? "";
  // no project chosen: ask, never pick one silently (that would switch the whole app's project)
  const waehle = (id: string) => setParams((p) => { const x = new URLSearchParams(p); x.set("projekt", id); return x; });
  const { daten, fehler, laedt } = useDaten<Daten>(pid ? `playbook?projekt_id=${pid}` : null);

  return (
    <>
      <Seitenkopf eyebrow="Planung" titel={daten ? `Playbook · ${daten.projekt.name.replaceAll("_", " ")}` : "Playbook"}
        unter="Von der Objektliste bis zu den Zusagen: wo das Projekt steht und was als Nächstes zu tun ist." />
      <div className="-mx-1 mb-6 flex gap-2 overflow-x-auto px-1 pb-1" role="group" aria-label="Projekt">
        {haupt.map((p) => (
          <button key={p.id} onClick={() => waehle(p.id)} aria-pressed={p.id === pid}
            className={`shrink-0 rounded-full border px-4 py-2 text-sm ${p.id === pid ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:text-text"}`}>{p.name}</button>
        ))}
      </div>
      {!pid ? <p className="text-sm text-text-2">Das Playbook gilt für ein Projekt: bitte oben eines wählen.</p>
        : fehler ? <Fehler text={fehler} /> : !daten || laedt ? <Laden /> : (
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
          <ol className="grid gap-3">
            {daten.schritte.map((s) => {
              const a = AMPEL[s.status] ?? AMPEL.offen;
              const Icon = ICON[s.code as keyof typeof ICON] ?? ListChecks;
              return (
                <li key={s.nr} className="glass min-w-0 p-5">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="grid size-9 shrink-0 place-items-center rounded-full border border-line text-sm tabular text-text-2">{s.nr}</span>
                    <Icon className="size-5 shrink-0 text-champagne-300" strokeWidth={1.75} />
                    <h2 className="min-w-0 flex-1 font-semibold"><span className="sr-only">Schritt {s.nr}: </span>{s.titel}</h2>
                    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs ${a.klasse}`}><a.Icon className="size-3.5" />{a.text}</span>
                  </div>
                  <p className="mt-3 text-sm text-text-2">{s.satz}</p>
                  <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-4">
                    {s.werte.map((w, i) => (
                      <div key={i} className={`min-w-0 ${w.wert.length > 28 ? "col-span-2 sm:col-span-4" : ""}`}>
                        <dt className="text-[11px] text-text-3">{w.label}</dt><dd className="mt-0.5 break-words tabular">{w.wert}</dd>
                      </div>
                    ))}
                  </dl>
                  <Link to={s.ziel} className="mt-4 inline-flex min-h-11 items-center gap-1.5 text-sm text-champagne-300 hover:text-champagne-100 sm:min-h-0">{s.knopf}<ArrowRight className="size-4" /></Link>
                </li>
              );
            })}
          </ol>
          <aside className="glass h-fit min-w-0 p-5">
            <h2 className="mb-3 font-semibold">Regeln für den Terminplan</h2>
            <ul className="grid gap-4 text-sm">
              {daten.regeln.map((r) => (
                <li key={r.name}>
                  <div className="flex items-baseline justify-between gap-3"><span className="font-medium">{r.name}</span><span className="text-right tabular text-champagne-100">{r.wert}</span></div>
                  <p className="mt-1 text-text-2">{r.wirkung}</p>
                  <Link to={r.ziel} className="mt-1 inline-block text-xs text-text-3 hover:text-text-2">Ändern →</Link>
                </li>
              ))}
            </ul>
          </aside>
        </div>
      )}
    </>
  );
}
