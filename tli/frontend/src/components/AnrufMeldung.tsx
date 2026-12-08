import { useEffect, useState } from "react";
import { PhoneCall } from "lucide-react";
import { ApiFehler, sende, useDaten } from "../lib/api";
import { useIstAdmin } from "../lib/rolle";

type Daten = { werte: { empfaenger: string[]; intervall_minuten: number; ab_stunde: number; bis_stunde: number }; version: string;
  max_empfaenger: number; konten: { id: string; name: string; email: string }[] };

/** „Neue Anrufe per E-Mail“ (audit 06 #20): ticked accounts get new call-list cases collected by mail. */
export default function AnrufMeldung() {
  const [neu, setNeu] = useState(0);
  const { daten } = useDaten<Daten>("einstellungen/anruf-meldung", neu);
  const [wahl, setWahl] = useState<string[]>([]);
  const [text, setText] = useState<string | null>(null);
  const admin = useIstAdmin();
  useEffect(() => { if (daten) setWahl(daten.werte.empfaenger); }, [daten]);
  if (!daten) return null;
  const w = daten.werte;
  async function speichern() {
    try {
      const r = await sende<{ empfaenger: number; erste_aktivierung: boolean }>("PUT", "einstellungen/anruf-meldung", { empfaenger: wahl, version: daten!.version });
      setText(r.empfaenger === 0 ? "Gespeichert. Niemand bekommt mehr eine E-Mail." :
        r.erste_aktivierung ? "Gespeichert. Gemeldet wird, was ab jetzt neu auf die Anrufliste kommt." : "Gespeichert.");
      setNeu((x) => x + 1);
    } catch (e) { setText(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."); }
  }
  return (
    <div className="glass mb-5 p-5 sm:p-6">
      <div className="flex items-center gap-3"><PhoneCall className="size-4 text-champagne-300" /><h3 className="font-medium">Neue Anrufe per E-Mail</h3></div>
      <p className="mt-2 text-sm text-text-2">Angehakte Konten bekommen neue Fälle der Anrufliste gesammelt per E-Mail – höchstens alle {w.intervall_minuten} Minuten, Mo–Fr {w.ab_stunde}–{w.bis_stunde} Uhr.</p>
      {daten.konten.length === 0 ? (
        <p className="mt-3 text-sm text-text-3">Noch keine Konten. Sie entstehen mit der Anmeldung über Microsoft (Zugänge).</p>
      ) : (
        <ul className="mt-3 grid grid-cols-[minmax(0,1fr)] gap-1.5 sm:grid-cols-2">
          {daten.konten.map((k) => (
            <li key={k.id} className="min-w-0">
              <label className="flex min-w-0 items-center gap-2 text-sm">
                <input type="checkbox" disabled={!admin} checked={wahl.includes(k.id)}
                  onChange={(e) => setWahl(e.target.checked ? [...wahl, k.id] : wahl.filter((x) => x !== k.id))} />
                <span className="truncate">{k.name} <span className="text-text-3">· {k.email}</span></span>
              </label>
            </li>
          ))}
        </ul>
      )}
      {wahl.length > daten.max_empfaenger && <p className="mt-2 text-xs text-st-kritisch">Höchstens {daten.max_empfaenger} Konten.</p>}
      {admin && daten.konten.length > 0 && <button onClick={speichern} disabled={wahl.length > daten.max_empfaenger}
        className="mt-3 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-50">Auswahl speichern</button>}
      {text && <p className="mt-2 text-sm text-text-2">{text}</p>}
    </div>
  );
}
