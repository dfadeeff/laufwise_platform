import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Archive, ArrowUpRight, FolderTree, HardHat, Moon, Pencil, Plus, Search, Trash2 } from "lucide-react";
import StatusBar from "../components/StatusBar";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten, type HauptFolgen, type ProjektVoll, type StatusFolgen } from "../lib/api";
import { anz, datum, n } from "../lib/format";
import { NurAdminHinweis, useIstAdmin } from "../lib/rolle";

const ERKUNDUNG: [string, string][] = [["offen", "Offen"], ["in_terminierung", "In Terminierung"], ["terminiert", "Terminiert"],
  ["erkundet", "Erkundet"], ["nicht_noetig", "Ohne Erkundung"]];
const ANSICHT = [["aktiv", "Aktiv"], ["ruht", "Ruhend"], ["alle", "Alle"]] as const;

/** Work packages. A main project is the sum of its parts; every change shows its consequences first. */
export default function Projekte() {
  const [neu, setNeu] = useState(0);
  const { daten, fehler } = useDaten<ProjektVoll[]>("projekte/uebersicht", neu);
  const [ansicht, setAnsicht] = useState<(typeof ANSICHT)[number][0]>("aktiv");
  const [q, setQ] = useState("");
  const [anlegen, setAnlegen] = useState(false);
  const [meldung, setMeldung] = useState<string | null>(null);
  const geaendert = (text?: string) => { setNeu((x) => x + 1); if (text) setMeldung(text); };

  const { haupt, einzeln, kinder } = useMemo(() => {
    const passt = (p: ProjektVoll) => (ansicht === "alle" || (ansicht === "aktiv" ? p.status === "aktiv" : p.status !== "aktiv"))
      && (!q.trim() || `${p.name} ${p.gebiet}`.toLowerCase().includes(q.trim().toLowerCase()));
    const alle = daten ?? [];
    const kinder = new Map<string, ProjektVoll[]>();
    for (const p of alle) if (p.haupt_id) kinder.set(p.haupt_id, [...(kinder.get(p.haupt_id) ?? []), p]);
    const haupt = alle.filter((p) => !p.haupt_id && p.unterprojekte > 0 && (passt(p) || (kinder.get(p.id) ?? []).some(passt)));
    const einzeln = alle.filter((p) => !p.haupt_id && p.unterprojekte === 0 && passt(p));
    for (const [k, v] of kinder) kinder.set(k, v.filter(passt));
    return { haupt, einzeln, kinder };
  }, [daten, ansicht, q]);
  const ruhend = daten?.filter((p) => p.status !== "aktiv").length ?? 0;
  const admin = useIstAdmin();

  return (
    <>
      <Seitenkopf eyebrow="Arbeitspakete" titel="Projekte"
        unter="Ein Projekt ist meist ein Stadtteil. Hauptprojekte zeigen die Summe ihrer Teilprojekte; Einsatzfenster eines Hauptprojekts gelten für alle Teile."
        rechts={admin && !anlegen && <button onClick={() => setAnlegen(true)} className="inline-flex items-center gap-2 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950"><Plus className="size-4" />Neues Projekt</button>} />
      {anlegen && daten && <NeuesProjekt alle={daten} fertig={(t) => { setAnlegen(false); if (t) geaendert(t); }} />}
      {meldung && <div role="status" className="mb-4 rounded-xl border border-st-installation/30 bg-st-installation/[0.07] px-4 py-3 text-sm">{meldung}</div>}

      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="flex gap-2" role="group" aria-label="Ansicht">
          {ANSICHT.map(([k, v]) => (
            <button key={k} onClick={() => setAnsicht(k)} aria-pressed={ansicht === k}
              className={`rounded-full border px-4 py-2 text-sm ${ansicht === k ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:text-text"}`}>
              {v}{k === "ruht" && ruhend ? <span className="tabular text-text-3"> {ruhend}</span> : null}
            </button>
          ))}
        </div>
        <div className="relative sm:ml-auto sm:w-72">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 size-4 -translate-y-1/2 text-text-3" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Projekt suchen"
            className="w-full rounded-xl border border-line bg-ink-900 py-2.5 pl-10 pr-3 text-base outline-none focus:border-champagne-400/50 sm:text-sm" />
        </div>
      </div>

      {daten && !admin && <NurAdminHinweis text="Nur ansehen – Projekte anlegen, ändern und freigeben dürfen Admins." />}
      {fehler && <Fehler text={fehler} />}
      {!daten && !fehler && <Laden />}
      {daten && haupt.length + einzeln.length === 0 && (
        <div className="glass p-8 text-center text-sm text-text-2">{q ? "Kein Projekt passt zur Suche." : ansicht === "ruht" ? "Kein Projekt ruht." : "Noch kein Projekt."}</div>
      )}
      <div className="grid gap-8">
        {haupt.map((h) => (
          <section key={h.id} className="grid gap-3">
            <Karte p={h} alle={daten!} geaendert={geaendert} gross />
            {(kinder.get(h.id) ?? []).length > 0 && (
              <div className="grid gap-3 border-l border-line pl-3 sm:ml-6 sm:pl-5 md:grid-cols-2 xl:grid-cols-3">
                {kinder.get(h.id)!.map((p) => <Karte key={p.id} p={p} alle={daten!} geaendert={geaendert} />)}
              </div>
            )}
          </section>
        ))}
        {einzeln.length > 0 && (
          <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {einzeln.map((p) => <Karte key={p.id} p={p} alle={daten!} geaendert={geaendert} />)}
          </section>
        )}
      </div>
    </>
  );
}

