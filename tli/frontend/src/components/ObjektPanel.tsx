import { useEffect, useState, type ReactNode } from "react";
import { Building2, CalendarPlus, FileText, Info, Mail, Phone, X } from "lucide-react";
import InstallationKarte from "./InstallationKarte";
import ObjektAktionen from "./ObjektAktionen";
import ObjektVerlauf from "./ObjektVerlauf";
import { BuchungChip, Fehler, StatusChip } from "./ui";
import { useDaten, type ObjektDetail } from "../lib/api";
import { EIGENTUEMER, LEITUNGSWEG, PHASE_ERKUNDUNG, PHASE_INSTALLATION, VERLAUF, datum, uhr } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";

/** The object as one side panel, opened from any screen with ?objekt=<id>. */
const ROLLE: Record<string, string> = { haupt: "Ansprechpartner", vertreter: "Vertreter", eigentuemer: "Eigentümer", frueherer_kontakt: "Früherer Kontakt" };

export default function ObjektPanel({ id, schliessen }: { id: string; schliessen: () => void }) {
  const [neu, setNeu] = useState(0);
  const [alleVerlauf, setAlleVerlauf] = useState(false);
  const oeffne = useOeffneObjekt();
  useEffect(() => setAlleVerlauf(false), [id]);
  const { daten: o, fehler } = useDaten<ObjektDetail>(`objekte/${id}`, neu);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && schliessen();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [schliessen]);
  return (
    <div className="fixed inset-0 z-40 flex justify-end" role="dialog" aria-modal>
      <div className="absolute inset-0 bg-ink-950/70 backdrop-blur-sm" onClick={schliessen} />
      <div className="relative flex h-full w-full max-w-xl flex-col overflow-y-auto border-l border-line bg-ink-850 shadow-2xl" style={{ animation: "rise .35s ease both" }}>
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-line bg-ink-850/95 px-6 py-5 backdrop-blur">
          <div className="min-w-0">
            <div className="eyebrow">{o?.projekt ?? "Objekt"}</div>
            <h2 className="mt-1 truncate text-xl font-semibold tracking-tight">{o?.strasse ?? "…"}</h2>
            {o && <div className="text-sm text-text-2">{o.plz} {o.ort} · {o.we} WE</div>}
          </div>
          <button onClick={schliessen} className="rounded-full border border-line p-2 text-text-2 hover:text-text" aria-label="Schließen"><X className="size-4" /></button>
        </div>
        {fehler && <div className="p-6"><Fehler text={fehler} /></div>}
        {o && (
          <div className="grid grid-cols-[minmax(0,1fr)] gap-7 px-4 py-6 sm:px-6">
            <div className="flex flex-wrap items-center gap-3">
              <StatusChip status={o.status} />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl border border-line bg-white/[0.02] p-3">
                <div className="eyebrow">Erkundung</div>
                <div className="mt-1 text-sm font-medium">{PHASE_ERKUNDUNG[o.erkundung_status] ?? o.erkundung_status}</div>
              </div>
              <div className="rounded-xl border border-line bg-white/[0.02] p-3">
                <div className="eyebrow">Installation</div>
                <div className="mt-1 text-sm font-medium">{PHASE_INSTALLATION[o.installation_status ?? "gesperrt"] ?? o.installation_status}</div>
              </div>
            </div>

            {o.warum && (
              <div className="flex items-start gap-2.5 rounded-xl border border-[#f3c26b]/30 bg-[#f3c26b]/[0.06] p-3.5 text-sm">
                <Info className="mt-0.5 size-4 shrink-0 text-[#f3c26b]" /><span><span className="font-medium">Warum nichts passiert: </span>{o.warum}</span>
              </div>
            )}

            <ObjektAktionen o={o} neuLaden={() => setNeu((x) => x + 1)} />

            {o.gleicher_kontakt && o.gleicher_kontakt.gesamt > 0 && (
              <Abschnitt titel="Gleicher Kontakt – eine Sammelmail">
                <p className="-mt-1 mb-3 text-xs text-text-3">{o.gleicher_kontakt.gesamt} weitere Objekte haben dieselbe Mail-Adresse ({o.gleicher_kontakt.email}). Anfragen und Erinnerungen gehen ihnen gemeinsam in einer Mail zu.</p>
                <ul className="grid gap-1.5">
                  {o.gleicher_kontakt.objekte.map((x) => (
                    <li key={x.id}><button onClick={() => oeffne(x.id)} className="flex w-full min-w-0 items-center gap-3 rounded-lg border border-line px-3 py-2 text-left text-sm hover:border-champagne-400/40">
                      <span className="min-w-0 flex-1 truncate">{x.adresse}</span><span className="shrink-0 text-xs text-text-3">{x.we} WE</span><StatusChip status={x.status} />
                    </button></li>
                  ))}
                </ul>
                {o.gleicher_kontakt.gesamt > o.gleicher_kontakt.objekte.length && <p className="mt-2 text-xs text-text-3">… und {o.gleicher_kontakt.gesamt - o.gleicher_kontakt.objekte.length} weitere.</p>}
              </Abschnitt>
            )}

            <Abschnitt titel="Kontakte">
              <p className="-mt-1 mb-3 text-xs text-text-3">Eigentümer-Art: {EIGENTUEMER[o.eigentuemer_art] ?? o.eigentuemer_art}</p>
              <div className="grid gap-3">
                {o.kontakte.map((k, i) => (
                  <div key={i} className="rounded-xl border border-line bg-white/[0.02] p-4">
                    <div className="flex items-center justify-between gap-2">
                      <div className="font-medium">{k.name ?? k.firma ?? "—"}</div>
                      <span className="text-[11px] uppercase tracking-wider text-text-3">{ROLLE[k.rolle] ?? k.rolle}</span>
                    </div>
                    {k.firma && k.name && <div className="text-xs text-text-2">{k.firma}</div>}
                    <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-text-2">
                      {k.email && <a href={`mailto:${k.email}`} className="inline-flex items-center gap-1.5 hover:text-champagne-200"><Mail className="size-3.5" />{k.email}</a>}
                      {k.telefon && <a href={`tel:${k.telefon}`} className="inline-flex items-center gap-1.5 hover:text-champagne-200"><Phone className="size-3.5" />{k.telefon}</a>}
                    </div>
                  </div>
                ))}
              </div>
            </Abschnitt>

            <Abschnitt titel="Erkundung">
                {o.erkundungen.length === 0 && (
                  <p className="text-sm text-text-2">
                    {o.erkundung_status === "nicht_noetig" ? "Ohne Erkundung freigegeben." : (() => {
                      const b = o.buchungen.find((x) => x.art === "erkundung" && ["bestaetigt", "vorgeschlagen"].includes(x.status));
                      return b ? `Noch kein Ergebnis. ${b.status === "bestaetigt" ? "Termin" : "Vorschlag"}: ${datum(b.beginnt)} ${uhr(b.beginnt)} · ${b.ressource}.` : "Noch kein Ergebnis und kein Termin.";
                    })()}
                  </p>
                )}
                {o.erkundungen.map((e, i) => (
                  <dl key={i} className="grid grid-cols-2 gap-3 rounded-xl border border-line bg-white/[0.02] p-4 text-sm sm:grid-cols-4">
                    <Wert k="Leitungsweg" v={e.leitungsweg ? LEITUNGSWEG[e.leitungsweg] ?? e.leitungsweg : "—"} />
                    <Wert k="Geschosse" v={e.geschosse ?? "—"} />
                    <Wert k="WE bestätigt" v={e.we_bestaetigt ?? "—"} />
                    <Wert k="Aufwand" v={e.aufwand_stunden != null ? `${e.aufwand_stunden} h` : "—"} />
                    {e.aufwand_vorschlag != null && <Wert k={e.aufwand_vorschlag_quelle === "erfahrung" ? "Erfahrung" : "Faustformel"} v={`${e.aufwand_vorschlag} h`} />}
                    {(e.zugang_keller != null) && <Wert k="Zugang" v={[e.zugang_keller && "Keller", e.zugang_treppenhaus && "Treppenhaus", e.zugang_wohnung && "Wohnungen"].filter(Boolean).join(", ") || "keiner"} />}
                    {e.erfasst_von && <Wert k="Erfasst" v={`${e.erfasst_von}${e.erfasst_ueber === "tageslink" ? " · Handy" : ""}`} />}
                    {e.notiz && <div className="col-span-full text-xs text-text-2">{e.notiz}</div>}
                  </dl>
                ))}
              </Abschnitt>

            <Abschnitt titel="Installation">
              <InstallationKarte objektId={o.id} neuLaden={() => setNeu((x) => x + 1)} />
            </Abschnitt>

            <Abschnitt titel="Termine">
              {o.buchungen.length === 0 ? <p className="text-sm text-text-3">Noch kein Termin.</p> : (
                <ul className="grid gap-2">
                  {o.buchungen.map((b) => (
                    <li key={b.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-white/[0.02] px-4 py-3 text-sm">
                      <span><span className="capitalize">{b.art}</span> · {datum(b.beginnt)} {uhr(b.beginnt)} · <span className="text-text-2">{b.ressource}</span></span>
                      <span className="flex items-center gap-3">
                        {b.status === "bestaetigt" && <>
                          <a href={`/api/v1/buchungen/${b.id}/termin.ics`} download className="inline-flex items-center gap-1 text-xs text-champagne-300 hover:text-champagne-100"><CalendarPlus className="size-3.5" />ICS</a>
                          <a href={`/api/v1/buchungen/${b.id}/info-blatt`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-champagne-300 hover:text-champagne-100"><FileText className="size-3.5" />Info-Blatt</a>
                        </>}
                        <BuchungChip status={b.status} />
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Abschnitt>

            <Abschnitt titel="Mails und Anrufe">
              <ObjektVerlauf objektId={o.id} neu={neu} />
            </Abschnitt>

            <Abschnitt titel="Verlauf">
              <ol className="relative ml-1 border-l border-line pl-5">
                {(alleVerlauf ? o.verlauf : o.verlauf.slice(0, 25)).map((v, i) => (
                  <li key={i} className="relative pb-3 text-sm last:pb-0">
                    <span className="absolute -left-[24.5px] top-2 size-1.5 rounded-full bg-text-3" />
                    <div className="text-text">{VERLAUF[v.art] ?? v.art.replaceAll("_", " ")}</div>
                    <div className="text-xs text-text-3">{datum(v.zeit)} {uhr(v.zeit)} · {v.akteur}{v.quelle === "cockpit" ? " · Cockpit" : ""}</div>
                  </li>
                ))}
              </ol>
              {o.verlauf.length > 25 && !alleVerlauf && <button onClick={() => setAlleVerlauf(true)} className="mt-3 text-sm text-champagne-300 hover:text-champagne-100">Alle {o.verlauf.length} Einträge zeigen</button>}
            </Abschnitt>

            {Object.keys(o.extern_felder).length > 0 && (
              <Abschnitt titel={<span className="inline-flex items-center gap-2"><Building2 className="size-4" />OXG-Liste {o.extern_id ? `· ${o.extern_id}` : ""}</span>}>
                <dl className="grid grid-cols-1 gap-x-6 gap-y-2 rounded-xl border border-line bg-white/[0.02] p-4 text-xs sm:grid-cols-2">
                  {Object.entries(o.extern_felder).map(([k, v]) => (
                    <div key={k} className="flex justify-between gap-3 border-b border-line/50 py-1"><dt className="text-text-3">{k}</dt><dd className="text-right text-text-2">{String(v)}</dd></div>
                  ))}
                </dl>
              </Abschnitt>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function Abschnitt({ titel, children }: { titel: ReactNode; children: ReactNode }) {
  return <section><h3 className="eyebrow mb-3">{titel}</h3>{children}</section>;
}
function Wert({ k, v }: { k: string; v: ReactNode }) {
  return <div><dt className="text-[11px] text-text-3">{k}</dt><dd className="mt-0.5 font-medium">{v}</dd></div>;
}
