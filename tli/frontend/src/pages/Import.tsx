import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, Download, FileSpreadsheet, Search, Upload } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten, type ProjektKarte } from "../lib/api";
import { n, relativ, anz } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";
import { useIstAdmin } from "../lib/rolle";

type Spalte = { nummer: number; buchstabe: string; ueberschrift: string; beispiele: string[] };
type Analyse = {
  sha256: string; dateiname: string; blaetter: { name: string; zeilen: number }[]; blatt: string; kopfzeile: number; datenzeilen: number;
  spalten: Spalte[]; felder: { key: string; label: string; pflicht: boolean }[]; vorschlag: Record<string, { spalte: number; sicherheit: number }>;
};
type Befund = { zeile: number; feld: string; feld_text?: string; art: string; code: string; meldung: string; wert: string | null; objekt_id: string | null };
type Vorschau = {
  gelesen: number; neu: number; ergaenzt: number; unveraendert: number; zur_korrektur: number; hinweise: number; neu_ohne_mail: number;
  gesperrt_neu: number; erkundet_laut_liste: number; gesperrt_laut_liste: number; zusatzspalten: number; befunde: Befund[]; befunde_gesamt: number; beispiele_neu: string[]; projekte_neu: string[]; projekte_vorhanden: number; stand: string;
};
type Lauf = { id: string; dateiname: string; blatt: string; gestartet_am: string; von: string; projekt: string | null; gelesen: number; neu: number; ergaenzt: number; unveraendert: number; zur_korrektur: number; gesperrt: number; hinweise: number };

const feld = "min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";
const primaer = "rounded-full bg-champagne-300 px-5 py-2.5 text-sm font-medium text-ink-950 disabled:opacity-50";
const zweit = "rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text disabled:opacity-50";
const fehlerText = (e: unknown) => e instanceof ApiFehler ? (Object.values(e.felder)[0] ?? e.message) : "Das hat nicht geklappt.";

async function base64(f: File): Promise<string> {
  const b = new Uint8Array(await f.arrayBuffer());
  let s = "";
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return btoa(s);
}

/** Object list → mapping → preview → confirm. Nothing changes before the confirmation; it is bound to the checked file. */
export default function Import() {
  const [neu, setNeu] = useState(0);
  const [gewaehlt, setGewaehlt] = useState<string | null>(null);
  const { daten: laeufe, fehler } = useDaten<Lauf[]>("importe", neu);
  const lauf = laeufe?.find((l) => l.id === gewaehlt) ?? laeufe?.[0] ?? null;
  return (
    <>
      <Seitenkopf eyebrow="Daten" titel="Import"
        unter="Eine Objektliste des Netzbetreibers einlesen. Die Datei wird zuerst nur gelesen; Sie sehen jede Zuordnung und was sich ändern würde. Importiert wird erst, wenn Sie bestätigen – an Ihrer Datei ändert sich nie etwas." />
      <Assistent fertig={(id) => { setGewaehlt(id); setNeu((x) => x + 1); }} />
      <section className="mt-10">
        <h2 className="mb-4 text-lg font-semibold tracking-tight">Bisher importiert</h2>
        {fehler && <Fehler text={fehler} />}
        {!laeufe && !fehler && <Laden />}
        {laeufe && laeufe.length === 0 && <div className="glass p-6 text-sm text-text-2">Noch kein Import gelaufen. Die Objekte aus dem Cockpit-Archiv sind ohne Import-Lauf übernommen.</div>}
        {laeufe && laeufe.length > 0 && (
          <ul className="grid gap-2">
            {laeufe.map((l) => (
              <li key={l.id}>
                <button onClick={() => setGewaehlt(l.id)} aria-pressed={lauf?.id === l.id}
                  className={`glass flex w-full min-w-0 flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-left text-sm ${lauf?.id === l.id ? "ring-1 ring-champagne-400/50" : ""}`}>
                  <FileSpreadsheet className="size-4 shrink-0 text-champagne-300" />
                  <span className="min-w-0 flex-1 break-words font-medium sm:truncate">{l.dateiname} · {l.blatt}</span>
                  <span className="text-xs text-text-3">{relativ(l.gestartet_am)} · {l.von}{l.projekt ? ` · ${l.projekt.replaceAll("_", " ")}` : ""}</span>
                  <span className="w-full text-xs text-text-2 sm:w-auto">{n(l.gelesen)} gelesen · {n(l.neu)} neu · {n(l.ergaenzt)} ergänzt{l.gesperrt ? ` · ${n(l.gesperrt)} gesperrt` : ""}</span>
                  {l.zur_korrektur > 0 && <span className="rounded-full bg-[#f3c26b]/10 px-2 py-0.5 text-xs text-[#f3c26b]">{n(l.zur_korrektur)} zur Korrektur</span>}
                </button>
              </li>
            ))}
          </ul>
        )}
        {lauf && <Korrekturliste lauf={lauf} />}
      </section>
    </>
  );
}