/** Surveyed objects whose current status is not „Erkundet“ (locked or excluded afterwards). */
function gesperrtErkundet(p: ProjektVoll) {
  return Math.max(0, (p.erkundung.erkundet ?? 0) - (p.status_zahlen.erkundet ?? 0) - (p.status_zahlen.installation_bestaetigt ?? 0) - (p.status_zahlen.abgeschlossen ?? 0));
}

function Karte({ p, alle, geaendert, gross = false }: { p: ProjektVoll; alle: ProjektVoll[]; geaendert: (t?: string) => void; gross?: boolean }) {
  const [modus, setModus] = useState<null | "umbenennen" | "haupt" | "status" | "loeschen" | "freigeben">(null);
  const fertig = (p.erkundung.erkundet ?? 0) + (p.erkundung.nicht_noetig ?? 0);
  const prozent = Math.round((fertig / Math.max(1, p.objekte)) * 100);
  const name = p.name.replaceAll("_", " ");
  const admin = useIstAdmin();
  const knopf = (m: typeof modus, icon: ReactNode, label: string) => (
    <button onClick={() => setModus(modus === m ? null : m)} aria-expanded={modus === m}
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs ${modus === m ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:text-text"}`}>{icon}{label}</button>
  );
  return (
    <article className={`glass rise min-w-0 p-5 ${p.status !== "aktiv" ? "opacity-80" : ""}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className={`break-words font-semibold tracking-tight ${gross ? "text-xl" : ""}`}>{name}</h2>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-text-3">
            {p.gebiet && <span>{p.gebiet}</span>}
            {p.unterprojekte > 0 && <span className="inline-flex items-center gap-1 text-text-2"><FolderTree className="size-3" />Hauptprojekt · {p.unterprojekte} Teilprojekte</span>}
            {p.status !== "aktiv" && <span className="inline-flex items-center gap-1 rounded-full bg-white/[0.06] px-2 py-0.5 text-text-2"><Moon className="size-3" />{p.status_text}{p.ruht_seit ? ` seit ${datum(p.ruht_seit)}` : ""}</span>}
          </div>
        </div>
        <div className="shrink-0 text-right" title="Anteil der Objekte, deren Erkundung erledigt ist oder entfällt">
          <div className="gold-text text-2xl font-semibold tabular">{prozent} %</div>
          <div className="text-[11px] text-text-3">erkundet</div>
        </div>
      </div>

      <h3 className="mb-2 mt-4 text-[11px] uppercase tracking-[0.14em] text-text-3">Stand jetzt</h3>
      <StatusBar status={p.status_zahlen} gesamt={p.objekte} />

      <h3 className="mb-2 mt-5 text-[11px] uppercase tracking-[0.14em] text-text-3">Erkundung
        {gesperrtErkundet(p) > 0 && <span className="normal-case tracking-normal"> · zählt auch {anz(gesperrtErkundet(p), "später gesperrtes oder ausgeschlossenes Objekt", "später gesperrte oder ausgeschlossene Objekte")}</span>}</h3>
      <dl className="grid grid-cols-5 gap-1 rounded-xl border border-line p-2 text-center" aria-label="Erkundung">
        {ERKUNDUNG.map(([k, v]) => (
          <div key={k} className="min-w-0">
            <dd className="tabular text-sm font-medium">{n(p.erkundung[k] ?? 0)}</dd>
            <dt className="truncate text-[10px] text-text-3" title={v}>{v}</dt>
          </div>
        ))}
      </dl>
      <h3 className="mb-2 mt-5 text-[11px] uppercase tracking-[0.14em] text-text-3">Installation</h3>
      <dl className="grid grid-cols-5 gap-1 rounded-xl border border-line p-2 text-center" aria-label="Installation">
        {INSTALLATION.map(([k, v]) => (
          <div key={k} className="min-w-0">
            <dd className="tabular text-sm font-medium">{n(k === "offen" ? (p.installation.offen ?? 0) + (p.installation.zugang_gescheitert ?? 0) : p.installation[k] ?? 0)}</dd>
            <dt className="truncate text-[10px] text-text-3" title={v}>{v}</dt>
          </div>
        ))}
      </dl>
      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-text-2">
        <span>{anz(p.objekte, "Objekt", "Objekte")} · {n(p.we)} WE</span>
        {p.termine_kommend > 0 && <span>{anz(p.termine_kommend, "Termin kommt", "Termine kommen")}</span>}
        {p.vorschlaege_offen > 0 && <span>{anz(p.vorschlaege_offen, "Vorschlag", "Vorschläge")} offen</span>}
        {p.klaerfaelle_offen > 0 && <span className="text-[#f3c26b]">{anz(p.klaerfaelle_offen, "Klärfall", "Klärfälle")}</span>}
      </div>
      {p.gesperrt && Object.keys(p.gesperrt).length > 0 && (
        <Link to={`/sperren?projekt=${p.id}`} className="mt-1 block text-xs text-text-3 hover:text-text-2">
          Gesperrt: {Object.entries(p.gesperrt).sort((a, b) => b[1] - a[1]).map(([g, z]) => `${n(z)} ${g}`).join(", ")}
        </Link>
      )}
      <div className="mt-1 text-xs text-text-3">{p.erkunder.length ? `Erkunder: ${p.erkunder.join(", ")}` : "Kein Erkunder eingeteilt (Team → Einsatzfenster)"}</div>

      <div className="mt-4 flex flex-wrap gap-2">
        <Link to={`/objekte?projekt=${p.id}`} className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-xs text-text-2 hover:text-text">Objekte<ArrowUpRight className="size-3" /></Link>
        {admin && (p.installation.gesperrt ?? 0) > 0 && knopf("freigeben", <HardHat className="size-3" />, "Installation freigeben")}
        {admin && knopf("umbenennen", <Pencil className="size-3" />, "Umbenennen")}
        {admin && p.unterprojekte === 0 && knopf("haupt", <FolderTree className="size-3" />, "Hauptprojekt")}
        {admin && knopf("status", p.status === "aktiv" ? <Archive className="size-3" /> : <Moon className="size-3" />, p.status === "aktiv" ? "Abschließen / Archivieren" : "Wieder aktiv")}
        {admin && p.objekte === 0 && p.unterprojekte === 0 && knopf("loeschen", <Trash2 className="size-3" />, "Löschen")}
      </div>
      {modus === "umbenennen" && <Umbenennen p={p} fertig={(t) => { setModus(null); if (t) geaendert(t); }} />}
      {modus === "haupt" && <Hauptprojekt p={p} alle={alle} fertig={(t) => { setModus(null); if (t) geaendert(t); }} />}
      {modus === "status" && <Ruhe p={p} fertig={(t) => { setModus(null); if (t) geaendert(t); }} />}
      {modus === "loeschen" && <Loeschen p={p} fertig={(t) => { setModus(null); if (t) geaendert(t); }} />}
      {modus === "freigeben" && <Freigeben p={p} fertig={(t) => { setModus(null); if (t) geaendert(t); }} />}
    </article>
  );
}

const feld = "min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";
const primaer = "rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-50";
const zweit = "rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text";

function useAktion(fertig: (t?: string) => void) {
  const [sendet, setSendet] = useState(false);
  const [fehler, setFehler] = useState<{ text: string; felder: Record<string, string> } | null>(null);
  async function tun<T>(f: () => Promise<T>, erfolg: (r: T) => string) {
    setSendet(true); setFehler(null);
    try { const r = await f(); fertig(erfolg(r)); }
    catch (e) { setFehler(e instanceof ApiFehler ? { text: e.message, felder: e.felder } : { text: "Das hat nicht geklappt.", felder: {} }); }
    finally { setSendet(false); }
  }
  return { sendet, fehler, tun };
}

function Box({ children }: { children: ReactNode }) {
  return <div className="mt-4 grid gap-3 rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-4 text-sm">{children}</div>;
}
function FehlerZeile({ f, feldname }: { f: { text: string; felder: Record<string, string> } | null; feldname?: string }) {
  if (!f) return null;
  return <p role="alert" className="text-xs text-[#ff9d9d]">{(feldname && f.felder[feldname]) || Object.values(f.felder)[0] || f.text}</p>;
}

function NeuesProjekt({ alle, fertig }: { alle: ProjektVoll[]; fertig: (t?: string) => void }) {
  const [name, setName] = useState("");
  const [gebiet, setGebiet] = useState("");
  const [haupt, setHaupt] = useState("");
  const { sendet, fehler, tun } = useAktion(fertig);
  const moegliche = alle.filter((p) => !p.haupt_id && p.status !== "archiviert");
  return (
    <div className="glass mb-6 p-5">
      <h2 className="mb-1 font-semibold">Neues Projekt</h2>
      <p className="mb-4 text-sm text-text-2">Ein Arbeitspaket, meist ein Stadtteil. Objekte kommen über den Import dazu.</p>
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="grid gap-1 text-xs text-text-3">Name<input autoFocus value={name} maxLength={120} onChange={(e) => setName(e.target.value)} className={feld} /></label>
        <label className="grid gap-1 text-xs text-text-3">Gebiet (freiwillig)<input value={gebiet} maxLength={120} onChange={(e) => setGebiet(e.target.value)} placeholder="z. B. Duisburg" className={feld} /></label>
        <label className="grid gap-1 text-xs text-text-3">Hauptprojekt
          <select value={haupt} onChange={(e) => setHaupt(e.target.value)} className={feld}>
            <option value="">Kein Hauptprojekt</option>
            {moegliche.map((p) => <option key={p.id} value={p.id}>{p.name.replaceAll("_", " ")}</option>)}
          </select>
        </label>
      </div>
      <div className="mt-3"><FehlerZeile f={fehler} feldname="name" /></div>
      <div className="mt-4 flex gap-2">
        <button disabled={sendet || !name.trim()} className={primaer}
          onClick={() => tun(() => sende<ProjektVoll>("POST", "projekte", { name, gebiet, haupt_id: haupt || null }), (p) => `„${p.name}“ ist angelegt.`)}>Anlegen</button>
        <button onClick={() => fertig()} className={zweit}>Abbrechen</button>
      </div>
    </div>
  );
}

function Umbenennen({ p, fertig }: { p: ProjektVoll; fertig: (t?: string) => void }) {
  const [name, setName] = useState(p.name);
  const [gebiet, setGebiet] = useState(p.gebiet);
  const { sendet, fehler, tun } = useAktion(fertig);
  return (
    <Box>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="grid gap-1 text-xs text-text-3">Name<input autoFocus value={name} maxLength={120} onChange={(e) => setName(e.target.value)} className={feld} /></label>
        <label className="grid gap-1 text-xs text-text-3">Gebiet<input value={gebiet} maxLength={120} onChange={(e) => setGebiet(e.target.value)} className={feld} /></label>
      </div>
      <FehlerZeile f={fehler} feldname="name" />
      <div className="flex gap-2">
        <button disabled={sendet || !name.trim()} className={primaer}
          onClick={() => name.trim() === p.name && gebiet === p.gebiet ? fertig() : tun(() => sende<ProjektVoll>("PUT", `projekte/${p.id}`, { version: p.version, name, gebiet }), (x) => `Umbenannt in „${x.name}“.`)}>Speichern</button>
        <button onClick={() => fertig()} className={zweit}>Abbrechen</button>
      </div>
    </Box>
  );
}

function Hauptprojekt({ p, alle, fertig }: { p: ProjektVoll; alle: ProjektVoll[]; fertig: (t?: string) => void }) {
  const [ziel, setZiel] = useState(p.haupt_id ?? "");
  const [folgen, setFolgen] = useState<HauptFolgen | null>(null);
  const { sendet, fehler, tun } = useAktion(fertig);
  const moegliche = alle.filter((x) => !x.haupt_id && x.id !== p.id && x.status !== "archiviert");
  async function pruefen(v: string) {
    setZiel(v); setFolgen(null);
    if (v === (p.haupt_id ?? "")) return;
    try { setFolgen(await sende<HauptFolgen>("POST", `projekte/${p.id}/haupt/folgen`, { haupt_id: v || null })); } catch { /* the box shows nothing; saving re-checks */ }
  }
  const neuDazu = folgen ? folgen.erkunder_nachher.filter((x) => !folgen.erkunder_vorher.includes(x)) : [];
  const wegfallen = folgen ? folgen.erkunder_vorher.filter((x) => !folgen.erkunder_nachher.includes(x)) : [];
  return (
    <Box>
      <label className="grid gap-1 text-xs text-text-3">Hauptprojekt
        <select value={ziel} onChange={(e) => pruefen(e.target.value)} className={feld}>
          <option value="">Kein Hauptprojekt</option>
          {moegliche.map((x) => <option key={x.id} value={x.id}>{x.name.replaceAll("_", " ")}</option>)}
        </select>
      </label>
      {folgen && (
        <div className="grid gap-1 text-sm">
          <p>{folgen.ziel ? `„${folgen.projekt}“ wird Teil von „${folgen.ziel}“.` : `„${folgen.projekt}“ wird vom Hauptprojekt gelöst.`}</p>
          <p className="text-text-2">Bestehende Termine ({folgen.termine}) und offene Vorschläge ({folgen.vorschlaege}) bleiben, wie sie sind.</p>
          <p className="text-text-2">Neue Vorschläge kommen danach von: {folgen.erkunder_nachher.length ? folgen.erkunder_nachher.join(", ") : <span className="text-[#f3c26b]">niemandem – kein Einsatzfenster deckt das Projekt</span>}
            {neuDazu.length > 0 && ` (neu: ${neuDazu.join(", ")})`}{wegfallen.length > 0 && ` (nicht mehr: ${wegfallen.join(", ")})`}.</p>
        </div>
      )}
      <FehlerZeile f={fehler} />
      <div className="flex gap-2">
        <button disabled={sendet || !folgen} className={primaer}
          onClick={() => tun(() => sende("PUT", `projekte/${p.id}/haupt`, { version: p.version, haupt_id: ziel || null, stand: folgen!.stand }), () => "Die Zuordnung ist gespeichert.")}>Zuordnung speichern</button>
        <button onClick={() => fertig()} className={zweit}>Abbrechen</button>
      </div>
    </Box>
  );
}

function Ruhe({ p, fertig }: { p: ProjektVoll; fertig: (t?: string) => void }) {
  const [nach, setNach] = useState<string>(p.status === "aktiv" ? "abgeschlossen" : "aktiv");
  const [folgen, setFolgen] = useState<StatusFolgen | null>(null);
  const [offen, setOffen] = useState(false);
  const { sendet, fehler, tun } = useAktion(fertig);
  async function pruefen(v: string) {
    setNach(v); setFolgen(null); setOffen(true);
    try { setFolgen(await sende<StatusFolgen>("POST", `projekte/${p.id}/status/folgen`, { status: v })); } catch { setOffen(false); }
  }
  const wahl = p.status === "aktiv" ? [["abgeschlossen", "Abschließen"], ["archiviert", "Archivieren"]] : [["aktiv", "Wieder aktiv"], ...(p.status === "abgeschlossen" ? [["archiviert", "Archivieren"]] : [])];
  const z = (x: number, eins: string, viele: string) => x === 1 ? eins : viele.replace("{n}", n(x));
  return (
    <Box>
      <div className="flex flex-wrap gap-2">
        {wahl.map(([k, v]) => <button key={k} onClick={() => pruefen(k)} aria-pressed={offen && nach === k}
          className={`rounded-full border px-3.5 py-1.5 text-sm ${offen && nach === k ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2"}`}>{v} …</button>)}
      </div>
      {offen && !folgen && <p className="text-text-3">Die Folgen werden gezählt …</p>}
      {folgen && (
        <div className="grid gap-1.5">
          <p className="font-medium">„{folgen.projekt}“ {nach === "aktiv" ? "wieder aktiv setzen" : nach === "archiviert" ? "archivieren" : "abschließen"}?{folgen.unterprojekte > 0 ? ` Das gilt auch für ${folgen.unterprojekte} Teilprojekte.` : ""}</p>
          {nach === "aktiv" ? (
            <p className="text-text-2">{z(folgen.warten_auf_termin, "1 Objekt wartet auf einen Termin", "{n} Objekte warten auf einen Termin")}: Der nächste Terminplan und die Anrufliste nehmen {folgen.warten_auf_termin === 1 ? "es" : "sie"} wieder auf.</p>
          ) : (
            <>
              <p className="text-text-2">{folgen.warten_auf_termin === 0 ? "Kein Objekt wartet mehr auf einen Termin." : `${z(folgen.warten_auf_termin, "1 Objekt wartet", "{n} Objekte warten")} noch auf einen Termin: Es gehen keine Anfragen und Erinnerungen mehr hinaus${folgen.laufende_erinnerungen ? ` (${n(folgen.laufende_erinnerungen)} laufende Erinnerungen enden)` : ""}, und keines steht auf der Anrufliste.`}</p>
              <p className="text-text-2">{folgen.termine + folgen.vorschlaege === 0 ? "Es kommt kein Termin mehr." : `${anz(folgen.termine, "bestätigter Termin", "bestätigte Termine")} und ${anz(folgen.vorschlaege, "offener Vorschlag", "offene Vorschläge")} bleiben – samt Bestätigungs- und Absagemails.`}</p>
              <p className="text-text-2">{folgen.klaerfaelle_offen === 0 ? "Kein Klärfall ist offen." : `${z(folgen.klaerfaelle_offen, "1 offener Klärfall steht", "{n} offene Klärfälle stehen")} danach nur noch im Projekt; neue Antworten erscheinen weiter unter „Heute“.`}</p>
              <p className="text-xs text-text-3">Die Objekte bleiben. „Wieder aktiv“ holt das Projekt zurück.</p>
            </>
          )}
        </div>
      )}
      <FehlerZeile f={fehler} />
      <div className="flex gap-2">
        {folgen && <button disabled={sendet} className={primaer}
          onClick={() => tun(() => sende<ProjektVoll>("PUT", `projekte/${p.id}/status`, { version: p.version, status: nach, stand: folgen.stand }),
            (x) => nach === "aktiv" ? `„${x.name}“ ist wieder aktiv.` : `„${x.name}“ ist ${nach === "archiviert" ? "archiviert" : "abgeschlossen"}. Es gehen keine neuen Anfragen und Erinnerungen hinaus; Termine bleiben.`)}>
          Ja, {nach === "aktiv" ? "wieder aktiv" : nach === "archiviert" ? "archivieren" : "abschließen"}</button>}
        <button onClick={() => fertig()} className={zweit}>Abbrechen</button>
      </div>
    </Box>
  );
}

const INSTALLATION: [string, string][] = [["gesperrt", "Wartet auf Freigabe"], ["offen", "Offen"], ["in_terminierung", "Angefragt"],
  ["terminiert", "Termin steht"], ["erledigt", "Installiert"]];

type FreigabeFolgen = { frei: number; davon_ohne_erkundung: number; warten_auf_erkundung: number; schon_frei: number; stand: string };
type Strasse = { strasse: string; objekte: number; erkundet: number; freigegeben: number };

/** Release objects for installation: the whole project or single streets; by default only surveyed objects. */
function Freigeben({ p, fertig }: { p: ProjektVoll; fertig: (t?: string) => void }) {
  const [ganz, setGanz] = useState(true);
  const [ohne, setOhne] = useState(false);
  const [wahl, setWahl] = useState<string[]>([]);
  const [folgen, setFolgen] = useState<FreigabeFolgen | null>(null);
  const { daten: strassen } = useDaten<Strasse[]>(ganz ? null : `installation/strassen?projekt_id=${p.id}`);
  const { sendet, fehler, tun } = useAktion(fertig);
  const body = () => ({ projekt_id: p.id, strassen: ganz ? null : wahl, ohne_erkundung: ohne });
  useEffect(() => {
    setFolgen(null);
    if (!ganz && wahl.length === 0) return;
    let aktiv = true;
    sende<FreigabeFolgen>("POST", "installation/freigabe/folgen", body()).then((f) => aktiv && setFolgen(f), () => undefined);
    return () => { aktiv = false; };
  }, [ganz, ohne, wahl.join("|")]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <Box>
      <fieldset className="grid gap-2">
        <legend className="mb-1 font-medium">Was wird freigegeben?</legend>
        <label className="inline-flex items-center gap-2"><input type="radio" checked={ganz} onChange={() => setGanz(true)} />Das ganze Projekt</label>
        <label className="inline-flex items-center gap-2"><input type="radio" checked={!ganz} onChange={() => setGanz(false)} />Einzelne Straßen</label>
      </fieldset>
      {!ganz && (
        <div className="grid max-h-56 gap-1 overflow-auto rounded-lg border border-line p-2 text-xs">
          {!strassen ? <span className="text-text-3">Lädt …</span> : strassen.map((x) => (
            <label key={x.strasse} className="flex items-center gap-2">
              <input type="checkbox" checked={wahl.includes(x.strasse)} onChange={(e) => setWahl(e.target.checked ? [...wahl, x.strasse] : wahl.filter((y) => y !== x.strasse))} />
              <span className="min-w-0 flex-1 truncate">{x.strasse}</span>
              <span className="tabular text-text-3">{x.objekte} Obj. · {x.erkundet} erkundet{x.freigegeben ? ` · ${x.freigegeben} frei` : ""}</span>
            </label>
          ))}
        </div>
      )}
      <label className="flex items-start gap-2"><input type="checkbox" checked={ohne} onChange={(e) => setOhne(e.target.checked)} className="mt-1" />
        <span>Ohne Erkundung: auch Objekte freigeben, die noch nicht erkundet sind. <span className="text-text-3">Ihr Aufwand wird dann nur nach WE geschätzt.</span></span></label>
      {folgen && (
        <p className="text-text-2">
          {folgen.frei === 0 ? "Nichts freizugeben." : `${anz(folgen.frei, "Objekt", "Objekte")} werden freigegeben${folgen.davon_ohne_erkundung ? `, davon ${n(folgen.davon_ohne_erkundung)} ohne Erkundung` : ""}.`}
          {folgen.warten_auf_erkundung > 0 && ` ${n(folgen.warten_auf_erkundung)} warten weiter auf die Erkundung.`}
          {folgen.schon_frei > 0 && ` ${n(folgen.schon_frei)} sind schon frei.`}
        </p>
      )}
      <FehlerZeile f={fehler} />
      <div className="flex flex-wrap gap-2">
        <button disabled={sendet || !folgen || folgen.frei === 0} className={primaer}
          onClick={() => tun(() => sende<{ frei: number }>("POST", "installation/freigabe", { ...body(), stand: folgen!.stand }),
            (r) => `Installation freigegeben: ${anz(r.frei, "Objekt", "Objekte")}. Termine schlägt die Objektkarte oder der Terminplan vor.`)}>Freigeben</button>
        <button onClick={() => fertig()} className={zweit}>Abbrechen</button>
      </div>
    </Box>
  );
}

function Loeschen({ p, fertig }: { p: ProjektVoll; fertig: (t?: string) => void }) {
  const { sendet, fehler, tun } = useAktion(fertig);
  return (
    <Box>
      <p>„{p.name}“ ist leer. Löschen entfernt das Projekt; der Eintrag im Protokoll bleibt.</p>
      <FehlerZeile f={fehler} />
      <div className="flex gap-2">
        <button disabled={sendet} className="rounded-full bg-st-kritisch/80 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          onClick={() => tun(() => sende("DELETE", `projekte/${p.id}?version=${p.version}`), () => `„${p.name}“ ist gelöscht.`)}>Löschen</button>
        <button onClick={() => fertig()} className={zweit}>Abbrechen</button>
      </div>
    </Box>
  );
}

