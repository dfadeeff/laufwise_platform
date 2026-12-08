import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import FallKarte, { Erledigen } from "../components/FallKarte";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten, type FallSeite, type ProjektKarte } from "../lib/api";
import { n } from "../lib/format";
import { useIstAdmin } from "../lib/rolle";

const SEITE = 30;
// these need a real decision (which object, keep or reset Outlook, which booking) – never closed in bulk
const NICHT_SAMMELN = new Set(["sammelantwort_zuordnen", "kalender_abweichung", "doppelbuchung", "kontakt_sperre", "m365_zeile_unklar"]);
const ANSICHTEN = [["offen", "Offen"], ["erkundet", "Erkundung schon erledigt"], ["zurueckgestellt", "Zurückgestellt"], ["gesperrt", "Gesperrte Objekte"]] as const;

/** The queue: overdue first, inside each group the longest-waiting first. Filter by reason, pick several, close them in one go. */
export default function Klaerfaelle() {
  const [params, setParams] = useSearchParams();
  const ansicht = params.get("ansicht") ?? "offen";
  const grund = params.get("grund") ?? "";
  const [limit, setLimit] = useState(SEITE);
  const [neu, setNeu] = useState(0);
  const [auswahl, setAuswahl] = useState<Record<string, number>>({});
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  const [sendet, setSendet] = useState(false);

  const projekt = params.get("projekt");
  const nurAntworten = params.get("nur") === "antworten";
  const pfad = `klaerfaelle?${new URLSearchParams({ ansicht, limit: String(limit), ...(grund ? { grund } : {}), ...(projekt ? { projekt_id: projekt } : {}), ...(nurAntworten ? { ohne_anrufe: "true" } : {}) })}`;
  const { daten: projekte } = useDaten<ProjektKarte[]>(projekt ? "projekte" : null);
  const { daten, fehler } = useDaten<FallSeite>(pfad, neu);
  const { daten: gruende } = useDaten<Record<string, { text: string }>>("klaerfaelle/gruende");
  const setze = (k: string, v: string | null) => {
    setParams((p) => { const x = new URLSearchParams(p); if (v) x.set(k, v); else x.delete(k); return x; }, { replace: true });
    setLimit(SEITE); setAuswahl({});
  };
  const chips = useMemo(() => Object.entries(daten?.zaehler ?? {}).sort((a, b) => b[1] - a[1]), [daten]);
  const gewaehlt = Object.keys(auswahl).length;

  async function sammelErledigen(g: string) {
    setSendet(true); setMeldung(null);
    try {
      const r = await sende<{ erledigt: number }>("POST", "klaerfaelle/erledigen", { versionen: auswahl, grund: g });
      setMeldung({ text: `${r.erledigt} ${r.erledigt === 1 ? "Fall" : "Fälle"} erledigt.`, gut: true }); setAuswahl({}); setNeu((x) => x + 1);
    } catch (e) {
      setMeldung({ text: e instanceof ApiFehler ? `${e.message} Es wurde keiner geschlossen.` : "Das hat nicht geklappt.", gut: false });
      setNeu((x) => x + 1);
    } finally { setSendet(false); }
  }

  return (
    <>
      <Seitenkopf eyebrow="Entscheiden" titel="Klärfälle"
        unter="Was die Automatik nicht allein entscheiden darf. Überfällige zuerst, darin der älteste zuerst. Fälle zum Anrufen stehen zusätzlich, nach Nummer gebündelt, in der Anrufliste." />
      <Doppelte geaendert={() => setNeu((x) => x + 1)} />
      {projekt && (
        <p className="mb-3 text-sm text-text-2">Nur Projekt <span className="text-text">{projekte?.find((p) => p.id === projekt)?.name ?? "…"}</span> ·{" "}
          <button onClick={() => setze("projekt", null)} className="text-champagne-300 hover:text-champagne-100">alle Projekte zeigen</button></p>
      )}
      {nurAntworten && (
        <p className="mb-3 text-sm text-text-2">Ohne Anrufe – die stehen in der <Link to="/anrufliste" className="text-champagne-300 hover:text-champagne-100">Anrufliste</Link> ·{" "}
          <button onClick={() => setze("nur", null)} className="text-champagne-300 hover:text-champagne-100">alle Klärfälle zeigen</button></p>
      )}
      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Ansicht">
        {ANSICHTEN.map(([k, v]) => (
          <button key={k} onClick={() => setze("ansicht", k === "offen" ? null : k)} aria-pressed={ansicht === k}
            className={`rounded-full border px-4 py-2 text-sm ${ansicht === k ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:text-text"}`}>{v}</button>
        ))}
      </div>
      {chips.length > 1 && (
        <div className="-mx-1 mb-6 flex gap-2 overflow-x-auto px-1 pb-1" role="group" aria-label="Nach Grund filtern">
          <button onClick={() => setze("grund", null)} aria-pressed={!grund}
            className={`shrink-0 rounded-full border px-3 py-1.5 text-xs ${!grund ? "border-white/25 bg-white/[0.06] text-text" : "border-line text-text-2"}`}>Alle</button>
          {chips.map(([g, z]) => (
            <button key={g} onClick={() => setze("grund", g === grund ? null : g)} aria-pressed={g === grund}
              className={`shrink-0 rounded-full border px-3 py-1.5 text-xs ${g === grund ? "border-white/25 bg-white/[0.06] text-text" : "border-line text-text-2"}`}>
              {gruende?.[g]?.text ?? "Sonstige"} <span className="tabular text-text-3">{z}</span>
            </button>
          ))}
        </div>
      )}

      {ansicht === "erkundet" && (
        <p className="mb-4 max-w-3xl text-sm text-text-2">Fälle an Objekten, deren Erkundung schon erledigt ist – das Cockpit hat sie offen gelassen. Lesen, und was erledigt ist, gemeinsam mit einem Grund schließen.</p>
      )}
      {meldung && <div role="status" className={`mb-4 rounded-xl border px-4 py-3 text-sm ${meldung.gut ? "border-st-installation/30 bg-st-installation/[0.07]" : "border-st-kritisch/30 bg-st-kritisch/[0.07]"}`}>{meldung.text}</div>}
      {gewaehlt > 0 && (
        <div className="glass sticky top-16 z-20 mb-4 p-4 lg:top-4">
          <div className="flex items-center justify-between gap-3 text-sm">
            <span>{gewaehlt} ausgewählt</span>
            <button onClick={() => setAuswahl({})} className="text-text-2 hover:text-text">Auswahl aufheben</button>
          </div>
          <Erledigen sendet={sendet} anzahl={gewaehlt} absenden={sammelErledigen} />
        </div>
      )}

      {fehler && <Fehler text={fehler} />}
      {!daten && !fehler && <Laden />}
      {daten && (
        <>
          <div className="mb-3 flex items-center justify-between text-xs text-text-3">
            <span>{n(daten.gesamt)} {daten.gesamt === 1 ? "Fall" : "Fälle"}</span>
            {daten.items.length > 1 && (
              <button onClick={() => setAuswahl(Object.keys(auswahl).length ? {} : Object.fromEntries(daten.items.filter((f) => !NICHT_SAMMELN.has(f.grund)).map((f) => [f.id, f.version])))} className="hover:text-text-2">
                {Object.keys(auswahl).length ? "Keinen wählen" : "Alle sichtbaren wählen (ohne Fälle, die eine Entscheidung brauchen)"}
              </button>
            )}
          </div>
          {daten.items.length === 0 && (
            <div className="glass p-8 text-center text-sm text-text-2">
              {ansicht === "offen" ? "Keine offenen Klärfälle – alles läuft automatisch." : ansicht === "erkundet" ? "Keine Fälle an schon erkundeten Objekten." : ansicht === "zurueckgestellt" ? "Nichts zurückgestellt." : "Keine Klärfälle bei gesperrten Objekten."}
            </div>
          )}
          <div className="grid grid-cols-[minmax(0,1fr)] gap-3">
            {daten.items.map((f) => (
              <FallKarte key={`${f.id}-${f.version}`} f={f} geaendert={() => setNeu((x) => x + 1)}
                auswahl={{ an: f.id in auswahl, umschalten: () => setAuswahl((a) => { const x = { ...a }; if (f.id in x) delete x[f.id]; else x[f.id] = f.version; return x; }) }} />
            ))}
          </div>
          {daten.items.length < daten.gesamt && (
            <button onClick={() => setLimit((l) => l + SEITE)} className="mt-5 w-full rounded-full border border-line py-3 text-sm text-text-2 hover:text-text">
              Weitere {Math.min(SEITE, daten.gesamt - daten.items.length)} von {n(daten.gesamt - daten.items.length)} laden
            </button>
          )}
        </>
      )}
    </>
  );
}

