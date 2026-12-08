import { useState } from "react";
import { CalendarClock, Pencil, Plus, Trash2 } from "lucide-react";
import { ApiFehler, sende, useDaten, type ProjektKarte } from "../lib/api";
import { datum, folgenKurz, folgenSatz } from "../lib/format";
import { useIstAdmin } from "../lib/rolle";

type Fenster = { id: string; gueltig_von: string; gueltig_bis: string | null; wochentage: number[]; beginn_minute: number; ende_minute: number; aktiv: boolean; abgelaufen: boolean; projekte: string[]; projekt_ids: string[] };
type Form = { id?: string; von: string; bis: string; tage: number[]; beginn: string; ende: string; projekte: string[]; aktiv: boolean };
type Folgen = { vorschlaege: number; bestaetigte: number; stand: string };
const WT = ["", "Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const zeit = (m: number) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const minuten = (t: string) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
const feld = "min-w-0 rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-base sm:text-xs";

/** When and for which projects an Erkunder is bookable. Removing a window shows first which appointments lose their footing. */
export default function Einsatzfenster({ erkunderId }: { erkunderId: string }) {
  const [neu, setNeu] = useState(0);
  const { daten } = useDaten<Fenster[]>(`erkunder/${erkunderId}/einsatzfenster`, neu);
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");
  const [form, setFormRoh] = useState<Form | null>(null);
  const [aenderFolgen, setAenderFolgen] = useState<Folgen | null>(null);
  const setForm = (f: Form | null) => { setFormRoh(f); setAenderFolgen(null); };
  const [felder, setFelder] = useState<Record<string, string>>({});
  const [weg, setWeg] = useState<{ id: string; vorschlaege: number; bestaetigte: number; stand: string } | null>(null);
  const [text, setText] = useState<string | null>(null);

  async function anlegen() {
    if (!form) return;
    setFelder({});
    const body = { gueltig_von: form.von, gueltig_bis: form.bis || null, wochentage: form.tage, beginn_minute: minuten(form.beginn),
      ende_minute: minuten(form.ende), projekt_ids: form.projekte, aktiv: form.aktiv };
    try {
      if (!form.id) {
        await sende("POST", `erkunder/${erkunderId}/einsatzfenster`, body);
        setForm(null); setNeu((x) => x + 1); setText("Einsatzfenster angelegt."); return;
      }
      // changing a window shows first which appointments no longer fit (Cockpit could not change one at all)
      const f = aenderFolgen ?? await sende<Folgen>("POST", `einsatzfenster/${form.id}/folgen`, body);
      if (!aenderFolgen && f.vorschlaege + f.bestaetigte > 0) { setAenderFolgen(f); return; }
      const r = await sende<{ vorschlaege: number; bestaetigte: number }>("PUT", `einsatzfenster/${form.id}`, { ...body, stand: f.stand });
      setForm(null); setNeu((x) => x + 1);
      setText(r.vorschlaege + r.bestaetigte ? `Geändert. ${folgenKurz(r.vorschlaege, r.bestaetigte)}` : "Einsatzfenster geändert.");
    } catch (e) { setAenderFolgen(null); if (e instanceof ApiFehler) setFelder(Object.keys(e.felder).length ? e.felder : { allgemein: e.message }); }
  }
  const bearbeiten = (f: Fenster) => setForm({ id: f.id, von: f.gueltig_von, bis: f.gueltig_bis ?? "", tage: f.wochentage, beginn: zeit(f.beginn_minute),
    ende: zeit(f.ende_minute), projekte: f.projekt_ids, aktiv: f.aktiv });
  async function pruefeWeg(id: string) {
    setText(null);
    setWeg({ id, ...(await sende<{ vorschlaege: number; bestaetigte: number; stand: string }>("POST", `einsatzfenster/${id}/entfernen/folgen`)) });
  }
  async function entfernen() {
    if (!weg) return;
    try {
      const r = await sende<{ vorschlaege: number; bestaetigte: number }>("POST", `einsatzfenster/${weg.id}/entfernen`, { stand: weg.stand });
      setText(`Entfernt. ${folgenKurz(r.vorschlaege, r.bestaetigte)}`); setWeg(null); setNeu((x) => x + 1);
    } catch (e) { setText(e instanceof ApiFehler ? e.message : "Fehler"); setWeg(null); }
  }

  const sichtbar = (daten ?? []).filter((f) => !f.abgelaufen);
  const admin = useIstAdmin();
  return (
    <div className="mt-5 border-t border-line pt-4">
      <div className="mb-2 flex items-center gap-2 text-xs text-text-2"><CalendarClock className="size-3.5" />Einsatzfenster
        {admin && !form && <button onClick={() => setForm({ von: new Date().toISOString().slice(0, 10), bis: "", tage: [1, 2, 3, 4, 5], beginn: "09:00", ende: "17:00", projekte: [], aktiv: true })}
          className="ml-auto inline-flex items-center gap-1 text-champagne-300 hover:text-champagne-100"><Plus className="size-3.5" />Neu</button>}
      </div>
      <ul className="grid gap-1.5 text-xs">
        {sichtbar.length === 0 && <li className="text-[#f3c26b]">Kein gültiges Fenster – nirgends buchbar.</li>}
        {sichtbar.map((f) => (
          <li key={f.id} className="flex items-start gap-2 rounded-lg border border-line px-2.5 py-2">
            <div className="min-w-0 flex-1">
              <div>{f.wochentage.map((t) => WT[t]).join(" ")} · {zeit(f.beginn_minute)}–{zeit(f.ende_minute)}{f.aktiv ? "" : " · aus"}</div>
              <div className="text-text-3">ab {datum(f.gueltig_von)}{f.gueltig_bis ? ` bis ${datum(f.gueltig_bis)}` : ""} · {f.projekte.map((p) => p.replaceAll("_", " ")).join(", ") || "kein Projekt"}</div>
            </div>
            {admin && <button onClick={() => bearbeiten(f)} aria-label="Einsatzfenster ändern" className="rounded-full p-1 text-text-3 hover:text-text"><Pencil className="size-3.5" /></button>}
            {admin && <button onClick={() => pruefeWeg(f.id)} aria-label="Einsatzfenster entfernen" className="rounded-full p-1 text-text-3 hover:text-st-kritisch"><Trash2 className="size-3.5" /></button>}
          </li>
        ))}
      </ul>
      {weg && (
        <div className="mt-2 rounded-lg border border-champagne-400/30 bg-champagne-400/[0.05] p-3 text-xs">
          {weg.vorschlaege + weg.bestaetigte === 0 ? "Kein Termin hängt an diesem Fenster." :
            folgenSatz(weg.vorschlaege, weg.bestaetigte)}
          <div className="mt-2 flex gap-2">
            <button onClick={entfernen} className="rounded-full bg-champagne-300 px-3 py-1.5 font-medium text-ink-950">Entfernen</button>
            <button onClick={() => setWeg(null)} className="rounded-full border border-line px-3 py-1.5 text-text-2">Abbrechen</button>
          </div>
        </div>
      )}
      {form && (
        <div className="mt-2 grid gap-2 rounded-lg border border-line p-3 text-xs">
          <div className="grid grid-cols-2 gap-2">
            <label className="grid gap-1 text-text-3">ab<input type="date" value={form.von} onChange={(e) => setForm({ ...form, von: e.target.value })} className={feld} /></label>
            <label className="grid gap-1 text-text-3">bis (leer = offen)<input type="date" min={form.von} value={form.bis} onChange={(e) => setForm({ ...form, bis: e.target.value })} className={feld} /></label>
            <label className="grid gap-1 text-text-3">von<input type="time" value={form.beginn} onChange={(e) => setForm({ ...form, beginn: e.target.value })} className={feld} /></label>
            <label className="grid gap-1 text-text-3">bis<input type="time" value={form.ende} onChange={(e) => setForm({ ...form, ende: e.target.value })} className={feld} /></label>
          </div>
          {felder.gueltig_bis && <p className="text-st-kritisch">{felder.gueltig_bis}</p>}
          {felder.ende_minute && <p className="text-st-kritisch">{felder.ende_minute}</p>}
          <div className="flex flex-wrap gap-1" role="group" aria-label="Wochentage">
            {[1, 2, 3, 4, 5, 6, 7].map((t) => {
              const an = form.tage.includes(t);
              return <button key={t} aria-pressed={an} onClick={() => setForm({ ...form, tage: an ? form.tage.filter((x) => x !== t) : [...form.tage, t].sort() })}
                className={`size-8 rounded-full border ${an ? "border-champagne-400/60 bg-champagne-400/15 text-champagne-100" : "border-line text-text-3"}`}>{WT[t]}</button>;
            })}
          </div>
          {felder.wochentage && <p className="text-st-kritisch">{felder.wochentage}</p>}
          <fieldset className="grid max-h-40 gap-1 overflow-auto rounded-lg border border-line p-2">
            <legend className="px-1 text-text-3">Projekte (ein Hauptprojekt schließt seine Teilprojekte ein)</legend>
            {projekte?.filter((p) => !p.haupt_id).map((p) => (
              <label key={p.id} className="inline-flex items-center gap-2">
                <input type="checkbox" checked={form.projekte.includes(p.id)} onChange={(e) => setForm({ ...form, projekte: e.target.checked ? [...form.projekte, p.id] : form.projekte.filter((x) => x !== p.id) })} />{p.name}
              </label>
            ))}
            {projekte?.filter((p) => p.haupt_id).map((p) => (
              <label key={p.id} className="inline-flex items-center gap-2 pl-5 text-text-2">
                <input type="checkbox" checked={form.projekte.includes(p.id)} onChange={(e) => setForm({ ...form, projekte: e.target.checked ? [...form.projekte, p.id] : form.projekte.filter((x) => x !== p.id) })} />{p.name.replaceAll("_", " ")}
              </label>
            ))}
          </fieldset>
          {(felder.projekt_ids || felder.allgemein) && <p className="text-st-kritisch">{felder.projekt_ids ?? felder.allgemein}</p>}
          {form.id && <label className="inline-flex items-center gap-2 text-text-2"><input type="checkbox" checked={form.aktiv} onChange={(e) => setForm({ ...form, aktiv: e.target.checked })} />Aktiv</label>}
          {aenderFolgen && <p className="rounded-lg border border-champagne-400/30 bg-champagne-400/[0.05] p-2">
            {folgenSatz(aenderFolgen.vorschlaege, aenderFolgen.bestaetigte)}</p>}
          <div className="flex gap-2">
            <button onClick={anlegen} className="rounded-full bg-champagne-300 px-3 py-1.5 font-medium text-ink-950">{!form.id ? "Anlegen" : aenderFolgen ? "Trotzdem ändern" : "Ändern"}</button>
            <button onClick={() => { setForm(null); setFelder({}); }} className="rounded-full border border-line px-3 py-1.5 text-text-2">Abbrechen</button>
          </div>
        </div>
      )}
      {text && <p className="mt-2 text-xs text-text-2">{text}</p>}
    </div>
  );
}
