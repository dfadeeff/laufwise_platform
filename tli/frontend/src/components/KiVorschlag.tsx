import { useEffect, useState } from "react";
import { AlertTriangle, Sparkles, X } from "lucide-react";
import { ApiFehler, hole, sende } from "../lib/api";
import { datum, uhr } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";

type Aktion = { code: string; satz: string; wirkung: string };
type Vorschlag = {
  id: string; version: number; status: "offen" | "uebernommen" | "verworfen"; erstellt_am: string; modell: string;
  absicht: string; absicht_text: string; eindeutig: boolean; begruendung: string; zusammenfassung: string;
  zeitwunsch: string | null; neue_email: string | null; neuer_kontakt: string | null; telefon: string | null;
  antwort_noetig: boolean; antwort_betreff: string | null; antwort_text: string | null; aktion: Aktion | null;
  entscheidung: { richtig?: string | null; aktion?: string | null } | null; entschieden_am: string | null;
};
type Daten = { verfuegbar: boolean; grund: string | null; vorschlag: Vorschlag | null };

const ABSICHTEN: Record<string, string> = {
  zusage: "Zusage", anderer_termin: "Anderer Termin", absage: "Absage", falscher_kontakt: "Falscher Kontakt",
  rueckruf: "Rückruf", frage: "Frage", beschwerde: "Beschwerde", sonstiges: "Sonstiges",
};

/** What the language model read in the owner's reply. A suggestion: nothing happens until a person clicks,
 * and the server checks the action against the object's state at that moment. */
