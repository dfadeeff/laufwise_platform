import { useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, Check, ExternalLink, Eye, FileSpreadsheet, Plus, Power, Trash2 } from "lucide-react";
import { Fehler, Karte, Seitenkopf } from "../components/ui";
import { sende, useDaten } from "../lib/api";
import { relativ } from "../lib/format";
import { NurAdmin, useIstAdmin } from "../lib/rolle";

type Regel = { spalte: string; feld: string; format: string; eigen?: boolean };
type Zeile = { objekt_id: string; adresse: string; feld: string; spalte: string; zelle: string; ist: string | null; soll: string | null; urteil: string };
type Vorschau = { zugriff?: "schreiben" | "lesen" | "unbekannt"; zaehler: Record<string, number>; objekte: number; neue_spalten: Record<string, string>; zeilen: Zeile[] };
type Ziel = {
  id: string; version: number; name: string; web_url: string; blatt: string; anker_spalte: string; regeln: Regel[];
  farben: Record<string, string>; farben_aktiv: boolean; aktiv: boolean; vorschau: Vorschau | null; vorschau_am: string | null;
  vorschau_frisch: boolean; gelesen_am: string | null; geschrieben_am: string | null; letzter_fehler: string | null; konflikte_offen: number;
};
type Meta = {
  verbunden: boolean; eingeschaltet: boolean; formate: Record<string, string>; standard: Regel[];
  felder: { feld: string; label: string; formate: string[] }[]; bedeutungen: { wert: string; text: string; farbe: string }[];
};
type Konflikt = { id: string; version: number; datei: string; blatt: string; web_url: string; objekt_id: string; adresse: string; feld: string; spalte: string; zelle: string; ist: string | null; soll: string | null };
type Geschrieben = { zeit: string; objekt_id: string | null; vorher: string | null; nachher: string | null; datei: string; zelle: string; spalte: string };

const URTEIL: Record<string, string> = {
  schreiben: "wird eingetragen", unveraendert: "steht schon so da", konflikt: "Konflikt: in Excel steht etwas anderes",
  behalten: "Excel bleibt (entschieden)", formel: "Formel – wird nie beschrieben", fremd: "Eintrag von Hand – bleibt",
  zeile_unklar: "Zeile nicht eindeutig", spalte_fehlt: "Spalte fehlt", hoeher: "Liste weiter – Farbe bleibt", design: "Tabellen-/Regel-Design – bleibt",
};
const ROT = new Set(["konflikt", "zeile_unklar", "spalte_fehlt", "formel"]);
const feld = "rounded-xl border border-line bg-ink-850 px-3 py-2 text-sm";

function Wert({ v, farbe }: { v: string | null; farbe: boolean }) {
  if (farbe) return v ? <span className="inline-flex items-center gap-1"><span className="size-3 rounded-sm border border-white/20" style={{ background: v }} />{v}</span> : <span className="text-text-3">(keine Farbe)</span>;
  return v ? <span>„{v}“</span> : <span className="text-text-3">(leer)</span>;
}

export default function Excel() {
  const [neu, setNeu] = useState(0);
  const auf = () => setNeu((x) => x + 1);
  const { daten: meta } = useDaten<Meta>("excel/meta", neu);
  const { daten: ziele, fehler } = useDaten<Ziel[]>("excel/ziele", neu);
  const { daten: konflikte } = useDaten<Konflikt[]>("excel/konflikte", neu);
  const { daten: geschrieben } = useDaten<Geschrieben[]>("excel/geschrieben?limit=20", neu);

  return (
    <>
      <Seitenkopf eyebrow="Daten" titel="Excel-Listen"
        unter="Status und Termine stehen in den Listen im SharePoint – dort, wo die Disposition sie ohnehin ansieht. Eingetragen wird nur in leere Zellen oder in die Spalten des Assistenten; was jemand von Hand eingetragen oder gefärbt hat, bleibt und landet hier als Frage." />
      {fehler && <Fehler text={fehler} />}
      {meta && (!meta.verbunden || !meta.eingeschaltet) && (
        <div className="glass mb-5 flex items-start gap-3 p-4 text-sm text-text-2">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-champagne-300" />
          <div>{!meta.verbunden ? "Microsoft 365 ist noch nicht verbunden (App-Registrierung bei TLI). Listen lassen sich erst danach hinzufügen und lesen."
            : <>Das Zurückschreiben ist für alle Listen ausgeschaltet. <Link to="/einstellungen" className="text-champagne-200">In den Einstellungen einschalten</Link> – danach je Liste mit Vorschau.</>}</div>
        </div>
      )}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,380px)]">
        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-5">
          {meta && <NurAdmin><NeueListe meta={meta} fertig={auf} /></NurAdmin>}
          {ziele?.length === 0 && <div className="glass p-6 text-sm text-text-2">Noch keine Liste eingetragen.</div>}
          {meta && ziele?.map((z) => <NurAdmin key={z.id} hinweis={false}><ZielKarte z={z} meta={meta} geaendert={auf} /></NurAdmin>)}
        </div>
        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-5">
          <Konflikte liste={konflikte ?? []} geaendert={auf} />
          <Karte titel="Zuletzt eingetragen">
            {!geschrieben?.length && <p className="text-sm text-text-3">Noch nichts eingetragen.</p>}
            <ul className="grid gap-2 text-sm">
              {geschrieben?.map((g, i) => (
                <li key={i} className="min-w-0">
                  <div className="truncate text-xs text-text-3">{relativ(g.zeit)} · {g.datei} · {g.zelle} ({g.spalte})</div>
                  <div className="break-words"><Wert v={g.vorher} farbe={g.spalte === "Zeilenfarbe"} /> → <Wert v={g.nachher} farbe={g.spalte === "Zeilenfarbe"} /></div>
                </li>
              ))}
            </ul>
          </Karte>
        </div>
      </div>
    </>
  );
}

