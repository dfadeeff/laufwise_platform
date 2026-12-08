import { useState } from "react";
import { CalendarCheck2, CalendarX2, Copy, HardHat, Pencil, Plus, ScanSearch, X } from "lucide-react";
import Abwesenheiten from "../components/Abwesenheiten";
import Einsatzfenster from "../components/Einsatzfenster";
import Tageslinks from "../components/Tageslinks";
import { Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten, type Ressource, type Tag } from "../lib/api";
import { NurAdminHinweis, useIstAdmin } from "../lib/rolle";

const WT = ["", "Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const zeit = (min: number) => `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`;
const feld = "w-full min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2 text-base outline-none focus:border-champagne-400/50 sm:text-sm";

export default function Team() {
  const [neu, setNeu] = useState(0);
  const { daten } = useDaten<Ressource[]>("ressourcen", neu);
  const [anlegen, setAnlegen] = useState<string | null>(null);
  const gruppen: [string, string, string, typeof ScanSearch, Ressource[]][] = [
    ["erkunder", "Erkunder", "Technische Auskundung vor Ort", ScanSearch, (daten ?? []).filter((r) => r.art === "erkunder")],
    ["trupp", "Trupps", "NE4-Installation · Vormittag und Nachmittag, Plan unter Installation", HardHat, (daten ?? []).filter((r) => r.art === "trupp")],
  ];
  const fertig = () => { setAnlegen(null); setNeu((x) => x + 1); };
  const admin = useIstAdmin();
  return (
    <>
      <Seitenkopf eyebrow="Ressourcen" titel="Team" unter="Jede Person und jeder Trupp mit eigenem Kalender. Wer Zeit wegnimmt, sieht vorher, welche Termine betroffen sind." />
      {daten && !admin && <NurAdminHinweis text="Abwesenheiten und Tageslinks gehen für alle. Personen, Trupps und Einsatzfenster ändern Admins." />}
      {!daten ? <Laden /> : (
        <div className="grid gap-10">
          {gruppen.map(([art, titel, unter, Icon, liste]) => (
            <section key={art}>
              <div className="mb-4 flex flex-wrap items-center gap-3">
                <Icon className="size-5 text-champagne-300" strokeWidth={1.75} />
                <h2 className="text-xl font-semibold tracking-tight">{titel}</h2>
                <span className="text-sm text-text-3">{unter}</span>
                {admin && <button onClick={() => setAnlegen(art)} className="ml-auto inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-sm text-text-2 hover:text-text"><Plus className="size-4" />{art === "erkunder" ? "Erkunder" : "Trupp"}</button>}
              </div>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {anlegen === art && <div className="glass p-5"><Formular art={art} fertig={fertig} abbrechen={() => setAnlegen(null)} /></div>}
                {liste.map((r) => <Person key={r.id} r={r} neu={() => setNeu((x) => x + 1)} />)}
              </div>
            </section>
          ))}
        </div>
      )}
    </>
  );
}

function Person({ r, neu }: { r: Ressource; neu: () => void }) {
  const admin = useIstAdmin();
  const [bearbeiten, setBearbeiten] = useState(false);
  const [folgen, setFolgen] = useState<{ vorschlaege: number; bestaetigte: number; stand: string } | null>(null);
  const [text, setText] = useState<string | null>(null);
  async function pruefeAktiv() {
    setText(null);
    setFolgen(await sende("POST", `ressourcen/${r.id}/aktiv/folgen`, { aktiv: !r.aktiv }));
  }
  async function setzeAktiv() {
    try {
      await sende("PUT", `ressourcen/${r.id}/aktiv`, { aktiv: !r.aktiv, stand: folgen?.stand }); setFolgen(null); neu();
    } catch (e) { setText(e instanceof ApiFehler ? e.message : "Fehler"); setFolgen(null); }
  }
  if (bearbeiten) return <div className="glass p-5"><Formular art={r.art} r={r} fertig={() => { setBearbeiten(false); neu(); }} abbrechen={() => setBearbeiten(false)} /></div>;
  return (
    <div className={`glass rise min-w-0 p-5 ${r.aktiv ? "" : "opacity-60"}`}>
      <div className="flex items-center gap-3">
        <span className="grid size-11 shrink-0 place-items-center rounded-full bg-gradient-to-br from-champagne-200 to-champagne-500 text-sm font-semibold text-ink-900">
          {r.name.split(" ").map((t) => t[0]).join("").slice(0, 2)}
        </span>
        <div className="min-w-0 flex-1">
          <div className="truncate font-medium">{r.name}</div>
          <div className="truncate text-xs text-text-3">{r.email ?? "noch kein Postfach hinterlegt"}{r.mobil ? <> · <a href={`tel:${r.mobil}`} className="hover:text-champagne-200">{r.mobil}</a></> : null}</div>
        </div>
        {admin && <button onClick={() => setBearbeiten(true)} aria-label={`${r.name} bearbeiten`} className="rounded-full p-1.5 text-text-3 hover:text-text"><Pencil className="size-4" /></button>}
      </div>
      <div className="mt-5 grid grid-cols-2 gap-3 text-sm">
        <div className="col-span-2"><div className="text-[11px] text-text-3">Arbeitszeit</div><div className="mt-0.5 tabular">{r.art === "trupp"
          ? `${r.arbeitstage.map((t) => WT[t === 0 ? 7 : t]).join(" · ")} · Halbtage laut Einstellungen`
          : r.arbeitszeit || `${r.arbeitstage.map((t) => WT[t === 0 ? 7 : t]).join(" · ")} ${zeit(r.beginn_minute)} – ${zeit(r.beginn_minute + r.stunden_je_tag * 60)}`}</div></div>
      </div>
      <div className={`mt-5 flex items-center gap-2 rounded-xl border px-3 py-2.5 text-xs ${r.kalender_verbunden ? "border-st-installation/40 text-text" : "border-line text-text-2"}`}>
        {r.kalender_verbunden ? <CalendarCheck2 className="size-4 text-st-installation" /> : <CalendarX2 className="size-4 text-text-3" />}
        {r.kalender_verbunden ? `Outlook-Kalender: ${r.m365_kalender}` : "Kein Outlook-Kalender eingetragen"}
      </div>
      {r.art === "erkunder" && r.aktiv && <><Einsatzfenster erkunderId={r.id} /><Tageslinks erkunderId={r.id} /><Abwesenheiten erkunderId={r.id} /></>}
      {r.art === "trupp" && r.aktiv && <Abwesenheiten erkunderId={r.id} />}
      <div className="mt-5 border-t border-line pt-4 text-xs">
        {!folgen ? (
          admin && <button onClick={pruefeAktiv} className="text-text-3 underline decoration-dotted hover:text-text-2">{r.aktiv ? "Nicht mehr im Einsatz …" : "Wieder in den Einsatz nehmen …"}</button>
        ) : (
          <div className="rounded-lg border border-champagne-400/30 bg-champagne-400/[0.05] p-3">
            {r.aktiv ? (folgen.vorschlaege + folgen.bestaetigte === 0 ? "Keine künftigen Termine." :
              `${folgen.vorschlaege} offene Vorschläge bekommen einen neuen Termin; ${folgen.bestaetigte} bestätigte Termine kommen als Klärfall zum Umbuchen.`) : "Danach wieder buchbar, soweit ein Einsatzfenster gilt."}
            <div className="mt-2 flex gap-2">
              <button onClick={setzeAktiv} className="rounded-full bg-champagne-300 px-3 py-1.5 font-medium text-ink-950">{r.aktiv ? "Aus dem Einsatz nehmen" : "Aktivieren"}</button>
              <button onClick={() => setFolgen(null)} className="rounded-full border border-line px-3 py-1.5 text-text-2">Abbrechen</button>
            </div>
          </div>
        )}
        {text && <p className="mt-2 text-st-kritisch">{text}</p>}
      </div>
    </div>
  );
}

function Formular({ art, r, fertig, abbrechen }: { art: string; r?: Ressource; fertig: () => void; abbrechen: () => void }) {
  const [name, setName] = useState(r?.name ?? "");
  const [email, setEmail] = useState(r?.email ?? "");
  const [kalender, setKalender] = useState(r?.m365_kalender ?? "");
  const [mobil, setMobil] = useState(r?.mobil ?? "");
  const [tage, setTage] = useState<number[]>(r?.arbeitstage.map((t) => (t === 0 ? 7 : t)) ?? [1, 2, 3, 4, 5]);
  const beginn = zeit(r?.beginn_minute ?? 480);
  const stunden = r?.stunden_je_tag ?? 8;
  // Erkunder: a time and up to four breaks per day (audit 06 #16); Trupps keep the Trupp day from the settings
  const mitPlan = art === "erkunder";
  const start = (t: number): Tag => r?.zeitplan?.find((z) => z.tag === t) ?? { tag: t, von: r?.zeitplan ? 480 : r?.beginn_minute ?? 480, bis: r?.zeitplan ? 960 : (r?.beginn_minute ?? 480) + (r?.stunden_je_tag ?? 8) * 60, pausen: [] };
  const [plan, setPlan] = useState<Record<number, Tag>>(() => Object.fromEntries([1, 2, 3, 4, 5, 6, 7].map((t) => [t, start(t)])));
  const [felder, setFelder] = useState<Record<string, string>>({});
  const [folgen, setFolgen] = useState<{ vorschlaege: number; bestaetigte: number; stand: string } | null>(null);
  const setzeTag = (t: number, z: Partial<Tag>) => { setFolgen(null); setPlan((p) => ({ ...p, [t]: { ...p[t], ...z } })); };
  async function speichern() {
    const [h, m] = beginn.split(":").map(Number);
    const body = { name, email: email || null, mobil: mobil || null, m365_kalender: kalender || null, arbeitstage: tage, beginn_minute: h * 60 + m, stunden_je_tag: stunden,
      zeitplan: mitPlan ? tage.map((t) => plan[t]) : null };
    try {
      if (!r) { await sende("POST", "ressourcen", { ...body, art }); fertig(); return; }
      // a change that takes working time away shows first which appointments move (audit 06 #17)
      const f = folgen ?? await sende<{ vorschlaege: number; bestaetigte: number; stand: string }>("POST", `ressourcen/${r.id}/folgen`, body);
      if (!folgen && f.vorschlaege + f.bestaetigte > 0) { setFolgen(f); return; }
      await sende("PUT", `ressourcen/${r.id}`, { ...body, stand: f.stand }); fertig();
    } catch (e) { setFolgen(null); if (e instanceof ApiFehler) setFelder(Object.keys(e.felder).length ? e.felder : { name: e.message }); }
  }
  const f = (k: string) => felder[k] && <p className="mt-1 text-xs text-st-kritisch">{felder[k]}</p>;
  return (
    <div className="grid gap-3 text-sm">
      <h3 className="font-medium">{r ? `${r.name} bearbeiten` : art === "erkunder" ? "Neuer Erkunder" : "Neuer Trupp"}</h3>
      <label className="grid gap-1 text-xs text-text-3">Name<input value={name} onChange={(e) => setName(e.target.value)} maxLength={120} className={feld} />{f("name")}</label>
      <label className="grid gap-1 text-xs text-text-3">E-Mail (für Tageslinks und Abendmail)<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} className={feld} />{f("email")}</label>
      <label className="grid gap-1 text-xs text-text-3">Mobilnummer (freiwillig)<input type="tel" value={mobil} onChange={(e) => setMobil(e.target.value)} placeholder="0151 23456789" className={feld} />{f("mobil")}</label>
      <label className="grid gap-1 text-xs text-text-3">Outlook-Kalender (Postfach, dessen Kalender gilt)<input type="email" value={kalender} onChange={(e) => setKalender(e.target.value)} placeholder="z. B. name@tli-technik.de" className={feld} />{f("m365_kalender")}</label>
      <div className="flex flex-wrap gap-1" role="group" aria-label="Arbeitstage">
        {[1, 2, 3, 4, 5, 6, 7].map((t) => {
          const an = tage.includes(t);
          return <button key={t} aria-pressed={an} onClick={() => { setFolgen(null); setTage(an ? tage.filter((x) => x !== t) : [...tage, t].sort()); }}
            className={`size-9 rounded-full border text-xs ${an ? "border-champagne-400/60 bg-champagne-400/15 text-champagne-100" : "border-line text-text-3"}`}>{WT[t]}</button>;
        })}
      </div>
      {f("arbeitstage")}
      {mitPlan ? (
        <div className="grid gap-2">
          <div className="text-xs text-text-3">Arbeitszeit und Pausen je Tag</div>
          {tage.map((t) => <TagZeile key={t} z={plan[t]} setze={(z) => setzeTag(t, z)} />)}
          {tage.length > 1 && <button onClick={() => setPlan((p) => ({ ...p, ...Object.fromEntries(tage.map((t) => [t, { ...p[tage[0]], tag: t }])) }))}
            className="inline-flex w-fit items-center gap-1.5 text-xs text-champagne-300 hover:text-champagne-100"><Copy className="size-3.5" />Zeiten von {WT[tage[0]]} auf alle Tage übertragen</button>}
          <p className="text-xs text-text-3">In einer Pause gibt es keine Termine. Ein schon vergebener Termin bleibt stehen.</p>
          {f("zeitplan")}
        </div>
      ) : (
        <p className="text-xs text-text-3">Ein Trupp arbeitet in den Halbtagen aus <span className="text-text-2">Einstellungen › Installation</span> (Vormittag und Nachmittag). Hier legen Sie nur die Arbeitstage fest.</p>
      )}
      {folgen && <p className="rounded-lg border border-champagne-400/30 bg-champagne-400/[0.05] p-3 text-xs">
        {`Die neue Arbeitszeit nimmt ${folgen.vorschlaege + folgen.bestaetigte} Termine weg: ${folgen.vorschlaege} offene Vorschläge bekommen einen neuen Termin, ${folgen.bestaetigte} bestätigte kommen als Klärfall zum Umbuchen.`}</p>}
      <div className="flex gap-2">
        <button onClick={speichern} className="rounded-full bg-champagne-300 px-4 py-2 font-medium text-ink-950">{folgen ? "Trotzdem speichern" : "Speichern"}</button>
        <button onClick={folgen ? () => setFolgen(null) : abbrechen} className="rounded-full border border-line px-4 py-2 text-text-2">{folgen ? "Zurück" : "Abbrechen"}</button>
      </div>
    </div>
  );
}