export default function KiVorschlag({ fallId, objektId, geaendert }: { fallId: string; objektId: string | null; geaendert: () => void }) {
  const [d, setD] = useState<Daten | null>(null);
  const [laeuft, setLaeuft] = useState(false);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [mitAntwort, setMitAntwort] = useState(false);
  const [betreff, setBetreff] = useState("");
  const [text, setText] = useState("");
  const [verwerfen, setVerwerfen] = useState(false);
  const [richtig, setRichtig] = useState("");
  const [korrektur, setKorrektur] = useState("");
  const oeffne = useOeffneObjekt();

  function setzen(x: Daten) {
    setD(x);
    const v = x.vorschlag;
    setBetreff(v?.antwort_betreff ?? ""); setText(v?.antwort_text ?? ""); setMitAntwort(!!v?.antwort_noetig);
  }
  useEffect(() => { hole<Daten>(`klaerfaelle/${fallId}/ki`).then(setzen, () => setD(null)); }, [fallId]);

  async function tun<T>(f: () => Promise<T>, danach: (r: T) => void) {
    setLaeuft(true); setMeldung(null);
    try { danach(await f()); }
    catch (e) { setMeldung(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."); }
    finally { setLaeuft(false); }
  }
  if (!d) return null;
  const v = d.vorschlag;

  if (!v || v.status === "verworfen") {
    if (!d.verfuegbar) return null;
    return (
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button disabled={laeuft} onClick={() => tun(() => sende<Vorschlag>("POST", `klaerfaelle/${fallId}/ki/auswerten`),
          (r) => setzen({ ...d, vorschlag: r }))}
          className="inline-flex items-center gap-1.5 rounded-full border border-champagne-400/40 px-3.5 py-2 text-[13px] text-champagne-100 hover:bg-champagne-400/10 disabled:opacity-50">
          <Sparkles className="size-3.5" />{laeuft ? "Wird gelesen …" : v ? "Noch einmal auswerten" : "Mit KI auswerten"}</button>
        {meldung && <span role="status" className="text-xs text-[#ff9d9d]">{meldung}</span>}
      </div>
    );
  }

  const offen = v.status === "offen";
  return (
    <section aria-label="Vorschlag der KI" className="mt-3 rounded-xl border border-champagne-400/30 bg-gradient-to-b from-champagne-400/[0.07] to-transparent p-3.5">
      <div className="flex flex-wrap items-center gap-2 text-[11px] text-text-3">
        <Sparkles className="size-3.5 text-champagne-300" /><span className="uppercase tracking-[0.12em]">Vorschlag der KI</span>
        <span className="rounded-full border border-champagne-400/40 px-2 py-0.5 text-[11px] normal-case tracking-normal text-champagne-100">{ABSICHTEN[v.absicht] ?? v.absicht_text}</span>
        {!v.eindeutig && <span className="rounded-full bg-st-klaerung/15 px-2 py-0.5 text-[#f3c26b]">nicht eindeutig</span>}
        <span className="ml-auto">{datum(v.erstellt_am)} {uhr(v.erstellt_am)}</span>
      </div>
      <p className="mt-2 text-sm text-text">{v.zusammenfassung}</p>
      <p className="mt-1 text-xs text-text-3">{v.begruendung}</p>
      {(v.zeitwunsch || v.neue_email || v.neuer_kontakt || v.telefon) && (
        <dl className="mt-2 grid gap-x-4 gap-y-1 text-xs sm:grid-cols-[auto_minmax(0,1fr)]">
          {v.zeitwunsch && <><dt className="text-text-3">Zeitwunsch</dt><dd className="break-words">{v.zeitwunsch}</dd></>}
          {v.neue_email && <><dt className="text-text-3">Neue Adresse</dt><dd className="break-all">{v.neue_email}</dd></>}
          {v.neuer_kontakt && <><dt className="text-text-3">Neuer Kontakt</dt><dd className="break-words">{v.neuer_kontakt}</dd></>}
          {v.telefon && <><dt className="text-text-3">Telefon</dt><dd><a href={`tel:${v.telefon}`} className="text-champagne-200">{v.telefon}</a></dd></>}
        </dl>
      )}

      {!offen && (
        <p className="mt-2 text-xs text-text-2">{v.status === "uebernommen" ? `Übernommen am ${datum(v.entschieden_am!)}.` : ""}</p>
      )}

      {offen && (
        <>
          <p className="mt-2 flex items-start gap-1.5 text-[11px] text-text-3"><AlertTriangle className="mt-px size-3.5 shrink-0" />
            Gelesen aus einer Mail von außen. Bitte die Antwort oben selbst prüfen, bevor Sie etwas übernehmen.</p>
          {v.aktion && (
            <div className="mt-3 rounded-lg border border-line p-3">
              <div className="text-sm font-medium">{v.aktion.satz}</div>
              <div className="mt-0.5 text-xs text-text-2">{v.aktion.wirkung}</div>
            </div>
          )}
          {(v.antwort_noetig || mitAntwort) && (
            <label className="mt-3 flex items-center gap-2 text-sm">
              <input type="checkbox" checked={mitAntwort} onChange={(e) => setMitAntwort(e.target.checked)} className="size-4 accent-[#e6c88f]" />
              Antwort schreiben <span className="text-xs text-text-3">(Entwurf der KI, vor dem Senden änderbar)</span>
            </label>
          )}
          {mitAntwort && (
            <div className="mt-2 grid gap-2">
              <input value={betreff} onChange={(e) => setBetreff(e.target.value)} maxLength={200} aria-label="Betreff"
                className="rounded-lg border border-line bg-ink-900 px-3 py-2 text-base sm:text-sm" />
              <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={4000} rows={7} aria-label="Text der Antwort"
                className="rounded-lg border border-line bg-ink-900 px-3 py-2 text-base leading-relaxed sm:text-sm" />
              <p className="text-[11px] text-text-3">Gruß und Signatur hängt das System an. Die Mail geht an den Absender der Antwort.</p>
            </div>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            {v.aktion?.code === "objekt_oeffnen" && objektId && (
              <button onClick={() => oeffne(objektId)} className="rounded-full bg-champagne-300 px-4 py-2 text-[13px] font-medium text-ink-950">{v.aktion.satz}</button>
            )}
            {v.aktion && v.aktion.code !== "objekt_oeffnen" && (
              <button disabled={laeuft || (mitAntwort && (!betreff.trim() || !text.trim()))}
                onClick={() => tun(() => sende<{ satz: string }>("POST", `ki/vorschlaege/${v.id}/uebernehmen`, {
                  version: v.version, aktion: v.aktion!.code, ...(mitAntwort ? { antwort_betreff: betreff, antwort_text: text } : {}),
                }), () => geaendert())}
                className="rounded-full bg-champagne-300 px-4 py-2 text-[13px] font-medium text-ink-950 disabled:opacity-50">
                {mitAntwort ? `${v.aktion.satz} + Antwort senden` : v.aktion.satz}</button>
            )}
            {mitAntwort && (!v.aktion || v.aktion.code === "objekt_oeffnen") && (
              <button disabled={laeuft || !betreff.trim() || !text.trim()}
                onClick={() => tun(() => sende("POST", `ki/vorschlaege/${v.id}/uebernehmen`, { version: v.version, antwort_betreff: betreff, antwort_text: text }),
                  () => geaendert())}
                className="rounded-full border border-champagne-400/50 px-4 py-2 text-[13px] text-champagne-100 disabled:opacity-50">Nur Antwort senden</button>
            )}
            <button onClick={() => setVerwerfen(!verwerfen)} aria-expanded={verwerfen}
              className="inline-flex items-center gap-1 rounded-full border border-line px-3.5 py-2 text-[13px] text-text-2 hover:text-text"><X className="size-3.5" />Stimmt nicht</button>
          </div>
          {verwerfen && (
            <div className="mt-3 grid gap-2 rounded-lg border border-line p-3 text-sm">
              <label className="grid gap-1 text-xs text-text-3">Was will der Absender wirklich?
                <select value={richtig} onChange={(e) => setRichtig(e.target.value)} className="rounded-lg border border-line bg-ink-900 px-2.5 py-2 text-base text-text sm:text-sm">
                  <option value="">– bitte wählen –</option>
                  {Object.entries(ABSICHTEN).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
                </select></label>
              <input value={korrektur} onChange={(e) => setKorrektur(e.target.value)} maxLength={2000} placeholder="Notiz (optional)"
                className="rounded-lg border border-line bg-ink-900 px-3 py-2 text-base sm:text-sm" />
              <button disabled={laeuft} onClick={() => tun(() => sende("POST", `ki/vorschlaege/${v.id}/verwerfen`, { version: v.version, richtig: richtig || null, korrektur: korrektur || null }),
                () => hole<Daten>(`klaerfaelle/${fallId}/ki`).then(setzen))}
                className="justify-self-start rounded-full border border-line px-4 py-2 text-[13px] text-text-2 hover:text-text">Vorschlag verwerfen</button>
              <p className="text-[11px] text-text-3">Der Klärfall bleibt offen. Die Korrektur zeigt später, wie oft die KI richtig lag.</p>
            </div>
          )}
          {meldung && <p role="status" className="mt-2 text-sm text-[#ff9d9d]">{meldung}</p>}
        </>
      )}
    </section>
  );
}
