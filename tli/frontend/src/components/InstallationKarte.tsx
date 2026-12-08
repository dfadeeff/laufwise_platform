import { useState } from "react";
import { CalendarClock, CalendarX2, Check, DoorClosed, FileText, HardHat, Send, ShieldCheck, Users } from "lucide-react";
import { ApiFehler, sende, useDaten } from "../lib/api";
import { datum, uhr } from "../lib/format";

type Kandidat = { ressource_id: string; trupp: string; tag: string; halb: number | null; tage: string[]; beginnt: string; endet: string; text: string; grund: string };
type Termin = {
  id: string; status: string; beginnt: string; endet: string; tage: string[]; text: string; trupp: string; abgesagt_grund: string | null;
  zugang_bestaetigt_am: string | null; zugang_bestaetigt_von: string | null; ausgehaengt_am: string | null; version: number;
  rueckmeldung: { ergebnis: string; personenstunden?: number | null; personen?: number | null; begruendung?: string; am: string; von: string } | null;
};
type Daten = {
  status: string; status_text: string; freigegeben_am: string | null; version: number; moeglich: boolean; satz: string; empfaenger: string | null;
  hinweise: string[]; vorschlag: Kandidat | null; personenstunden: number | null; quelle: string | null; umfang: string | null; zugang_noetig: boolean;
  termine: Termin[];
};

const QUELLE: Record<string, string> = { erkundung: "laut Erkundung", erfahrung: "aus ähnlichen Objekten (Erfahrungstabelle)", faustformel: "Faustformel aus der Erkundung", vorlaeufig: "vorläufig nach WE" };
const STATUSFARBE: Record<string, string> = {
  gesperrt: "border-line text-text-3", offen: "border-sky-400/40 text-sky-300", in_terminierung: "border-[#f3c26b]/50 text-[#f3c26b]",
  terminiert: "border-st-installation/50 text-st-installation", erledigt: "border-st-installation/50 bg-st-installation/10 text-st-installation",
  zugang_gescheitert: "border-rose-400/50 text-rose-300",
};
const TERMIN: Record<string, string> = { vorgeschlagen: "Vorschlag", bestaetigt: "Bestätigt", abgesagt: "Abgesagt", erledigt: "Erledigt", konflikt: "Konflikt" };
const feld = "w-full min-w-0 rounded-lg border border-line bg-ink-900 px-2.5 py-2 text-base sm:text-sm";
const iso = (d: Date) => d.toISOString().slice(0, 10);