/** Cockpit left the same case several times on one object; an admin folds them into one after seeing how many. */
function Doppelte({ geaendert }: { geaendert: () => void }) {
  const [neu, setNeu] = useState(0);
  const { daten: d } = useDaten<{ objekte: number; faelle: number; stand: string | null }>("klaerfaelle/doppelte", neu);
  const admin = useIstAdmin();
  const [laeuft, setLaeuft] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);
  if (!d || d.faelle === 0 || !d.stand) return null;
  async function los() {
    setLaeuft(true); setFehler(null);
    try { await sende("POST", "klaerfaelle/zusammenfuehren", { stand: d!.stand }); setNeu((x) => x + 1); geaendert(); }
    catch (e) { setFehler(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."); setNeu((x) => x + 1); }
    finally { setLaeuft(false); }
  }
  return (
    <div className="mb-5 flex flex-wrap items-center gap-3 rounded-xl border border-line bg-white/[0.02] p-4 text-sm">
      <span className="min-w-0 flex-1">{d.faelle === 1 ? "1 Klärfall steht" : `${d.faelle} Klärfälle stehen`} doppelt (gleiches Objekt, gleicher Grund) bei {d.objekte === 1 ? "1 Objekt" : `${d.objekte} Objekten`}. Zusammenführen behält je Objekt den ältesten Fall; die Texte der anderen bleiben darin erhalten.</span>
      {admin && <button disabled={laeuft} onClick={los} className="rounded-full border border-line px-4 py-2 text-text-2 hover:text-text disabled:opacity-50">{laeuft ? "Wird zusammengeführt …" : "Zusammenführen"}</button>}
      {fehler && <span className="w-full text-[#ff9d9d]">{fehler}</span>}
    </div>
  );
}
