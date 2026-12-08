import { useMemo, useState } from "react";
import { LifeBuoy, Send } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten } from "../lib/api";
import { datum, uhr } from "../lib/format";

type Nachricht = { zeit: string; von: string; text: string; status_nachher: string | null };
type Meldung = {
  id: string; art: string; art_text: string; bereich_text: string; beschreibung: string; beispiel: string | null; seite: string | null;
  status: string; status_text: string; eingegangen_am: string; frist_bis: string | null; geloest_am: string | null; gemeldet_von: string; version: number;
  nachrichten: Nachricht[];
};
type Daten = { arten: Record<string, string>; bereiche: Record<string, string>; meldungen: Meldung[] };

const ARTHILFE: Record<string, string> = {
  stoerung: "Etwas Wichtiges geht gerade nicht. Rückmeldung binnen 8 Arbeitsstunden.", fehler: "Etwas ist falsch, die Arbeit geht aber weiter.",
  frage: "Sie wissen nicht, wie etwas geht.", wunsch: "Etwas fehlt, das helfen würde.",
};
const STATUSFARBE: Record<string, string> = { offen: "border-[#f3c26b]/50 text-[#f3c26b]", in_arbeit: "border-sky-400/50 text-sky-300", geloest: "border-st-installation/50 text-st-installation" };
const feld = "w-full min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";

/** Reports with a full thread. „Gelöst“ needs a note of what was done; anyone can reopen. */
export default function Support() {
  const [neu, setNeu] = useState(0);
  const { daten, fehler } = useDaten<Daten>("support", neu);
  return (
    <>
      <Seitenkopf eyebrow="System" titel="Support" unter="Störung, Fehler, Frage oder Wunsch – mit Verlauf. Bitte keine Passwörter und keine ganzen Excel-Listen mitschicken." />
      {fehler ? <Fehler text={fehler} /> : !daten ? <Laden /> : (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <div className="grid content-start gap-5">
            <Formular d={daten} fertig={() => setNeu((x) => x + 1)} />
            <section className="glass p-5 text-sm text-text-2">
              <h2 className="mb-2 font-semibold text-text">Wenn etwas ausfällt</h2>
              <ul className="grid list-disc gap-1.5 pl-5">
                <li>Bestätigte Termine bleiben gültig. Den Stand sichert der Tagesreport als Excel.</li>
                <li>Die freigegebenen Mailtexte stehen unter Einstellungen › Vorlagen.</li>
                <li>Nichts doppelt verschicken: Wer in der Zwischenzeit angeschrieben werden muss, steht danach im Postausgang.</li>
              </ul>
            </section>
          </div>
          <section className="min-w-0">
            <h2 className="mb-3 font-semibold">Meldungen</h2>
            {daten.meldungen.length === 0
              ? <div className="glass p-8 text-center text-sm text-text-2"><LifeBuoy className="mx-auto mb-2 size-6 text-text-3" />Noch keine Meldungen.</div>
              : <ul className="grid gap-3">{daten.meldungen.map((m) => <Eintrag key={m.id} m={m} neu={() => setNeu((x) => x + 1)} />)}</ul>}
          </section>
        </div>
      )}
    </>
  );
}

function Formular({ d, fertig }: { d: Daten; fertig: () => void }) {
  const [art, setArt] = useState("");
  const [bereich, setBereich] = useState("");
  const [text, setText] = useState("");
  const [beispiel, setBeispiel] = useState("");
  const [felder, setFelder] = useState<Record<string, string>>({});
  const [meldung, setMeldung] = useState<string | null>(null);
  const schluessel = useMemo(() => crypto.randomUUID().replaceAll("-", ""), [meldung]);  // stable until a report went through
  const seite = sessionStorage.getItem("letzte_seite");

  async function senden() {
    setFelder({});
    try {
      const r = await sende<{ frist_bis: string | null }>("POST", "support", { art, bereich, beschreibung: text, beispiel, seite, schluessel });
      setMeldung(r.frist_bis ? `Eingegangen. Rückmeldung spätestens ${datum(r.frist_bis)}, ${uhr(r.frist_bis)} Uhr.` : "Eingegangen. Die Antwort steht dann rechts bei der Meldung.");
      setArt(""); setBereich(""); setText(""); setBeispiel(""); fertig();
    } catch (e) { if (e instanceof ApiFehler) setFelder(Object.keys(e.felder).length ? e.felder : { allgemein: e.message }); }
  }
  return (
    <section className="glass p-5">
      <h2 className="mb-4 font-semibold">Neue Meldung</h2>
      <fieldset>
        <legend className="mb-2 text-sm font-medium">Was ist passiert?</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {Object.entries(d.arten).map(([k, v]) => (
            <button key={k} aria-pressed={art === k} onClick={() => setArt(k)}
              className={`rounded-xl border p-3 text-left text-sm ${art === k ? "border-champagne-400/60 bg-champagne-400/[0.08]" : "border-line hover:border-text-3/40"}`}>
              <div className="font-medium">{v}</div><div className="mt-0.5 text-xs text-text-3">{ARTHILFE[k]}</div>
            </button>
          ))}
        </div>
        {felder.art && <p className="mt-1 text-sm text-st-kritisch">{felder.art}</p>}
      </fieldset>
      <label className="mt-4 grid gap-1.5 text-sm font-medium">Bereich
        <select value={bereich} onChange={(e) => setBereich(e.target.value)} className={feld}>
          <option value="">Bitte wählen</option>
          {Object.entries(d.bereiche).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </label>
      {felder.bereich && <p className="mt-1 text-sm text-st-kritisch">{felder.bereich}</p>}
      <label className="mt-4 grid gap-1.5 text-sm font-medium">Was ist passiert, und was hätte passieren sollen?
        <textarea rows={5} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} className={feld} />
      </label>
      {felder.beschreibung && <p className="mt-1 text-sm text-st-kritisch">{felder.beschreibung}</p>}
      <label className="mt-4 grid gap-1.5 text-sm font-medium">Ein Beispiel <span className="font-normal text-text-3">(freiwillig)</span>
        <input maxLength={1000} placeholder="Adresse oder Liste und Uhrzeit" value={beispiel} onChange={(e) => setBeispiel(e.target.value)} className={feld} />
      </label>
      {felder.allgemein && <p className="mt-2 text-sm text-st-kritisch">{felder.allgemein}</p>}
      {meldung && <p role="status" className="mt-3 text-sm text-st-installation">{meldung}</p>}
      <button onClick={senden} className="mt-4 inline-flex items-center gap-2 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950"><Send className="size-4" />Meldung senden</button>
    </section>
  );
}