function Assistent({ fertig }: { fertig: (laufId: string) => void }) {
  const [datei, setDatei] = useState<{ name: string; b64: string } | null>(null);
  const [analyse, setAnalyse] = useState<Analyse | null>(null);
  const [zuordnung, setZuordnung] = useState<Record<string, number | null>>({});
  const [aus, setAus] = useState<number[]>([]);
  const [projekt, setProjekt] = useState("");
  const [projektSpalte, setProjektSpalte] = useState<number | null>(null);
  const admin = useIstAdmin();
  const [vorschau, setVorschau] = useState<Vorschau | null>(null);
  const [laedt, setLaedt] = useState<string | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [erfolg, setErfolg] = useState<string | null>(null);
  // several sheets of one workbook, one after the other (audit 06 #25): the file stays, done sheets are remembered
  const [erledigt, setErledigt] = useState<string[]>([]);
  const [alleBlaetter, setAlleBlaetter] = useState<{ name: string; zeilen: number }[]>([]);
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");

  async function lesen(f: File | null, blatt?: string, kopfzeile?: number) {
    setFehler(null); setVorschau(null); setErfolg(null);
    if (!f && !datei) return;
    setLaedt("Die Datei wird gelesen …");
    try {
      const d = f ? { name: f.name, b64: await base64(f) } : datei!;
      if (f) setErledigt([]);
      setDatei(d);
      const a = await sende<Analyse>("POST", "importe/analyse", { dateiname: d.name, inhalt_b64: d.b64, blatt: blatt ?? null, kopfzeile: kopfzeile ?? null });
      setAnalyse(a);
      setAlleBlaetter(a.blaetter);
      setZuordnung(Object.fromEntries(a.felder.map((x) => [x.key, a.vorschlag[x.key]?.spalte ?? null])));
      setAus([]);
      // Cockpit took the area from `polygon` (or cluster / pdp_polygon_id): offer it, admins decide
      const gebiet = a.spalten.find((x) => ["polygon", "cluster"].includes((x.ueberschrift || "").toLowerCase().replace(/[^a-z]/g, "")));
      setProjektSpalte(gebiet ? gebiet.nummer : null);
      if (gebiet) setProjekt((p) => (projekte?.find((x) => x.id === p)?.haupt_id ? "" : p));
    } catch (e) { setFehler(fehlerText(e)); setAnalyse(null); } finally { setLaedt(null); }
  }

  const body = () => ({ dateiname: datei!.name, inhalt_b64: datei!.b64, blatt: analyse!.blatt, kopfzeile: analyse!.kopfzeile,
    sha256: analyse!.sha256, zuordnung, ausgeschlossen: aus, projekt_id: projekt || null,
    projekt_spalte: admin ? projektSpalte : null });
  const belegt = useMemo(() => new Map(Object.entries(zuordnung).filter(([, v]) => v).map(([k, v]) => [v as number, k])), [zuordnung]);
  const doppelt = useMemo(() => {
    const z = Object.values(zuordnung).filter(Boolean) as number[];
    return new Set(z.filter((v, i) => z.indexOf(v) !== i));
  }, [zuordnung]);
  const fehlend = analyse?.felder.filter((f) => f.pflicht && !zuordnung[f.key]) ?? [];
  const keinKontakt = analyse && !zuordnung.email && !zuordnung.telefon;
  const bereit = analyse && fehlend.length === 0 && !keinKontakt && doppelt.size === 0;

  // the preview follows the mapping; a changed mapping invalidates it
  useEffect(() => { setVorschau(null); }, [zuordnung, aus, projekt]);

  async function pruefen() {
    setFehler(null); setLaedt("Die Liste wird mit dem Bestand verglichen …");
    try { setVorschau(await sende<Vorschau>("POST", "importe/vorschau", body())); } catch (e) { setFehler(fehlerText(e)); } finally { setLaedt(null); }
  }
  async function importieren() {
    setFehler(null); setLaedt("Import läuft …");
    try {
      const l = await sende<Lauf>("POST", "importe", { ...body(), stand: vorschau!.stand });
      setErfolg(`Importiert: ${n(l.neu)} neu, ${n(l.ergaenzt)} ergänzt, ${n(l.unveraendert)} unverändert.${l.gesperrt ? ` ${anz(l.gesperrt, "neues Objekt ist", "neue Objekte sind")} gesperrt (Sperrliste oder Stand laut Liste) und ${l.gesperrt === 1 ? "bekommt" : "bekommen"} keine Mail.` : ""}${l.zur_korrektur ? ` ${n(l.zur_korrektur)} Zeilen stehen in der Korrekturliste.` : ""} Den ersten Vorschlag schickt der Terminplan.`);
      const rest = alleBlaetter.filter((b) => b.zeilen > 0 && b.name !== analyse!.blatt && !erledigt.includes(b.name));
      setErledigt((e) => [...e, analyse!.blatt]);
      if (!rest.length) setDatei(null);
      setAnalyse(null); setVorschau(null);
      fertig(l.id);
    } catch (e) { setFehler(fehlerText(e)); setVorschau(null); } finally { setLaedt(null); }
  }

  return (
    <section className="glass p-5 sm:p-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <label className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-full border border-champagne-400/50 bg-champagne-400/10 px-5 py-2.5 text-sm text-champagne-100 hover:bg-champagne-400/15">
          <Upload className="size-4" />{datei ? "Andere Datei wählen" : "Objektliste wählen (.xlsx)"}
          <input type="file" accept=".xlsx" className="sr-only" onChange={(e) => lesen(e.target.files?.[0] ?? null)} />
        </label>
        {datei && <span className="min-w-0 truncate text-sm text-text-2">{datei.name}</span>}
      </div>
      {laedt && <p role="status" className="mt-4 text-sm text-text-3">{laedt}</p>}
      {fehler && <p role="alert" className="mt-4 rounded-xl border border-st-kritisch/30 bg-st-kritisch/[0.07] px-4 py-3 text-sm">{fehler}</p>}
      {erfolg && <p role="status" className="mt-4 flex gap-2 rounded-xl border border-st-installation/30 bg-st-installation/[0.07] px-4 py-3 text-sm"><CheckCircle2 className="mt-0.5 size-4 shrink-0 text-st-installation" />{erfolg}</p>}

      {!analyse && datei && erledigt.length > 0 && (() => {
        const rest = alleBlaetter.filter((b) => b.zeilen > 0 && !erledigt.includes(b.name));
        return rest.length > 0 && (
          <div className="mt-4 rounded-xl border border-line p-4 text-sm">
            <p className="text-text-2">Importiert aus {datei.name}: {erledigt.join(", ")}. Weitere Blätter dieser Datei:</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {rest.map((b) => <button key={b.name} onClick={() => lesen(null, b.name)} className="rounded-full border border-champagne-400/50 px-4 py-1.5 text-sm text-champagne-100 hover:bg-champagne-400/10">{b.name} · {n(b.zeilen)} Zeilen</button>)}
              <button onClick={() => { setDatei(null); setErledigt([]); }} className="rounded-full border border-line px-4 py-1.5 text-sm text-text-2">Fertig</button>
            </div>
          </div>
        );
      })()}

      {analyse && (
        <div className="mt-6 grid gap-6">
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="grid gap-1 text-xs text-text-3">Blatt
              <select value={analyse.blatt} onChange={(e) => lesen(null, e.target.value)} className={feld}>
                {analyse.blaetter.map((b) => <option key={b.name} value={b.name}>{b.name} ({n(b.zeilen)} Zeilen)</option>)}
              </select>
            </label>
            <label className="grid gap-1 text-xs text-text-3">Überschriften in Zeile
              <input type="number" min={1} value={analyse.kopfzeile} onChange={(e) => { const v = Number(e.target.value); if (v >= 1) lesen(null, analyse.blatt, v); }} className={feld} />
            </label>
            <div className="grid content-end text-sm text-text-2">{n(analyse.datenzeilen)} Datenzeilen ab Zeile {analyse.kopfzeile + 1}</div>
          </div>

          <div>
            <h3 className="mb-1 font-semibold">Zuordnung</h3>
            <p className="mb-3 text-sm text-text-2">Vorgeschlagen aus den Überschriften. Jede Spalte zeigt auf höchstens ein Feld. Eine Zeile braucht E-Mail <em>oder</em> Telefon; ein fehlender Name hält sie nicht auf.</p>
            <ul className="grid gap-2">
              {analyse.felder.map((f) => {
                const nr = zuordnung[f.key];
                const sp = analyse.spalten.find((x) => x.nummer === nr);
                const sicher = analyse.vorschlag[f.key];
                return (
                  <li key={f.key} className="grid gap-2 rounded-xl border border-line px-3 py-2.5 sm:grid-cols-[14rem_minmax(0,18rem)_minmax(0,1fr)] sm:items-center">
                    <div className="text-sm">{f.label} {f.pflicht ? <span className="rounded-full bg-st-angefragt/15 px-1.5 py-0.5 text-[10px] text-st-angefragt">Pflicht</span> : <span className="text-[10px] text-text-3">optional</span>}</div>
                    <select value={nr ?? ""} onChange={(e) => setZuordnung((z) => ({ ...z, [f.key]: e.target.value ? Number(e.target.value) : null }))}
                      aria-label={`Spalte für ${f.label}`} className={`${feld} ${nr && doppelt.has(nr) ? "border-st-kritisch/60" : ""}`}>
                      <option value="">— nicht zuordnen —</option>
                      {analyse.spalten.map((x) => <option key={x.nummer} value={x.nummer}>Spalte {x.buchstabe} · {x.ueberschrift || "(ohne Überschrift)"}</option>)}
                    </select>
                    <div className="min-w-0 truncate text-xs text-text-3">
                      {sp ? <><span className="font-mono text-text-2">{sp.beispiele.join(" · ") || "—"}</span>
                        {sicher && sicher.spalte === nr ? <span> · {Math.round(sicher.sicherheit * 100)} % sicher</span> : <span> · von Ihnen gesetzt</span>}</> : "—"}
                      {nr && doppelt.has(nr) && <span className="text-[#ff9d9d]"> · Spalte doppelt belegt</span>}
                    </div>
                  </li>
                );
              })}
            </ul>
            {(fehlend.length > 0 || keinKontakt) && (
              <p className="mt-3 text-sm text-[#f3c26b]">{fehlend.length > 0 ? `Noch ohne Spalte: ${fehlend.map((f) => f.label).join(", ")}. ` : ""}{keinKontakt ? "Bitte eine E-Mail- oder Telefonspalte wählen." : ""}</p>
            )}
          </div>

          <div>
            <h3 className="mb-1 font-semibold">Übrige Spalten</h3>
            <p className="mb-3 text-sm text-text-2">Sie werden als Zusatzangaben am Objekt gespeichert (z. B. Polygon, Gestattung). Ausgeschlossene Spalten werden gar nicht übernommen.</p>
            <div className="flex flex-wrap gap-2">
              {analyse.spalten.filter((x) => !belegt.has(x.nummer)).map((x) => {
                const raus = aus.includes(x.nummer);
                return (
                  <button key={x.nummer} onClick={() => setAus((a) => raus ? a.filter((y) => y !== x.nummer) : [...a, x.nummer])} aria-pressed={!raus}
                    title={x.beispiele.join(" · ")}
                    className={`max-w-full truncate rounded-full border px-3 py-1.5 text-xs ${raus ? "border-line text-text-3 line-through" : "border-white/20 bg-white/[0.05] text-text"}`}>
                    {x.buchstabe} · {x.ueberschrift || "(ohne Überschrift)"}
                  </button>
                );
              })}
            </div>
          </div>

          <label className="grid max-w-md gap-1 text-xs text-text-3">{admin && projektSpalte ? "Hauptprojekt für neue Objekte (vorhandene bleiben in ihrem Projekt)" : "Projekt für neue Objekte (vorhandene bleiben in ihrem Projekt)"}
            <select value={projekt} onChange={(e) => setProjekt(e.target.value)} className={feld}>
              <option value="">Bitte wählen</option>
              {projekte?.filter((p) => (p.projekt_status ?? "aktiv") === "aktiv" && !(admin && projektSpalte && p.haupt_id)).map((p) => <option key={p.id} value={p.id}>{p.name.replaceAll("_", " ")}</option>)}
            </select>
          </label>

          {admin && (
            <label className="grid max-w-md gap-1 text-xs text-text-3">Teilprojekt je Zeile aus Spalte (optional, nur Admins)
              <select value={projektSpalte ?? ""} onChange={(e) => {
                const nr = e.target.value ? Number(e.target.value) : null;
                setProjektSpalte(nr); setVorschau(null);
                if (nr && projekte?.find((p) => p.id === projekt)?.haupt_id) setProjekt("");  // a sub-project cannot hold sub-projects
              }} className={feld}>
                <option value="">Nein – alle neuen Objekte in das gewählte Projekt</option>
                {analyse.spalten.filter((x) => !belegt.has(x.nummer)).map((x) => <option key={x.nummer} value={x.nummer}>Spalte {x.buchstabe} · {x.ueberschrift || "(ohne Überschrift)"}</option>)}
              </select>
              <span>Gebiete, die es noch nicht gibt, werden als Teilprojekte des gewählten Projekts angelegt. Leere Zellen bleiben im gewählten Projekt.</span>
            </label>
          )}

          {!vorschau && <div><button disabled={!bereit || !!laedt} onClick={pruefen} className={primaer}>Vorschau: was würde sich ändern?</button></div>}
          {vorschau && <VorschauKarte v={vorschau} projektFehlt={!projekt && vorschau.neu > 0} laedt={!!laedt} los={importieren} zurueck={() => setVorschau(null)} />}
        </div>
      )}
    </section>
  );
}

