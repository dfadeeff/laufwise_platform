import { useSearchParams } from "react-router-dom";
import { useState } from "react";
import { BellRing, Phone, PhoneOff } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten, type AnrufGruppe } from "../lib/api";
import { datum, uhr } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";

const ERGEBNIS: Record<string, string> = { erreicht: "Erreicht", nicht_erreicht: "Nicht erreicht", mailbox: "Mailbox", falsche_nummer: "Falsche Nummer" };

/** Who to call, most urgent first. One card per phone number: a Hausverwaltung with five houses is one call. */
export default function Anrufliste() {
  const [neu, setNeu] = useState(0);
  const [gespeichert, setGespeichert] = useState<string | null>(null);
  const [params] = useSearchParams();
  const projekt = params.get("projekt");
  const { daten, fehler } = useDaten<AnrufGruppe[]>(projekt ? `anrufliste?projekt_id=${projekt}` : "anrufliste", neu);
  const mit = daten?.filter((g) => g.telefon) ?? [];
  const ohne = daten?.filter((g) => !g.telefon) ?? [];
  return (
    <>
      <Seitenkopf eyebrow="Telefon" titel="Anrufliste"
        unter="Rückrufwünsche und ausfallende Termine zuerst. „Nicht erreicht“ nimmt den Anruf bis zum nächsten Werktag von der Liste; jeder Versuch bleibt am Objekt stehen." />
      {fehler && <Fehler text={fehler} />}
      {gespeichert && <p role="status" className="mb-4 rounded-xl border border-st-installation/40 bg-st-installation/[0.06] px-4 py-3 text-sm">{gespeichert}</p>}
      {!daten && !fehler && <Laden />}
      {daten && daten.length === 0 && (
        <div className="glass p-8 text-center text-sm text-text-2">Niemand anzurufen. Gesperrte Objekte stehen nie auf dieser Liste.</div>
      )}
      {mit.length > 0 && (
        <section className="grid gap-3">
          {mit.map((g) => <Karte key={g.telefon} g={g} geaendert={(m) => { setGespeichert(m ?? null); setNeu((x) => x + 1); }} />)}
        </section>
      )}
      {ohne.length > 0 && (
        <section className="mt-10">
          <h2 className="mb-1 flex items-center gap-2 text-lg font-semibold tracking-tight"><PhoneOff className="size-4 text-text-3" />Ohne Telefonnummer</h2>
          <p className="mb-4 text-sm text-text-2">Hier fehlt die Nummer. Im Objekt eine Mail-Adresse oder Nummer nachtragen – oder über die OXG-Liste klären.</p>
          <div className="grid gap-3">{ohne.map((g) => <Karte key={g.eintraege[0].objekt_id} g={g} geaendert={(m) => { setGespeichert(m ?? null); setNeu((x) => x + 1); }} />)}</div>
        </section>
      )}
    </>
  );
}

/** `geaendert(text)`: the card may leave the list after saving, so the page shows what happened. */
export function Karte({ g, geaendert }: { g: AnrufGruppe; geaendert: (meldung?: string) => void }) {
  const oeffne = useOeffneObjekt();
  const [offen, setOffen] = useState(false);
  const [ergebnis, setErgebnis] = useState("erreicht");
  const [notiz, setNotiz] = useState("");
  const [meldung, setMeldung] = useState<string | null>(null);
  const [sendet, setSendet] = useState(false);
  const dringend = g.eintraege[0].prioritaet <= 1;

  async function speichern() {
    setSendet(true); setMeldung(null);
    try {
      const r = await sende<{ wieder_am: string | null }>("POST", "anrufe", { objekt_ids: g.eintraege.map((e) => e.objekt_id), ergebnis, notiz });
      const text = `${g.kontakt ?? g.telefon ?? "Anruf"}: gespeichert.${r.wieder_am ? ` Wieder auf der Liste am ${datum(r.wieder_am)}.` : ""}`;
      setMeldung(text);
      setOffen(false); setNotiz(""); geaendert(text);
    } catch (e) { setMeldung(e instanceof ApiFehler ? e.message : "Nicht gespeichert."); }
    finally { setSendet(false); }
  }

  return (
    <article className={`glass rise p-4 sm:p-5 ${dringend ? "border-champagne-400/25" : ""}`}>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">{g.kontakt ?? "Ohne Namen"}</span>
            {dringend && <span className="inline-flex items-center gap-1 rounded-full bg-champagne-400/15 px-2 py-0.5 text-[11px] text-champagne-200"><BellRing className="size-3" />dringend</span>}
            {g.eintraege.length > 1 && <span className="text-xs text-text-3">{g.eintraege.length} Objekte</span>}
          </div>
          <ul className="mt-2 grid gap-1.5">
            {g.eintraege.map((e) => (
              <li key={e.objekt_id} className="text-sm">
                <button onClick={() => oeffne(e.objekt_id)} className="text-left hover:text-champagne-200">{e.adresse}</button>
                <span className="text-text-3"> · {e.we} WE</span>
                <div className="text-xs text-text-2">{e.aufgabe}{e.termin_am ? ` · Termin am ${datum(e.termin_am)}` : ""}</div>
                {e.versuche > 0 && <div className="text-[11px] text-text-3">{e.versuche}. Versuch zuletzt {datum(e.letzter_versuch!)} {uhr(e.letzter_versuch!)}: {ERGEBNIS[e.letztes_ergebnis!] ?? e.letztes_ergebnis}</div>}
              </li>
            ))}
          </ul>
        </div>
        <div className="flex shrink-0 flex-col gap-2 sm:items-end">
          {g.telefon && <a href={`tel:${g.telefon}`} className="inline-flex items-center justify-center gap-2 rounded-full bg-champagne-300 px-5 py-2.5 font-mono text-sm font-medium text-ink-950"><Phone className="size-4" />{g.telefon}</a>}
          <button onClick={() => { setOffen(!offen); setMeldung(null); }} aria-expanded={offen} className="rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text">Anruf eintragen</button>
        </div>
      </div>
      {offen && (
        <div className="mt-4 grid gap-3 border-t border-line pt-4">
          <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Ergebnis">
            {Object.entries(ERGEBNIS).map(([k, v]) => (
              <button key={k} role="radio" aria-checked={ergebnis === k} onClick={() => setErgebnis(k)}
                className={`rounded-full border px-3.5 py-2 text-sm ${ergebnis === k ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2"}`}>{v}</button>
            ))}
          </div>
          <input value={notiz} onChange={(e) => setNotiz(e.target.value)} maxLength={1000} placeholder="Notiz (freiwillig), z. B. „ruft Donnerstag zurück“"
            className="rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm" />
          <p className="text-xs text-text-3">
            {ergebnis === "erreicht" ? "Danach im Objekt den Termin festlegen oder den Fall erledigen." : ergebnis === "falsche_nummer" ? "Der Fall bleibt offen; bitte die Nummer im Objekt korrigieren." : "Der Anruf verschwindet bis zum nächsten Werktag, 7 Uhr."}
            {g.eintraege.length > 1 ? ` Gilt für alle ${g.eintraege.length} Objekte dieser Nummer.` : ""}
          </p>
          <button disabled={sendet} onClick={speichern} className="justify-self-start rounded-full bg-champagne-300 px-5 py-2.5 text-sm font-medium text-ink-950 disabled:opacity-50">Speichern</button>
        </div>
      )}
      {meldung && <p role="status" className="mt-3 text-sm text-text-2">{meldung}</p>}
    </article>
  );
}