function NeueListe({ meta, fertig }: { meta: Meta; fertig: () => void }) {
  const [url, setUrl] = useState("");
  const [datei, setDatei] = useState<{ name: string; blaetter: string[] } | null>(null);
  const [blatt, setBlatt] = useState("");
  const [anker, setAnker] = useState("OXG Object ID");
  const [meldung, setMeldung] = useState<string | null>(null);
  const [sendet, setSendet] = useState(false);
  const tun = async (f: () => Promise<void>) => { setSendet(true); setMeldung(null); try { await f(); } catch (e) { setMeldung((e as Error).message); } finally { setSendet(false); } };
  return (
    <Karte titel="Liste hinzufügen">
      <p className="mb-3 text-sm text-text-2">Den Freigabelink der Datei aus SharePoint einfügen. Die App liest danach das gewählte Blatt; die Zeile eines Objekts findet sie über die Ankerspalte, auch wenn jemand sortiert.</p>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input value={url} onChange={(e) => { setUrl(e.target.value); setDatei(null); }} placeholder="https://….sharepoint.com/…" className={`${feld} min-w-0 flex-1`} disabled={!meta.verbunden} />
        <button disabled={!meta.verbunden || sendet || url.length < 8} onClick={() => tun(async () => { const d = await sende<{ name: string; blaetter: string[] }>("POST", "excel/aufloesen", { url }); setDatei(d); setBlatt(d.blaetter[0] ?? ""); })}
          className="rounded-full border border-line px-4 py-2 text-sm disabled:opacity-40">Datei prüfen</button>
      </div>
      {datei && (
        <div className="mt-3 grid gap-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
          <label className="grid gap-1 text-xs text-text-3">Blatt in „{datei.name}“<select value={blatt} onChange={(e) => setBlatt(e.target.value)} className={feld}>{datei.blaetter.map((b) => <option key={b}>{b}</option>)}</select></label>
          <label className="grid gap-1 text-xs text-text-3">Ankerspalte<input value={anker} onChange={(e) => setAnker(e.target.value)} className={feld} /></label>
          <button disabled={sendet || !blatt} onClick={() => tun(async () => { await sende("POST", "excel/ziele", { url, blatt, anker_spalte: anker }); setUrl(""); setDatei(null); fertig(); })}
            className="rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-40">Hinzufügen</button>
        </div>
      )}
      {meldung && <p role="status" className="mt-2 text-sm text-[#ff9d9d]">{meldung}</p>}
    </Karte>
  );
}