function Eintrag({ m, neu }: { m: Meldung; neu: () => void }) {
  const [text, setText] = useState("");
  const [fehler, setFehler] = useState<string | null>(null);
  async function schreiben(status: string | null) {
    setFehler(null);
    try { await sende("POST", `support/${m.id}/nachricht`, { text, status, erwartet_version: m.version }); setText(""); neu(); }
    catch (e) { setFehler(e instanceof ApiFehler ? Object.values(e.felder)[0] ?? e.message : "Fehler"); if (e instanceof ApiFehler && e.code === "veraltet") neu(); }
  }
  return (
    <li className="glass p-4 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded-full border px-2.5 py-0.5 text-xs ${m.art === "stoerung" ? "border-rose-400/50 text-rose-300" : "border-line text-text-2"}`}>{m.art_text}</span>
        <span className="text-xs text-text-3">{m.bereich_text}</span>
        <span className={`ml-auto rounded-full border px-2.5 py-0.5 text-xs ${STATUSFARBE[m.status]}`}>{m.status_text}</span>
      </div>
      <p className="mt-2 whitespace-pre-wrap">{m.beschreibung}</p>
      {m.beispiel && <p className="mt-1 text-text-2">Beispiel: {m.beispiel}</p>}
      <p className="mt-2 text-xs text-text-3">Eingegangen {datum(m.eingegangen_am)} {uhr(m.eingegangen_am)} von {m.gemeldet_von}{m.seite ? ` · Seite ${m.seite}` : ""}
        {m.frist_bis && m.nachrichten.length === 0 ? ` · Rückmeldung spätestens ${datum(m.frist_bis)} ${uhr(m.frist_bis)}` : ""}</p>
      {m.nachrichten.length > 0 && (
        <ol className="mt-3 grid gap-2 border-l border-line pl-3">
          {m.nachrichten.map((x, i) => (
            <li key={i}><div className="text-xs text-text-3">{datum(x.zeit)} {uhr(x.zeit)} · {x.von}{x.status_nachher ? ` · → ${({ offen: "Offen", in_arbeit: "In Arbeit", geloest: "Gelöst" } as Record<string, string>)[x.status_nachher]}` : ""}</div>
              <p className="whitespace-pre-wrap">{x.text}</p></li>
          ))}
        </ol>
      )}
      <details className="mt-3">
        <summary className="cursor-pointer text-xs text-champagne-300">Nachricht schreiben</summary>
        <textarea rows={3} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} className={`${feld} mt-2`} aria-label="Nachricht" />
        {fehler && <p className="mt-1 text-sm text-st-kritisch">{fehler}</p>}
        <div className="mt-2 flex flex-wrap gap-2">
          <button onClick={() => schreiben(null)} className="rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text">Senden</button>
          {m.status !== "geloest" && <button onClick={() => schreiben("geloest")} className="rounded-full border border-st-installation/50 px-3 py-1.5 text-xs text-st-installation">Senden und als gelöst markieren</button>}
          {m.status === "geloest" && <button onClick={() => schreiben("offen")} className="rounded-full border border-[#f3c26b]/50 px-3 py-1.5 text-xs text-[#f3c26b]">Senden und wieder öffnen</button>}
        </div>
      </details>
    </li>
  );
}
