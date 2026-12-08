import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CalendarClock, Search, ShieldOff, UserX } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten, type ProjektKarte } from "../lib/api";
import { datum, n, uhr, anz } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";
import { useIstAdmin } from "../lib/rolle";

type Gruppe = { projekt_id: string; projekt: string; sperre: string; sperre_text: string; quelle: string | null; quelle_text: string | null; objekte: number };
type GesperrtesObjekt = { id: string; adresse: string; we: number; projekt: string; blatt: string | null; sperre: string; sperre_text: string; grund: string | null; quelle: string | null; kontakt: string | null };
type Uebersicht = { gesamt_gesperrt: number; zaehler: Record<string, number>; gruppen: Gruppe[]; objekte: GesperrtesObjekt[]; objekte_gesamt: number };
type Pause = { buchung_id: string; objekt_id: string; adresse: string; beginnt: string; status: string; sperre_text: string; grund: string | null };
type Pausiert = { vorschlaege: Pause[]; termine: Pause[]; stand: string };
type AufhebenFolgen = { objekte: number; adresse: string | null; vorschlaege: number; termine: number; aus_liste: number; von_hand: number; sperrliste: number;
  vorschlaege_ungueltig: number; ungueltig_gruende: Record<string, number>; stand: string };
type Zurueckholbar = { vorschlaege: { buchung_id: string; objekt_id: string; adresse: string; beginnt: string }[]; bleiben: Record<string, number>; stand: string };
type Eintrag = { id: string; eintrag: string; art: string; notiz: string | null; angelegt_am: string; angelegt_von: string; treffer: number; durch_liste_gesperrt: number };
type ListeFolgen = { eintrag: string; art: string; treffer: number; neu_gesperrt: number; schon_gesperrt: number; vorschlaege: number; termine: number; beispiele: string[]; stand: string };
type EntfernenFolgen = { eintrag: string; frei: number; vorschlaege: number; termine: number; stand: string };

const SEITE = 100;
const ART = { name: "Name / Firma", email: "Mail-Adresse", domain: "Ganze Domain" } as Record<string, string>;
const feld = "min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";
const primaer = "rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-50";
const zweit = "rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text";
const klein = "shrink-0 rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text disabled:opacity-50";
const fehlerText = (e: unknown) => e instanceof ApiFehler ? (Object.values(e.felder)[0] ?? e.message) : "Das hat nicht geklappt.";
const objekteText = (x: number) => x === 1 ? "1 Objekt" : `${anz(x, "Objekt", "Objekte")}`;

