import { useState } from "react";
import { Copy, Link2, Lock } from "lucide-react";
import { ApiFehler, sende, useDaten, type Tageslink } from "../lib/api";
import { datum, isoTag, uhr } from "../lib/format";

/** One link per Erkunder and day, valid from 18:00 the evening before until 12:00 the day after.
 * The plain link is shown once, right after issuing; only its hash is stored. */
export default function Tageslinks({ erkunderId }: { erkunderId: string }) {
  const morgen = isoTag(new Date(Date.now() + 864e5));
  const [tag, setTag] = useState(morgen);
  const [neu, setNeu] = useState(0);
  const [frisch, setFrisch] = useState<Tageslink | null>(null);
  const [frage, setFrage] = useState<string | null>(null);
  const [kopiert, setKopiert] = useState(false);
  const { daten } = useDaten<Tageslink[]>(`erkunder/${erkunderId}/tageslinks?tag=${tag}`, neu);

  async function ausstellen(ersetzen: boolean) {
    setFrage(null); setKopiert(false);
    try { setFrisch(await sende<Tageslink>("POST", `erkunder/${erkunderId}/tageslinks`, { tag, ersetzen })); setNeu((x) => x + 1); }
    catch (e) { if (e instanceof ApiFehler && e.code === "tageslink_vorhanden") setFrage(e.message); else setFrage(e instanceof Error ? e.message : "Fehler"); }
  }
  async function sperren(id: string) { await sende("POST", `tageslinks/${id}/sperren`); setNeu((x) => x + 1); setFrisch(null); }

  return (
    <div className="mt-5 border-t border-line pt-4">
      <div className="mb-2 flex items-center gap-2 text-xs text-text-2"><Link2 className="size-3.5" />Tageslink fürs Handy</div>
      <div className="flex flex-wrap items-center gap-2">
        <input type="date" value={tag} onChange={(e) => { setTag(e.target.value); setFrisch(null); setFrage(null); }} className="rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-xs" />
        <button onClick={() => ausstellen(false)} className="rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text">Link ausstellen</button>
      </div>
      {frage && (
        <div className="mt-2 rounded-lg border border-st-klaerung/30 p-3 text-xs">
          {frage}
          {frage.startsWith("Für diesen Tag") && <button onClick={() => ausstellen(true)} className="mt-2 block rounded-full bg-champagne-300 px-3 py-1.5 font-medium text-ink-950">Sperren und neu ausstellen</button>}
        </div>
      )}
      {frisch?.link && (
        <div className="mt-2 rounded-lg border border-champagne-400/30 bg-champagne-400/[0.05] p-3 text-xs">
          <div className="text-text-2">Gilt {datum(frisch.gueltig_ab)} {uhr(frisch.gueltig_ab)} bis {datum(frisch.gueltig_bis)} {uhr(frisch.gueltig_bis)} · {frisch.termine} Termine. Den Link sehen Sie nur jetzt.</div>
          <div className="mt-1.5 break-all font-mono text-[11px] text-champagne-100">{frisch.link}</div>
          <button onClick={() => { navigator.clipboard.writeText(frisch.link!); setKopiert(true); }} className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-champagne-300 px-3 py-1.5 font-medium text-ink-950"><Copy className="size-3.5" />{kopiert ? "Kopiert – nur an den Erkunder selbst geben" : "Link kopieren"}</button>
        </div>
      )}
      <ul className="mt-2 grid gap-1.5">
        {daten?.map((t) => (
          <li key={t.id} className="flex items-center justify-between gap-2 text-xs text-text-2">
            <span>{t.termine} Termine · {t.gesperrt_am ? `gesperrt ${datum(t.gesperrt_am)}` : t.gesendet_am ? `per Mail ${datum(t.gesendet_am)}${t.aenderungen ? `, ${t.aenderungen}× Änderung gemeldet` : ""}` : "noch nicht verschickt"}</span>
            {t.aktiv && <button onClick={() => sperren(t.id)} className="inline-flex items-center gap-1 text-[#ff9d9d]"><Lock className="size-3" />Sperren</button>}
          </li>
        ))}
      </ul>
    </div>
  );
}
