import { useEffect, useMemo, useState } from "react";
import { M365Status } from "../components/M365Status";
import { Link, NavLink, useParams } from "react-router-dom";
import { CheckCircle2, CircleAlert, CircleDashed, RotateCcw, Save } from "lucide-react";
import { Fehler, Laden, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten } from "../lib/api";
import Vorlagen from "./Vorlagen";
import Feiertage from "./Feiertage";
import AnrufMeldung from "../components/AnrufMeldung";
import Erfahrungstabellen from "../components/Erfahrungstabellen";
import LogoKarte from "../components/LogoKarte";
import { NurAdmin, useIstAdmin } from "../lib/rolle";

type Feld = {
  pfad: string; bereich: string; label: string; typ: string; hilfe: string; min: number | null; max: number | null; optionen?: [string, string][];
  leer_ok: boolean; stufe: number; wert: unknown; standard: unknown; gesetzt: boolean;
};
type Daten = { version: number; bereiche: Record<string, string>; felder: Feld[]; weitere: { pfad: string; wert: unknown }[]; hinweise: { pfad: string; text: string; ziel?: string }[] };
type Punkt = { code: string; titel: string; text: string; ziel: string | null; ok: boolean | null };

const REITER: [string, string][] = [
  ["", "Einrichten"], ["allgemein", "Allgemein"], ["versand", "Versand & Automatik"], ["absender", "Absender"], ["vorlagen", "Vorlagen"],
  ["terminarten", "Terminarten"], ["aufwand", "Aufwand"], ["feiertage", "Feiertage"], ["installation", "Installation"],
];
const WT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const feld = "w-full min-w-0 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm";

/** All settings come with their label, range and help text from the server (Cockpit kept a stale copy in the client). */
export default function Einstellungen() {
  const { bereich = "" } = useParams();
  return (
    <>
      <Seitenkopf eyebrow="System" titel="Einstellungen" unter="Jede Änderung steht mit altem und neuem Wert im Protokoll." />
      <nav aria-label="Bereiche" className="-mx-1 mb-6 flex gap-2 overflow-x-auto px-1 pb-1">
        {REITER.map(([k, v]) => (
          <NavLink key={k} to={`/einstellungen${k ? `/${k}` : ""}`} end
            className={({ isActive }) => `shrink-0 rounded-full border px-4 py-2 text-sm ${isActive ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2 hover:text-text"}`}>{v}</NavLink>
        ))}
      </nav>
      {bereich === "" ? <Einrichten /> : bereich === "vorlagen" ? <Vorlagen /> : <NurAdmin>{bereich === "feiertage" ? <Feiertage /> : <Formular bereich={bereich} />}</NurAdmin>}
    </>
  );
}

function Einrichten() {
  const { daten, fehler } = useDaten<Punkt[]>("einrichten");
  if (fehler) return <Fehler text={fehler} />;
  if (!daten) return <Laden />;
  const offen = daten.filter((p) => p.ok === false).length;
  return (
    <section>
      <p className="mb-4 text-sm text-text-2">{offen ? `${offen} Punkt${offen > 1 ? "e sind" : " ist"} noch offen.` : "Alles Nötige ist eingerichtet."}</p>
      <ul className="grid gap-3 md:grid-cols-2">
        {daten.map((p) => {
          const Icon = p.ok === null ? CircleDashed : p.ok ? CheckCircle2 : CircleAlert;
          const farbe = p.ok === null ? "text-text-3" : p.ok ? "text-st-installation" : "text-[#f3c26b]";
          const inhalt = (
            <div className="flex gap-3">
              <Icon className={`mt-0.5 size-5 shrink-0 ${farbe}`} />
              <div className="min-w-0"><div className="font-medium">{p.titel}</div><p className="mt-0.5 text-sm text-text-2">{p.text}</p></div>
            </div>
          );
          return (
            <li key={p.code} className={`glass p-4 ${p.ok === false ? "border-[#f3c26b]/30" : ""}`}>
              {p.ziel ? <Link to={p.ziel} className="block hover:opacity-90">{inhalt}</Link> : inhalt}
            </li>
          );
        })}
      </ul>
      <Umstellung />
    </section>
  );
}

type AltlinkFolgen = { objekte: number; bestaetigt: number; vorgeschlagen: number; ohne_mail: number; stand: string };