/** Who gets no mail and why; lifting locks with their consequences shown first; paused proposals; the contact block list. */
export default function Sperren() {
  const [params, setParams] = useSearchParams();
  const projekt = params.get("projekt") ?? "";
  const sperre = params.get("sperre") ?? "";
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(SEITE);
  const [neu, setNeu] = useState(0);
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  const setze = (k: string, v: string) => {
    setParams((p) => { const x = new URLSearchParams(p); if (v) x.set(k, v); else x.delete(k); return x; }, { replace: true });
    setLimit(SEITE);
  };
  const pfad = `sperren?${new URLSearchParams({ limit: String(limit), ...(projekt ? { projekt_id: projekt } : {}), ...(sperre ? { sperre } : {}), ...(q.trim() ? { q: q.trim() } : {}) })}`;
  const { daten, fehler } = useDaten<Uebersicht>(pfad, neu);
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");
  const geaendert = (text: string, gut = true) => { setMeldung({ text, gut }); setNeu((x) => x + 1); };

  return (
    <>
      <Seitenkopf eyebrow="Daten" titel="Sperren & Pausen"
        unter="Wer keine Mail bekommt und warum. Gesperrte Objekte lässt der Terminplan aus; ihre offenen Vorschläge pausieren, der Link sagt „zurzeit nicht buchbar“." />
      {meldung && <div role="status" className={`mb-5 rounded-xl border px-4 py-3 text-sm ${meldung.gut ? "border-st-installation/30 bg-st-installation/[0.07]" : "border-st-kritisch/30 bg-st-kritisch/[0.07]"}`}>{meldung.text}</div>}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <PausierteVorschlaege projekt={projekt} neu={neu} geaendert={geaendert} />
        <StornierteVorschlaege projekt={projekt} neu={neu} geaendert={geaendert} />
        <Sperrliste neu={neu} geaendert={geaendert} />
      </div>

      <section className="mt-8">
        <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-lg font-semibold tracking-tight">Gesperrte Objekte</h2>
          {daten && <span className="text-sm text-text-2">{daten.gesamt_gesperrt === 1 ? "1 Objekt bekommt keine Mail" : `${anz(daten.gesamt_gesperrt, "Objekt", "Objekte")} bekommen keine Mail`}</span>}
        </div>
        <div className="mb-4 flex flex-col gap-3 sm:flex-row">
          <select value={projekt} onChange={(e) => setze("projekt", e.target.value)} className={`${feld} sm:w-72`} aria-label="Projekt">
            <option value="">Alle Projekte</option>
            {projekte?.filter((p) => !p.haupt_id).map((h) => (
              <optgroup key={h.id} label={h.name}>
                <option value={h.id}>{h.name} (alle)</option>
                {projekte.filter((p) => p.haupt_id === h.id).map((p) => <option key={p.id} value={p.id}>{p.name.replaceAll("_", " ")}</option>)}
              </optgroup>
            ))}
          </select>
          <div className="relative sm:ml-auto sm:w-80">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-text-3" />
            <input value={q} onChange={(e) => { setQ(e.target.value); setLimit(SEITE); }} placeholder="Adresse, Kontakt, Grund, OXG-ID"
              className={`${feld} w-full pl-10`} />
          </div>
        </div>
        {daten && Object.keys(daten.zaehler).length > 1 && (
          <div className="-mx-1 mb-5 flex gap-2 overflow-x-auto px-1 pb-1" role="group" aria-label="Nach Sperrgrund filtern">
            <button onClick={() => setze("sperre", "")} aria-pressed={!sperre} className={`shrink-0 rounded-full border px-3 py-1.5 text-xs ${!sperre ? "border-white/25 bg-white/[0.06] text-text" : "border-line text-text-2"}`}>Alle</button>
            {Object.entries(daten.zaehler).sort((a, b) => b[1] - a[1]).map(([k, z]) => (
              <button key={k} onClick={() => setze("sperre", k === sperre ? "" : k)} aria-pressed={k === sperre}
                className={`shrink-0 rounded-full border px-3 py-1.5 text-xs ${k === sperre ? "border-white/25 bg-white/[0.06] text-text" : "border-line text-text-2"}`}>
                {daten.gruppen.find((g) => g.sperre === k)?.sperre_text ?? k} <span className="tabular text-text-3">{n(z)}</span>
              </button>
            ))}
          </div>
        )}
        {fehler && <Fehler text={fehler} />}
        {!daten && !fehler && <Laden />}
        {daten && daten.gesamt_gesperrt === 0 && <div className="glass p-8 text-center text-sm text-text-2"><ShieldOff className="mx-auto mb-2 size-5 text-text-3" />Kein Objekt ist gesperrt.</div>}
        {daten && daten.gesamt_gesperrt > 0 && (
          <>
            <Gruppen gruppen={daten.gruppen.filter((g) => !sperre || g.sperre === sperre)} geaendert={geaendert} />
            <Objektliste daten={daten} geaendert={geaendert} mehr={() => setLimit((l) => l + SEITE)} />
          </>
        )}
      </section>
    </>
  );
}

