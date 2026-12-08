import { useEffect, useState, type ReactNode } from "react";
import { AlertTriangle, Ban, CalendarClock, CalendarX2, ChevronDown, ClipboardCheck, DoorClosed, Lock, LockOpen, Mail, Send, Sparkles } from "lucide-react";
import BefundFormular, { type Befund } from "./BefundFormular";
import { ApiFehler, hole, sende, useDaten, type Fall, type Mail as MailT, type ObjektDetail, type Slot, type Vorschau } from "../lib/api";
import { MAILART, MAILSTATUS, datum, isoTag, tagKurz, uhr } from "../lib/format";
import { useIstAdmin } from "../lib/rolle";
import FallKarte from "./FallKarte";

type Modus = "korrektur" | null | "vorschlag" | "nicht_wahrgenommen" | "umbuchen" | "absagen" | "befund" | "kein_zugang" | "ohne" | "sperren" | "adresse" | "ablehnen";

/** What the office can do with one object. Every action shows what will happen before it happens and
 * sends the version it saw, so a change made meanwhile by someone else is refused, not overwritten. */
export default function ObjektAktionen({ o, neuLaden }: { o: ObjektDetail; neuLaden: () => void }) {
  const admin = useIstAdmin();
  const [modus, setModus] = useState<Modus>(null);
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  const [sendet, setSendet] = useState(false);
  const [felder, setFelder] = useState<Record<string, string>>({});

  const jetzt = Date.now();
  const bestaetigt = o.buchungen.find((b) => b.art === "erkundung" && b.status === "bestaetigt");
  const vorbei = bestaetigt && new Date(bestaetigt.beginnt).getTime() <= jetzt + 12 * 3600e3;
  const erfasst = o.erkundung_ergebnis === "erfasst" || o.erkundung_status === "erkundet";
  const offeneFaelle = o.klaerfaelle.filter((k) => k.offen);
  const konflikte = o.buchungen.filter((b) => b.status === "konflikt");

  async function tun(methode: "POST" | "PUT", pfad: string, body: unknown, erfolg: string, danach: Modus = null) {
    setSendet(true); setFelder({}); setMeldung(null);
    try {
      await sende(methode, `objekte/${o.id}/${pfad}`, body);
      setModus(danach); setMeldung({ text: erfolg, gut: true }); neuLaden();
    } catch (e) {
      if (e instanceof ApiFehler) { setFelder(e.felder); setMeldung({ text: e.message, gut: false }); if (e.code === "veraltet") neuLaden(); }
      else setMeldung({ text: "Das hat nicht geklappt.", gut: false });
    } finally { setSendet(false); }
  }

  const knopf = (m: Modus, icon: ReactNode, label: string, gefahr = false) => (
    <button key={label} onClick={() => { setModus(modus === m ? null : m); setMeldung(null); setFelder({}); }} aria-expanded={modus === m}
      className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-2 text-[13px] transition ${modus === m ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : gefahr ? "border-st-kritisch/30 text-[#ff9d9d] hover:border-st-kritisch/60" : "border-line text-text-2 hover:border-white/20 hover:text-text"}`}>
      {icon}{label}
    </button>
  );

  return (
    <div className="grid gap-5">
      <div className="rounded-xl border border-line bg-white/[0.02] p-4">
        <div className="eyebrow">Lage</div>
        <div className="mt-1 text-[15px] font-medium">{o.lage_text}</div>
        {o.lage_seit && <div className="text-xs text-text-3">seit {datum(o.lage_seit)} {uhr(o.lage_seit)}{o.lage_durch ? ` · ${o.lage_durch}` : ""}</div>}
        {o.sperre && <div className="mt-2 inline-flex items-center gap-1.5 text-xs text-[#f3c26b]"><Lock className="size-3.5" />Kontakt gesperrt: {o.sperre_text ?? o.sperre}</div>}
        {o.mail_unzustellbar && <div className="mt-2 inline-flex items-center gap-1.5 text-xs text-[#ff9d9d]"><AlertTriangle className="size-3.5" />Die letzte Mail kam nicht an.</div>}
      </div>

      {offeneFaelle.length > 0 && <ObjektFaelle objektId={o.id} geaendert={neuLaden} />}

      {konflikte.map((b) => (
        <div key={b.id} className="rounded-xl border border-st-kritisch/30 bg-st-kritisch/[0.05] p-4">
          <div className="eyebrow">Doppelbuchung aus dem Cockpit</div>
          <p className="mt-1 text-sm">
            {tagKurz(b.beginnt)}, {uhr(b.beginnt)} – {uhr(b.endet)} · {b.ressource}
            {b.status_vor_konflikt === "bestaetigt" ? " · vom Eigentümer bestätigt" : " · war nur vorgeschlagen"}
          </p>
          <p className="mt-1 text-xs text-text-2">Zur selben Zeit hat {b.ressource} einen anderen Termin. Behalten geht nur, wenn der andere Termin verlegt oder abgesagt ist.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button disabled={sendet} onClick={() => tun("POST", "konflikt", { version: o.version, buchung_id: b.id, entscheidung: "behalten" }, "Termin behalten.")}
              className="rounded-full border border-line px-3.5 py-2 text-[13px] text-text-2 hover:text-text disabled:opacity-50">Behalten</button>
            <button disabled={sendet} onClick={() => { setModus("umbuchen"); setMeldung(null); }}
              className="rounded-full border border-line px-3.5 py-2 text-[13px] text-text-2 hover:text-text">Verlegen</button>
            <button disabled={sendet} onClick={() => tun("POST", "konflikt", { version: o.version, buchung_id: b.id, entscheidung: "absagen" },
              b.status_vor_konflikt === "bestaetigt" ? "Abgesagt. Die Absage an den Eigentümer ist im Postausgang." : "Vorschlag verworfen.")}
              className="rounded-full border border-st-kritisch/30 px-3.5 py-2 text-[13px] text-[#ff9d9d] disabled:opacity-50">Absagen</button>
          </div>
        </div>
      ))}

      <div className="flex flex-wrap gap-2">
        {!erfasst && !bestaetigt && o.erkundung_status !== "nicht_noetig" && knopf("vorschlag", <Send className="size-3.5" />, o.erkundung_status === "in_terminierung" ? "Neuen Vorschlag senden" : "Terminvorschlag senden")}
        {!erfasst && o.erkundung_status !== "nicht_noetig" && knopf("umbuchen", <CalendarClock className="size-3.5" />, bestaetigt ? "Umbuchen" : "Termin festlegen")}
        {!erfasst && o.erkundung_status !== "nicht_noetig" && knopf("befund", <ClipboardCheck className="size-3.5" />, vorbei ? "Erkundung erfassen" : "Ergebnis im Büro erfassen")}
        {erfasst && o.erkundungen.length > 0 && knopf("korrektur", <ClipboardCheck className="size-3.5" />, "Ergebnis im Büro ändern")}
        {vorbei && !erfasst && knopf("kein_zugang", <DoorClosed className="size-3.5" />, "Kein Zugang")}
        {vorbei && !erfasst && knopf("nicht_wahrgenommen", <Send className="size-3.5" />, "Nicht wahrgenommen – neu vorschlagen")}
        {!erfasst && o.erkundung_status !== "nicht_noetig" && knopf("ohne", <Sparkles className="size-3.5" />, "Ohne Erkundung freigeben")}
        {o.erkundung_status === "nicht_noetig" && (
          <button onClick={() => tun("POST", "erkundung-noetig", { version: o.version }, "Erkundung ist wieder offen.")} className="rounded-full border border-line px-3.5 py-2 text-[13px] text-text-2">Erkundung doch nötig</button>
        )}
        {knopf("adresse", <Mail className="size-3.5" />, "Mail-Adresse ändern")}
        {o.sperre
          ? admin && <button onClick={() => tun("POST", "entsperren", { version: o.version }, "Sperre aufgehoben.")} className="inline-flex items-center gap-1.5 rounded-full border border-line px-3.5 py-2 text-[13px] text-text-2"><LockOpen className="size-3.5" />Sperre aufheben</button>
          : knopf("sperren", <Lock className="size-3.5" />, "Kontakt sperren", true)}
        {(bestaetigt || o.buchungen.some((b) => b.status === "vorgeschlagen")) && knopf("absagen", <CalendarX2 className="size-3.5" />, "Absagen", true)}
        {!["abgelehnt", "kontakt_ungueltig", "erledigt", "zugang_gescheitert"].includes(o.vorgang_status ?? "") && knopf("ablehnen", <Ban className="size-3.5" />, "Vorgang ablehnen", true)}
      </div>

      {meldung && <div role="status" className={`rounded-xl border px-4 py-3 text-sm ${meldung.gut ? "border-st-installation/30 bg-st-installation/[0.07]" : "border-st-kritisch/30 bg-st-kritisch/[0.07]"}`}>{meldung.text}</div>}

      {(modus === "vorschlag" || modus === "nicht_wahrgenommen") && (
        <VorschlagVorschau key={modus} o={o} nichtWahrgenommen={modus === "nicht_wahrgenommen"} sendet={sendet}
          senden={(bestaetigtFlag) => tun("POST", "vorschlag", { version: o.version, bestaetigt: bestaetigtFlag, nicht_wahrgenommen: modus === "nicht_wahrgenommen" }, "Vorschlag ist im Postausgang.")} />
      )}
      {modus === "umbuchen" && <SlotWahl o={o} sendet={sendet} waehle={(s) => tun("POST", "termin", { version: o.version, beginnt: s.beginnt, ressource_id: s.ressource_id }, `Termin am ${tagKurz(s.beginnt)} um ${uhr(s.beginnt)} gebucht. Die Bestätigung ist im Postausgang.`)} />}
      {modus === "absagen" && (
        <Bereich>
          <p className="text-sm">Termin und offene Vorschläge absagen? Ein bestätigter Termin bekommt eine Absage-Mail mit Kalender-Absage. Danach entsteht ein Klärfall, um einen neuen Termin zu finden.</p>
          <button disabled={sendet} onClick={() => tun("POST", "absagen", { version: o.version, grund: "buero" }, "Abgesagt.")} className="mt-3 rounded-full bg-st-kritisch px-5 py-2 text-sm text-white disabled:opacity-50">Absagen</button>
        </Bereich>
      )}
      {modus === "korrektur" && <Bereich>
        <p className="mb-3 text-sm text-text-2">Die Korrektur wird als neuer Stand gespeichert; der alte bleibt im Verlauf. Ab jetzt gilt der neue – auch für die Installationsplanung.</p>
        <BefundFormular we={o.we} start={o.erkundungen[0] as never} fehler={felder} sendet={sendet} abbrechen={() => setModus(null)}
          absenden={(b: Befund) => tun("POST", "erkundung", { version: o.version, ...b }, "Ergebnis geändert.")} /></Bereich>}
      {modus === "befund" && <Bereich>{!vorbei && <p className="mb-3 text-sm text-text-2">Gibt ein Erkunder das Ergebnis am Telefon durch, erfassen Sie es hier – auch ohne Termin im System.</p>}<BefundFormular we={o.we} fehler={felder} sendet={sendet} abbrechen={() => setModus(null)} absenden={(b: Befund) => tun("POST", "erkundung", { version: o.version, ...b }, "Erkundung gespeichert.")} /></Bereich>}
      {modus === "kein_zugang" && <TextAktion label="Was war los?" knopfText="Kein Zugang melden" sendet={sendet} feld="grund" fehler={felder} pflicht={false}
        absenden={(t) => tun("POST", "kein-zugang", { art: "kein_zugang", grund: t }, "Gemeldet. Ein Klärfall für den neuen Termin ist angelegt.")} />}
      {modus === "ohne" && <TextAktion label="Aufwand in Personenstunden" knopfText="Ohne Erkundung freigeben" sendet={sendet} feld="aufwand_stunden" fehler={felder} zahl
        absenden={(t) => tun("POST", "ohne-erkundung", { version: o.version, aufwand_stunden: Number(t.replace(",", ".")) }, "Freigegeben – wartet auf die Installation.")} />}
      {modus === "sperren" && <TextAktion label="Grund (z. B. „Hausverwaltung bittet um Pause“)" knopfText="Sperren" sendet={sendet} feld="grund" fehler={felder}
        hinweis={<SperrFolgen o={o} />}
        absenden={(t) => tun("POST", "sperre", { version: o.version, grund: t }, "Gesperrt. Wartende Mails gehen nicht mehr raus.")} />}
      {modus === "ablehnen" && <TextAktion label="Warum? (z. B. „Eigentümer will keinen Anschluss“)" knopfText="Vorgang ablehnen" sendet={sendet} feld="grund" fehler={felder}
        absenden={(t) => tun("POST", "ablehnen", { version: o.version, grund: t }, "Vorgang abgelehnt. Es gehen keine Mails mehr an diesen Kontakt.")} />}
      {modus === "adresse" && <TextAktion label="Neue Mail-Adresse" knopfText="Speichern" sendet={sendet} feld="adresse" fehler={felder}
        anfang={o.kontakte.find((k) => k.rolle === "haupt")?.email ?? ""}
        absenden={(t) => {
          const neuerVorschlag = !erfasst && !bestaetigt && o.erkundung_status !== "nicht_noetig" && !o.sperre;
          tun("PUT", "mail-adresse", { version: o.version, adresse: t },
            neuerVorschlag ? "Mail-Adresse geändert. Wartende Mails gehen an die neue Adresse; hier unten können Sie gleich einen neuen Vorschlag senden." : "Mail-Adresse geändert. Wartende Mails gehen an die neue Adresse.",
            neuerVorschlag ? "vorschlag" : null);
        }} />}

      <Mails mails={o.mails} />
    </div>
  );
}

function Bereich({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border border-champagne-400/25 bg-champagne-400/[0.04] p-4">{children}</div>;
}

function VorschlagVorschau({ o, nichtWahrgenommen, senden, sendet }: { o: ObjektDetail; nichtWahrgenommen: boolean; senden: (b: boolean) => void; sendet: boolean }) {
  const [v, setV] = useState<Vorschau | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  useEffect(() => {
    hole<Vorschau>(`objekte/${o.id}/vorschlag?nicht_wahrgenommen=${nichtWahrgenommen}`).then(setV, (e) => setFehler(e.message));
  }, [o.id, o.version, nichtWahrgenommen]);
  return (
    <Bereich>
      {fehler && <p className="text-sm">{fehler}</p>}
      {!v && !fehler && <div className="h-16 animate-pulse rounded-lg bg-white/5" />}
      {v && (
        <div className="grid gap-3 text-sm">
          <div className="font-medium">{v.satz}</div>
          {v.moeglich && (
            <dl className="grid gap-1.5">
              <div className="flex gap-2"><dt className="w-24 shrink-0 text-text-3">An</dt><dd>{v.empfaenger}</dd></div>
              <div className="flex gap-2"><dt className="w-24 shrink-0 text-text-3">Vorschlag</dt><dd>{v.vorschlag ? `${tagKurz(v.vorschlag.beginnt)}, ${uhr(v.vorschlag.beginnt)} Uhr · ${v.vorschlag.ressource}` : "keiner – Eigentümer wählt selbst"}</dd></div>
              {v.vorschlag?.grund && <div className="flex gap-2"><dt className="w-24 shrink-0 text-text-3">Warum</dt><dd className="text-text-2">{v.vorschlag.grund}</dd></div>}
              {v.bisher && <div className="flex gap-2"><dt className="w-24 shrink-0 text-text-3">Bisher</dt><dd className="text-text-2 line-through">{v.bisher}</dd></div>}
            </dl>
          )}
          {v.hinweise.map((h) => <div key={h} className="text-xs text-text-2">• {h}</div>)}
          {v.moeglich && v.bestaetigung && (
            <label className="flex items-start gap-2 rounded-lg border border-st-klaerung/30 p-3 text-[13px]">
              <input type="checkbox" checked={ok} onChange={(e) => setOk(e.target.checked)} className="mt-0.5" />{v.bestaetigung}
            </label>
          )}
          {v.moeglich && (
            <button disabled={sendet || (!!v.bestaetigung && !ok)} onClick={() => senden(ok)} className="justify-self-start rounded-full bg-champagne-300 px-5 py-2 font-medium text-ink-950 disabled:opacity-40">
              {sendet ? "Sendet …" : "In den Postausgang"}
            </button>
          )}
        </div>
      )}
    </Bereich>
  );
}

function SlotWahl({ o, waehle, sendet }: { o: ObjektDetail; waehle: (s: Slot) => void; sendet: boolean }) {
  const [von, setVon] = useState(() => isoTag(new Date()));
  const [slots, setSlots] = useState<Slot[] | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  useEffect(() => {
    let aktiv = true;
    const bis = isoTag(new Date(new Date(`${von}T12:00:00`).getTime() + 13 * 864e5));
    hole<Slot[]>(`objekte/${o.id}/slots?von=${von}&bis=${bis}`).then((x) => { if (aktiv) { setSlots(x); setFehler(null); } }, (e) => aktiv && setFehler(e.message));
    return () => { aktiv = false; };
  }, [o.id, von]);
  const tage = new Map<string, Slot[]>();
  slots?.forEach((s) => { const k = tagKurz(s.beginnt); tage.set(k, [...(tage.get(k) ?? []), s]); });
  return (
    <Bereich>
      <div className="mb-3 flex flex-wrap items-center gap-2 text-sm">
        <span className="text-text-2">Freie Termine ab</span>
        <input type="date" value={von} onChange={(e) => e.target.value && setVon(e.target.value)} className="rounded-lg border border-line bg-ink-900 px-2 py-1" />
        <span className="text-xs text-text-3">· 14 Tage · ohne Feiertage, Abwesenheiten und belegte Zeiten</span>
      </div>
      {fehler && <p className="text-sm">{fehler}</p>}
      {slots && slots.length === 0 && <p className="text-sm text-text-2">In diesen 14 Tagen ist nichts frei.</p>}
      <div className="grid max-h-80 gap-3 overflow-y-auto pr-1">
        {[...tage.entries()].map(([tag, liste]) => (
          <div key={tag}>
            <div className="mb-1.5 text-xs font-medium text-text-2">{tag}</div>
            <div className="flex flex-wrap gap-1.5">
              {liste.map((s) => (
                <button key={s.beginnt + s.ressource_id} disabled={sendet} onClick={() => waehle(s)} title={s.ressource}
                  className="tabular rounded-lg border border-line px-2.5 py-1.5 text-xs hover:border-champagne-400/50 hover:text-champagne-100 disabled:opacity-40">
                  {uhr(s.beginnt)} <span className="text-text-3">{s.ressource.split(" ")[0]}</span>
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
    </Bereich>
  );
}

/** What a lock does to this object, before it is set (audit 06 #30). */
function SperrFolgen({ o }: { o: ObjektDetail }) {
  const wartend = o.mails.filter((m) => ["wartet", "zurueckgestellt"].includes(m.status)).length;
  const vorschlaege = o.buchungen.filter((b) => b.status === "vorgeschlagen").length;
  const termine = o.buchungen.filter((b) => b.status === "bestaetigt" && new Date(b.beginnt).getTime() > Date.now()).length;
  return (
    <ul className="mb-1 list-disc pl-5 text-xs text-text-2">
      <li>{wartend ? `${wartend} wartende Mail${wartend === 1 ? "" : "s"} geh${wartend === 1 ? "t" : "en"} nicht hinaus.` : "Es gehen keine Mails mehr an diesen Kontakt."} Erinnerungen hören auf.</li>
      {vorschlaege > 0 && <li>{vorschlaege} offene{vorschlaege === 1 ? "r" : ""} Vorschlag{vorschlaege === 1 ? "" : "e"} ruh{vorschlaege === 1 ? "t" : "en"}: der Link sagt „zurzeit nicht buchbar“, die Zeit bleibt reserviert.</li>}
      {termine > 0 && <li>{termine} bestätigte{termine === 1 ? "r" : ""} Termin{termine === 1 ? "" : "e"} bleib{termine === 1 ? "t" : "en"} bestehen – absagen geht extra.</li>}
      <li>Aufheben dürfen nur Admins.</li>
    </ul>
  );
}

function TextAktion({ label, knopfText, absenden, sendet, feld, fehler, anfang = "", pflicht = true, zahl = false, hinweis }: {
  label: string; knopfText: string; absenden: (t: string) => void; sendet: boolean; feld: string; fehler: Record<string, string>;
  anfang?: string; pflicht?: boolean; zahl?: boolean; hinweis?: ReactNode;
}) {
  const [t, setT] = useState(anfang);
  return (
    <Bereich>
      <form className="grid gap-2" onSubmit={(e) => { e.preventDefault(); absenden(t.trim()); }}>
        {hinweis}
        <label className="text-xs text-text-2">{label}</label>
        <input value={t} onChange={(e) => setT(e.target.value)} inputMode={zahl ? "decimal" : undefined} autoFocus
          className="rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-sm outline-none focus:border-champagne-400/50" />
        {fehler[feld] && <div className="text-xs text-[#ff8a8a]" role="alert">{fehler[feld]}</div>}
        <button disabled={sendet || (pflicht && !t.trim())} className="justify-self-start rounded-full bg-champagne-300 px-5 py-2 text-sm font-medium text-ink-950 disabled:opacity-40">{knopfText}</button>
      </form>
    </Bereich>
  );
}

export function Mails({ mails }: { mails: MailT[] }) {
  const [offen, setOffen] = useState<string | null>(null);
  if (mails.length === 0) return null;
  return (
    <section>
      <h3 className="eyebrow mb-3">Mails</h3>
      <ul className="grid gap-2">
        {mails.map((m) => {
          const st = MAILSTATUS[m.status] ?? { label: m.status, farbe: "var(--color-st-neutral)" };
          return (
            <li key={m.id} className="rounded-xl border border-line bg-white/[0.02]">
              <button onClick={() => setOffen(offen === m.id ? null : m.id)} aria-expanded={offen === m.id} className="flex w-full items-center gap-3 px-4 py-3 text-left text-sm">
                <div className="min-w-0 flex-1">
                  <div className="truncate">{MAILART[m.art] ?? m.art}{m.quelle === "cockpit" && <span className="text-text-3"> · Cockpit</span>}</div>
                  <div className="text-xs text-text-3">{datum(m.gesendet_am ?? m.erstellt_am)} {uhr(m.gesendet_am ?? m.erstellt_am)}{m.empfaenger ? ` · ${m.empfaenger}` : ""}</div>
                </div>
                <span className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-line px-2 py-0.5 text-[11px] text-text-2"><span className="size-1.5 rounded-full" style={{ background: st.farbe }} />{st.label}</span>
                <ChevronDown className={`size-4 shrink-0 text-text-3 transition ${offen === m.id ? "rotate-180" : ""}`} />
              </button>
              {offen === m.id && (
                <div className="border-t border-line px-4 py-3 text-sm">
                  {m.grund && <div className="mb-2 text-xs text-[#f3c26b]">{m.grund}</div>}
                  {m.betreff && <div className="mb-2 font-medium">{m.betreff}</div>}
                  {m.text ? <pre className="whitespace-pre-wrap break-words font-sans text-[13px] leading-relaxed text-text-2">{m.text}</pre> : <div className="text-xs text-text-3">Kein Text gespeichert.</div>}
                  <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-text-3">
                    {m.hat_ics && <span>Mit Kalendereintrag (.ics)</span>}
                    {m.hat_html && <a href={`/api/v1/postausgang/${m.id}/html`} target="_blank" rel="noreferrer" className="text-champagne-200 hover:text-champagne-100">So sieht die Mail aus (HTML) ↗</a>}
                    {m.anhaenge?.map((n, i) => <a key={n} href={`/api/v1/postausgang/${m.id}/anhang/${i}`} target="_blank" rel="noreferrer" className="ml-3 text-champagne-200 hover:text-champagne-100">Anhang: {n} ↗</a>)}
                  </div>
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** The open cases of this object, decided right here – same card as on the Klärfälle page (audit 06 #6). */
function ObjektFaelle({ objektId, geaendert }: { objektId: string; geaendert: () => void }) {
  const [neu, setNeu] = useState(0);
  const { daten } = useDaten<{ items: Fall[] }>(`klaerfaelle?ansicht=alle_offen&objekt_id=${objektId}&_=${neu}`);
  if (!daten?.items.length) return null;
  return <div className="grid gap-3">{daten.items.map((f) => <FallKarte key={f.id} f={f} imObjekt geaendert={() => { setNeu((x) => x + 1); geaendert(); }} />)}</div>;
}