/** Cutover from Cockpit: old /booking/ links stop working, so every live appointment gets its new link once. */
function Umstellung() {
  const admin = useIstAdmin();
  const [neu, setNeu] = useState(0);
  const { daten } = useDaten<AltlinkFolgen>(admin ? `umstellung/altlinks?_=${neu}` : null);
  const [frage, setFrage] = useState(false);
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  if (!admin || !daten) return null;
  const los = async () => {
    try {
      const r = await sende<{ objekte: number; bereit: number; blockiert: number }>("POST", "umstellung/altlinks", { stand: daten.stand });
      setMeldung({ gut: r.blockiert === 0, text: r.blockiert
        ? `${r.bereit} Mails im Postausgang, ${r.blockiert} blockiert – meist fehlt die Freigabe der Vorlage „Neuer Link“ oder eine Mail-Adresse.`
        : `${r.bereit} Mails stehen im Postausgang.` });
    } catch (e) { setMeldung({ gut: false, text: e instanceof ApiFehler ? e.message : "Das hat nicht geklappt." }); }
    setFrage(false); setNeu((x) => x + 1);
  };
  return (
    <div className="glass mt-6 p-5">
      <h2 className="font-semibold">Umstellung vom Cockpit: neue Links</h2>
      <p className="mt-1 max-w-2xl text-sm text-text-2">
        Die Links in Cockpit-Mails (termin.tli-tech.de/booking/…) gehen nach der Umstellung nicht mehr. Jedes Objekt mit einem kommenden Termin bekommt
        einmal eine Mail mit dem neuen Link (Vorlage „Neuer Link“). Wer trotzdem einen alten Link öffnet, sieht einen Hinweis mit Telefon und Mail.
        Erst senden, wenn das Cockpit keine Mails mehr verschickt und termin.tli-tech.de auf diese App zeigt.
      </p>
      <p className="mt-3 text-sm">{daten.objekte} Objekte · {daten.bestaetigt} bestätigt · {daten.vorgeschlagen} vorgeschlagen{daten.ohne_mail ? ` · ${daten.ohne_mail} ohne Mail-Adresse` : ""}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {!frage
          ? <button disabled={daten.objekte === 0} onClick={() => setFrage(true)} className="rounded-full border border-line px-4 py-2 text-sm text-text-2 hover:text-text disabled:opacity-40">Neue Links verschicken …</button>
          : <><button onClick={los} className="rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950">{daten.objekte} Mails in den Postausgang</button>
              <button onClick={() => setFrage(false)} className="rounded-full border border-line px-4 py-2 text-sm text-text-2">Abbrechen</button></>}
      </div>
      {meldung && <p role="status" className={`mt-3 text-sm ${meldung.gut ? "text-text-2" : "text-[#f3c26b]"}`}>{meldung.text}</p>}
    </div>
  );
}

