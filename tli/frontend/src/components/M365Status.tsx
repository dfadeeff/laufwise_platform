import { useState } from "react";
import { Cloud } from "lucide-react";
import { sende, useDaten } from "../lib/api";
import { datum, uhr } from "../lib/format";
import { useIstAdmin } from "../lib/rolle";

type Pruefung = { am: string; grund: "ok" | "graph_fehler" | "nicht_konfiguriert"; postfach: string | null; meldung: string;
  kalender: { name: string; postfach: string; ok: boolean; meldung: string | null }[] };
type Status = { konfiguration: { tenant: boolean; client_id: boolean; secret: boolean; postfach: string | null };
  schalter: Record<string, boolean>; letzte_pruefung: Pruefung | null };

const SCHALTER: [string, string][] = [["versand", "Mails senden"], ["empfang", "Posteingang lesen"], ["kalender", "Outlook-Kalender"], ["excel", "Excel-Listen"]];

/** Microsoft 365: what is set on the server, which features are on, and a read-only connection test (audit 06 #28). */
export function M365Status() {
  const [neu, setNeu] = useState(0);
  const { daten: st } = useDaten<Status>("einstellungen/m365", neu);
  const [laeuft, setLaeuft] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  const admin = useIstAdmin();
  if (!st) return null;
  const k = st.konfiguration;
  const vollstaendig = k.tenant && k.client_id && k.secret && !!k.postfach;
  const p = st.letzte_pruefung;
  async function testen() {
    setLaeuft(true); setFehler(null);
    try { await sende("POST", "einstellungen/m365/testen"); setNeu((x) => x + 1); }
    catch (e) { setFehler(e instanceof Error ? e.message : "Fehler"); } finally { setLaeuft(false); }
  }
  const punkt = (ok: boolean) => <span className={`inline-block size-2 rounded-full ${ok ? "bg-st-installation" : "bg-[#f3c26b]"}`} />;
  return (
    <div className="glass mb-5 p-5 sm:p-6">
      <div className="flex flex-wrap items-center gap-3">
        <Cloud className="size-4 text-champagne-300" /><h3 className="font-medium">Microsoft 365</h3>
        <span className={`rounded-full px-2.5 py-0.5 text-xs ${vollstaendig ? "bg-st-installation/15 text-st-installation" : "bg-[#f3c26b]/15 text-[#f3c26b]"}`}>{vollstaendig ? "konfiguriert" : "nicht verbunden"}</span>
      </div>
      <dl className="mt-3 grid gap-1.5 text-sm sm:grid-cols-2">
        {([["Verzeichnis-ID (Tenant)", k.tenant], ["App-ID (Client)", k.client_id], ["Geheimnis (Secret)", k.secret]] as [string, boolean][]).map(([t, ok]) => (
          <div key={t} className="flex items-center gap-2">{punkt(ok)}<dt className="text-text-2">{t}</dt><dd className="text-text-3">{ok ? "hinterlegt" : "fehlt"}</dd></div>
        ))}
        <div className="flex min-w-0 items-center gap-2">{punkt(!!k.postfach)}<dt className="text-text-2">Postfach</dt><dd className="min-w-0 truncate text-text-3">{k.postfach ?? "fehlt"}</dd></div>
      </dl>
      <p className="mt-2 text-xs text-text-3">Die Zugangsdaten stehen nur in der Server-Konfiguration, nie im Browser. Eingeschaltet: {SCHALTER.filter(([key]) => st.schalter[key]).map(([, t]) => t).join(", ") || "nichts – alle Mails bleiben im Postausgang"}.</p>
      <p className="mt-3 text-sm text-text-2">Der Test liest einmal das Postfach und die eingetragenen Outlook-Kalender. Er verschickt nichts und ändert nichts.</p>
      {admin && <button disabled={laeuft} onClick={testen} className="mt-3 rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text disabled:opacity-50">{laeuft ? "Wird geprüft …" : "Verbindung testen"}</button>}
      {fehler && <p className="mt-2 text-sm text-[#ff9d9d]">{fehler}</p>}
      {p && (
        <div className={`mt-3 rounded-xl border p-3 text-sm ${p.grund === "ok" ? "border-st-installation/30 bg-st-installation/[0.05]" : p.grund === "graph_fehler" ? "border-st-kritisch/30 bg-st-kritisch/[0.05]" : "border-[#f3c26b]/30 bg-[#f3c26b]/[0.05]"}`}>
          <p className="font-medium">{p.grund === "ok" ? "Microsoft Graph hat geantwortet" : "Noch nicht verbunden"}</p>
          <p className="mt-0.5 text-text-2">{p.meldung}</p>
          {p.kalender.length > 0 && (
            <ul className="mt-2 grid gap-1 text-xs">
              {p.kalender.map((c) => <li key={c.postfach} className="flex min-w-0 items-center gap-2">{punkt(c.ok)}<span className="truncate">{c.name} · {c.postfach}{c.ok ? "" : ` – ${c.meldung ?? "kein Zugriff"}`}</span></li>)}
            </ul>
          )}
          <p className="mt-2 text-xs text-text-3">Geprüft am {datum(p.am)}, {uhr(p.am)} Uhr</p>
        </div>
      )}
    </div>
  );
}