const alsMin = (v: string) => { const [h, m] = v.split(":").map(Number); return h * 60 + m; };

function TagZeile({ z, setze }: { z: Tag; setze: (z: Partial<Tag>) => void }) {
  const zeitFeld = "min-w-0 rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-sm tabular text-text";
  return (
    <div className="grid gap-2 rounded-xl border border-line p-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="w-7 text-xs font-medium">{WT[z.tag]}</span>
        <input type="time" step={900} value={zeit(z.von)} onChange={(e) => setze({ von: alsMin(e.target.value) })} aria-label={`${WT[z.tag]} von`} className={zeitFeld} />
        <span className="text-text-3">–</span>
        <input type="time" step={900} value={zeit(z.bis)} onChange={(e) => setze({ bis: alsMin(e.target.value) })} aria-label={`${WT[z.tag]} bis`} className={zeitFeld} />
        {z.pausen.length < 4 && <button onClick={() => setze({ pausen: [...z.pausen, [720, 780]] })} className="text-xs text-champagne-300 hover:text-champagne-100">+ Pause</button>}
      </div>
      {z.pausen.map((p, i) => (
        <div key={i} className="flex flex-wrap items-center gap-2 pl-9 text-xs text-text-3">
          Pause
          <input type="time" step={900} value={zeit(p[0])} onChange={(e) => setze({ pausen: z.pausen.map((q, k) => (k === i ? [alsMin(e.target.value), q[1]] : q)) })} aria-label="Pause von" className={zeitFeld} />
          –
          <input type="time" step={900} value={zeit(p[1])} onChange={(e) => setze({ pausen: z.pausen.map((q, k) => (k === i ? [q[0], alsMin(e.target.value)] : q)) })} aria-label="Pause bis" className={zeitFeld} />
          <button onClick={() => setze({ pausen: z.pausen.filter((_, k) => k !== i) })} aria-label="Pause entfernen" className="rounded-full p-1 hover:text-text"><X className="size-3.5" /></button>
        </div>
      ))}
    </div>
  );
}
