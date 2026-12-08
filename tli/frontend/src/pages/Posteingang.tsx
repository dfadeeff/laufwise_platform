import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertTriangle, ChevronDown, Search } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, hole, sende, useDaten, type EingangSeite, type EingangZeile, type NachrichtText, type ObjektSeite } from "../lib/api";
import { anz, datum, n, uhr } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";

const SEITE = 50;
const FILTER: [string, string][] = [["", "Alles"], ["unzugeordnet", "Unzugeordnet"], ["reply", "Antwort"], ["calendar_reply", "Kalender"],
  ["auto_reply", "Automatische Antwort"], ["bounce", "Unzustellbar"], ["intern", "Intern"], ["quarantaene", "Quarantäne"], ["kein_objekt", "Kein Objekt"]];
const FARBE: Record<string, string> = {
  reply: "var(--color-st-installation)", calendar_reply: "var(--color-st-installation)", bounce: "var(--color-st-klaerung)",
  quarantaene: "var(--color-st-kritisch)", auto_reply: "var(--color-st-neutral)", intern: "var(--color-st-neutral)",
};

/** Everything that came into termin@, with how it was matched. Unmatched mail is assigned here by hand. */
export default function Posteingang() {
  const [params, setParams] = useSearchParams();
  const filter = params.get("filter") ?? "";
  const [eingabe, setEingabe] = useState(params.get("q") ?? "");
  const [limit, setLimit] = useState(SEITE);
  const [neu, setNeu] = useState(0);
  const setze = (k: string, v: string | null) => {
    setParams((p) => { const x = new URLSearchParams(p); if (v) x.set(k, v); else x.delete(k); return x; }, { replace: true });
    setLimit(SEITE);
  };
  useEffect(() => { const t = setTimeout(() => setze("q", eingabe.trim() || null), 250); return () => clearTimeout(t); }, [eingabe]); // eslint-disable-line react-hooks/exhaustive-deps
  const abfrage = new URLSearchParams({ limit: String(limit) });
  if (filter) abfrage.set("filter", filter);
  if (params.get("q")) abfrage.set("q", params.get("q")!);
  const { daten, fehler } = useDaten<EingangSeite>(`posteingang?${abfrage}`, neu);
  const z = daten?.zaehler;

  return (
    <>
      <Seitenkopf eyebrow="termin@tli-technik.de" titel="Posteingang"
        unter={z ? `${anz(z.alle, "Nachricht", "Nachrichten")}. Zuordnung über Antwort-Kopfzeilen, Buchungslink oder Kalendereintrag – was nicht passt, ordnen Sie hier zu.` : undefined} />
      {z && z.unzugeordnet + z.quarantaene > 0 && (
        <div className="mb-5 flex items-start gap-3 rounded-xl border border-st-klaerung/30 bg-st-klaerung/[0.06] p-3.5 text-sm">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-[#f3c26b]" />
          <span>{z.unzugeordnet > 0 && `${anz(z.unzugeordnet, "Nachricht", "Nachrichten")} ohne Objekt. `}{z.quarantaene > 0 && `${z.quarantaene} in Quarantäne. `}Diese Post hat die Automatik nicht verarbeiten können.</span>
        </div>
      )}
      <div className="relative mb-4 max-w-xl">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-text-3" />
        <input value={eingabe} onChange={(e) => setEingabe(e.target.value)} placeholder="Betreff, Absender, Text oder Straße"
          className="w-full rounded-xl border border-line bg-ink-900 py-2.5 pl-10 pr-3 text-base outline-none focus:border-champagne-400/50 sm:text-sm" />
      </div>
      <div className="-mx-1 mb-6 flex gap-2 overflow-x-auto px-1 pb-1" role="group" aria-label="Nach Art filtern">
        {FILTER.map(([k, v]) => {
          const zahl = k ? z?.[k] : z?.alle;
          if (k && !zahl && k !== filter) return null;
          return (
            <button key={k} onClick={() => setze("filter", k || null)} aria-pressed={filter === k}
              className={`shrink-0 rounded-full border px-3 py-1.5 text-xs ${filter === k ? "border-white/25 bg-white/[0.06] text-text" : "border-line text-text-2"}`}>
              {v} {zahl != null && <span className="tabular text-text-3">{zahl}</span>}
            </button>
          );
        })}
      </div>
      {fehler && <Fehler text={fehler} />}
      {!daten && !fehler && <Laden />}
      {daten && daten.items.length === 0 && <div className="glass p-8 text-center text-sm text-text-2">Mit dieser Auswahl ist nichts eingegangen.</div>}
      <ul className="grid gap-2">
        {daten?.items.map((m) => <Zeile key={`${m.id}-${m.version}`} m={m} geaendert={() => setNeu((x) => x + 1)} />)}
      </ul>
      {daten && daten.items.length < daten.gesamt && (
        <button onClick={() => setLimit((l) => l + SEITE)} className="mt-5 w-full rounded-full border border-line py-3 text-sm text-text-2 hover:text-text">
          Weitere laden ({n(daten.gesamt - daten.items.length)} übrig)
        </button>
      )}
    </>
  );
}

function Zeile({ m, geaendert }: { m: EingangZeile; geaendert: () => void }) {
  const oeffne = useOeffneObjekt();
  const [text, setText] = useState<NachrichtText | null>(null);
  const [zuordnen, setZuordnen] = useState(false);
  async function zeigeText() {
    if (text) { setText(null); return; }
    try { setText(await hole<NachrichtText>(`nachrichten/${m.id}/text`)); }
    catch { setText({ verfuegbar: false, text: null, zitat: null, hinweis: "Der Text konnte nicht geladen werden." }); }
  }
  const offen = !m.objekt_id && !m.sichtung;
  return (
    <li className={`glass p-4 ${offen ? "border-st-angefragt/30" : ""}`}>
      <div className="grid gap-2 sm:grid-cols-[9rem_minmax(0,1fr)_minmax(0,16rem)] sm:items-start sm:gap-4">
        <div className="text-xs text-text-3">
          <div className="tabular">{datum(m.empfangen_am)}, {uhr(m.empfangen_am)}</div>
          <span className="mt-1 inline-flex items-center gap-1.5 rounded-full border border-line px-2 py-0.5 text-[11px] text-text-2">
            <span className="size-1.5 rounded-full" style={{ background: FARBE[m.klassifikation] ?? "var(--color-st-neutral)" }} />{m.klassifikation_text}
          </span>
        </div>
        <div className="min-w-0">
          <div className="truncate text-sm font-medium">{m.betreff || "(ohne Betreff)"}</div>
          <div className="truncate text-xs text-text-2">{m.absender}</div>
          {m.quarantaene_grund && <div className="text-xs text-[#ff9d9d]">Grund: {m.quarantaene_grund}</div>}
          {m.hat_text
            ? <button onClick={zeigeText} aria-expanded={!!text} className="mt-1 inline-flex items-center gap-1 text-xs text-text-3 hover:text-text-2">
                <ChevronDown className={`size-3.5 transition ${text ? "rotate-180" : ""}`} />Text
              </button>
            : <div className="mt-1 text-[11px] text-text-3">Text nicht im Cockpit-Archiv – im Postfach lesen</div>}
        </div>
        <div className="min-w-0 text-sm">
          {m.objekt_id ? (
            <>
              <button onClick={() => oeffne(m.objekt_id!)} className="block max-w-full truncate text-left hover:text-champagne-200">{m.adresse}</button>
              <div className="text-[11px] text-text-3">{m.zuordnung_text}</div>
            </>
          ) : m.sichtung === "kein_objekt" ? <span className="text-xs text-text-3">Gehört zu keinem Objekt</span> : (
            <>
              <div className="text-xs text-st-angefragt">Keinem Objekt zugeordnet</div>
              <button onClick={() => setZuordnen(!zuordnen)} aria-expanded={zuordnen} className="mt-1 rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text">Zuordnen …</button>
            </>
          )}
        </div>
      </div>
      {text && (
        <div className="mt-3 rounded-xl border border-line bg-white/[0.02] p-3">
          {text.verfuegbar ? <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words font-sans text-sm leading-relaxed">{text.text}</pre>
            : <p className="text-sm text-text-2">{text.hinweis}</p>}
        </div>
      )}
      {zuordnen && offen && <Zuordnen m={m} fertig={() => { setZuordnen(false); geaendert(); }} />}
    </li>
  );
}

function Zuordnen({ m, fertig }: { m: EingangZeile; fertig: () => void }) {
  // a likely address from the subject ("Begehung 47804 Krefeld, Forstwaldstr. 162") as the first search
  const vorschlag = (m.betreff ?? "").match(/([A-ZÄÖÜ][\wäöüß.-]+(?:str\.|straße|weg|platz|allee|ring)\s*\d+[a-z]?)/i)?.[1] ?? "";
  const [q, setQ] = useState(vorschlag);
  const [treffer, setTreffer] = useState<{ id: string; adresse: string }[]>([]);
  const [wahl, setWahl] = useState<{ id: string; adresse: string } | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  useEffect(() => {
    if (q.trim().length < 2) { setTreffer([]); return; }
    const t = setTimeout(() => hole<ObjektSeite>(`objekte?limit=6&q=${encodeURIComponent(q.trim())}`)
      .then((r) => setTreffer(r.items.map((o) => ({ id: o.id, adresse: `${o.strasse}, ${o.plz} ${o.ort}` }))), () => setTreffer([])), 200);
    return () => clearTimeout(t);
  }, [q]);
  async function senden(aktion: "zuordnen" | "kein_objekt") {
    setFehler(null);
    try { await sende("POST", `posteingang/${m.id}/sichtung`, { version: m.version, aktion, objekt_id: wahl?.id }); fertig(); }
    catch (e) { setFehler(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."); }
  }
  return (
    <div className="mt-3 grid gap-2 rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-3">
      {!wahl ? (
        <>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text-3" />
            <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Objekt suchen: Straße, Name, Mail oder Telefon"
              className="w-full rounded-xl border border-line bg-ink-900 py-2 pl-9 pr-3 text-base sm:text-sm" />
          </div>
          <ul className="grid gap-1">
            {treffer.map((o) => <li key={o.id}><button onClick={() => setWahl(o)} className="w-full truncate rounded-lg px-2 py-1.5 text-left text-sm text-text-2 hover:bg-white/[0.04]">{o.adresse}</button></li>)}
          </ul>
          <button onClick={() => senden("kein_objekt")} className="justify-self-start text-xs text-text-3 hover:text-text-2">Gehört zu keinem Objekt</button>
        </>
      ) : (
        <>
          <div className="text-sm font-medium">{wahl.adresse}</div>
          <p className="text-xs text-text-2">{m.klassifikation === "auto_reply" ? "Die Abwesenheitsnotiz erscheint am Objekt." : m.klassifikation === "bounce" ? "Das Objekt gilt dann als per Mail nicht erreichbar und kommt auf die Anrufliste." : "Die Zuordnung öffnet einen Klärfall „Antwort lesen“ und stoppt die Erinnerungen."}</p>
          <div className="flex gap-2">
            <button onClick={() => senden("zuordnen")} className="rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950">Zuordnen</button>
            <button onClick={() => setWahl(null)} className="rounded-full border border-line px-4 py-2 text-sm text-text-2">Andere wählen</button>
          </div>
        </>
      )}
      {fehler && <p className="text-xs text-[#ff9d9d]">{fehler}</p>}
    </div>
  );
}