function ZielKarte({ z, meta, geaendert }: { z: Ziel; meta: Meta; geaendert: () => void }) {
  const [offen, setOffen] = useState(false);
  const [regeln, setRegeln] = useState<Regel[]>(z.regeln);
  const [anker, setAnker] = useState(z.anker_spalte);
  const [farben, setFarben] = useState<Record<string, string>>(z.farben);
  const [farbenAktiv, setFarbenAktiv] = useState(z.farben_aktiv);
  const [meldung, setMeldung] = useState<string | null>(null);
  const [sendet, setSendet] = useState(false);
  const formate = (f: string) => meta.felder.find((x) => x.feld === f)?.formate ?? ["text"];
  const tun = async (f: () => Promise<unknown>, ok?: string) => {
    setSendet(true); setMeldung(null);
    try { await f(); if (ok) setMeldung(ok); geaendert(); } catch (e) { setMeldung((e as Error).message); } finally { setSendet(false); }
  };
  const v = z.vorschau;
  const neueSpalten = Object.entries(v?.neue_spalten ?? {});
  return (
    <div className="glass p-4 sm:p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2"><FileSpreadsheet className="size-4 shrink-0 text-champagne-300" /><span className="truncate font-medium">{z.name}</span></div>
          <div className="mt-0.5 text-xs text-text-3">Blatt „{z.blatt}“ · Anker „{z.anker_spalte}“{z.gelesen_am ? ` · gelesen ${relativ(z.gelesen_am)}` : ""}{z.geschrieben_am ? ` · zuletzt eingetragen ${relativ(z.geschrieben_am)}` : ""}</div>
        </div>
        <div className="flex items-center gap-2">
          {z.konflikte_offen > 0 && <span className="rounded-full bg-[#ffb86b]/15 px-2.5 py-1 text-xs text-[#ffcf99]">{z.konflikte_offen} {z.konflikte_offen === 1 ? "Frage" : "Fragen"}</span>}
          <span className={`rounded-full px-2.5 py-1 text-xs ${z.aktiv ? "bg-st-installation/15 text-st-installation" : "bg-white/5 text-text-3"}`}>{z.aktiv ? "schreibt zurück" : "aus"}</span>
          <a href={z.web_url} target="_blank" rel="noreferrer" aria-label="In Excel öffnen" className="rounded-full p-1.5 text-text-3 hover:text-text"><ExternalLink className="size-4" /></a>
        </div>
      </div>
      {z.letzter_fehler && <p className="mt-3 rounded-xl border border-[#ff6b6b]/30 bg-[#ff6b6b]/5 p-3 text-sm text-[#ffb3b3]">{z.letzter_fehler}</p>}

      <div className="mt-4 flex flex-wrap gap-2">
        <button onClick={() => setOffen(!offen)} className="rounded-full border border-line px-4 py-2 text-[13px]">{offen ? "Zuordnung schließen" : "Zuordnung und Farben"}</button>
        <button disabled={sendet || !meta.verbunden} onClick={() => tun(() => sende("POST", `excel/ziele/${z.id}/vorschau`), "Die Vorschau ist da. Sie schreibt nichts und gilt 24 Stunden.")}
          className="inline-flex items-center gap-1.5 rounded-full border border-line px-4 py-2 text-[13px] disabled:opacity-40"><Eye className="size-3.5" />{sendet ? "Excel wird gelesen …" : "Vorschau ansehen"}</button>
        {neueSpalten.length > 0 && (
          <button disabled={sendet || !z.vorschau_frisch} onClick={() => tun(() => sende("POST", `excel/ziele/${z.id}/spalten`, { version: z.version }), "Die Spalten sind angelegt.")}
            className="inline-flex items-center gap-1.5 rounded-full border border-champagne-400/50 px-4 py-2 text-[13px] text-champagne-100 disabled:opacity-40"><Plus className="size-3.5" />Spalten anlegen ({neueSpalten.map(([s, a]) => `${s} → ${a.replace(/1$/, "")}`).join(", ")})</button>
        )}
        <button disabled={sendet || (!z.aktiv && (!z.vorschau_frisch || neueSpalten.length > 0))}
          title={!z.aktiv && !z.vorschau_frisch ? "Erst die Vorschau zu den aktuellen Regeln ansehen." : undefined}
          onClick={() => tun(() => sende("POST", `excel/ziele/${z.id}/schalten`, { version: z.version, aktiv: !z.aktiv }),
            z.aktiv ? "Ausgeschaltet. In diese Datei wird nichts mehr eingetragen." : "Eingeschaltet. Neue Stände stehen innerhalb weniger Minuten in der Liste.")}
          className={`inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-[13px] font-medium disabled:opacity-40 ${z.aktiv ? "border border-line" : "bg-champagne-300 text-ink-950"}`}>
          <Power className="size-3.5" />{z.aktiv ? "Zurückschreiben ausschalten" : "Zurückschreiben einschalten"}</button>
      </div>
      {meldung && <p role="status" className="mt-3 text-sm text-text-2">{meldung}</p>}

      {offen && (
        <div className="mt-4 grid gap-4 border-t border-line pt-4">
          <label className="grid gap-1 text-xs text-text-3 sm:max-w-xs">Ankerspalte (Kopf in Zeile 1)<input value={anker} onChange={(e) => setAnker(e.target.value)} className={feld} /></label>
          <div className="grid gap-2">
            <div className="text-xs text-text-3">Zuordnung · Spalten mit „(Assistent)“ gehören dem Assistenten; in alle anderen trägt er nur in leere Zellen ein.</div>
            {regeln.map((r, i) => (
              <div key={i} className="grid grid-cols-[minmax(0,1fr)_auto] gap-2 sm:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)_auto]">
                <input aria-label="Spalte in Excel" value={r.spalte} onChange={(e) => setRegeln(regeln.map((x, j) => j === i ? { ...x, spalte: e.target.value } : x))} placeholder="Spaltenkopf wie in Excel" className={`${feld} min-w-0`} />
                <button aria-label="Zuordnung entfernen" onClick={() => setRegeln(regeln.filter((_, j) => j !== i))} className="rounded-full p-2 text-text-3 hover:text-text sm:order-last"><Trash2 className="size-4" /></button>
                <select aria-label="Systemfeld" value={r.feld} onChange={(e) => setRegeln(regeln.map((x, j) => j === i ? { ...x, feld: e.target.value, format: formate(e.target.value)[0] } : x))} className={`${feld} col-span-2 min-w-0 sm:col-span-1`}>
                  {meta.felder.map((f) => <option key={f.feld} value={f.feld}>{f.label}</option>)}
                </select>
                <select aria-label="Format" value={r.format} onChange={(e) => setRegeln(regeln.map((x, j) => j === i ? { ...x, format: e.target.value } : x))} className={`${feld} col-span-2 min-w-0 sm:col-span-1`}>
                  {formate(r.feld).map((f) => <option key={f} value={f}>{meta.formate[f]}</option>)}
                </select>
              </div>
            ))}
            <button onClick={() => setRegeln([...regeln, { spalte: "", feld: "erkundung_termin", format: "datum" }])} className="inline-flex w-fit items-center gap-1 text-sm text-champagne-200"><Plus className="size-3.5" />Spalte hinzufügen</button>
          </div>
          <div className="grid gap-2">
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={farbenAktiv} onChange={(e) => setFarbenAktiv(e.target.checked)} />Zeilen nach Status einfärben (Legende von TLI)</label>
            {farbenAktiv && meta.bedeutungen.map((b) => (
              <label key={b.wert} className="flex flex-wrap items-center gap-2 text-sm">
                <span className="size-4 rounded border border-white/20" style={{ background: farben[b.wert] ?? b.farbe }} />
                <span className="w-48 text-text-2">{b.text}</span>
                <input value={farben[b.wert] ?? b.farbe} onChange={(e) => setFarben({ ...farben, [b.wert]: e.target.value })} className={`${feld} w-28 font-mono`} />
              </label>
            ))}
            {farbenAktiv && <p className="text-xs text-text-3">Eine Zeile geht nie auf eine niedrigere Farbe zurück. Von Hand anders gefärbte Zeilen bleiben und werden zur Frage; einzeln gefärbte Zellen werden ausgespart; Tabellen- und Regel-Design wird nie überfärbt.</p>}
          </div>
          <div><button disabled={sendet} onClick={() => tun(() => sende("PUT", `excel/ziele/${z.id}/regeln`, { version: z.version, anker_spalte: anker, regeln, farben, farben_aktiv: farbenAktiv }),
            "Gespeichert. Das Zurückschreiben ist jetzt aus – Vorschau ansehen, dann wieder einschalten.")}
            className="rounded-full bg-champagne-300 px-4 py-2 text-[13px] font-medium text-ink-950 disabled:opacity-40">Zuordnung speichern</button></div>
        </div>
      )}

      {v && (
        <div className="mt-4 border-t border-line pt-4">
          <div className="mb-2 text-xs text-text-3">Vorschau {z.vorschau_am ? relativ(z.vorschau_am) : ""} · {v.objekte} Objekte in der Liste{!z.vorschau_frisch && " · veraltet"}
            {v.zugriff && <> · Zugriff: <span className={v.zugriff === "schreiben" ? "text-st-installation" : v.zugriff === "lesen" ? "text-[#8ec5ff]" : ""}>{v.zugriff === "schreiben" ? "lesen und schreiben" : v.zugriff === "lesen" ? "nur lesen" : "unbekannt"}</span></>}</div>
          {v.zugriff === "lesen" && <p className="mb-3 rounded-lg border border-st-kritisch/30 bg-st-kritisch/[0.05] px-3 py-2 text-xs text-[#ffb3b3]">Das Konto darf diese Datei nur lesen. Bitte die Datei mit Bearbeitungsrecht freigeben und danach die Vorschau neu ansehen – vorher lässt sich das Zurückschreiben nicht einschalten.</p>}
          <div className="mb-3 flex flex-wrap gap-2">
            {Object.entries(v.zaehler).map(([k, n]) => (
              <span key={k} className={`rounded-full px-2.5 py-1 text-xs ${ROT.has(k.replace("farbe_", "")) ? "bg-[#ff6b6b]/10 text-[#ffb3b3]" : "bg-white/5 text-text-2"}`}>
                {k.startsWith("farbe_") ? "Farbe: " : ""}{URTEIL[k.replace("farbe_", "")] ?? k} · {n}</span>
            ))}
          </div>
          <ul className="grid max-h-80 gap-1.5 overflow-auto text-sm">
            {v.zeilen.slice(0, 60).map((x, i) => (
              <li key={i} className="min-w-0 break-words">
                <span className="text-text-3">{x.zelle} {x.spalte}:</span> <Wert v={x.ist} farbe={x.feld === "zeilenfarbe"} /> → <Wert v={x.soll} farbe={x.feld === "zeilenfarbe"} />
                <span className={`ml-2 text-xs ${ROT.has(x.urteil) ? "text-[#ffb3b3]" : "text-text-3"}`}>{URTEIL[x.urteil] ?? x.urteil}</span>
                <span className="block truncate text-xs text-text-3">{x.adresse}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function Konflikte({ liste, geaendert }: { liste: Konflikt[]; geaendert: () => void }) {
  const admin = useIstAdmin();
  const [wahl, setWahl] = useState<Set<string>>(new Set());
  const [meldung, setMeldung] = useState<string | null>(null);
  const entscheiden = async (aktion: string, ids: string[]) => {
    setMeldung(null);
    try {
      await sende("POST", "excel/konflikte/entscheiden", { aktion, versionen: Object.fromEntries(liste.filter((k) => ids.includes(k.id)).map((k) => [k.id, k.version])) });
      setWahl(new Set()); geaendert();
    } catch (e) { setMeldung((e as Error).message); }
  };
  return (
    <Karte titel={`Fragen aus Excel (${liste.length})`}>
      {liste.length === 0 && <p className="text-sm text-text-3">Keine. Steht in Excel schon etwas anderes, fragt das System hier nach, statt zu überschreiben.</p>}
      {wahl.size > 0 && (
        <div className="mb-3 flex flex-wrap gap-2">
          <button onClick={() => entscheiden("excel_behalten", [...wahl])} className="rounded-full border border-line px-3 py-1.5 text-xs">{wahl.size} × Excel behalten</button>
          {admin && <button onClick={() => entscheiden("ueberschreiben", [...wahl])} className="rounded-full border border-champagne-400/50 px-3 py-1.5 text-xs text-champagne-100">{wahl.size} × Überschreiben</button>}
        </div>
      )}
      <ul className="grid gap-3">
        {liste.slice(0, 100).map((k) => (
          <li key={k.id} className="flex min-w-0 gap-2.5 text-sm">
            <input type="checkbox" aria-label={`${k.adresse} auswählen`} checked={wahl.has(k.id)} className="mt-1"
              onChange={(e) => { const w = new Set(wahl); if (e.target.checked) w.add(k.id); else w.delete(k.id); setWahl(w); }} />
            <div className="min-w-0 flex-1">
              <Link to={`?objekt=${k.objekt_id}`} className="block truncate font-medium hover:text-champagne-200">{k.adresse}</Link>
              <div className="text-xs text-text-3">{k.datei} · {k.zelle} ({k.spalte})</div>
              <div className="mt-0.5 break-words">In Excel <Wert v={k.ist} farbe={k.feld === "zeilenfarbe"} />, das System würde <Wert v={k.soll} farbe={k.feld === "zeilenfarbe"} /> setzen.</div>
              <div className="mt-1.5 flex gap-2">
                <button onClick={() => entscheiden("excel_behalten", [k.id])} className="inline-flex items-center gap-1 rounded-full border border-line px-3 py-1 text-xs"><Check className="size-3" />Excel behalten</button>
                {admin && <button onClick={() => entscheiden("ueberschreiben", [k.id])} className="rounded-full border border-champagne-400/50 px-3 py-1 text-xs text-champagne-100">Überschreiben</button>}
              </div>
            </div>
          </li>
        ))}
      </ul>
      {meldung && <p role="status" className="mt-2 text-sm text-[#ff9d9d]">{meldung}</p>}
    </Karte>
  );
}