function Formular({ bereich }: { bereich: string }) {
  const [neu, setNeu] = useState(0);
  const { daten, fehler } = useDaten<Daten>("einstellungen", neu);
  const [entwurf, setEntwurf] = useState<Record<string, unknown>>({});
  const [felder, setFelder] = useState<Record<string, string>>({});
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  const [speichert, setSpeichert] = useState(false);
  useEffect(() => { setEntwurf({}); setFelder({}); setMeldung(null); }, [bereich]);

  const liste = useMemo(() => (daten?.felder ?? []).filter((f) => f.bereich === bereich), [daten, bereich]);
  if (fehler) return <Fehler text={fehler} />;
  if (!daten) return <Laden />;
  if (!liste.length) return <Fehler text="Diesen Bereich gibt es nicht." />;
  const geaendert = Object.keys(entwurf).filter((p) => liste.some((f) => f.pfad === p));
  const wert = (f: Feld) => (f.pfad in entwurf ? entwurf[f.pfad] : f.wert);
  const setze = (p: string, v: unknown) => { setEntwurf((e) => ({ ...e, [p]: v })); setFelder((x) => { const { [p]: _, ...rest } = x; return rest; }); setMeldung(null); };

  // a number field holds the text as typed; the server gets a number (or the text, and says what is wrong)
  const alsWert = (p: string, v: unknown) => {
    const f = liste.find((x) => x.pfad === p);
    if (!f || (f.typ !== "zahl" && f.typ !== "ganz") || typeof v !== "string") return v;
    const t = v.trim().replace(",", ".");
    return t === "" ? null : Number.isNaN(Number(t)) ? v : Number(t);
  };
  async function speichern() {
    setSpeichert(true); setMeldung(null);
    try {
      const r = await sende<{ geaendert: string[] }>("PUT", "einstellungen", { erwartet_version: daten!.version, aenderungen: Object.fromEntries(geaendert.map((p) => [p, alsWert(p, entwurf[p])])) });
      setEntwurf({}); setNeu((x) => x + 1);
      setMeldung({ text: r.geaendert.length ? `Gespeichert: ${r.geaendert.length} Wert${r.geaendert.length > 1 ? "e" : ""}.` : "Nichts geändert.", gut: true });
    } catch (e) {
      if (e instanceof ApiFehler) { setFelder(e.felder); setMeldung({ text: e.message, gut: false }); if (e.code === "veraltet") setNeu((x) => x + 1); }
      else setMeldung({ text: "Das hat nicht geklappt.", gut: false });
    } finally { setSpeichert(false); }
  }

  const hinweise = daten.hinweise.filter((h) => liste.some((f) => f.pfad === h.pfad));
  return (
    <section className="pb-24">
      {bereich === "installation" && <p className="mb-5 rounded-xl border border-line px-4 py-3 text-sm text-text-2">Diese Werte liest erst der Installationsplaner (Etappe 2). Sie sind aus dem Cockpit übernommen und lassen sich schon pflegen.</p>}
      {bereich === "absender" && <LogoKarte />}
      {bereich === "aufwand" && <Erfahrungstabellen />}
      {bereich === "versand" && <M365Status />}
      {bereich === "versand" && <AnrufMeldung />}
      {hinweise.length > 0 && (
        <ul className="mb-5 grid gap-2">
          {hinweise.map((h) => <li key={h.text} className="rounded-xl border border-[#f3c26b]/30 bg-[#f3c26b]/[0.05] px-4 py-3 text-sm">{h.text}{h.ziel && <> <Link to={h.ziel} className="text-champagne-300">Öffnen →</Link></>}</li>)}
        </ul>
      )}
      <div className="glass grid gap-x-8 gap-y-6 p-5 sm:p-6 lg:grid-cols-2">
        {liste.map((f) => <Eingabe key={f.pfad} f={f} wert={wert(f)} fehler={felder[f.pfad]} geaendert={f.pfad in entwurf} setze={(v) => setze(f.pfad, v)} />)}
      </div>
      {bereich === "allgemein" && daten.weitere.length > 0 && (
        <details className="glass mt-6 p-5 text-sm">
          <summary className="cursor-pointer font-medium">Weitere gespeicherte Werte ({daten.weitere.length})</summary>
          <p className="mt-2 text-text-3">Aus dem Cockpit übernommen, ohne eigene Bedienung. Sie gehen beim Speichern nicht verloren.</p>
          <ul className="mt-3 grid gap-1 font-mono text-xs text-text-2">{daten.weitere.map((w) => <li key={w.pfad} className="break-all">{w.pfad} = {JSON.stringify(w.wert)}</li>)}</ul>
        </details>
      )}
      <div className="fixed inset-x-0 bottom-[4.5rem] z-20 px-4 lg:bottom-6 lg:left-[16.25rem]">
        <div className={`mx-auto flex max-w-3xl items-center gap-3 rounded-2xl border px-4 py-3 shadow-2xl backdrop-blur transition ${geaendert.length || meldung ? "border-line bg-ink-900/90 opacity-100" : "pointer-events-none border-transparent opacity-0"}`}>
          <p role="status" className={`min-w-0 flex-1 text-sm ${meldung && !meldung.gut ? "text-st-kritisch" : "text-text-2"}`}>
            {meldung?.text ?? `${geaendert.length} ungespeicherte Änderung${geaendert.length > 1 ? "en" : ""}`}
          </p>
          {geaendert.length > 0 && <>
            <button onClick={() => { setEntwurf({}); setFelder({}); setMeldung(null); }} className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-2 text-sm text-text-2 hover:text-text"><RotateCcw className="size-4" />Verwerfen</button>
            <button disabled={speichert} onClick={speichern} className="inline-flex items-center gap-1.5 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-50"><Save className="size-4" />Speichern</button>
          </>}
        </div>
      </div>
    </section>
  );
}