/** One confirm box for every "lift" action: loads the consequences, shows them, sends them back with their `stand`. */
function Aufheben({ auswahl, fertig }: { auswahl: { objekt_id?: string; projekt_id?: string; sperre?: string; quelle?: string | null }; fertig: (t?: string, gut?: boolean) => void }) {
  const [f, setF] = useState<AufhebenFolgen | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [sendet, setSendet] = useState(false);
  const schluessel = JSON.stringify(auswahl);
  useEffect(() => {
    let aktiv = true;
    sende<AufhebenFolgen>("POST", "sperren/aufheben/folgen", JSON.parse(schluessel)).then((x) => aktiv && setF(x), (e) => aktiv && setFehler(fehlerText(e)));
    return () => { aktiv = false; };
  }, [schluessel]);
  async function los() {
    setSendet(true);
    try {
      const r = await sende<{ aufgehoben: number }>("POST", "sperren/aufheben", { ...auswahl, stand: f!.stand });
      fertig(`${objekteText(r.aufgehoben)} ${r.aufgehoben === 1 ? "bekommt" : "bekommen"} wieder Mails; der nächste Terminplan nimmt ${r.aufgehoben === 1 ? "es" : "sie"} auf.`);
    } catch (e) { fertig(fehlerText(e), false); } finally { setSendet(false); }
  }
  return (
    <div className="mt-3 grid gap-2 rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-4 text-sm">
      {fehler && <p className="text-[#ff9d9d]">{fehler}</p>}
      {!f && !fehler && <p className="text-text-3">Die Folgen werden gezählt …</p>}
      {f && (
        <>
          <p className="font-medium">{f.adresse ? `${f.adresse} bekommt danach Mails wie jedes andere Objekt.` : `${objekteText(f.objekte)} ${f.objekte === 1 ? "bekommt" : "bekommen"} danach Mails.`}</p>
          {f.sperrliste > 0 && <p className="text-[#f3c26b]">Darunter {objekteText(f.sperrliste)} von der Kontakt-Sperrliste – die nehmen Sie oben von der Liste, nicht hier.</p>}
          {f.aus_liste > 0 && <p className="text-text-2">Die Sperre kam aus der Objektliste des Netzbetreibers. Ein späterer Import ändert bestehende Objekte nicht: die Sperre bleibt aufgehoben, bis jemand sie wieder setzt.</p>}
          {f.von_hand > 0 && <p className="text-text-2">Jemand aus dem Büro hatte {f.von_hand === 1 ? "es" : `${n(f.von_hand)} davon`} von Hand gestoppt.</p>}
          <p className="text-text-2">{f.vorschlaege ? `${n(f.vorschlaege)} pausierte Vorschläge gelten wieder: Die Eigentümer können über ihren Link zusagen. Es geht sofort keine Mail hinaus.` : "Es gibt keinen pausierten Vorschlag."}
            {f.termine ? ` ${n(f.termine)} bestätigte Termine bleiben.` : ""}</p>
          {f.vorschlaege_ungueltig > 0 && <p className="text-[#f3c26b]">{n(f.vorschlaege_ungueltig)} {f.vorschlaege_ungueltig === 1 ? "Vorschlag kann" : "Vorschläge können"} nicht wieder gelten ({Object.entries(f.ungueltig_gruende).map(([g, k]) => `${g}: ${n(k)}`).join("; ")}). {f.vorschlaege_ungueltig === 1 ? "Er wird" : "Sie werden"} storniert, der Link gilt nicht mehr, und ein Klärfall bittet, einen neuen Termin zu vereinbaren. Es geht keine Mail hinaus.</p>}
        </>
      )}
      <div className="flex gap-2">
        {f && !f.sperrliste && <button disabled={sendet} onClick={los} className={primaer}>{f.objekte === 1 ? "Sperre aufheben" : "Alle aufheben"}</button>}
        <button onClick={() => fertig()} className={zweit}>Abbrechen</button>
      </div>
    </div>
  );
}