/** The installation of one object: release state, estimate, the proposal it would get, its dates and the Trupp's report. */
export default function InstallationKarte({ objektId, neuLaden }: { objektId: string; neuLaden: () => void }) {
  const [neu, setNeu] = useState(0);
  const { daten: d } = useDaten<Daten>(`objekte/${objektId}/installation`, neu);
  const [modus, setModus] = useState<null | "umbuchen" | "absagen" | "erledigt" | "kein_zugang">(null);
  const [text, setText] = useState<{ ok: boolean; t: string } | null>(null);
  const [arbeitet, setArbeitet] = useState(false);
  const fertig = (t: string) => { setText({ ok: true, t }); setModus(null); setNeu((x) => x + 1); neuLaden(); };

  async function tun(pfad: string, body: object, ok: string) {
    setArbeitet(true); setText(null);
    try { await sende("POST", `objekte/${objektId}/installation/${pfad}`, { version: d?.version, ...body }); fertig(ok); }
    catch (e) {
      setText({ ok: false, t: e instanceof ApiFehler ? (Object.values(e.felder)[0] ?? e.message) : "Fehler" });
      if (e instanceof ApiFehler && e.code === "veraltet") setNeu((x) => x + 1);
    } finally { setArbeitet(false); }
  }

  if (!d) return <div className="h-24 animate-pulse rounded-xl bg-white/[0.03]" />;
  const laufend = d.termine.find((t) => t.status === "bestaetigt");
  const vorschlag = d.termine.find((t) => t.status === "vorgeschlagen");
  return (
    <div className="grid gap-3 rounded-xl border border-line bg-white/[0.02] p-4 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <HardHat className="size-4 text-champagne-300" />
        <span className={`rounded-full border px-2.5 py-0.5 text-xs ${STATUSFARBE[d.status] ?? "border-line"}`}>{d.status_text}</span>
        {d.freigegeben_am && <span className="text-xs text-text-3">freigegeben {datum(d.freigegeben_am)}</span>}
      </div>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <div><dt className="text-[11px] text-text-3">Aufwand</dt><dd className="mt-0.5 font-medium tabular">{d.personenstunden != null ? `${String(d.personenstunden).replace(".", ",")} Ph` : "—"}</dd>
          {d.quelle && <dd className="text-[11px] text-text-3">{QUELLE[d.quelle] ?? d.quelle}</dd>}</div>
        <div><dt className="text-[11px] text-text-3">Braucht</dt><dd className="mt-0.5 font-medium">{d.umfang ?? "—"}</dd></div>
        {d.zugang_noetig && <div className="col-span-2 sm:col-span-1"><dt className="text-[11px] text-text-3">Zugang</dt>
          <dd className="mt-0.5 inline-flex items-center gap-1 font-medium text-[#f3c26b]"><DoorClosed className="size-3.5" />alle Wohnungen nötig</dd></div>}
      </dl>

      {laufend && (
        <div className="rounded-lg border border-st-installation/40 bg-st-installation/[0.06] p-3">
          <div className="text-xs text-text-3">Installationstermin · {laufend.trupp}</div>
          <div className="mt-0.5 font-medium">{laufend.text}</div>
          <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-text-2">
            {laufend.zugang_bestaetigt_am && <span className="inline-flex items-center gap-1"><ShieldCheck className="size-3.5 text-st-installation" />Zugang bestätigt {datum(laufend.zugang_bestaetigt_am)} · {laufend.zugang_bestaetigt_von}</span>}
            <span>{laufend.ausgehaengt_am ? `Aushang hängt seit ${datum(laufend.ausgehaengt_am)}` : "Aushang noch nicht abgehakt"}</span>
            <a href={`/api/v1/buchungen/${laufend.id}/aushang.pdf`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-champagne-300 hover:text-champagne-100"><FileText className="size-3.5" />Aushang (PDF)</a>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <Knopf an={modus === "erledigt"} onClick={() => setModus(modus === "erledigt" ? null : "erledigt")} icon={<Check className="size-3.5" />}>Erledigt melden</Knopf>
            <Knopf an={modus === "kein_zugang"} onClick={() => setModus(modus === "kein_zugang" ? null : "kein_zugang")} icon={<DoorClosed className="size-3.5" />}>Kein Zugang</Knopf>
            <Knopf an={modus === "umbuchen"} onClick={() => setModus(modus === "umbuchen" ? null : "umbuchen")} icon={<CalendarClock className="size-3.5" />}>Umbuchen</Knopf>
            <Knopf an={modus === "absagen"} onClick={() => setModus(modus === "absagen" ? null : "absagen")} icon={<CalendarX2 className="size-3.5" />}>Absagen</Knopf>
          </div>
        </div>
      )}

      {!laufend && vorschlag && (
        <div className="rounded-lg border border-[#f3c26b]/40 bg-[#f3c26b]/[0.05] p-3">
          <div className="text-xs text-text-3">Vorgeschlagen · {vorschlag.trupp} · wartet auf den Eigentümer</div>
          <div className="mt-0.5 font-medium">{vorschlag.text}</div>
          <div className="mt-3 flex flex-wrap gap-2">
            <Knopf an={modus === "umbuchen"} onClick={() => setModus(modus === "umbuchen" ? null : "umbuchen")} icon={<CalendarClock className="size-3.5" />}>Termin am Telefon festmachen</Knopf>
            <Knopf an={modus === "absagen"} onClick={() => setModus(modus === "absagen" ? null : "absagen")} icon={<CalendarX2 className="size-3.5" />}>Vorschlag zurückziehen</Knopf>
          </div>
        </div>
      )}

      {!laufend && (
        <div className="grid gap-2">
          <p className={d.moeglich ? "text-text-2" : "text-text-3"}>{d.moeglich ? (d.vorschlag ? <>Nächster Vorschlag: <span className="font-medium text-text">{d.vorschlag.text}</span> · {d.vorschlag.trupp}<span className="block text-xs text-text-3">{d.vorschlag.grund}</span></> : d.satz) : d.satz}</p>
          {d.hinweise.map((h) => <p key={h} className="text-xs text-[#f3c26b]">{h}</p>)}
          {d.moeglich && (
            <button disabled={arbeitet} onClick={() => tun("vorschlag", {}, `Vorschlag geht an ${d.empfaenger}. Die Mail steht im Postausgang.`)}
              className="inline-flex items-center gap-2 justify-self-start rounded-full bg-champagne-300 px-4 py-2 font-medium text-ink-950 disabled:opacity-50">
              <Send className="size-4" />{vorschlag ? "Neuen Vorschlag senden" : "Installationstermin vorschlagen"}
            </button>
          )}
        </div>
      )}

      {modus === "umbuchen" && <Umbuchen objektId={objektId} zugangNoetig={d.zugang_noetig} arbeitet={arbeitet}
        buchen={(k, zugang) => tun("buchen", { tag: k.tag, halb: k.halb, ressource_id: k.ressource_id, zugang }, `Gebucht: ${k.text}. Der Eigentümer bekommt die Bestätigung.`)} />}
      {modus === "absagen" && <Absagen arbeitet={arbeitet} absagen={(grund) => tun("absagen", { grund }, "Abgesagt. Ein Klärfall erinnert daran, einen neuen Termin zu finden.")} />}
      {modus === "erledigt" && laufend && <Erledigt t={laufend} arbeitet={arbeitet}
        melden={(ph, p, vorzeitig) => tun("erledigt", { personenstunden: ph, personen: p, vorzeitig }, "Als erledigt gemeldet.")} />}
      {modus === "kein_zugang" && <KeinZugang arbeitet={arbeitet} melden={(b) => tun("kein-zugang", { begruendung: b }, "Gemeldet. Ein Klärfall bittet um einen neuen Termin.")} />}

      {text && <p role="status" className={`text-xs ${text.ok ? "text-st-installation" : "text-st-kritisch"}`}>{text.t}</p>}

      {d.termine.filter((t) => t !== laufend && t !== vorschlag).length > 0 && (
        <details className="text-xs">
          <summary className="cursor-pointer text-text-3">Frühere Installationstermine</summary>
          <ul className="mt-2 grid gap-1.5">
            {d.termine.filter((t) => t !== laufend && t !== vorschlag).map((t) => (
              <li key={t.id} className="rounded-lg border border-line px-2.5 py-2">
                <span className="text-text-2">{TERMIN[t.status] ?? t.status}</span> · {t.text} · {t.trupp}
                {t.abgesagt_grund && <span className="text-text-3"> · {t.abgesagt_grund.replaceAll("_", " ")}</span>}
                {t.rueckmeldung?.ergebnis === "erledigt" && <span className="text-text-3"> · {t.rueckmeldung.personenstunden != null ? `${t.rueckmeldung.personenstunden} Ph` : "ohne Stunden"}{t.rueckmeldung.personen ? ` mit ${t.rueckmeldung.personen} Personen` : ""}</span>}
                {t.rueckmeldung?.begruendung && <span className="text-text-3"> · {t.rueckmeldung.begruendung}</span>}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function Knopf({ an, onClick, icon, children }: { an: boolean; onClick: () => void; icon: React.ReactNode; children: React.ReactNode }) {
  return <button aria-pressed={an} onClick={onClick} className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs ${an ? "border-champagne-400/60 text-champagne-100" : "border-line text-text-2 hover:text-text"}`}>{icon}{children}</button>;
}

function Umbuchen({ objektId, zugangNoetig, buchen, arbeitet }: { objektId: string; zugangNoetig: boolean; buchen: (k: Kandidat, zugang: boolean) => void; arbeitet: boolean }) {
  const [von] = useState(() => iso(new Date()));
  const [bis] = useState(() => iso(new Date(Date.now() + 56 * 864e5)));
  const { daten, fehler } = useDaten<Kandidat[]>(`objekte/${objektId}/installation/termine?von=${von}&bis=${bis}`);
  const [wahl, setWahl] = useState<Kandidat | null>(null);
  const [zugang, setZugang] = useState(false);
  if (fehler) return <p className="text-xs text-st-kritisch">{fehler}</p>;
  if (!daten) return <div className="h-16 animate-pulse rounded-lg bg-white/[0.03]" />;
  if (daten.length === 0) return <p className="text-xs text-text-3">In den nächsten 8 Wochen ist kein Trupp frei.</p>;
  return (
    <div className="grid gap-2 rounded-lg border border-line p-3">
      <div className="text-xs text-text-3">Freie Plätze (frühester zuerst)</div>
      <ul className="grid max-h-60 gap-1 overflow-auto">
        {daten.slice(0, 60).map((k) => (
          <li key={`${k.ressource_id}${k.beginnt}${k.endet}`}>
            <button onClick={() => setWahl(k)} aria-pressed={wahl === k}
              className={`flex w-full flex-wrap justify-between gap-x-3 rounded-lg border px-2.5 py-1.5 text-left text-xs ${wahl === k ? "border-champagne-400/60 bg-champagne-400/[0.08]" : "border-line hover:border-text-3/40"}`}>
              <span>{k.text}</span><span className="text-text-3">{k.trupp}</span>
            </button>
          </li>
        ))}
      </ul>
      {zugangNoetig && (
        <label className="flex items-start gap-2 text-xs"><input type="checkbox" checked={zugang} onChange={(e) => setZugang(e.target.checked)} className="mt-0.5" />
          Der Eigentümer hat bestätigt, dass alle betroffenen Wohnungen an diesem Termin zugänglich sind.</label>
      )}
      <button disabled={!wahl || arbeitet || (zugangNoetig && !zugang)} onClick={() => wahl && buchen(wahl, zugang)}
        className="justify-self-start rounded-full bg-champagne-300 px-3.5 py-1.5 text-xs font-medium text-ink-950 disabled:opacity-40">Diesen Termin buchen</button>
    </div>
  );
}

function Absagen({ absagen, arbeitet }: { absagen: (grund: string) => void; arbeitet: boolean }) {
  const [grund, setGrund] = useState("");
  return (
    <div className="grid gap-2 rounded-lg border border-line p-3">
      <label className="grid gap-1 text-xs text-text-3">Grund (für das Protokoll)<input value={grund} maxLength={200} onChange={(e) => setGrund(e.target.value)} className={feld} placeholder="z. B. Eigentümer am Telefon abgesagt" /></label>
      <button disabled={arbeitet} onClick={() => absagen(grund.trim() || "buero")} className="justify-self-start rounded-full border border-rose-400/50 px-3.5 py-1.5 text-xs text-rose-300 disabled:opacity-40">Absagen</button>
    </div>
  );
}

function Erledigt({ t, melden, arbeitet }: { t: Termin; melden: (ph: number | null, p: number | null, vorzeitig: boolean) => void; arbeitet: boolean }) {
  const [ph, setPh] = useState("");
  const [p, setP] = useState("");
  const zukunft = new Date(t.beginnt) > new Date();
  return (
    <div className="grid gap-2 rounded-lg border border-line p-3 text-xs">
      <p className="text-text-2">Danach ist der Termin abgeschlossen und lässt sich nicht mehr umbuchen oder absagen.{zukunft && ` Der Termin ist erst am ${datum(t.beginnt)} um ${uhr(t.beginnt)} Uhr.`}</p>
      <div className="grid grid-cols-2 gap-2">
        <label className="grid gap-1 text-text-3">Personenstunden (freiwillig)<input inputMode="decimal" placeholder="z. B. 14,5" value={ph} onChange={(e) => setPh(e.target.value)} className={feld} /></label>
        <label className="grid gap-1 text-text-3"><span className="inline-flex items-center gap-1"><Users className="size-3" />Personen vor Ort</span><input inputMode="numeric" value={p} onChange={(e) => setP(e.target.value)} className={feld} /></label>
      </div>
      <p className="text-text-3">Aus diesen Zahlen lernt die Aufwandsschätzung. Leer lassen geht auch.</p>
      <button disabled={arbeitet} onClick={() => melden(ph.trim() ? Number(ph.replace(",", ".")) : null, p.trim() ? Number(p) : null, zukunft)}
        className="justify-self-start rounded-full bg-champagne-300 px-3.5 py-1.5 font-medium text-ink-950 disabled:opacity-40">Als erledigt melden</button>
    </div>
  );
}

function KeinZugang({ melden, arbeitet }: { melden: (b: string) => void; arbeitet: boolean }) {
  const [b, setB] = useState("");
  return (
    <div className="grid gap-2 rounded-lg border border-line p-3">
      <label className="grid gap-1 text-xs text-text-3">Woran scheiterte es?<textarea rows={2} maxLength={1000} value={b} onChange={(e) => setB(e.target.value)} className={feld} placeholder="z. B. Wohnung 1. OG nicht geöffnet" /></label>
      <button disabled={arbeitet || !b.trim()} onClick={() => melden(b)} className="justify-self-start rounded-full border border-rose-400/50 px-3.5 py-1.5 text-xs text-rose-300 disabled:opacity-40">Kein Zugang melden</button>
    </div>
  );
}
