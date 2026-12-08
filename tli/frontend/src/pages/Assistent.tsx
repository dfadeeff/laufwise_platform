import { Fragment, useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowUp, Check, MessageSquarePlus, Sparkles, X } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, hole, sende, useDaten } from "../lib/api";
import { datum, uhr } from "../lib/format";

type Status = { verfuegbar: boolean; grund: string | null; offene_karten: number };
type Gespraech = { id: string; titel: string; aktualisiert_am: string; laeuft: boolean };
type Nachricht = { id: string; rolle: "operator" | "assistent" | "fehler"; text: string; erstellt_am: string; werkzeuge: string[];
  bewertung?: { hilfreich: boolean; korrektur: string | null; von: string } | null };
type Karte = {
  id: string; version: number; art: string; titel: string; zeilen: [string, string][]; wirkung: string;
  status: "offen" | "freigegeben" | "abgelehnt" | "abgelaufen"; gilt_bis: string; entschieden_am: string | null; ergebnis: string | null;
  nachricht_id: string | null;
};
type Verlauf = { id: string; titel: string; laeuft: boolean; nachrichten: Nachricht[]; karten: Karte[] };
type Regel = { id: string; text: string; projekt: string | null; aktiv: boolean; erstellt_am: string; freigegeben_von: string; version: number;
  versionen: { version: number; text: string; bis: string; von: string }[] };

const VORSCHLAEGE = [
  "Was steht heute an?",
  "Welcher Klärfall wartet am längsten?",
  "Wie viele Objekte in Krefeld warten noch auf einen Termin?",
  "Welche Erkundungen sind diese Woche bestätigt?",
];
const WERKZEUG: Record<string, string> = {
  objekte_suchen: "Objekte gesucht", objekt_details: "Objekt gelesen", stand_heute: "Heute gelesen", klaerfaelle: "Klärfälle gelesen",
  termine: "Termine gelesen", projekte: "Projekte gelesen", objekt_sperren: "Sperre vorgeschlagen", vorgang_ablehnen: "Ablehnung vorgeschlagen",
  mail_adresse_aendern: "Adresse vorgeschlagen", kontakt_sperrliste: "Sperrliste vorgeschlagen", regel_merken: "Regel vorgeschlagen",
};

/** Plain text with **bold** and "- " lists — nothing else is interpreted, so no HTML from the model reaches the page. */
function Text({ text }: { text: string }) {
  const fett = (z: string) => z.split(/(\*\*[^*]+\*\*)/g).map((t, i) =>
    t.startsWith("**") && t.endsWith("**") ? <strong key={i} className="font-semibold text-text">{t.slice(2, -2)}</strong> : <Fragment key={i}>{t}</Fragment>);
  const bloecke: ReactNode[] = [];
  let liste: string[] = [];
  const zu = () => { if (liste.length) { bloecke.push(<ul key={bloecke.length} className="grid list-disc gap-1 pl-5">{liste.map((l, i) => <li key={i}>{fett(l)}</li>)}</ul>); liste = []; } };
  for (const z of text.split("\n")) {
    if (/^\s*[-•]\s+/.test(z)) { liste.push(z.replace(/^\s*[-•]\s+/, "")); continue; }
    zu();
    if (z.trim()) bloecke.push(<p key={bloecke.length}>{fett(z)}</p>);
  }
  zu();
  return <div className="grid gap-2 break-words">{bloecke}</div>;
}