function Eingabe({ f, wert, fehler, geaendert, setze }: { f: Feld; wert: unknown; fehler?: string; geaendert: boolean; setze: (v: unknown) => void }) {
  const id = `f-${f.pfad}`;
  const kopf = (
    <div className="mb-1.5 flex items-baseline gap-2">
      <label htmlFor={id} className="text-sm font-medium">{f.label}</label>
      {geaendert && <span className="text-[11px] text-champagne-300">geändert</span>}
      {f.stufe === 2 && f.bereich !== "installation" && <span className="rounded-full border border-line px-2 text-[10px] text-text-3">Etappe 2</span>}
    </div>
  );
  const fuss = (
    <>
      {fehler && <p className="mt-1.5 text-sm text-st-kritisch">{fehler}</p>}
      {f.hilfe && <p className="mt-1.5 text-xs text-text-3">{f.hilfe}</p>}
      {f.standard !== null && f.standard !== "" && JSON.stringify(f.standard) !== JSON.stringify(wert) && f.typ !== "langtext" && (
        <button onClick={() => setze(f.standard)} className="mt-1 text-xs text-text-3 underline decoration-dotted hover:text-text-2">Standard: {anzeige(f.standard)}</button>
      )}
    </>
  );
  const rahmen = fehler ? "border-st-kritisch/60" : "";
  if (f.typ === "schalter") {
    const an = Boolean(wert);
    return (
      <div>
        <div className="flex items-center justify-between gap-4">
          {kopf}
          <button id={id} role="switch" aria-checked={an} onClick={() => setze(!an)}
            className={`relative h-7 w-12 shrink-0 rounded-full border transition ${an ? "border-champagne-400/60 bg-champagne-400/30" : "border-line bg-ink-900"}`}>
            <span className={`absolute top-0.5 size-5.5 rounded-full transition-all ${an ? "left-6 bg-champagne-200" : "left-0.5 bg-text-3"}`} />
          </button>
        </div>
        {fuss}
      </div>
    );
  }
  if (f.typ === "auswahl") {
    return (
      <div>
        {kopf}
        <select id={id} value={String(wert ?? "")} onChange={(e) => setze(e.target.value)}
          className="mt-2 w-full rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50 sm:text-sm">
          {(f.optionen ?? []).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
        {fuss}
      </div>
    );
  }
  if (f.typ === "wochentage") {
    const tage = (wert as number[]) ?? [];
    return (
      <div>
        {kopf}
        <div id={id} role="group" aria-label={f.label} className="flex flex-wrap gap-1.5">
          {WT.map((t, i) => {
            const an = tage.includes(i + 1);
            return <button key={t} aria-pressed={an} onClick={() => setze(an ? tage.filter((x) => x !== i + 1) : [...tage, i + 1].sort())}
              className={`size-10 rounded-full border text-sm ${an ? "border-champagne-400/60 bg-champagne-400/15 text-champagne-100" : "border-line text-text-3"}`}>{t}</button>;
          })}
        </div>
        {fuss}
      </div>
    );
  }
  if (f.typ === "langtext") {
    return <div className="lg:col-span-2">{kopf}<textarea id={id} rows={3} value={String(wert ?? "")} onChange={(e) => setze(e.target.value)} className={`${feld} ${rahmen} font-mono`} />{fuss}</div>;
  }
  const zahl = f.typ === "ganz" || f.typ === "zahl";
  return (
    <div>
      {kopf}
      <input id={id} value={wert === null || wert === undefined ? "" : typeof wert === "number" ? String(wert).replace(".", ",") : String(wert)} inputMode={zahl ? "decimal" : undefined}
        type={f.typ === "zeit" ? "time" : f.typ === "email" ? "email" : f.typ === "url" ? "url" : "text"}
        onChange={(e) => setze(e.target.value)}  // kept as typed („2,“ on the way to „2,5“); converted when saving
        placeholder={f.leer_ok ? "leer" : undefined} className={`${feld} ${rahmen} ${zahl ? "tabular sm:max-w-40" : ""}`} />
      {fuss}
    </div>
  );
}

function anzeige(v: unknown): string {
  if (typeof v === "boolean") return v ? "an" : "aus";
  if (Array.isArray(v)) return v.map((t) => WT[(t as number) - 1]).join(", ");
  return String(v).replace(".", ",");
}
