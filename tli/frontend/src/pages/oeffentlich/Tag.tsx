import { FaserLinie } from "../../components/Faser";
import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Check, DoorClosed, MapPin, Navigation, Phone } from "lucide-react";
import BefundFormular, { type Befund } from "../../components/BefundFormular";
import { ApiFehler, holeOeffentlich, sende } from "../../lib/api";
import { tagVoll, uhr } from "../../lib/format";

type Termin = {
  objekt_id: string; buchung_status: string; beginnt: string; endet: string; adresse: string; plz_ort: string; we: number;
  referenz: string; kontakt: string | null; telefon: string | null; hinweis: string | null; ergebnis: string;
  aufwand_vorschlag: number; aufwand_quelle: string;
};
type Seite = { erkunder: string; tag: string; gueltig_bis: string; termine: Termin[] };

export default function Tag() {
  const { token = "" } = useParams();
  const [seite, setSeite] = useState<Seite | null>(null);
  const [fehler, setFehler] = useState<string | null>(null);
  const [offen, setOffen] = useState<{ id: string; art: "befund" | "kein_zugang" } | null>(null);
  const [feldfehler, setFeldfehler] = useState<Record<string, string>>({});
  const [meldung, setMeldung] = useState<string | null>(null);
  const [sendet, setSendet] = useState(false);

  useEffect(() => {
    holeOeffentlich<Seite>(`tag/${token}`).then(setSeite, (e) => setFehler(e instanceof ApiFehler ? e.message : "Die Seite konnte nicht geladen werden."));
  }, [token]);

  async function speichern(pfad: string, body: unknown, erfolg: string) {
    setSendet(true); setFeldfehler({}); setMeldung(null);
    try {
      setSeite(await sende<Seite>("POST", `tag/${token}/${pfad}`, body, "/api/public"));
      setOffen(null); setMeldung(erfolg);
    } catch (e) {
      if (e instanceof ApiFehler) { setFeldfehler(e.felder); setMeldung(e.message); } else setMeldung("Nicht gespeichert – bitte noch einmal.");
    } finally { setSendet(false); }
  }

  const erledigt = seite?.termine.filter((t) => t.ergebnis !== "offen").length ?? 0;

  return (
    <div className="mx-auto min-h-dvh max-w-xl px-4 pb-16 pt-6">
      {fehler && <div className="glass p-6"><div className="text-lg font-semibold">Link nicht nutzbar</div><p className="mt-2 text-sm text-text-2">{fehler}</p></div>}
      {seite && (
        <>
          <header className="mb-5">
            <div className="eyebrow">Tagesplan · {seite.erkunder}</div>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight">{tagVoll(`${seite.tag}T12:00:00`)}</h1>
          <FaserLinie className="mt-3 opacity-80" />
            <div className="mt-3 flex items-center gap-3">
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/10">
                <div className="h-full rounded-full bg-champagne-300 transition-all" style={{ width: `${seite.termine.length ? (erledigt / seite.termine.length) * 100 : 0}%` }} />
              </div>
              <span className="tabular text-xs text-text-2">{erledigt} von {seite.termine.length} erfasst</span>
            </div>
          </header>
          {meldung && <div role="status" className="glass mb-4 px-4 py-3 text-sm">{meldung}</div>}
          {seite.termine.length === 0 && <div className="glass p-6 text-sm text-text-2">Für diesen Tag stehen keine Termine an.</div>}
          <ol className="grid grid-cols-[minmax(0,1fr)] gap-3">
            {seite.termine.map((t) => (
              <li key={t.objekt_id} className={`glass p-4 ${t.ergebnis !== "offen" ? "opacity-70" : ""}`}>
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="tabular text-sm text-champagne-200">{uhr(t.beginnt)} – {uhr(t.endet)}</div>
                    <div className="mt-0.5 text-lg font-semibold leading-snug">{t.adresse}</div>
                    <div className="text-sm text-text-2">{t.plz_ort} · {t.we} WE · {t.referenz}</div>
                  </div>
                  {t.ergebnis === "erfasst" && <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-st-installation/15 px-2.5 py-1 text-xs text-[#7ee08c]"><Check className="size-3.5" />Erfasst</span>}
                  {t.ergebnis === "kein_zugang" && <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-st-kritisch/15 px-2.5 py-1 text-xs text-[#ff9d9d]"><DoorClosed className="size-3.5" />Kein Zugang</span>}
                </div>
                {(t.kontakt || t.telefon) && (
                  <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-text-2">
                    {t.kontakt && <span>{t.kontakt}</span>}
                    {t.telefon && <a href={`tel:${t.telefon}`} className="inline-flex items-center gap-1.5 text-champagne-200"><Phone className="size-4" />{t.telefon}</a>}
                  </div>
                )}
                <div className="mt-3 flex flex-wrap gap-2">
                  <a href={`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(`${t.adresse}, ${t.plz_ort}`)}`} target="_blank" rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-full border border-line px-3.5 py-2 text-sm text-text-2"><Navigation className="size-4" />Route</a>
                  {t.ergebnis === "offen" && (
                    <>
                      <button onClick={() => { setOffen({ id: t.objekt_id, art: "befund" }); setFeldfehler({}); }} className="inline-flex items-center gap-1.5 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950"><MapPin className="size-4" />Ergebnis erfassen</button>
                      <button onClick={() => setOffen({ id: t.objekt_id, art: "kein_zugang" })} className="rounded-full border border-line px-3.5 py-2 text-sm text-text-2">Kein Zugang</button>
                    </>
                  )}
                </div>
                {offen?.id === t.objekt_id && offen.art === "befund" && (
                  <div className="mt-4 border-t border-line pt-4">
                    <BefundFormular we={t.we} fehler={feldfehler} sendet={sendet} abbrechen={() => setOffen(null)}
                      absenden={(b: Befund) => speichern(`erkundung/${t.objekt_id}`, { version: 0, ...b }, `${t.adresse}: Erkundung gespeichert.`)} />
                  </div>
                )}
                {offen?.id === t.objekt_id && offen.art === "kein_zugang" && (
                  <KeinZugang sendet={sendet} abbrechen={() => setOffen(null)}
                    absenden={(art, grund) => speichern(`kein-zugang/${t.objekt_id}`, { art, grund }, `${t.adresse}: gemeldet. Das Büro klärt einen neuen Termin.`)} />
                )}
              </li>
            ))}
          </ol>
          <p className="mt-6 text-center text-xs text-text-3">Dieser Link gilt bis {tagVoll(seite.gueltig_bis)}, {uhr(seite.gueltig_bis)} Uhr. Bitte nicht weitergeben.</p>
        </>
      )}
      {!seite && !fehler && <div className="glass h-40 animate-pulse" />}
    </div>
  );
}

function KeinZugang({ sendet, absenden, abbrechen }: { sendet: boolean; absenden: (art: string, grund: string) => void; abbrechen: () => void }) {
  const [art, setArt] = useState("niemand_angetroffen");
  const [grund, setGrund] = useState("");
  return (
    <div className="mt-4 grid gap-3 border-t border-line pt-4">
      <div className="flex flex-wrap gap-2">
        {[["niemand_angetroffen", "Niemand angetroffen"], ["kein_zugang", "Kein Zugang"]].map(([k, v]) => (
          <button key={k} onClick={() => setArt(k)} aria-pressed={art === k}
            className={`rounded-full border px-3.5 py-2 text-sm ${art === k ? "border-champagne-400/60 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2"}`}>{v}</button>
        ))}
      </div>
      <input value={grund} onChange={(e) => setGrund(e.target.value)} maxLength={500} placeholder="Was war los? (freiwillig)"
        className="rounded-xl border border-line bg-ink-900 px-3 py-2.5 text-base outline-none focus:border-champagne-400/50" />
      <div className="flex gap-2">
        <button disabled={sendet} onClick={() => absenden(art, grund.trim())} className="rounded-full bg-champagne-300 px-5 py-2.5 text-sm font-medium text-ink-950 disabled:opacity-50">Melden</button>
        <button onClick={abbrechen} className="rounded-full border border-line px-5 py-2.5 text-sm text-text-2">Abbrechen</button>
      </div>
    </div>
  );
}
