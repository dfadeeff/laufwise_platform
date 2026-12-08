import { useEffect, useState } from "react";
import { AlarmClockOff, Check, ChevronDown, Lock, MessageSquareText, Search, X } from "lucide-react";
import { ApiFehler, hole, sende, type Fall, type NachrichtText, type ObjektSeite } from "../lib/api";
import { datum, uhr } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";
import KiVorschlag from "./KiVorschlag";

export function Wartezeit({ f }: { f: Pick<Fall, "wartet_stunden" | "ueberfaellig"> }) {
  const t = f.wartet_stunden >= 48 ? `${Math.floor(f.wartet_stunden / 24)} Tage` : `${f.wartet_stunden} h`;
  return f.ueberfaellig
    ? <span className="tabular whitespace-nowrap rounded-full bg-st-kritisch/15 px-2 py-0.5 text-[11px] text-[#ff9d9d]">Überfällig · {t}</span>
    : <span className="tabular whitespace-nowrap text-[11px] text-text-3">seit {t}</span>;
}

/** One Klärfall: what it is about, the owner's reply, and what the office can do right here.
 * Booking, cancelling and everything else about the object opens the object panel. */
export default function FallKarte({ f, geaendert, auswahl, imObjekt = false }: {
  f: Fall; geaendert: () => void; auswahl?: { an: boolean; umschalten: () => void };
  /** Inside the object panel: the object is already open, its actions sit right below. */
  imObjekt?: boolean;
}) {
  const [modus, setModus] = useState<null | "erledigen" | "zurueck" | "zuordnen">(null);
  const [text, setText] = useState<NachrichtText | null>(null);
  const [zitat, setZitat] = useState(false);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [sendet, setSendet] = useState(false);
  const oeffne = useOeffneObjekt();

  async function tun(pfad: string, body: unknown) {
    setSendet(true); setMeldung(null);
    try { await sende("POST", pfad, body); setModus(null); geaendert(); }
    catch (e) { setMeldung(e instanceof ApiFehler ? e.message : "Das hat nicht geklappt."); if (e instanceof ApiFehler && e.code === "veraltet") geaendert(); }
    finally { setSendet(false); }
  }
  async function ganzeAntwort() {
    if (text) { setText(null); return; }
    try { setText(await hole<NachrichtText>(`nachrichten/${f.nachricht_id}/text`)); }
    catch { setText({ verfuegbar: false, text: null, zitat: null, hinweis: "Der Text konnte nicht geladen werden. Bitte im Postfach lesen." }); }
  }
  const knopf = (m: typeof modus, label: string) => (
    <button onClick={() => { setModus(modus === m ? null : m); setMeldung(null); }} aria-expanded={modus === m}
      className={`rounded-full border px-3.5 py-2 text-[13px] ${modus === m ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:text-text"}`}>{label}</button>
  );

  return (
    <article className="glass rise min-w-0 p-4 sm:p-5">
      <div className="flex items-start gap-3">
        {auswahl && <input type="checkbox" checked={auswahl.an} onChange={auswahl.umschalten} aria-label={`${f.adresse ?? "Klärfall"} auswählen`} className="mt-1.5 size-4 shrink-0 accent-[#e6c88f]" />}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
            {f.objekt_id
              ? <button onClick={() => oeffne(f.objekt_id!)} className="min-w-0 truncate text-left font-medium hover:text-champagne-200">{f.adresse}</button>
              : <span className="font-medium">Ohne Objekt</span>}
            <Wartezeit f={f} />
          </div>
          <div className="mt-0.5 text-sm text-text-2">{f.grund_text}{f.we ? <span className="text-text-3"> · {f.we} WE</span> : null}</div>
          {f.text && f.text !== f.grund_text && <div className="mt-0.5 text-xs text-text-3">{f.text}</div>}
          {!!f.wiederholt && <div className="mt-0.5 text-xs text-text-3">{f.wiederholt === 1 ? "1 gleicher Fall" : `${f.wiederholt} gleiche Fälle`} hier zusammengefasst</div>}
          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-text-3">
            {f.kontakt && <span>{f.kontakt}</span>}
            {f.lage_text && <span>· {f.lage_text}</span>}
            {f.sperre && <span className="inline-flex items-center gap-1 rounded-full bg-st-klaerung/15 px-2 py-0.5 text-[#f3c26b]"><Lock className="size-3" />Gesperrt</span>}
            {f.zurueck_bis && new Date(f.zurueck_bis) > new Date() && <span className="inline-flex items-center gap-1"><AlarmClockOff className="size-3" />zurück am {datum(f.zurueck_bis)}</span>}
          </div>
        </div>
      </div>

      {f.antwort_auszug && (
        <div className="mt-3 rounded-xl border border-line bg-white/[0.02] p-3">
          <div className="mb-1 flex items-center gap-1.5 text-[11px] text-text-3"><MessageSquareText className="size-3.5" />Antwort des Kunden</div>
          {!text && <p className="line-clamp-3 text-sm italic text-text-2">„{f.antwort_auszug}“</p>}
          {text && (text.verfuegbar
            ? <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words font-sans text-sm leading-relaxed text-text">{text.text}</pre>
            : <p className="text-sm text-text-2">{text.hinweis}</p>)}
          {text?.zitat && (
            <div className="mt-2">
              <button onClick={() => setZitat(!zitat)} className="inline-flex items-center gap-1 text-xs text-text-3"><ChevronDown className={`size-3.5 transition ${zitat ? "rotate-180" : ""}`} />Ursprüngliche Nachricht</button>
              {zitat && <pre className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap break-words font-sans text-xs text-text-3">{text.zitat}</pre>}
            </div>
          )}
          {f.nachricht_id && <button onClick={ganzeAntwort} className="mt-2 text-xs text-champagne-200">{text ? "Weniger" : "Ganze Antwort lesen"}</button>}
        </div>
      )}

      {f.nachricht_id && f.antwort_auszug && <KiVorschlag fallId={f.id} objektId={f.objekt_id} geaendert={geaendert} />}

      <div className="mt-3 flex flex-wrap gap-2">
        {f.objekt_id && !imObjekt && <button onClick={() => oeffne(f.objekt_id!)} className="rounded-full bg-champagne-300 px-4 py-2 text-[13px] font-medium text-ink-950">Objekt öffnen · Termin</button>}
        {f.grund === "sammelantwort_zuordnen" && knopf("zuordnen", "Objekte zuordnen")}
        {f.grund === "kalender_abweichung" && (
          <button disabled={sendet} onClick={() => tun(`klaerfaelle/${f.id}/kalender_zuruecksetzen`, { version: f.version })}
            title="Unsere Zeit gilt: der Termin wird in Outlook wieder so eingetragen, wie er gebucht ist. Zum Übernehmen der Outlook-Zeit im Objekt umbuchen."
            className="rounded-full border border-champagne-400/50 px-4 py-2 text-[13px] text-champagne-100 disabled:opacity-50">In Outlook zurücksetzen</button>
        )}
        {knopf("erledigen", "Erledigt")}
        {knopf("zurueck", "Zurückstellen")}
      </div>

      {meldung && <p role="status" className="mt-3 text-sm text-[#ff9d9d]">{meldung}</p>}
      {modus === "erledigen" && <Erledigen sendet={sendet} absenden={(g) => tun("klaerfaelle/erledigen", { versionen: { [f.id]: f.version }, grund: g })} />}
      {modus === "zurueck" && (
        <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <span className="text-text-2">Wieder auf der Liste in</span>
          {[1, 3, 7].map((t) => <button key={t} disabled={sendet} onClick={() => tun(`klaerfaelle/${f.id}/zurueckstellen`, { version: f.version, tage: t })}
            className="rounded-full border border-line px-3.5 py-1.5 text-[13px] text-text-2 hover:text-text disabled:opacity-50">{t} {t === 1 ? "Tag" : "Tagen"}</button>)}
        </div>
      )}
      {modus === "zuordnen" && <Zuordnen f={f} sendet={sendet} absenden={(ids) => tun(`klaerfaelle/${f.id}/zuordnen`, { version: f.version, objekt_ids: ids })} />}
    </article>
  );
}

export function Erledigen({ sendet, absenden, anzahl = 1 }: { sendet: boolean; absenden: (grund: string) => void; anzahl?: number }) {
  const [g, setG] = useState("");
  return (
    <div className="mt-3 flex flex-col gap-2 sm:flex-row">
      <input value={g} onChange={(e) => setG(e.target.value)} maxLength={500} placeholder="Abschlussgrund, z. B. „telefonisch geklärt“"
        className="min-w-0 flex-1 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm" />
      <button disabled={sendet || !g.trim()} onClick={() => absenden(g.trim())}
        className="inline-flex items-center justify-center gap-1.5 rounded-full bg-champagne-300 px-5 py-2.5 text-sm font-medium text-ink-950 disabled:opacity-50">
        <Check className="size-4" />{anzahl > 1 ? `${anzahl} Fälle erledigen` : "Erledigen"}
      </button>
    </div>
  );
}

/** Which objects a Sammelmail reply is about. Cockpit listed them for only 1 of 99 cases, so the office can search, too. */
function Zuordnen({ f, sendet, absenden }: { f: Fall; sendet: boolean; absenden: (ids: string[]) => void }) {
  const vorgabe = f.sammel_objekte.map((o) => ({ id: o.id, adresse: o.adresse ?? o.id }));
  const [gewaehlt, setGewaehlt] = useState<{ id: string; adresse: string }[]>(vorgabe);
  const [q, setQ] = useState("");
  const [treffer, setTreffer] = useState<{ id: string; adresse: string }[]>([]);
  useEffect(() => {
    if (q.trim().length < 2) { setTreffer([]); return; }
    const t = setTimeout(() => hole<ObjektSeite>(`objekte?limit=6&q=${encodeURIComponent(q.trim())}`)
      .then((r) => setTreffer(r.items.map((o) => ({ id: o.id, adresse: `${o.strasse}, ${o.plz} ${o.ort}` }))), () => setTreffer([])), 200);
    return () => clearTimeout(t);
  }, [q]);
  const an = (o: { id: string; adresse: string }) => setGewaehlt((g) => g.some((x) => x.id === o.id) ? g : [...g, o]);
  return (
    <div className="mt-3 grid gap-2 rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-3">
      <p className="text-sm">Für welche Objekte gilt die Antwort? Jedes bekommt einen eigenen Fall „Antwort lesen“; seine Erinnerungen stoppen.</p>
      <div className="flex flex-wrap gap-2">
        {gewaehlt.map((o) => (
          <span key={o.id} className="inline-flex items-center gap-1 rounded-full border border-line px-2.5 py-1 text-xs">
            {o.adresse}<button onClick={() => setGewaehlt((g) => g.filter((x) => x.id !== o.id))} aria-label={`${o.adresse} entfernen`}><X className="size-3" /></button>
          </span>
        ))}
        {gewaehlt.length === 0 && <span className="text-xs text-text-3">Noch kein Objekt gewählt.</span>}
      </div>
      <div className="relative">
        <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text-3" />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Weiteres Objekt suchen" className="w-full rounded-xl border border-line bg-ink-900 py-2 pl-9 pr-3 text-base sm:text-sm" />
      </div>
      {treffer.length > 0 && (
        <ul className="grid gap-1">
          {treffer.map((o) => <li key={o.id}><button onClick={() => { an(o); setQ(""); }} className="w-full truncate rounded-lg px-2 py-1.5 text-left text-sm text-text-2 hover:bg-white/[0.04]">{o.adresse}</button></li>)}
        </ul>
      )}
      <button disabled={sendet || gewaehlt.length === 0} onClick={() => absenden(gewaehlt.map((o) => o.id))}
        className="justify-self-start rounded-full bg-champagne-300 px-5 py-2 text-sm font-medium text-ink-950 disabled:opacity-50">Antwort zuordnen</button>
    </div>
  );
}

export const zeit = (iso: string) => `${datum(iso)} ${uhr(iso)}`;