function Gruppen({ gruppen, geaendert }: { gruppen: Gruppe[]; geaendert: (t: string, gut?: boolean) => void }) {
  const admin = useIstAdmin();
  const [offen, setOffen] = useState<string | null>(null);
  const key = (g: Gruppe) => `${g.projekt_id}|${g.sperre}|${g.quelle}`;
  return (
    <div className="glass mb-6 overflow-hidden">
      <h3 className="border-b border-line px-5 py-3 text-[11px] uppercase tracking-[0.14em] text-text-3">Nach Projekt und Grund</h3>
      <ul className="divide-y divide-line">
        {gruppen.map((g) => (
          <li key={key(g)} className="px-5 py-3">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium">{g.projekt.replaceAll("_", " ")}</div>
                <div className="text-xs text-text-2">{g.sperre_text}{g.quelle_text ? <span className="text-text-3"> · {g.quelle_text}</span> : null}</div>
              </div>
              <span className="tabular text-sm">{n(g.objekte)}</span>
              {admin && g.quelle !== "sperrliste" && (
                <button onClick={() => setOffen(offen === key(g) ? null : key(g))} aria-expanded={offen === key(g)} className={klein}>Alle aufheben …</button>
              )}
            </div>
            {offen === key(g) && <Aufheben auswahl={{ projekt_id: g.projekt_id, sperre: g.sperre, quelle: g.quelle }}
              fertig={(t, gut) => { setOffen(null); if (t) geaendert(t, gut); }} />}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Objektliste({ daten, geaendert, mehr }: { daten: Uebersicht; geaendert: (t: string, gut?: boolean) => void; mehr: () => void }) {
  const admin = useIstAdmin();
  const [offen, setOffen] = useState<string | null>(null);
  const oeffne = useOeffneObjekt();
  return (
    <>
      <div className="mb-2 text-xs text-text-3">{objekteText(daten.objekte_gesamt)}{daten.objekte_gesamt !== daten.gesamt_gesperrt ? " passen zum Filter" : ""}</div>
      {daten.objekte.length === 0 && <div className="glass p-6 text-center text-sm text-text-2">Kein gesperrtes Objekt passt zur Suche.</div>}
      <ul className="grid grid-cols-[minmax(0,1fr)] gap-2">
        {daten.objekte.map((o) => (
          <li key={o.id} className="glass min-w-0 px-4 py-3">
            <div className="flex flex-wrap items-start gap-x-4 gap-y-2">
              <div className="min-w-0 flex-1">
                <button onClick={() => oeffne(o.id)} className="block max-w-full truncate text-left text-sm font-medium hover:text-champagne-200">{o.adresse}</button>
                <div className="truncate text-xs text-text-3">{o.projekt.replaceAll("_", " ")}{o.blatt ? ` · ${o.blatt}` : ""}{o.kontakt ? ` · ${o.kontakt}` : ""}</div>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
                  <span className="rounded-full bg-[#f3c26b]/10 px-2 py-0.5 text-[#f3c26b]">{o.sperre_text}</span>
                  {o.grund && <span className="min-w-0 break-words text-text-2">{o.grund}</span>}
                </div>
              </div>
              {admin && o.quelle !== "sperrliste" && <button onClick={() => setOffen(offen === o.id ? null : o.id)} aria-expanded={offen === o.id} className={klein}>Sperre aufheben …</button>}
            </div>
            {offen === o.id && <Aufheben auswahl={{ objekt_id: o.id }} fertig={(t, gut) => { setOffen(null); if (t) geaendert(t, gut); }} />}
          </li>
        ))}
      </ul>
      {daten.objekte.length < daten.objekte_gesamt && (
        <button onClick={mehr} className="mt-4 w-full rounded-full border border-line py-3 text-sm text-text-2 hover:text-text">
          Weitere {n(Math.min(SEITE, daten.objekte_gesamt - daten.objekte.length))} von {n(daten.objekte_gesamt - daten.objekte.length)} laden
        </button>
      )}
    </>
  );
}

function PausierteVorschlaege({ projekt, neu, geaendert }: { projekt: string; neu: number; geaendert: (t: string, gut?: boolean) => void }) {
  const { daten: p } = useDaten<Pausiert>(`sperren/pausiert${projekt ? `?projekt_id=${projekt}` : ""}`, neu);
  const [frage, setFrage] = useState(false);
  const [sendet, setSendet] = useState(false);
  const oeffne = useOeffneObjekt();
  async function freigeben(body: object) {
    setSendet(true);
    try {
      const r = await sende<{ freigegeben: number }>("POST", "sperren/pausiert/freigeben", body);
      geaendert(r.freigegeben === 1 ? "Der Termin ist wieder frei." : `Die Termine von ${n(r.freigegeben)} Vorschlägen sind wieder frei.`); setFrage(false);
    } catch (e) { geaendert(fehlerText(e), false); } finally { setSendet(false); }
  }
  return (
    <section className="glass min-w-0 p-5">
      <h2 className="mb-1 flex items-center gap-2 font-semibold"><CalendarClock className="size-4 text-champagne-300" />Pausierte Vorschläge</h2>
      {!p && <Laden />}
      {p && p.vorschlaege.length === 0 && p.termine.length === 0 && <p className="text-sm text-text-2">Kein Vorschlag pausiert, kein Termin an einem gesperrten Objekt.</p>}
      {p && p.vorschlaege.length > 0 && (
        <>
          <p className="mb-3 text-sm text-text-2">{p.vorschlaege.length === 1 ? "1 offener Vorschlag pausiert" : `${n(p.vorschlaege.length)} offene Vorschläge pausieren`}: Der Termin bleibt für den Eigentümer reserviert, der Link sagt „zurzeit nicht buchbar“. Von selbst läuft nichts ab – Sie entscheiden, ob der Termin wieder frei wird.</p>
          <ul className="mb-3 grid gap-2">
            {p.vorschlaege.map((v) => (
              <li key={v.buchung_id} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-line px-3 py-2 text-sm">
                <div className="min-w-0 flex-1">
                  <button onClick={() => oeffne(v.objekt_id)} className="block max-w-full truncate text-left hover:text-champagne-200">{v.adresse}</button>
                  <div className="text-xs text-text-3">{datum(v.beginnt)}, {uhr(v.beginnt)} Uhr · {v.sperre_text}</div>
                </div>
                <button disabled={sendet} onClick={() => freigeben({ buchung_id: v.buchung_id })} className={klein}>Termin freigeben</button>
              </li>
            ))}
          </ul>
          {p.vorschlaege.length > 1 && !frage && <button onClick={() => setFrage(true)} className={zweit}>Alle Termine freigeben …</button>}
          {frage && (
            <div className="grid gap-2 rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-4 text-sm">
              <p>{anz(p.vorschlaege.length, "Vorschlag", "Vorschläge")} werden abgesagt, ihre Termine sind danach frei. Die Links gelten nicht mehr, es geht keine Mail hinaus.</p>
              <div className="flex gap-2">
                <button disabled={sendet} onClick={() => freigeben({ stand: p.stand, projekt_id: projekt || null })} className={primaer}>Termine freigeben</button>
                <button onClick={() => setFrage(false)} className={zweit}>Abbrechen</button>
              </div>
            </div>
          )}
        </>
      )}
      {p && p.termine.length > 0 && (
        <div className="mt-4 rounded-xl border border-[#f3c26b]/30 bg-[#f3c26b]/[0.05] p-3 text-sm">
          <p className="mb-2 font-medium">Bestätigte Termine an gesperrten Objekten – bitte prüfen</p>
          <ul className="grid gap-1">
            {p.termine.map((t) => (
              <li key={t.buchung_id} className="min-w-0">
                <button onClick={() => oeffne(t.objekt_id)} className="max-w-full truncate text-left hover:text-champagne-200">{t.adresse}</button>
                <span className="text-xs text-text-3"> · {datum(t.beginnt)}, {uhr(t.beginnt)} Uhr · {t.sperre_text}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

function Sperrliste({ neu, geaendert }: { neu: number; geaendert: (t: string, gut?: boolean) => void }) {
  const admin = useIstAdmin();
  const { daten: liste } = useDaten<Eintrag[]>("sperrliste", neu);
  const [eintrag, setEintrag] = useState("");
  const [notiz, setNotiz] = useState("");
  const [folgen, setFolgen] = useState<ListeFolgen | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [weg, setWeg] = useState<{ id: string; f: EntfernenFolgen | null } | null>(null);
  const [sendet, setSendet] = useState(false);

  async function pruefen() {
    setFehler(null); setFolgen(null);
    try { setFolgen(await sende<ListeFolgen>("POST", "sperrliste/folgen", { eintrag })); } catch (e) { setFehler(fehlerText(e)); }
  }
  async function setzen() {
    setSendet(true);
    try {
      const r = await sende<{ eintrag: string; neu_gesperrt: number }>("POST", "sperrliste", { eintrag, notiz, stand: folgen!.stand });
      geaendert(`„${r.eintrag}“ steht auf der Sperrliste – für alle Projekte und künftige Importe. ${objekteText(r.neu_gesperrt)} neu gesperrt.`);
      setEintrag(""); setNotiz(""); setFolgen(null);
    } catch (e) { setFehler(fehlerText(e)); setFolgen(null); } finally { setSendet(false); }
  }
  async function entfernenFragen(id: string) {
    setWeg({ id, f: null });
    try { setWeg({ id, f: await sende<EntfernenFolgen>("POST", `sperrliste/${id}/entfernen/folgen`) }); } catch (e) { setWeg(null); geaendert(fehlerText(e), false); }
  }
  async function entfernen() {
    setSendet(true);
    try {
      const r = await sende<{ frei: number }>("POST", `sperrliste/${weg!.id}/entfernen`, { stand: weg!.f!.stand });
      geaendert(`Von der Sperrliste genommen. ${objekteText(r.frei)} ${r.frei === 1 ? "bekommt" : "bekommen"} wieder Mails.`); setWeg(null);
    } catch (e) { geaendert(fehlerText(e), false); setWeg(null); } finally { setSendet(false); }
  }

  return (
    <section className="glass min-w-0 p-5">
      <h2 className="mb-1 flex items-center gap-2 font-semibold"><UserX className="size-4 text-champagne-300" />Kontakt-Sperrliste</h2>
      <p className="mb-4 text-sm text-text-2">Kontakte, die nie angeschrieben werden – in allen Projekten und bei jedem künftigen Import. Name oder Firma, eine Mail-Adresse oder eine ganze Domain wie <span className="font-mono text-text">@verwaltung.de</span>.</p>
      {liste && liste.length > 0 && (
        <ul className="mb-4 grid gap-2">
          {liste.map((e) => (
            <li key={e.id} className="rounded-xl border border-line px-3 py-2 text-sm">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <div className="min-w-0 flex-1">
                  <div className="break-words font-medium">{e.eintrag}</div>
                  <div className="text-xs text-text-3">{ART[e.art]} · {objekteText(e.treffer)} im Bestand, {n(e.durch_liste_gesperrt)} durch diesen Eintrag gesperrt · seit {datum(e.angelegt_am)}</div>
                  {e.notiz && <div className="mt-0.5 text-xs text-text-2">{e.notiz}</div>}
                </div>
                {admin && <button onClick={() => entfernenFragen(e.id)} className={klein}>Von der Liste nehmen …</button>}
              </div>
              {weg?.id === e.id && (
                <div className="mt-3 grid gap-2 rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-3">
                  {!weg.f ? <p className="text-text-3">Die Folgen werden gezählt …</p> : (
                    <p>{weg.f.frei ? `${objekteText(weg.f.frei)} ${weg.f.frei === 1 ? "bekommt" : "bekommen"} danach wieder Mails${weg.f.vorschlaege ? `, ${n(weg.f.vorschlaege)} pausierte Vorschläge gelten wieder` : ""}.` : "Kein Objekt wird dadurch frei."} Sperren aus der Objektliste oder von Hand bleiben.</p>
                  )}
                  <div className="flex gap-2">
                    {weg.f && <button disabled={sendet} onClick={entfernen} className={primaer}>Von der Liste nehmen</button>}
                    <button onClick={() => setWeg(null)} className={zweit}>Abbrechen</button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      <div className="grid gap-2 sm:grid-cols-[minmax(0,1fr)_auto]">
        <input value={eintrag} onChange={(e) => { setEintrag(e.target.value); setFolgen(null); setFehler(null); }} placeholder="z. B. Musterbau Wohnungs AG"
          aria-label="Kontakt sperren" className={feld} />
        <button disabled={eintrag.trim().length < 3} onClick={pruefen} className={zweit}>Prüfen</button>
      </div>
      {fehler && <p role="alert" className="mt-2 text-xs text-[#ff9d9d]">{fehler}</p>}
      {folgen && (
        <div className="mt-3 grid gap-2 rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-4 text-sm">
          <p className="font-medium">{folgen.treffer === 0 ? `„${folgen.eintrag}“ passt zu keinem Objekt im Bestand. Er wird trotzdem bei künftigen Importen gesperrt.` : `„${folgen.eintrag}“ (${ART[folgen.art]}) passt zu ${objekteText(folgen.treffer)}.`}</p>
          {folgen.treffer > 0 && <p className="text-text-2">{objekteText(folgen.neu_gesperrt)} {folgen.neu_gesperrt === 1 ? "wird" : "werden"} neu gesperrt{folgen.schon_gesperrt ? `, ${n(folgen.schon_gesperrt)} sind schon gesperrt und behalten ihren Grund` : ""}. Laufende Erinnerungen enden, wartende Mails gehen nicht hinaus.
            {folgen.vorschlaege ? ` ${n(folgen.vorschlaege)} offene Vorschläge pausieren.` : ""}{folgen.termine ? ` ${n(folgen.termine)} bestätigte Termine bleiben und erscheinen unter „bitte prüfen“.` : ""}</p>}
          {folgen.beispiele.length > 0 && <p className="text-xs text-text-3">Zum Beispiel: {folgen.beispiele.join(" · ")}</p>}
          <input value={notiz} onChange={(e) => setNotiz(e.target.value)} placeholder="Notiz (freiwillig), z. B. Schlüssel bei der Verwaltung" className={feld} />
          <div className="flex gap-2">
            <button disabled={sendet} onClick={setzen} className={primaer}>Auf die Sperrliste</button>
            <button onClick={() => setFolgen(null)} className={zweit}>Abbrechen</button>
          </div>
        </div>
      )}
    </section>
  );
}

function StornierteVorschlaege({ projekt, neu, geaendert }: { projekt: string; neu: number; geaendert: (t: string, gut?: boolean) => void }) {
  const { daten: z } = useDaten<Zurueckholbar>(`sperren/zurueckholbar${projekt ? `?projekt_id=${projekt}` : ""}`, neu);
  const [frage, setFrage] = useState(false);
  const [sendet, setSendet] = useState(false);
  const admin = useIstAdmin();
  const oeffne = useOeffneObjekt();
  if (!z || (z.vorschlaege.length === 0 && Object.keys(z.bleiben).length === 0)) return null;
  const bleiben = Object.entries(z.bleiben);
  async function los() {
    setSendet(true);
    try {
      const r = await sende<{ zurueckgeholt: number; bleiben: Record<string, number> }>("POST", "sperren/zurueckholen", { stand: z!.stand, projekt_id: projekt || null });
      const rest = Object.values(r.bleiben).reduce((a, b) => a + b, 0);
      geaendert(`${n(r.zurueckgeholt)} ${r.zurueckgeholt === 1 ? "Vorschlag" : "Vorschläge"} zurückgeholt. Es ging keine Mail hinaus.${rest ? ` ${n(rest)} bleiben storniert; diese Termine bucht ein Mensch, etwa im Klärfall.` : ""}`);
      setFrage(false);
    } catch (e) { geaendert(fehlerText(e), false); } finally { setSendet(false); }
  }
  return (
    <section className="glass min-w-0 p-5">
      <h2 className="mb-1 flex items-center gap-2 font-semibold"><CalendarClock className="size-4 text-champagne-300" />Stornierte Vorschläge</h2>
      <p className="mb-3 text-sm text-text-2">{z.vorschlaege.length
        ? `${n(z.vorschlaege.length)} ${z.vorschlaege.length === 1 ? "Vorschlag wurde" : "Vorschläge wurden"} wegen einer Sperre freigegeben, die nicht mehr steht. Zurückgeholt gelten sie wieder mit Termin und Link. Sofort geht keine Mail hinaus, Erinnerungen kommen keine mehr.`
        : "Kein Vorschlag, den eine Sperre freigegeben hat, lässt sich zurückholen."}</p>
      {bleiben.length > 0 && <p className="mb-3 text-xs text-text-3">Storniert bleiben: {bleiben.map(([g, k]) => `${g} (${n(k)})`).join(", ")}.</p>}
      {z.vorschlaege.length > 0 && (
        <ul className="mb-3 grid gap-1">
          {z.vorschlaege.map((v) => (
            <li key={v.buchung_id} className="min-w-0 text-sm">
              <button onClick={() => oeffne(v.objekt_id)} className="max-w-full truncate text-left hover:text-champagne-200">{v.adresse}</button>
              <span className="text-xs text-text-3"> · {datum(v.beginnt)}, {uhr(v.beginnt)} Uhr</span>
            </li>
          ))}
        </ul>
      )}
      {admin && z.vorschlaege.length > 0 && !frage && <button onClick={() => setFrage(true)} className={zweit}>Vorschläge zurückholen …</button>}
      {frage && (
        <div className="grid gap-2 rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-4 text-sm">
          <p>Stornierte Vorschläge zurückholen? {anz(z.vorschlaege.length, "Termin", "Termine")} sind wieder für die Eigentümer reserviert, ihre Links gelten wieder.</p>
          <div className="flex gap-2">
            <button disabled={sendet} onClick={los} className={primaer}>Zurückholen</button>
            <button onClick={() => setFrage(false)} className={zweit}>Abbrechen</button>
          </div>
        </div>
      )}
    </section>
  );
}
