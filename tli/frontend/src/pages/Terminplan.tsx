import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertTriangle, CalendarRange, Mail, PhoneCall, Play, Repeat, Square, Users } from "lucide-react";
import { Karte, Laden, Seitenkopf, StatTile } from "../components/ui";
import { ApiFehler, sende, useDaten, type Dauerlauf, type Entwurf, type Lauf, type ProjektKarte } from "../lib/api";
import { datum, n, tagKurz, uhr, anz } from "../lib/format";
import { NurAdmin, useIstAdmin } from "../lib/rolle";

/** Terminplan: the first contact for a whole area. First a draft that writes nothing, then a release
 * that only goes through if nothing changed since the draft (same plan_hash). */
export default function Terminplan() {
  const admin = useIstAdmin();
  const { daten: projekte } = useDaten<ProjektKarte[]>("projekte");
  // a main project's objects mostly sit in its sub-projects; the plan covers both
  const haupt = useMemo(() => (projekte ?? []).filter((p) => !p.haupt_id)
    .map((p) => ({ ...p, objekte: p.objekte + (projekte ?? []).filter((k) => k.haupt_id === p.id).reduce((a, k) => a + k.objekte, 0) }))
    .filter((p) => p.objekte > 0).sort((a, b) => a.name.localeCompare(b.name)), [projekte]);
  const [params] = useSearchParams();
  const [pid, setPid] = useState(params.get("projekt") ?? "");
  const [art, setArt] = useState<"erkundung" | "installation">(params.get("art") === "installation" ? "installation" : "erkundung");
  const inst = art === "installation";
  const [max, setMax] = useState(params.get("art") === "installation" ? 50 : 200);
  const [entwurf, setEntwurf] = useState<Entwurf | null>(null);
  const [laedt, setLaedt] = useState(false);
  const [meldung, setMeldung] = useState<{ text: string; gut: boolean } | null>(null);
  const [frage, setFrage] = useState(false);
  const [alle, setAlle] = useState(false);
  const [neu, setNeu] = useState(0);
  const { daten: laeufe } = useDaten<Lauf[]>("terminplan/laeufe", neu);
  const { daten: dauer } = useDaten<Dauerlauf>(`terminplan/dauerlauf?art=${art}`, neu);
  const { daten: importe } = useDaten<{ id: string; dateiname: string; blatt: string; gestartet_am: string; projekt: string | null; neu: number }[]>("importe", 0);
  const [liste, setListe] = useState("");

  useEffect(() => { if (!pid && haupt.length) setPid(haupt[0].id); }, [haupt, pid]);
  const projekt = haupt.find((p) => p.id === pid);

  async function erstellen() {
    setLaedt(true); setMeldung(null); setFrage(false); setAlle(false);
    try { setEntwurf(await sende<Entwurf>("POST", "terminplan/entwurf", { projekt_id: pid, max_objekte: max, art, import_lauf_id: !inst && liste ? liste : null })); }
    catch (e) { setMeldung({ text: e instanceof Error ? e.message : "Fehler", gut: false }); }
    finally { setLaedt(false); }
  }
  async function freigeben() {
    if (!entwurf) return;
    setLaedt(true);
    try {
      const r = await sende<{ angelegt: number; mails: number; anrufliste: number; fehler: string[] }>("POST", "terminplan/freigeben", { projekt_id: pid, max_objekte: max, plan_hash: entwurf.plan_hash, art, import_lauf_id: !inst && liste ? liste : null });
      setMeldung({ text: `${anz(r.angelegt, "Vorschlag", "Vorschläge")} angelegt, ${anz(r.mails, "Mail", "Mails")} im Postausgang, ${n(r.anrufliste)} auf der Anrufliste.${r.fehler.length ? ` ${r.fehler.length} Termine waren inzwischen vergeben.` : ""}`, gut: true });
      setEntwurf(null); setNeu((x) => x + 1);
    } catch (e) {
      setMeldung({ text: e instanceof Error ? e.message : "Fehler", gut: false });
      if (e instanceof ApiFehler && e.code === "veraltet") setEntwurf(null);
    } finally { setLaedt(false); setFrage(false); }
  }

  const tage = Object.entries(entwurf?.je_tag ?? {});
  const tagMax = Math.max(1, ...tage.map(([, v]) => v));

  return (
    <>
      <Seitenkopf eyebrow="Erstkontakt" titel="Terminplan" unter="Erst ansehen, dann freigeben: wer angeschrieben wird, welcher Termin vorgeschlagen wird und wer übersprungen wird – mit Grund." />
      <div className="mb-5 inline-flex rounded-full border border-line p-1 text-sm" role="group" aria-label="Terminart">
        {([["erkundung", "Erkundung"], ["installation", "Installation"]] as const).map(([k, l]) => (
          <button key={k} aria-pressed={art === k} onClick={() => { setArt(k); setEntwurf(null); setMeldung(null); setMax(k === "installation" ? Math.min(max, 50) : max); }}
            className={`rounded-full px-4 py-1.5 ${art === k ? "bg-white/10 text-text" : "text-text-3 hover:text-text-2"}`}>{l}</button>))}
      </div>
      {!projekte ? <Laden /> : (
        <div className="grid gap-6">
          <Karte>
            <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_auto_auto] sm:items-end">
              {!inst && !!importe?.length && (
                <label className="grid min-w-0 gap-1.5 text-xs text-text-2 sm:col-span-3">Objekte
                  <select value={liste} onChange={(e) => { setListe(e.target.value); setEntwurf(null); setMeldung(null); }}
                    className="w-full min-w-0 truncate rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-sm text-text">
                    <option value="">Alle offenen</option>
                    {importe.filter((l) => l.neu > 0).map((l) => <option key={l.id} value={l.id}>{l.dateiname} · {l.blatt} vom {datum(l.gestartet_am)} · {n(l.neu)} neu</option>)}
                  </select>
                </label>
              )}
              <label className="grid gap-1.5 text-xs text-text-2">Gebiet
                <select value={pid} onChange={(e) => { setPid(e.target.value); setEntwurf(null); setMeldung(null); }}
                  className="rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-sm text-text">
                  {haupt.map((p) => <option key={p.id} value={p.id}>{p.name.replaceAll("_", " ")} · {anz(p.objekte, "Objekt", "Objekte")}</option>)}
                </select>
              </label>
              <label className="grid gap-1.5 text-xs text-text-2">Höchstens
                <input type="number" min={1} max={inst ? 200 : 500} value={max} onChange={(e) => setMax(Math.min(inst ? 200 : 500, Math.max(1, Number(e.target.value) || 1)))}
                  className="w-28 rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-sm tabular text-text" />
              </label>
              <button disabled={!pid || laedt} onClick={erstellen} className="inline-flex items-center justify-center gap-2 rounded-full bg-champagne-300 px-5 py-2.5 text-sm font-medium text-ink-950 disabled:opacity-50">
                <CalendarRange className="size-4" />{laedt && !entwurf ? "Rechne …" : "Entwurf ansehen"}
              </button>
            </div>
            {inst && <p className="mt-4 border-t border-line pt-4 text-xs text-text-3">Nur Objekte, die für die Installation freigegeben sind (Installation › Freigabe). Jedes bekommt denselben Vorschlag wie einzeln aus dem Objekt: WE-Regel, Halbtage, Trupp-Fenster, Zugang. Ohne freien Trupp gibt es keine Mail.</p>}
            {projekt && !inst && <NurAdmin hinweis={false}><Frist key={projekt.id} projekt={projekt} geaendert={() => { setEntwurf(null); }} /></NurAdmin>}
          </Karte>

          {meldung && <div role="status" className={`rounded-xl border px-4 py-3 text-sm ${meldung.gut ? "border-st-installation/30 bg-st-installation/[0.07]" : "border-st-kritisch/30 bg-st-kritisch/[0.07]"}`}>{meldung.text}</div>}

          {entwurf && (
            <>
              <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                <StatTile titel="Bekommen Vorschlag" wert={entwurf.geplant} akzent unter={`von ${n(entwurf.kandidaten)} möglichen`} />
                <StatTile titel="Mails" wert={entwurf.mails} unter={entwurf.gebuendelt ? "eine je Kontakt" : "eine je Objekt"} />
                <StatTile titel="Anrufliste" wert={entwurf.anrufliste} unter="ohne Mail-Adresse" />
                <StatTile titel="Erste Mail" wert={`${tagKurz(entwurf.erste_mail).split(",")[0]} ${uhr(entwurf.erste_mail)}`} unter={inst ? "Termine nach Trupp-Plan" : entwurf.frist ? `Termine bis ${datum(entwurf.frist)}` : "kein Enddatum fürs Gebiet"} />
              </div>

              {entwurf.hinweise.map((h) => (
                <div key={h} className="flex items-start gap-3 rounded-xl border border-st-klaerung/30 bg-st-klaerung/[0.06] p-3.5 text-sm">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0 text-[#f3c26b]" />{h}
                </div>
              ))}

              <div className="grid gap-6 lg:grid-cols-2">
                <Karte titel="Plan je Tag">
                  {tage.length === 0 ? <p className="text-sm text-text-2">Kein Termin im Plan.</p> : (
                    <ul className="grid gap-2">
                      {tage.map(([t, v]) => (
                        <li key={t} className="grid grid-cols-[6.5rem_minmax(0,1fr)_2.5rem] items-center gap-3 text-sm">
                          <span className="text-text-2">{tagKurz(`${t}T12:00:00`)}</span>
                          <span className="h-2 rounded-full bg-white/[0.06]"><span className="block h-full rounded-full bg-champagne-300" style={{ width: `${(v / tagMax) * 100}%` }} /></span>
                          <span className="tabular text-right">{v}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </Karte>
                <Karte titel="Übersprungen">
                  {entwurf.uebersprungen.length === 0 ? <p className="text-sm text-text-2">Niemand.</p> : (
                    <ul className="grid gap-2.5">
                      {entwurf.uebersprungen.map((u) => (
                        <li key={u.grund} className="flex items-baseline justify-between gap-4 text-sm">
                          <span className="text-text-2">{u.satz}</span><span className="tabular shrink-0">{n(u.anzahl)}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  {entwurf.empfaenger_spitze.length > 0 && (
                    <div className="mt-5 border-t border-line pt-4">
                      <div className="mb-2 flex items-center gap-2 text-xs text-text-3"><Users className="size-3.5" />Meiste Objekte je Kontakt</div>
                      <ul className="grid gap-1.5 text-sm">
                        {entwurf.empfaenger_spitze.map((e) => <li key={e.empfaenger} className="flex justify-between gap-3"><span className="truncate text-text-2">{e.empfaenger}</span><span className="tabular">{e.objekte}</span></li>)}
                      </ul>
                    </div>
                  )}
                </Karte>
              </div>

              <Karte titel={`Vorschläge (${n(entwurf.plan.length)})`}>
                <ul className="grid gap-2">
                  {(alle ? entwurf.plan : entwurf.plan.slice(0, 25)).map((z) => (
                    <li key={z.objekt_id} className="grid gap-1 rounded-xl border border-line px-3.5 py-2.5 text-sm sm:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)_minmax(0,1fr)] sm:items-center sm:gap-4">
                      <span className="min-w-0 truncate">{z.adresse} <span className="text-text-3">· {z.we} WE</span></span>
                      <span className="tabular text-text-2">{tagKurz(z.beginnt)}, {uhr(z.beginnt)} · {z.erkunder}</span>
                      <span className="min-w-0 truncate text-xs text-text-3" title={z.grund}>{z.empfaenger}</span>
                    </li>
                  ))}
                </ul>
                {!alle && entwurf.plan.length > 25 && <button onClick={() => setAlle(true)} className="mt-3 text-sm text-champagne-200">Alle {n(entwurf.plan.length)} zeigen</button>}
              </Karte>

              <div className="glass flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-sm text-text-2">Freigeben legt die Vorschläge an und stellt {anz(entwurf.mails, "Mail", "Mails")} in den Postausgang. Hat sich seit dem Entwurf etwas geändert, wird nichts angelegt.</p>
                {!frage
                  ? <button disabled={!admin || laedt || (entwurf.geplant === 0 && entwurf.anrufliste === 0)} title={admin ? "" : "Freigeben dürfen nur Admins"} onClick={() => setFrage(true)} className="inline-flex shrink-0 items-center gap-2 rounded-full bg-champagne-300 px-5 py-2.5 text-sm font-medium text-ink-950 disabled:opacity-50"><Play className="size-4" />Freigeben</button>
                  : <div className="flex shrink-0 flex-wrap gap-2">
                      <button disabled={laedt} onClick={freigeben} className="inline-flex items-center gap-2 rounded-full bg-champagne-300 px-5 py-2.5 text-sm font-medium text-ink-950 disabled:opacity-50"><Mail className="size-4" />{anz(entwurf.mails, "Mail", "Mails")} senden</button>
                      <button onClick={() => setFrage(false)} className="rounded-full border border-line px-5 py-2.5 text-sm text-text-2">Abbrechen</button>
                    </div>}
              </div>
            </>
          )}

          {projekt && <NurAdmin hinweis={false}><DauerlaufKarte key={art} art={art} projekt={projekt} dauer={dauer} geaendert={() => setNeu((x) => x + 1)} /></NurAdmin>}

          <Karte titel="Läufe">
            {!laeufe?.length ? <p className="text-sm text-text-2">Noch kein Terminplan freigegeben.</p> : (
              <ul className="grid gap-2">
                {laeufe.map((l) => <LaufZeile key={l.lauf} lauf={l} gestoppt={() => setNeu((x) => x + 1)} />)}
              </ul>
            )}
          </Karte>
          <p className="flex items-center gap-2 text-xs text-text-3"><PhoneCall className="size-3.5" />Objekte ohne Mail-Adresse landen als Klärfall „bitte anrufen“ in der Anrufliste.</p>
        </div>
      )}
    </>
  );
}

function Frist({ projekt, geaendert }: { projekt: ProjektKarte; geaendert: () => void }) {
  const [wert, setWert] = useState(projekt.frist ?? "");
  const [text, setText] = useState<string | null>(null);
  async function speichern() {
    try { await sende("PUT", `projekte/${projekt.id}/frist`, { frist: wert || null }); setText(wert ? `Gespeichert: Termine bis ${datum(wert)}.` : "Kein Enddatum mehr."); geaendert(); }
    catch (e) { setText(e instanceof Error ? e.message : "Fehler"); }
  }
  return (
    <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-4 text-xs text-text-2">
      <span>Terminiert bis</span>
      <input type="date" value={wert} onChange={(e) => { setWert(e.target.value); setText(null); }} className="rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-xs text-text" />
      <button onClick={speichern} className="rounded-full border border-line px-3 py-1.5 hover:text-text">Speichern</button>
      <span className="text-text-3">{text ?? "Danach bietet die Buchungsseite keine Termine mehr an."}</span>
    </div>
  );
}

function DauerlaufKarte({ art, projekt, dauer, geaendert }: { art: "erkundung" | "installation"; projekt: ProjektKarte; dauer: Dauerlauf | null; geaendert: () => void }) {
  const an = dauer?.[projekt.id];
  const [max, setMax] = useState(an?.max_je_tag ?? (art === "installation" ? 10 : 50));
  const [horizont, setHorizont] = useState(an?.horizont_tage ?? (art === "installation" ? 42 : 21));
  const [fehler, setFehler] = useState<string | null>(null);
  async function schalten(ein: boolean) {
    setFehler(null);
    try { await sende("PUT", "terminplan/dauerlauf", { projekt_id: projekt.id, an: ein, max_je_tag: max, horizont_tage: horizont, art }); geaendert(); }
    catch (e) { setFehler(e instanceof Error ? e.message : "Fehler"); }
  }
  return (
    <Karte titel={<span className="inline-flex items-center gap-2"><Repeat className="size-4 text-champagne-300" />Laufend fortsetzen</span>}>
      <p className="text-sm text-text-2">Werktags ab 8:00 schreibt das System die nächsten Eigentümer dieses Gebiets an{art === "installation" ? " (Installation, nur freigegebene Objekte)" : ""} – nach denselben Regeln wie oben. Nur wenn die Automatik läuft.</p>
      <div className="mt-4 flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-xs text-text-2">Höchstens je Tag
          <input type="number" min={1} max={500} value={max} onChange={(e) => setMax(Number(e.target.value) || 1)} className="w-24 rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-sm tabular text-text" /></label>
        <label className="grid gap-1 text-xs text-text-2">Termine bis in Tagen
          <input type="number" min={7} max={90} value={horizont} onChange={(e) => setHorizont(Number(e.target.value) || 7)} className="w-24 rounded-lg border border-line bg-ink-900 px-2 py-1.5 text-sm tabular text-text" /></label>
        {an
          ? <><button onClick={() => schalten(true)} className="rounded-full border border-line px-4 py-2 text-sm text-text-2">Übernehmen</button>
              <button onClick={() => schalten(false)} className="rounded-full border border-st-kritisch/30 px-4 py-2 text-sm text-[#ff9d9d]">Ausschalten</button></>
          : <button onClick={() => schalten(true)} className="rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950">Einschalten</button>}
      </div>
      {an && <p className="mt-3 text-xs text-text-3">An seit {datum(an.seit)} · freigegeben von {an.freigegeben_von}{an.letzter_lauf ? ` · zuletzt ${datum(an.letzter_lauf)}` : " · noch nicht gelaufen"}</p>}
      {an?.statistik && an.statistik.objekte > 0 && <p className="mt-1 text-xs text-text-3">Bisher an {n(an.statistik.tage)} Tagen {anz(an.statistik.objekte, "Objekt", "Objekte")} angeschrieben · {n(an.statistik.laufen)} laufen · {n(an.statistik.gebucht)} gebucht · {n(an.statistik.antwort)} mit Antwort · {n(an.statistik.gestoppt)} gestoppt</p>}
      {an && an.gueltig === false && <p className="mt-2 rounded-lg border border-st-kritisch/30 bg-st-kritisch/[0.05] px-3 py-2 text-xs text-[#ff9d9d]">Ruht: {an.freigegeben_von} ist kein Admin mehr. Ein Admin muss die Freigabe mit „Übernehmen“ neu bestätigen.</p>}
      {fehler && <p className="mt-3 text-xs text-[#ff9d9d]">{fehler}</p>}
    </Karte>
  );
}

function LaufZeile({ lauf, gestoppt }: { lauf: Lauf; gestoppt: () => void }) {
  const [frage, setFrage] = useState<null | "stopp" | "storno">(null);
  const [text, setText] = useState<string | null>(null);
  const admin = useIstAdmin();
  async function stoppen() {
    try {
      const r = await sende<{ gestoppt: number; mails_angehalten: number; dauerlauf_beendet: string[] }>("POST", `terminplan/laeufe/${encodeURIComponent(lauf.lauf)}/stoppen`);
      setText(`Terminplan gestoppt: ${r.gestoppt} Objekte angehalten, ${r.mails_angehalten} wartende Mails gehen nicht mehr raus.`
        + (r.dauerlauf_beendet.length ? ` „Laufend fortsetzen“ ist beendet für ${r.dauerlauf_beendet.join(", ")}.` : ""));
      gestoppt();
    } catch (e) { setText(e instanceof Error ? e.message : "Fehler"); }
    setFrage(null);
  }
  async function stornieren() {
    try {
      const r = await sende<{ storniert: number; zurueck_auf_neu: number }>("POST", `terminplan/laeufe/${encodeURIComponent(lauf.lauf)}/vorschlaege-stornieren`, { erwartet: lauf.offene_vorschlaege });
      setText(`${r.storniert} Vorschläge storniert. Die Termine sind wieder frei, die Links gelten nicht mehr, es ging keine Mail raus.`
        + (r.zurueck_auf_neu ? ` ${r.zurueck_auf_neu} Objekte ohne je gesendete Mail stehen wieder auf „offen“.` : ""));
      gestoppt();
    } catch (e) { setText(e instanceof Error ? e.message : "Fehler"); gestoppt(); }
    setFrage(null);
  }
  const knopf = "rounded-full px-3 py-1.5 text-xs";
  return (
    <li className="grid gap-2 rounded-xl border border-line px-3.5 py-2.5 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="min-w-0">
          {lauf.gestoppt_am && lauf.aktiv === 0 && <span className="text-[#ff9d9d]">Gestoppt: </span>}{lauf.titel}
          <span className="text-text-3"> · {lauf.aktiv > 0 ? `${n(lauf.aktiv)} von ${n(lauf.objekte)} Objekten laufen` : `${anz(lauf.objekte, "Objekt", "Objekte")}`}
            {lauf.gestoppt_am && ` · gestoppt am ${datum(lauf.gestoppt_am)} · ${anz(lauf.mails_draussen, "Mail", "Mails")} waren draußen · ${n(lauf.offene_vorschlaege)} offene Vorschläge`} · Nr. {lauf.nr}</span>
        </span>
        {admin && !frage && lauf.aktiv > 0 && <button onClick={() => setFrage("stopp")} className={`inline-flex items-center gap-1.5 border border-st-kritisch/30 text-[#ff9d9d] ${knopf}`}><Square className="size-3" />Terminplan stoppen</button>}
        {admin && !frage && lauf.aktiv === 0 && lauf.offene_vorschlaege > 0 && <button onClick={() => setFrage("storno")} className={`border border-line text-text-2 ${knopf}`}>Offene Vorschläge dieses Laufs stornieren</button>}
      </div>
      {frage === "stopp" && (
        <div className="rounded-lg border border-st-kritisch/30 bg-st-kritisch/[0.05] p-3 text-xs text-text-2">
          <p className="font-medium text-text">Terminplan für {anz(lauf.aktiv, "Objekt", "Objekte")} stoppen?</p>
          <p className="mt-1">Diese Objekte bekommen keine Anfrage und keine Erinnerung mehr. Mails, die schon draußen sind, holt das nicht zurück. Offene Vorschläge und ihre Links bleiben gültig; danach lassen sie sich hier stornieren. Ist für das Projekt „Laufend fortsetzen“ an, endet das mit.</p>
          <div className="mt-2 flex gap-2"><button onClick={stoppen} className={`bg-st-kritisch text-white ${knopf}`}>{anz(lauf.aktiv, "Objekt", "Objekte")} stoppen</button><button onClick={() => setFrage(null)} className={`border border-line ${knopf}`}>Abbrechen</button></div>
        </div>
      )}
      {frage === "storno" && (
        <div className="rounded-lg border border-champagne-400/30 bg-champagne-400/[0.05] p-3 text-xs text-text-2">
          <p className="font-medium text-text">{n(lauf.offene_vorschlaege)} offene Vorschläge stornieren?</p>
          <p className="mt-1">Die Termine werden wieder frei. Die Links dieser Vorschläge gelten nicht mehr. Es geht keine Mail raus ({anz(lauf.mails_draussen, "Mail", "Mails")} waren schon draußen). Bestätigte Termine bleiben. Das Storno ist endgültig.</p>
          <div className="mt-2 flex gap-2"><button onClick={stornieren} className={`bg-champagne-300 font-medium text-ink-950 ${knopf}`}>{anz(lauf.offene_vorschlaege, "Vorschlag", "Vorschläge")} stornieren</button><button onClick={() => setFrage(null)} className={`border border-line ${knopf}`}>Abbrechen</button></div>
        </div>
      )}
      {text && <p className="text-xs text-text-2">{text}</p>}
    </li>
  );
}
