import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertTriangle, ArrowRight, Check, ClipboardList, Inbox, ListChecks, PhoneCall, ScanSearch, Sparkles, LifeBuoy, HardHat, FileSpreadsheet, Users } from "lucide-react";
import { Karte as AnrufKarte } from "./Anrufliste";
import FallKarte from "../components/FallKarte";
import InstallationKarte from "../components/InstallationKarte";
import { Karte, Laden, Fehler } from "../components/ui";
import { useDaten, type Heute as HeuteT, type Uebersicht as UebersichtT } from "../lib/api";
import FiberPipeline from "../components/FiberPipeline";
import { FaserLinie } from "../components/Faser";
import { useIch } from "../lib/rolle";

function gruss(d: Date) {
  const h = d.getHours();
  return h < 11 ? "Guten Morgen" : h < 18 ? "Guten Tag" : "Guten Abend";
}
import { anz, n, tagLang, uhr } from "../lib/format";
import { useOeffneObjekt } from "../lib/objekt";

const morgen = (iso: string) => { const d = new Date(`${iso}T12:00:00`); d.setDate(d.getDate() + 1); return d.toISOString().slice(0, 10); };

/** „Was muss ich heute tun?“ Every card shows only when there is something to do. */
export default function Heute() {
  const [neu, setNeu] = useState(0);
  const [anrufMeldung, setAnrufMeldung] = useState<string | null>(null);
  const [params] = useSearchParams();
  const projekt = params.get("projekt");
  const { daten: h, fehler } = useDaten<HeuteT>(projekt ? `heute?projekt_id=${projekt}` : "heute", neu);
  const { daten: u } = useDaten<UebersichtT>(projekt ? `uebersicht?projekt_id=${projekt}` : "uebersicht");
  const ich = useIch();
  const vorname = ich?.name && !ich.name.startsWith("Lokal") ? ich.name.split(" ")[0] : "TLI";
  const oeffne = useOeffneObjekt();
  const neuLaden = () => setNeu((x) => x + 1);

  if (fehler) return <Fehler text={fehler} />;
  if (!h) return <Laden />;
  const nichts = h.antworten_gesamt + h.anrufe_gesamt + h.unzugeordnet + h.ergebnisse_fehlen + h.erkundungen_heute.length
    + h.installationen_heute.length + h.support_offen + h.postausgang_wartet + h.fehlt.length + h.excel_fragen + h.assistent_offen === 0;

  return (
    <>
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="eyebrow">Heute · {tagLang(new Date(`${h.datum}T12:00:00`))}</div>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{gruss(new Date())}, <span className="gold-text">{vorname}</span></h1>
          <p className="mt-2 max-w-2xl text-sm text-text-2">Antworten entscheiden, anrufen, Ergebnisse nachtragen – in dieser Reihenfolge.</p>
        </div>
        <div className="grid grid-cols-3 gap-2 text-center sm:flex sm:gap-3">
          <Zahl titel="Entscheiden" wert={h.antworten_gesamt} ziel="/klaerfaelle?nur=antworten" />
          <Zahl titel="Anrufen" wert={h.anrufe_gesamt} ziel="/anrufliste" />
          <Zahl titel="Zusagen diese Woche" wert={h.zusagen_woche} />
        </div>
      </div>

      <FaserLinie className="-mt-4 mb-6 opacity-80" />
      {u && <div className="mb-6"><FiberPipeline status={u.status} /></div>}

      {h.fehlt.length > 0 && (
        <div className="mb-6 grid gap-2">
          {h.fehlt.map((x) => (
            <div key={x.code} className="flex items-start gap-3 rounded-xl border border-st-klaerung/30 bg-st-klaerung/[0.06] p-3.5 text-sm">
              <AlertTriangle className="mt-0.5 size-4 shrink-0 text-[#f3c26b]" />
              <span className="flex-1">{x.satz}</span>
              {x.ziel && <Link to={x.ziel} className="shrink-0 text-champagne-200">Ansehen</Link>}
            </div>
          ))}
        </div>
      )}

      {nichts && (
        <div className="glass mb-6 flex flex-col items-center gap-3 p-10 text-center">
          <Sparkles className="size-6 text-champagne-300" />
          <div className="text-lg font-medium">Alles erledigt – nichts wartet auf Sie.</div>
        </div>
      )}

      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-6">
          {h.antworten_gesamt > 0 && (
            <section>
              <Kopf icon={ListChecks} titel="Antworten entscheiden" zahl={h.antworten_gesamt} ziel="/klaerfaelle?nur=antworten" text={`Alle ${anz(h.antworten_gesamt, "Klärfall", "Klärfälle")}`} />
              <div className="grid grid-cols-[minmax(0,1fr)] gap-3">{h.antworten.map((f) => <FallKarte key={`${f.id}-${f.version}`} f={f} geaendert={neuLaden} />)}</div>
              {(h.klaerfaelle_gesperrt > 0 || h.klaerfaelle_zurueckgestellt > 0) && (
                <p className="mt-3 text-xs text-text-3">
                  Nicht in dieser Liste: {h.klaerfaelle_zurueckgestellt > 0 && <Link to="/klaerfaelle?ansicht=zurueckgestellt" className="underline decoration-line underline-offset-2">{h.klaerfaelle_zurueckgestellt} zurückgestellt</Link>}
                  {h.klaerfaelle_zurueckgestellt > 0 && h.klaerfaelle_gesperrt > 0 && " · "}
                  {h.klaerfaelle_gesperrt > 0 && <Link to="/klaerfaelle?ansicht=gesperrt" className="underline decoration-line underline-offset-2">{h.klaerfaelle_gesperrt} bei gesperrten Objekten</Link>}
                </p>
              )}
            </section>
          )}
        </div>

        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-6">
          {h.anrufe_gesamt > 0 && (
            <section>
              <Kopf icon={PhoneCall} titel="Anrufen" zahl={h.anrufe_gesamt} ziel="/anrufliste" text="Zur Anrufliste" />
              <div className="grid grid-cols-[minmax(0,1fr)] gap-3">
                {anrufMeldung && <p role="status" className="text-sm text-text-2">{anrufMeldung}</p>}
                {h.anrufe.slice(0, 3).map((g) => <AnrufKarte key={g.telefon ?? g.eintraege[0].objekt_id} g={g} geaendert={(m) => { setAnrufMeldung(m ?? null); neuLaden(); }} />)}
              </div>
              {h.anrufe_ohne_telefon > 0 && <p className="mt-2 text-xs text-text-3">{h.anrufe_ohne_telefon} davon ohne Telefonnummer.</p>}
            </section>
          )}

          {h.installationen_heute.length > 0 && <ImEinsatz liste={h.installationen_heute} neuLaden={neuLaden} />}

          {(h.erkundungen_heute.length > 0 || h.ergebnisse_fehlen > 0 || h.erkundungen_morgen > 0) && (
            <Karte titel={<span className="inline-flex items-center gap-2"><ScanSearch className="size-4 text-st-erkundung" />Erkundungen</span>}>
              {h.erkundungen_heute.length > 0 ? (
                <ul className="grid grid-cols-[minmax(0,1fr)] gap-2">
                  {h.erkundungen_heute.map((e) => (
                    <li key={e.objekt_id} className="flex items-center gap-3 text-sm">
                      <span className="tabular w-24 shrink-0 text-text-2">{uhr(e.beginnt)}–{uhr(e.endet)}</span>
                      <button onClick={() => oeffne(e.objekt_id)} className="min-w-0 flex-1 truncate text-left hover:text-champagne-200">{e.adresse}</button>
                      {e.ergebnis === "erfasst" ? <Check className="size-4 shrink-0 text-st-installation" aria-label="erfasst" /> : <span className="shrink-0 text-[11px] text-text-3">{e.erkunder.split(" ")[0]}</span>}
                    </li>
                  ))}
                </ul>
              ) : <p className="text-sm text-text-2">Heute keine Erkundung.</p>}
              <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1 border-t border-line pt-3 text-xs text-text-2">
                {h.erkundungen_morgen > 0 && <Link to={`/kalender?ansicht=tag&datum=${morgen(h.datum)}`} className="hover:text-text">Morgen {h.erkundungen_morgen}</Link>}
                {h.ergebnisse_fehlen > 0 && <Link to="/objekte?status=erkundung_bestaetigt" className="text-[#f3c26b] hover:text-text">Bei {h.ergebnisse_fehlen} vergangenen fehlt das Ergebnis</Link>}
                <Link to="/team" className="hover:text-text">Tageslinks</Link>
              </div>
            </Karte>
          )}

          {h.unzugeordnet > 0 && (
            <Karte titel={<span className="inline-flex items-center gap-2"><Inbox className="size-4 text-st-angefragt" />Antworten ohne Objekt</span>}
              aktion={<Link to="/posteingang?filter=unzugeordnet" className="inline-flex items-center gap-1 text-sm text-champagne-200">Zuordnen<ArrowRight className="size-3.5" /></Link>}>
              <p className="text-sm text-text-2">
                {anz(h.unzugeordnet, "Nachricht", "Nachrichten")} · älteste {h.unzugeordnet_aelteste_tage ? `${h.unzugeordnet_aelteste_tage} Tage` : "unter einem Tag"} alt
                {h.unzugeordnet_aelter_drei_tage > 0 ? ` · ${h.unzugeordnet_aelter_drei_tage} älter als drei Tage` : ""}
              </p>
            </Karte>
          )}

          {h.erkundungen_heute.length > 0 && <Einsatzplan liste={h.erkundungen_heute} />}

          {(h.excel_fragen > 0 || h.assistent_offen > 0) && (
            <div className="grid gap-2">
              {h.excel_fragen > 0 && <Link to="/excel" className="glass flex items-center gap-3 p-4 text-sm text-text-2 hover:text-text">
                <FileSpreadsheet className="size-4 text-text-3" />{h.excel_fragen === 1 ? "1 Frage aus den Excel-Listen wartet" : `${n(h.excel_fragen)} Fragen aus den Excel-Listen warten`}<ArrowRight className="ml-auto size-3.5" /></Link>}
              {h.assistent_offen > 0 && <Link to="/assistent" className="glass flex items-center gap-3 p-4 text-sm text-text-2 hover:text-text">
                <Sparkles className="size-4 text-text-3" />{h.assistent_offen === 1 ? "1 Vorschlag des Assistenten wartet auf Freigabe" : `${anz(h.assistent_offen, "Vorschlag", "Vorschläge")} des Assistenten warten auf Freigabe`}<ArrowRight className="ml-auto size-3.5" /></Link>}
            </div>
          )}

          {h.support_offen > 0 && (
            <Link to="/support" className="glass flex items-center gap-3 p-4 text-sm text-text-2 hover:text-text">
              <LifeBuoy className="size-4 text-text-3" />{anz(h.support_offen, "Support-Meldung", "Support-Meldungen")} noch nicht gelöst<ArrowRight className="ml-auto size-3.5" />
            </Link>
          )}

          {h.postausgang_wartet > 0 && (
            <Link to="/postausgang?status=wartet" className="glass flex items-center gap-3 p-4 text-sm text-text-2 hover:text-text">
              <ClipboardList className="size-4 text-text-3" />{anz(h.postausgang_wartet, "Mail", "Mails")} {h.postausgang_wartet === 1 ? "wartet" : "warten"} im Postausgang<ArrowRight className="ml-auto size-3.5" />
            </Link>
          )}
        </div>
      </div>
    </>
  );
}

