import { useState } from "react";
import { CalendarOff, Pencil, X } from "lucide-react";
import { sende, useDaten, type Abwesenheit } from "../lib/api";
import { datum, folgenKurz, folgenSatz } from "../lib/format";

type Folgen = { vorschlaege: number; bestaetigte: number; stand?: string };

/** Absences of one Erkunder or Trupp. Saving or changing one shows first what it moves: open proposals in the
 * period get a new one, confirmed appointments become a Klärfall (Cockpit let them stand). All future absences
 * are listed; earlier ones fold away. */
export default function Abwesenheiten({ erkunderId }: { erkunderId: string }) {
  const [neu, setNeu] = useState(0);
  const { daten } = useDaten<Abwesenheit[]>(`erkunder/${erkunderId}/abwesenheiten`, neu);
  const [von, setVon] = useState("");
  const [bis, setBis] = useState("");
  const [grund, setGrund] = useState("");
  const [bearbeite, setBearbeite] = useState<string | null>(null);
  const [folgen, setFolgen] = useState<Folgen | null>(null);
  const [text, setText] = useState<string | null>(null);
  const [frueher, setFrueher] = useState(false);

  const body = () => ({ von, bis: bis || von, grund });
  function leeren() { setFolgen(null); setVon(""); setBis(""); setGrund(""); setBearbeite(null); }
  async function pruefen() {
    setText(null);
    try {
      setFolgen(await sende<Folgen>("POST", bearbeite ? `abwesenheiten/${bearbeite}/folgen` : `erkunder/${erkunderId}/abwesenheiten/vorschau`, body()));
    } catch (e) { setText(e instanceof Error ? e.message : "Fehler"); }
  }
  async function speichern() {
    try {
      if (bearbeite) {
        const r = await sende<{ vorschlaege: number; bestaetigte: number }>("PUT", `abwesenheiten/${bearbeite}`, { ...body(), stand: folgen?.stand });
        setText(`Geändert. ${folgenKurz(r.vorschlaege, r.bestaetigte)}`);
      } else {
        const r = await sende<{ vorschlaege_ersetzt: number; termine_zu_klaeren: number }>("POST", `erkunder/${erkunderId}/abwesenheiten`, body());
        setText(`Gespeichert. ${folgenKurz(r.vorschlaege_ersetzt, r.termine_zu_klaeren)}`);
      }
      leeren(); setNeu((x) => x + 1);
    } catch (e) { setText(e instanceof Error ? e.message : "Fehler"); setFolgen(null); }
  }
  function aendern(a: Abwesenheit) { setBearbeite(a.id); setVon(a.von); setBis(a.bis); setGrund(a.grund ?? ""); setFolgen(null); setText(null); }

  const heute = new Date().toISOString().slice(0, 10);
  const kommend = (daten ?? []).filter((a) => a.bis >= heute).sort((a, b) => a.von.localeCompare(b.von));
  const vorbei = (daten ?? []).filter((a) => a.bis < heute);
  const zeile = (a: Abwesenheit) => (
    <li key={a.id} className={`flex items-center gap-2 ${bearbeite === a.id ? "text-champagne-200" : ""}`}>
      <span className="min-w-0 flex-1">{datum(a.von)}{a.bis !== a.von ? ` – ${datum(a.bis)}` : ""}{a.grund ? ` · ${a.grund}` : ""}</span>
      <button onClick={() => aendern(a)} aria-label="Abwesenheit ändern" title="Ändern" className="rounded-full p-1 hover:text-text"><Pencil className="size-3.5" /></button>
      <button onClick={async () => { await sende("DELETE", `abwesenheiten/${a.id}`); if (bearbeite === a.id) leeren(); setNeu((x) => x + 1); }} aria-label="Abwesenheit entfernen" title="Entfernen – gibt die Zeit wieder frei"
        className="rounded-full p-1 hover:text-st-kritisch"><X className="size-3.5" /></button>
    </li>
  );

  return (
    <div className="mt-5 border-t border-line pt-4">
      <div className="mb-2 flex items-center gap-2 text-xs text-text-2"><CalendarOff className="size-3.5" />{bearbeite ? "Abwesenheit ändern" : "Abwesenheit"}</div>
      <div className="flex flex-wrap items-center gap-2">
        <input type="date" aria-label="von" value={von} onChange={(e) => { setVon(e.target.value); setFolgen(null); }} className="rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-xs" />
        <input type="date" aria-label="bis" value={bis} min={von} onChange={(e) => { setBis(e.target.value); setFolgen(null); }} className="rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-xs" />
        <input value={grund} onChange={(e) => setGrund(e.target.value)} maxLength={200} placeholder="Grund (freiwillig)" className="min-w-0 flex-1 rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-xs" />
        <button disabled={!von} onClick={pruefen} className="rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text disabled:opacity-50">Folgen prüfen</button>
        {bearbeite && <button onClick={leeren} className="text-xs text-text-3 underline decoration-dotted">Abbrechen</button>}
      </div>
      {folgen && (
        <div className="mt-2 rounded-lg border border-champagne-400/30 bg-champagne-400/[0.05] p-3 text-xs">
          {folgen.vorschlaege + folgen.bestaetigte === 0 ? (bearbeite ? "Die Änderung nimmt keinen Termin weg." : "In dieser Zeit stehen keine Termine.") :
            folgenSatz(folgen.vorschlaege, folgen.bestaetigte)}
          <button onClick={speichern} className="mt-2 block rounded-full bg-champagne-300 px-3 py-1.5 font-medium text-ink-950">{bearbeite ? "Änderung speichern" : "Abwesenheit speichern"}</button>
        </div>
      )}
      {text && <p className="mt-2 text-xs text-text-2">{text}</p>}
      <ul className="mt-2 grid gap-1 text-xs text-text-3">
        {kommend.length === 0 && <li>Keine geplante Abwesenheit.</li>}
        {kommend.map(zeile)}
      </ul>
      {vorbei.length > 0 && (
        <div className="mt-1 text-xs text-text-3">
          <button onClick={() => setFrueher(!frueher)} className="underline decoration-dotted">{frueher ? "Frühere ausblenden" : `Frühere (${vorbei.length})`}</button>
          {frueher && <ul className="mt-1 grid gap-1 opacity-70">{vorbei.map(zeile)}</ul>}
        </div>
      )}
    </div>
  );
}