function VorschauKarte({ v, projektFehlt, laedt, los, zurueck }: { v: Vorschau; projektFehlt: boolean; laedt: boolean; los: () => void; zurueck: () => void }) {
  const kachel = (wert: number, titel: string, ton = "") => (
    <div className="rounded-xl border border-line p-3"><div className={`tabular text-xl font-semibold ${ton}`}>{n(wert)}</div><div className="text-xs text-text-3">{titel}</div></div>
  );
  return (
    <div className="grid gap-4 rounded-2xl border border-champagne-400/30 bg-champagne-400/[0.04] p-4 sm:p-5">
      <h3 className="font-semibold">Was dieser Import täte</h3>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
        {kachel(v.neu, "neue Objekte", "gold-text")}
        {kachel(v.ergaenzt, "ergänzt (nur leere Felder)")}
        {kachel(v.unveraendert, "unverändert")}
        {kachel(v.zur_korrektur, "nicht importiert", v.zur_korrektur ? "text-[#f3c26b]" : "")}
        {kachel(v.hinweise, "Hinweise")}
      </div>
      <ul className="grid gap-1 text-sm text-text-2">
        {v.neu > 0 && <li>{anz(v.neu, "Objekt kommt", "Objekte kommen")} neu dazu{v.neu_ohne_mail ? `, ${n(v.neu_ohne_mail)} davon nur mit Telefon (Anrufliste)` : ""}. Angeschrieben werden sie erst vom Terminplan.</li>}
        {v.erkundet_laut_liste > 0 && <li>{anz(v.erkundet_laut_liste, "neues Objekt ist", "neue Objekte sind")} laut Liste schon erkundet (z. B. NE4_Begehung = Ja) – {v.erkundet_laut_liste === 1 ? "es bekommt" : "sie bekommen"} keine Erkundungsanfrage.</li>}
        {v.gesperrt_laut_liste > 0 && <li>{anz(v.gesperrt_laut_liste, "neues Objekt ist", "neue Objekte sind")} laut Liste schon abgenommen, gebaut oder ohne Ausbau – {v.gesperrt_laut_liste === 1 ? "es wird" : "sie werden"} gesperrt und nicht angeschrieben.</li>}
        {v.gesperrt_neu > 0 && <li>{anz(v.gesperrt_neu, "neues Objekt steht", "neue Objekte stehen")} auf der Kontakt-Sperrliste und {v.gesperrt_neu === 1 ? "wird" : "werden"} gleich gesperrt.</li>}
        {v.projekte_neu.length > 0 && <li>{v.projekte_neu.length === 1 ? "Ein neues Teilprojekt wird" : `${n(v.projekte_neu.length)} neue Teilprojekte werden`} angelegt: {v.projekte_neu.slice(0, 8).map((x) => x.replaceAll("_", " ")).join(" · ")}{v.projekte_neu.length > 8 ? " …" : ""}</li>}
        {v.projekte_vorhanden > 0 && <li>{v.projekte_vorhanden === 1 ? "Ein Gebiet aus der Liste gibt es schon – seine Objekte kommen" : `${n(v.projekte_vorhanden)} Gebiete aus der Liste gibt es schon – ihre Objekte kommen`} in die vorhandenen Projekte.</li>}
        {v.zusatzspalten > 0 && <li>{n(v.zusatzspalten)} weitere Spalten werden als Zusatzangaben gespeichert.</li>}
        {v.beispiele_neu.length > 0 && <li className="text-xs text-text-3">Zum Beispiel: {v.beispiele_neu.join(" · ")}</li>}
      </ul>
      {v.befunde.length > 0 && (
        <details className="rounded-xl border border-line">
          <summary className="cursor-pointer px-3 py-2 text-sm">Befunde ansehen ({n(v.befunde_gesamt)})</summary>
          <BefundListe befunde={v.befunde} />
          {v.befunde_gesamt > v.befunde.length && <p className="px-3 pb-3 text-xs text-text-3">Die ersten {v.befunde.length}; alle stehen nach dem Import in der Korrekturliste.</p>}
        </details>
      )}
      {projektFehlt && <p className="text-sm text-[#f3c26b]">Neue Objekte brauchen ein Projekt – bitte oben wählen.</p>}
      <div className="flex flex-wrap gap-2">
        <button disabled={laedt || projektFehlt || v.neu + v.ergaenzt === 0} onClick={los} className={primaer}>
          {v.neu + v.ergaenzt === 0 ? "Nichts zu importieren" : `Import starten: ${n(v.neu)} neu, ${n(v.ergaenzt)} ergänzt`}</button>
        <button onClick={zurueck} className={zweit}>Zuordnung ändern</button>
      </div>
    </div>
  );
}