function FreigabeKarte({ k, fertig }: { k: Karte; fertig: () => void }) {
  const [laeuft, setLaeuft] = useState(false);
  const [meldung, setMeldung] = useState<string | null>(null);
  async function tun(was: "freigeben" | "ablehnen") {
    setLaeuft(true); setMeldung(null);
    try { await sende("POST", `assistent/karten/${k.id}/${was}`, { version: k.version }); fertig(); }
    catch (e) { setMeldung(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."); }
    finally { setLaeuft(false); }
  }
  const offen = k.status === "offen";
  const chip = { offen: "Wartet auf Freigabe", freigegeben: "Freigegeben", abgelehnt: "Abgelehnt", abgelaufen: "Abgelaufen" }[k.status];
  return (
    <section aria-label={k.titel} className={`rounded-xl border p-4 ${offen ? "border-champagne-400/40 bg-champagne-400/[0.05]" : "border-line bg-white/[0.02]"}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium">{k.titel}</span>
        <span className={`ml-auto rounded-full border px-2 py-0.5 text-[11px] ${offen ? "border-champagne-400/50 text-champagne-100"
          : k.status === "freigegeben" ? "border-st-installation/50 text-st-installation" : "border-line text-text-3"}`}>{chip}</span>
      </div>
      <dl className="mt-3 grid gap-x-4 gap-y-1 text-[13px] sm:grid-cols-[auto_minmax(0,1fr)]">
        {k.zeilen.map(([f, w]) => <Fragment key={f}><dt className="text-text-3">{f}</dt><dd className="break-words">{w}</dd></Fragment>)}
      </dl>
      <p className="mt-2 text-xs text-text-2">{k.wirkung}</p>
      {k.ergebnis && <p className="mt-2 text-xs text-st-installation">{k.ergebnis}</p>}
      {offen && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button disabled={laeuft} onClick={() => tun("freigeben")}
            className="inline-flex items-center gap-1.5 rounded-full bg-champagne-300 px-4 py-2 text-[13px] font-medium text-ink-950 disabled:opacity-50">
            <Check className="size-3.5" />Freigeben</button>
          <button disabled={laeuft} onClick={() => tun("ablehnen")}
            className="inline-flex items-center gap-1.5 rounded-full border border-line px-4 py-2 text-[13px] text-text-2 hover:text-text disabled:opacity-50">
            <X className="size-3.5" />Ablehnen</button>
          <span className="text-[11px] text-text-3">gilt bis {datum(k.gilt_bis)} {uhr(k.gilt_bis)}</span>
        </div>
      )}
      {meldung && <p role="status" className="mt-2 text-sm text-[#ff9d9d]">{meldung}</p>}
    </section>
  );
}

function Regeln({ neu }: { neu: number }) {
  const [n, setN] = useState(0);
  const { daten } = useDaten<Regel[]>("assistent/regeln", neu + n);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [bearbeite, setBearbeite] = useState<string | null>(null);
  const [entwurf, setEntwurf] = useState("");
  if (!daten) return null;
  return (
    <section className="glass p-4">
      <h2 className="text-sm font-semibold">Gemerkte Regeln</h2>
      <p className="mt-1 text-xs text-text-3">Hinweise für den Assistenten. Sagen Sie „Merk dir: …“ – gespeichert wird erst nach Freigabe. Import, Terminplan und Versand ändern sie nicht.</p>
      {daten.length === 0 ? <p className="mt-3 text-xs text-text-3">Noch keine.</p> : (
        <ul className="mt-3 grid gap-2">
          {daten.map((r) => (
            <li key={r.id} className={`rounded-lg border border-line p-2.5 text-[13px] ${r.aktiv ? "" : "opacity-50"}`}>
              {bearbeite === r.id ? (
                <div className="grid gap-2">
                  <textarea value={entwurf} onChange={(e) => setEntwurf(e.target.value)} maxLength={500} rows={3} aria-label="Regeltext"
                    className="w-full rounded-lg border border-line bg-ink-850 p-2 text-[13px] outline-none focus:border-champagne-400/50" />
                  <div className="flex gap-2 text-[11px]">
                    <button onClick={() => sende("POST", `assistent/regeln/${r.id}`, { version: r.version, text: entwurf }).then(() => { setBearbeite(null); setN((x) => x + 1); },
                      (e) => setMeldung(e instanceof ApiFehler ? Object.values(e.felder)[0] ?? e.message : "Das hat nicht geklappt."))}
                      className="rounded-full bg-champagne-300 px-3 py-1 font-medium text-ink-950">Als neue Version speichern</button>
                    <button onClick={() => setBearbeite(null)} className="rounded-full border border-line px-3 py-1 text-text-2">Abbrechen</button>
                  </div>
                </div>
              ) : <div className="break-words">{r.text}</div>}
              {r.versionen.length > 0 && (
                <details className="mt-1 text-[11px] text-text-3">
                  <summary className="cursor-pointer">Version {r.version} · frühere ansehen ({r.versionen.length})</summary>
                  <ul className="mt-1 grid gap-1">{r.versionen.map((v) => <li key={v.version} className="break-words">v{v.version} (bis {datum(v.bis)}, geändert von {v.von}): {v.text}</li>)}</ul>
                </details>
              )}
              <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-text-3">
                <span className="flex-1">{r.projekt ?? "Alle Projekte"} · {datum(r.erstellt_am)}</span>
                {bearbeite !== r.id && <button onClick={() => { setBearbeite(r.id); setEntwurf(r.text); }} className="rounded-full border border-line px-2.5 py-1 text-text-2 hover:text-text">Ändern</button>}
                <button onClick={() => sende("POST", `assistent/regeln/${r.id}`, { version: r.version, aktiv: !r.aktiv }).then(() => setN((x) => x + 1),
                  (e) => setMeldung(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."))}
                  className="rounded-full border border-line px-2.5 py-1 text-text-2 hover:text-text">{r.aktiv ? "Ausschalten" : "Einschalten"}</button>
              </div>
            </li>
          ))}
        </ul>
      )}
      {meldung && <p role="status" className="mt-2 text-xs text-[#ff9d9d]">{meldung}</p>}
    </section>
  );
}

/** The assistant reads through tools and proposes changes as cards. Nothing changes until a person approves a card. */
export default function Assistent() {
  const [neu, setNeu] = useState(0);
  const { daten: st, fehler } = useDaten<Status>("assistent/status", neu);
  const { daten: liste } = useDaten<Gespraech[]>("assistent/unterhaltungen", neu);
  const [aktiv, setAktiv] = useState<string | null>(null);
  const [v, setV] = useState<Verlauf | null>(null);
  const [frage, setFrage] = useState("");
  const [wartet, setWartet] = useState<string | null>(null);
  const [meldung, setMeldung] = useState<string | null>(null);
  const ende = useRef<HTMLDivElement>(null);

  useEffect(() => { if (aktiv) hole<Verlauf>(`assistent/unterhaltungen/${aktiv}`).then(setV, () => setV(null)); else setV(null); }, [aktiv, neu]);
  useEffect(() => { ende.current?.scrollIntoView({ block: "end" }); }, [v, wartet]);

  async function senden(text: string) {
    const t = text.trim();
    if (!t || wartet) return;
    setWartet(t); setFrage(""); setMeldung(null);
    try {
      const r = await sende<Verlauf>("POST", "assistent/fragen", { nachricht: t, unterhaltung_id: aktiv });
      setV(r); setAktiv(r.id); setNeu((x) => x + 1);
    } catch (e) {
      setFrage(t); setMeldung(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt.");
    } finally { setWartet(null); }
  }

  if (fehler) return <Fehler text={fehler} />;
  if (!st) return <Laden />;
  const karten = (nid: string) => v?.karten.filter((k) => k.nachricht_id === nid) ?? [];

  return (
    <>
      <Seitenkopf eyebrow="Arbeit" titel="Assistent"
        unter="Fragen zu Objekten, Terminen und Klärfällen. Änderungen schlägt der Assistent als Karte vor – erst Ihre Freigabe führt sie aus, mit dem Stand von damals." />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
        <section className="glass flex min-h-[60dvh] min-w-0 flex-col p-4 sm:p-5">
          {!st.verfuegbar && (
            <p className="mb-4 rounded-xl border border-st-klaerung/40 bg-st-klaerung/10 p-3 text-sm text-[#f3c26b]">{st.grund}</p>
          )}
          <div className="flex-1 space-y-5" aria-live="polite">
            {!v && !wartet && (
              <div className="grid place-items-center gap-4 py-10 text-center">
                <Sparkles className="size-8 text-champagne-300" strokeWidth={1.5} />
                <p className="max-w-md text-sm text-text-2">Der Assistent liest Ihre Daten über Werkzeuge und rechnet nichts aus dem Kopf. Mail-Adressen und Telefonnummern bekommt er nicht zu sehen.</p>
                <div className="flex flex-wrap justify-center gap-2">
                  {VORSCHLAEGE.map((x) => (
                    <button key={x} onClick={() => setFrage(x)} className="rounded-full border border-line px-3.5 py-2 text-[13px] text-text-2 hover:border-champagne-400/40 hover:text-text">{x}</button>
                  ))}
                </div>
              </div>
            )}
            {v?.nachrichten.map((m) => (
              <div key={m.id} className={m.rolle === "operator" ? "flex justify-end" : "grid gap-3"}>
                {m.rolle === "operator" ? (
                  <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-white/[0.07] px-4 py-2.5 text-sm">{m.text}</div>
                ) : (
                  <>
                    <div className={`max-w-full text-sm leading-relaxed ${m.rolle === "fehler" ? "text-[#ff9d9d]" : "text-text-2"}`}><Text text={m.text} /></div>
                    {m.werkzeuge.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {[...new Set(m.werkzeuge)].map((w) => <span key={w} className="rounded-full bg-white/[0.04] px-2 py-0.5 text-[11px] text-text-3">{WERKZEUG[w] ?? w}</span>)}
                      </div>
                    )}
                    {karten(m.id).map((k) => <FreigabeKarte key={k.id} k={k} fertig={() => setNeu((x) => x + 1)} />)}
                    {m.rolle === "assistent" && m.text.trim() && <Bewertung m={m} fertig={() => setNeu((x) => x + 1)} />}
                  </>
                )}
              </div>
            ))}
            {wartet && (
              <>
                <div className="flex justify-end"><div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-white/[0.07] px-4 py-2.5 text-sm">{wartet}</div></div>
                <p className="flex items-center gap-2 text-sm text-text-3"><Sparkles className="size-4 animate-pulse text-champagne-300" />Der Assistent sieht nach …</p>
              </>
            )}
            <div ref={ende} />
          </div>
          <form onSubmit={(e) => { e.preventDefault(); senden(frage); }} className="mt-5 flex items-end gap-2 rounded-2xl border border-line bg-ink-900 p-2 focus-within:border-champagne-400/50">
            <textarea value={frage} onChange={(e) => setFrage(e.target.value)} rows={2} maxLength={4000} aria-label="Frage an den Assistenten"
              disabled={!st.verfuegbar}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); senden(frage); } }}
              placeholder={st.verfuegbar ? "Fragen Sie etwas – Enter sendet, Shift+Enter neue Zeile" : "Assistent nicht verfügbar"}
              className="min-w-0 flex-1 resize-none bg-transparent px-2 py-1.5 text-base outline-none placeholder:text-text-3 sm:text-sm" />
            <button type="submit" disabled={!st.verfuegbar || !!wartet || !frage.trim()} aria-label="Senden"
              className="grid size-10 shrink-0 place-items-center rounded-full bg-champagne-300 text-ink-950 disabled:opacity-40"><ArrowUp className="size-4" /></button>
          </form>
          {meldung && <p role="status" className="mt-2 text-sm text-[#ff9d9d]">{meldung}</p>}
        </section>

        <div className="grid content-start gap-5">
          <section className="glass p-4">
            <div className="flex items-center gap-2">
              <h2 className="flex-1 text-sm font-semibold">Gespräche</h2>
              <button onClick={() => { setAktiv(null); setFrage(""); }} className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text">
                <MessageSquarePlus className="size-3.5" />Neu</button>
            </div>
            {st.offene_karten > 0 && <p className="mt-2 text-xs text-champagne-100">{st.offene_karten} Vorschläge warten auf Freigabe.</p>}
            <ul className="mt-3 grid max-h-[40dvh] gap-1 overflow-y-auto">
              {(liste ?? []).length === 0 && <li className="text-xs text-text-3">Noch keine.</li>}
              {(liste ?? []).map((g) => (
                <li key={g.id}>
                  <button onClick={() => setAktiv(g.id)} aria-current={g.id === aktiv}
                    className={`w-full rounded-lg px-2.5 py-2 text-left text-[13px] ${g.id === aktiv ? "bg-white/[0.07] text-text" : "text-text-2 hover:bg-white/[0.03]"}`}>
                    <div className="truncate">{g.titel}</div>
                    <div className="text-[11px] text-text-3">{datum(g.aktualisiert_am)} {uhr(g.aktualisiert_am)}</div>
                  </button>
                </li>
              ))}
            </ul>
          </section>
          <Regeln neu={neu} />
        </div>
      </div>
    </>
  );
}

/** „Hilfreich / Nicht hilfreich“ with an optional correction (audit 06 wave 4). The correction is kept for review;
 *  it does not change the assistant by itself — a lasting change is a rule („Merk dir: …“). */
function Bewertung({ m, fertig }: { m: Nachricht; fertig: () => void }) {
  const [offen, setOffen] = useState<boolean | null>(null);
  const [korrektur, setKorrektur] = useState("");
  const [fehler, setFehler] = useState<string | null>(null);
  const senden = (hilfreich: boolean, text?: string) =>
    sende("POST", `assistent/nachrichten/${m.id}/bewertung`, { hilfreich, korrektur: text || null })
      .then(() => { setOffen(null); fertig(); }, (e) => setFehler(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."));
  if (m.bewertung && offen === null)
    return <p className="text-[11px] text-text-3">Als {m.bewertung.hilfreich ? "hilfreich" : "nicht hilfreich"} bewertet{m.bewertung.korrektur ? ` · Korrektur: „${m.bewertung.korrektur}“` : ""}.</p>;
  return (
    <div className="text-[11px] text-text-3">
      {offen === null ? (
        <div className="flex gap-2">
          <button onClick={() => senden(true)} className="rounded-full border border-line px-2.5 py-1 hover:text-text">Hilfreich</button>
          <button onClick={() => setOffen(false)} className="rounded-full border border-line px-2.5 py-1 hover:text-text">Nicht hilfreich</button>
        </div>
      ) : (
        <div className="grid gap-2">
          <textarea value={korrektur} onChange={(e) => setKorrektur(e.target.value)} maxLength={2000} rows={2} placeholder="Was wäre richtig gewesen? (freiwillig)"
            className="w-full rounded-lg border border-line bg-ink-850 p-2 text-[13px] text-text outline-none focus:border-champagne-400/50" />
          <div className="flex gap-2">
            <button onClick={() => senden(false, korrektur.trim())} className="rounded-full bg-champagne-300 px-3 py-1 font-medium text-ink-950">Speichern</button>
            <button onClick={() => setOffen(null)} className="rounded-full border border-line px-3 py-1 text-text-2">Abbrechen</button>
          </div>
        </div>
      )}
      {fehler && <p className="mt-1 text-[#ff9d9d]">{fehler}</p>}
    </div>
  );
}