function Zahl({ titel, wert, ziel }: { titel: string; wert: number; ziel?: string }) {
  const inhalt = (
    <>
      <div className="gold-text text-2xl font-semibold tabular sm:text-3xl">{n(wert)}</div>
      <div className="text-[11px] text-text-3">{titel}</div>
    </>
  );
  return ziel ? <Link to={ziel} className="glass px-4 py-3 hover:border-champagne-400/30">{inhalt}</Link> : <div className="glass px-4 py-3">{inhalt}</div>;
}

function Kopf({ icon: Icon, titel, zahl, ziel, text }: { icon: typeof ListChecks; titel: string; zahl: number; ziel: string; text: string }) {
  return (
    <div className="mb-3 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
      <h2 className="inline-flex items-center gap-2 text-lg font-semibold tracking-tight"><Icon className="size-[18px] text-champagne-300" />{titel}
        <span className="tabular rounded-full bg-white/[0.06] px-2 py-0.5 text-xs font-normal text-text-2">{n(zahl)}</span></h2>
      <Link to={ziel} className="inline-flex shrink-0 items-center gap-1 text-sm text-champagne-200">{text}<ArrowRight className="size-3.5" /></Link>
    </div>
  );
}

/** Installations today; a row opens the installation card with „Erledigt melden“ / „Kein Zugang“ (audit 06 #13). */
function ImEinsatz({ liste, neuLaden }: { liste: HeuteT["installationen_heute"]; neuLaden: () => void }) {
  const [offen, setOffen] = useState<string | null>(null);
  const rest = liste.filter((x) => !x.erledigt).length;
  return (
    <Karte titel={<span className="inline-flex items-center gap-2"><HardHat className="size-4 text-st-installation" />Heute im Einsatz{rest ? ` · ${rest} offen` : ""}</span>}>
      <ul className="grid grid-cols-[minmax(0,1fr)] gap-2">
        {liste.map((x) => (
          <li key={x.objekt_id} className="grid gap-2">
            <button onClick={() => setOffen(offen === x.objekt_id ? null : x.objekt_id)} className="flex items-center gap-3 text-left text-sm hover:text-champagne-200">
              <span className="tabular w-24 shrink-0 text-text-2">{uhr(x.beginnt)}–{uhr(x.endet)}</span>
              <span className="min-w-0 flex-1 truncate">{x.adresse} <span className="text-text-3">· {x.we} WE</span></span>
              {x.erledigt ? <Check className="size-4 shrink-0 text-st-installation" aria-label="erledigt" />
                : <span className="shrink-0 text-[11px] text-text-3">{x.trupp}</span>}
            </button>
            {offen === x.objekt_id && <InstallationKarte objektId={x.objekt_id} neuLaden={neuLaden} />}
          </li>
        ))}
      </ul>
    </Karte>
  );
}