function BefundListe({ befunde }: { befunde: Befund[] }) {
  const oeffne = useOeffneObjekt();
  return (
    <ul className="divide-y divide-line text-sm">
      {befunde.map((b, i) => (
        <li key={`${b.zeile}-${b.feld}-${i}`} className="grid gap-1 px-3 py-2 sm:grid-cols-[5rem_10rem_minmax(0,1fr)]">
          <span className="tabular text-text-3">Zeile {b.zeile}</span>
          <span className="text-text-2">{b.feld_text ?? b.feld}</span>
          <span className="min-w-0">
            <span className={b.art === "fehler" ? "text-[#f3c26b]" : "text-text"}>{b.meldung}</span>
            {b.wert && <span className="ml-1 break-all font-mono text-xs text-text-3">„{b.wert}“</span>}
            {b.objekt_id && <button onClick={() => oeffne(b.objekt_id!)} className="ml-2 text-xs text-champagne-300 hover:text-champagne-100">Objekt öffnen</button>}
          </span>
        </li>
      ))}
    </ul>
  );
}

function Korrekturliste({ lauf }: { lauf: Lauf }) {
  const [art, setArt] = useState("fehler");
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(200);
  useEffect(() => { setLimit(200); }, [lauf.id, art, q]);
  const pfad = `importe/${lauf.id}/befunde?${new URLSearchParams({ limit: String(limit), ...(art ? { art } : {}), ...(q.trim() ? { q: q.trim() } : {}) })}`;
  const { daten, fehler } = useDaten<{ gesamt: number; items: Befund[] }>(pfad);
  return (
    <div className="glass mt-6 min-w-0 p-5">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-semibold">Korrekturliste · {lauf.dateiname}</h3>
        <a href={`/api/v1/importe/${lauf.id}/korrekturliste.csv${art ? `?art=${art}` : ""}`} className="inline-flex items-center gap-1.5 text-xs text-text-2 hover:text-text"><Download className="size-3.5" />CSV</a>
      </div>
      <p className="mb-4 text-sm text-text-2">Nicht importierte Zeilen korrigieren Sie in der Liste und importieren sie erneut – schon vorhandene Objekte bleiben unverändert. Hinweise betreffen importierte Zeilen.</p>
      <div className="mb-3 flex flex-col gap-2 sm:flex-row">
        <div className="flex gap-2" role="group" aria-label="Art">
          {[["fehler", `Nicht importiert ${n(lauf.zur_korrektur)}`], ["hinweis", `Hinweise ${n(lauf.hinweise)}`], ["", "Alle"]].map(([k, v]) => (
            <button key={k} onClick={() => setArt(k)} aria-pressed={art === k} className={`rounded-full border px-3 py-1.5 text-xs ${art === k ? "border-white/25 bg-white/[0.06] text-text" : "border-line text-text-2"}`}>{v}</button>
          ))}
        </div>
        <div className="relative sm:ml-auto sm:w-64">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-text-3" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Zeile, Wert, Meldung" className={`${feld} w-full pl-9`} />
        </div>
      </div>
      {fehler && <Fehler text={fehler} />}
      {!daten && !fehler && <Laden />}
      {daten && daten.items.length === 0 && <p className="py-4 text-center text-sm text-text-2">{art === "fehler" ? "Keine Korrekturen nötig." : "Nichts gefunden."}</p>}
      {daten && daten.items.length > 0 && <div className="rounded-xl border border-line"><BefundListe befunde={daten.items} /></div>}
      {daten && daten.items.length < daten.gesamt && (
        <button onClick={() => setLimit((l) => l + 200)} className="mt-3 w-full rounded-full border border-line py-2.5 text-sm text-text-2 hover:text-text">Weitere {n(Math.min(200, daten.gesamt - daten.items.length))} von {n(daten.gesamt - daten.items.length)} anzeigen</button>
      )}
    </div>
  );
}
