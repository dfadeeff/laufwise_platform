import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { BadgeCheck, CircleAlert, History, Lock, Mail, Save, ShieldX, TriangleAlert } from "lucide-react";
import { useIch } from "../lib/rolle";
import { Fehler, Laden } from "../components/ui";
import { ApiFehler, hole, sende, useDaten } from "../lib/api";
import { datum, n, uhr } from "../lib/format";

type Karte = {
  art: string; label: string; gruppe: string; wann: string; betreff: string; version: number; freigegeben: boolean; freigegeben_von: string | null;
  geaendert_am: string; fehler: string[]; warnungen: string[]; gesendet: number; blockiert: number;
};
type Version = { version: number; betreff: string; text: string; gespeichert_am: string; gespeichert_von: string; freigegeben_am: string | null; freigegeben_von: string | null };
type Detail = Karte & { text: string; platzhalter: { name: string; bedeutung: string; beispiel?: string }[]; versionen: Version[];
  standard?: { betreff: string; text: string } | null };
type Vorschau = { betreff: string; text: string; html: string | null; von: string; fehler: string[]; warnungen: string[] };

const feld = "w-full min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";

/** Every change withdraws the approval; approval is refused while the check finds an error. */
export default function Vorlagen() {
  const [params, setParams] = useSearchParams();
  const [neu, setNeu] = useState(0);
  const { daten, fehler } = useDaten<Karte[]>("vorlagen", neu);
  const art = params.get("art") ?? daten?.[0]?.art ?? null;
  if (fehler) return <Fehler text={fehler} />;
  if (!daten) return <Laden />;
  const gruppen: [string, string][] = [["erkundung", "Erkundung"], ["installation", "Installation"], ["umstellung", "Umstellung vom Cockpit"]];
  return (
    <div className="grid gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
      <nav aria-label="Vorlagen" className="grid content-start gap-5">
        {gruppen.map(([g, titel]) => (
          <div key={g}>
            <h2 className="mb-2 text-[11px] uppercase tracking-[0.14em] text-text-3">{titel}</h2>
            <ul className="grid gap-1.5">
              {daten.filter((v) => v.gruppe === g).map((v) => (
                <li key={v.art}>
                  <button onClick={() => setParams({ art: v.art }, { replace: true })} aria-current={v.art === art}
                    className={`w-full rounded-xl border px-3 py-2.5 text-left text-sm ${v.art === art ? "border-champagne-400/50 bg-champagne-400/[0.07]" : "border-line hover:border-text-3/40"}`}>
                    <div className="flex items-center gap-2">
                      <span className="min-w-0 flex-1 truncate font-medium">{v.label}</span>
                      {v.fehler.length ? <CircleAlert className="size-4 text-st-kritisch" aria-label="hat Fehler" />
                        : v.freigegeben ? <BadgeCheck className="size-4 text-st-installation" aria-label="freigegeben" />
                        : <span className="rounded-full border border-[#f3c26b]/40 px-2 text-[10px] text-[#f3c26b]">Entwurf</span>}
                    </div>
                    <div className="mt-0.5 truncate text-xs text-text-3">v{v.version} · {n(v.gesendet)} gesendet{v.blockiert ? ` · ${v.blockiert} blockiert` : ""}</div>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      {art && <Editor key={art} art={art} geaendert={() => setNeu((x) => x + 1)} />}
    </div>
  );
}

function Editor({ art, geaendert }: { art: string; geaendert: () => void }) {
  const [neu, setNeu] = useState(0);
  const { daten: d, fehler } = useDaten<Detail>(`vorlagen/${art}`, neu);
  const [betreff, setBetreff] = useState("");
  const [text, setText] = useState("");
  const [basis, setBasis] = useState<number | null>(null);
  const [fremd, setFremd] = useState<Detail | null>(null);
  const [vorschau, setVorschau] = useState<Vorschau | null>(null);
  const [alsHtml, setAlsHtml] = useState(true);
  const [sammel, setSammel] = useState(false);
  const [ohne, setOhne] = useState(false);
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  const [felder, setFelder] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const ich = useIch();
  const admin = ich?.rolle === "admin";
  const ta = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { if (d && basis === null) { setBetreff(d.betreff); setText(d.text); setBasis(d.version); } }, [d, basis]);
  useEffect(() => {
    if (basis === null) return;
    const t = setTimeout(() => {
      sende<Vorschau>("POST", `vorlagen/${art}/vorschau`, { betreff, text, sammel, ohne_vorschlag: ohne }).then(setVorschau, () => setVorschau(null));
    }, 350);
    return () => clearTimeout(t);
  }, [art, betreff, text, sammel, ohne, basis]);

  if (fehler) return <Fehler text={fehler} />;
  if (!d || basis === null) return <Laden />;
  const ungespeichert = betreff !== d.betreff || text !== d.text;

  function einfuegen(name: string) {
    const el = ta.current; const ph = `{{${name}}}`;
    if (!el) { setText((t) => t + ph); return; }
    const a = el.selectionStart, b = el.selectionEnd;
    setText(text.slice(0, a) + ph + text.slice(b));
    requestAnimationFrame(() => { el.focus(); el.setSelectionRange(a + ph.length, a + ph.length); });
  }
  function laden() { setNeu((x) => x + 1); setBasis(null); setFremd(null); setMeldung(null); }
  async function speichern(gegen = basis!) {
    setBusy(true); setMeldung(null); setFelder({});
    try {
      const x = await sende<Detail>("PUT", `vorlagen/${art}`, { betreff, text, erwartet_version: gegen });
      setBasis(x.version); setFremd(null); setNeu((v) => v + 1); geaendert();
      setMeldung({ text: `Version ${x.version} gespeichert. Sie ist noch nicht freigegeben – erst nach der Freigabe geht sie hinaus.`, gut: true });
    } catch (e) {
      if (e instanceof ApiFehler && e.code === "veraltet") { setFremd(await hole<Detail>(`vorlagen/${art}`)); }
      if (e instanceof ApiFehler) { setFelder(e.felder); setMeldung({ text: e.message, gut: false }); }
    } finally { setBusy(false); }
  }
  async function freigabe(aktion: "freigeben" | "widerrufen") {
    setBusy(true); setMeldung(null);
    try {
      const r = await sende<{ blockiert?: number }>("POST", `vorlagen/${art}/${aktion}`, { erwartet_version: d!.version });
      setNeu((v) => v + 1); geaendert();
      setMeldung({ text: aktion === "widerrufen" ? "Freigabe zurückgenommen. Mails dieser Art werden blockiert, bis wieder freigegeben ist."
        : `Freigegeben.${r.blockiert ? ` ${r.blockiert} früher blockierte Mails stehen im Postausgang.` : ""}`, gut: true });
    } catch (e) { setMeldung({ text: e instanceof ApiFehler ? e.message : "Das hat nicht geklappt.", gut: false }); }
    finally { setBusy(false); }
  }

  const pruefung = vorschau ?? { fehler: d.fehler, warnungen: d.warnungen };
  return (
    <section className="grid min-w-0 gap-5">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-xl font-semibold tracking-tight">{d.label} <span className="text-base font-normal text-text-3">· {d.gruppe === "erkundung" ? "Erkundung" : d.gruppe === "installation" ? "Installation" : "Umstellung"}</span></h2>
          <p className="text-sm text-text-2">{d.wann} · Version {d.version} vom {datum(d.geaendert_am)} · {d.freigegeben ? `freigegeben${d.freigegeben_von ? ` von ${d.freigegeben_von}` : ""}` : "nicht freigegeben"}</p>
        </div>
        {!admin
          ? <span className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-xs text-text-2"><Lock className="size-3.5 text-champagne-300" />Freigeben dürfen nur Admins</span>
          : !d.freigegeben && ich?.vier_augen && d.versionen.find((x) => x.version === d.version)?.gespeichert_von === ich.name
          ? <span className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-xs text-text-2" title="Vier-Augen-Prinzip"><Lock className="size-3.5 text-champagne-300" />Selbst gespeichert – eine zweite Person gibt frei</span>
          : d.freigegeben
          ? <button disabled={busy || ungespeichert} onClick={() => freigabe("widerrufen")} className="inline-flex items-center gap-1.5 rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text disabled:opacity-50"><ShieldX className="size-4" />Freigabe zurücknehmen</button>
          : <button disabled={busy || ungespeichert || d.fehler.length > 0} onClick={() => freigabe("freigeben")} title={ungespeichert ? "Erst speichern" : d.fehler.length ? "Erst die Fehler beheben" : ""}
              className="inline-flex items-center gap-1.5 rounded-full bg-st-installation/90 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-40"><BadgeCheck className="size-4" />Freigeben</button>}
      </div>
      {meldung && <div role="status" className={`rounded-xl border px-4 py-3 text-sm ${meldung.gut ? "border-st-installation/30 bg-st-installation/[0.07]" : "border-st-kritisch/30 bg-st-kritisch/[0.07]"}`}>{meldung.text}</div>}
      {fremd && (
        <div className="rounded-2xl border border-[#f3c26b]/40 bg-[#f3c26b]/[0.05] p-4 text-sm">
          <p className="font-medium">Version {fremd.version} wurde inzwischen gespeichert ({datum(fremd.geaendert_am)}, {uhr(fremd.geaendert_am)} Uhr). So lautet sie:</p>
          <pre className="mt-2 max-h-56 overflow-auto whitespace-pre-wrap rounded-xl border border-line bg-ink-950/60 p-3 font-sans text-text-2">{fremd.betreff}{"\n\n"}{fremd.text}</pre>
          <div className="mt-3 flex flex-wrap gap-2">
            <button onClick={() => speichern(fremd.version)} className="rounded-full bg-champagne-300 px-4 py-2 font-medium text-ink-950">Meinen Text trotzdem speichern</button>
            <button onClick={laden} className="rounded-full border border-line px-4 py-2 text-text-2 hover:text-text">Diese Version übernehmen</button>
          </div>
        </div>
      )}

      <div className="grid gap-5 xl:grid-cols-2">
        <div className="glass grid min-w-0 content-start gap-4 p-5">
          <div>
            <label htmlFor="betreff" className="mb-1.5 block text-sm font-medium">Betreff</label>
            <input id="betreff" value={betreff} onChange={(e) => setBetreff(e.target.value)} maxLength={200} className={`${feld} ${felder.betreff ? "border-st-kritisch/60" : ""}`} />
            {felder.betreff && <p className="mt-1 text-sm text-st-kritisch">{felder.betreff}</p>}
          </div>
          <div>
            <label htmlFor="text" className="mb-1.5 block text-sm font-medium">Text</label>
            <textarea id="text" ref={ta} rows={16} value={text} onChange={(e) => setText(e.target.value)} className={`${feld} font-mono text-[13px] leading-relaxed ${felder.text ? "border-st-kritisch/60" : ""}`} />
            {felder.text && <p className="mt-1 text-sm text-st-kritisch">{felder.text}</p>}
          </div>
          <div>
            <div className="mb-1.5 text-xs text-text-3">Platzhalter einfügen</div>
            <div className="flex flex-wrap gap-1.5">
              {d.platzhalter.map((p) => <button key={p.name} onClick={() => einfuegen(p.name)} title={p.bedeutung} className="rounded-full border border-line px-2.5 py-1 font-mono text-[11px] text-text-2 hover:border-champagne-400/50 hover:text-champagne-100">{`{{${p.name}}}`}</button>)}
            </div>
            <details className="mt-2 text-xs text-text-3">
              <summary className="cursor-pointer hover:text-text-2">Was bedeuten die Platzhalter?</summary>
              <dl className="mt-2 grid gap-1.5">
                {d.platzhalter.map((p) => (
                  <div key={p.name} className="grid gap-0.5 sm:grid-cols-[10rem_minmax(0,1fr)]">
                    <dt className="font-mono text-text-2">{`{{${p.name}}}`}</dt>
                    <dd className="min-w-0">{p.bedeutung}{p.beispiel ? <span className="text-text-3"> · Beispiel: {p.beispiel}</span> : null}</dd>
                  </div>
                ))}
              </dl>
            </details>
          </div>
          <Pruefung fehler={pruefung.fehler} warnungen={pruefung.warnungen} />
          <div className="flex flex-wrap items-center gap-2">
            <button disabled={!admin || busy || !ungespeichert} title={admin ? "" : "Vorlagen ändern dürfen nur Admins"} onClick={() => speichern()} className="inline-flex items-center gap-1.5 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-40"><Save className="size-4" />Als neue Version speichern</button>
            {ungespeichert && <button onClick={() => { setBetreff(d.betreff); setText(d.text); }} className="rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text">Verwerfen</button>}
            {d.standard && (betreff !== d.standard.betreff || text !== d.standard.text) && (
              <button onClick={() => { setBetreff(d.standard!.betreff); setText(d.standard!.text); }} title="Lädt unseren Standardtext in den Editor. Gespeichert und freigegeben wird er erst mit den Knöpfen."
                className="rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text">Standardtext übernehmen</button>
            )}
            {ungespeichert && d.freigegeben && <span className="text-xs text-[#f3c26b]">Speichern nimmt die Freigabe zurück.</span>}
          </div>
        </div>

        <div className="glass min-w-0 p-5">
          <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
            <span className="inline-flex items-center gap-2 font-medium"><Mail className="size-4 text-champagne-300" />Vorschau</span>
            <label className="inline-flex items-center gap-2 text-text-2"><input type="checkbox" checked={sammel} onChange={(e) => setSammel(e.target.checked)} />Sammelmail (2 Objekte)</label>
            <label className="inline-flex items-center gap-2 text-text-2"><input type="checkbox" checked={ohne} onChange={(e) => setOhne(e.target.checked)} />kein Termin frei</label>
            <div className="ml-auto inline-flex rounded-full border border-line p-0.5 text-xs" role="group" aria-label="Ansicht">
              {([["HTML", true], ["Text", false]] as const).map(([l, w]) => (
                <button key={l} onClick={() => setAlsHtml(w)} aria-pressed={alsHtml === w}
                  className={`rounded-full px-3 py-1 ${alsHtml === w ? "bg-white/10 text-text" : "text-text-3"}`}>{l}</button>))}
            </div>
          </div>
          {vorschau && alsHtml && vorschau.html ? (
            <div className="overflow-hidden rounded-xl border border-line">
              <div className="border-b border-line bg-white/[0.03] px-4 py-2 text-xs text-text-3">Von: <span className="text-text-2">{vorschau.von}</span> · <span className="font-medium text-text">{vorschau.betreff}</span></div>
              <iframe title="HTML-Vorschau" sandbox="allow-same-origin" srcDoc={vorschau.html} className="h-[560px] w-full bg-[#f2f2f5]" />
            </div>
          ) : vorschau ? (
            <div className="rounded-xl border border-line bg-white/[0.97] p-4 text-[13px] leading-relaxed text-[#1b1d22] sm:p-5">
              <div className="mb-3 border-b border-black/10 pb-3 text-xs text-black/55">
                <div>Von: <span className="text-black/80">{vorschau.von}</span></div>
                <div className="mt-0.5 text-sm font-semibold text-black/90">{vorschau.betreff}</div>
              </div>
              <div className="whitespace-pre-wrap break-words">{vorschau.text}</div>
            </div>
          ) : <Laden />}
          <p className="mt-2 text-xs text-text-3">Beispieldaten. Links führen nirgendwohin. Jede Mail geht als HTML und zugleich als Text hinaus; Logos stellen Sie unter Einstellungen › Absender ein.{vorschau && !vorschau.html ? " HTML erscheint, sobald die Vorlage fehlerfrei ist." : ""}</p>
        </div>
      </div>

      <details className="glass p-5 text-sm">
        <summary className="flex cursor-pointer items-center gap-2 font-medium"><History className="size-4" />Versionen ({d.versionen.length})</summary>
        <ul className="mt-3 grid gap-2">
          {d.versionen.map((v) => (
            <li key={v.version} className="rounded-xl border border-line p-3">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="font-medium">Version {v.version}</span>
                <span className="text-text-3">{datum(v.gespeichert_am)} {uhr(v.gespeichert_am)} · {v.gespeichert_von}</span>
                {v.freigegeben_am && <span className="text-st-installation">freigegeben {datum(v.freigegeben_am)}{v.freigegeben_von ? ` von ${v.freigegeben_von}` : ""}</span>}
                {v.version !== d.version && <button onClick={() => { setBetreff(v.betreff); setText(v.text); }} className="ml-auto text-champagne-300 hover:text-champagne-100">In den Editor laden</button>}
              </div>
              <details className="mt-2"><summary className="cursor-pointer text-xs text-text-3">Text ansehen</summary>
                <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap font-sans text-text-2">{v.betreff}{"\n\n"}{v.text}</pre>
              </details>
            </li>
          ))}
        </ul>
      </details>
      {d.blockiert > 0 && <p className="text-sm text-text-2">{d.blockiert} Mails dieser Art sind blockiert. <Link to="/postausgang?status=blockiert" className="text-champagne-300">Postausgang →</Link></p>}
    </section>
  );
}

function Pruefung({ fehler, warnungen }: { fehler: string[]; warnungen: string[] }) {
  if (!fehler.length && !warnungen.length) return <p className="inline-flex items-center gap-2 text-sm text-st-installation"><BadgeCheck className="size-4" />Prüfung ohne Befund.</p>;
  return (
    <ul className="grid gap-1.5 text-sm">
      {fehler.map((f) => <li key={f} className="flex gap-2 text-st-kritisch"><CircleAlert className="mt-0.5 size-4 shrink-0" />{f}</li>)}
      {warnungen.map((w) => <li key={w} className="flex gap-2 text-[#f3c26b]"><TriangleAlert className="mt-0.5 size-4 shrink-0" />{w}</li>)}
    </ul>
  );
}