/** Who is out surveying today, first to last appointment (audit 06 #29). */
function Einsatzplan({ liste }: { liste: HeuteT["erkundungen_heute"] }) {
  const je = new Map<string, HeuteT["erkundungen_heute"]>();
  for (const e of liste) je.set(e.erkunder, [...(je.get(e.erkunder) ?? []), e]);
  return (
    <Karte titel={<span className="inline-flex items-center gap-2"><Users className="size-4 text-st-erkundung" />Erkunder heute</span>}>
      <ul className="grid grid-cols-[minmax(0,1fr)] gap-2 text-sm">
        {[...je].map(([name, xs]) => (
          <li key={name} className="flex min-w-0 items-center gap-3">
            <span className="min-w-0 flex-1 truncate">{name}{xs[0].mobil && <a href={`tel:${xs[0].mobil}`} className="ml-2 font-mono text-xs text-champagne-300">{xs[0].mobil}</a>}</span>
            <span className="tabular shrink-0 text-text-2">{uhr(xs[0].beginnt)}–{uhr(xs[xs.length - 1].endet)}</span>
            <span className="tabular shrink-0 text-xs text-text-3">{xs.length} Termin{xs.length === 1 ? "" : "e"} · {xs.filter((x) => x.ergebnis === "erfasst").length} erfasst</span>
          </li>
        ))}
      </ul>
    </Karte>
  );
}
