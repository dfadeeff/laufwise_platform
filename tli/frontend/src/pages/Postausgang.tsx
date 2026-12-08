import { useState } from "react";
import { Link } from "react-router-dom";
import { Fehler, Seitenkopf } from "../components/ui";
import { Mails } from "../components/ObjektAktionen";
import { useDaten, type PostausgangSeite } from "../lib/api";
import { MAILART, MAILSTATUS, n, anz } from "../lib/format";

const REIHE = ["wartet", "zurueckgestellt", "blockiert", "sendet", "unbestaetigt", "simuliert", "gesendet", "ueberholt"];

export default function Postausgang() {
  const [status, setStatus] = useState<string | null>(new URLSearchParams(window.location.search).get("status") ?? "wartet");
  const [art, setArt] = useState("");
  const [quelle, setQuelle] = useState("tli");
  const [limit, setLimit] = useState(50);
  const q = new URLSearchParams({ limit: String(limit) });
  if (status) q.append("status", status);
  if (art) q.set("art", art);
  if (quelle) q.set("quelle", quelle);
  const { daten, fehler, laedt } = useDaten<PostausgangSeite>(`postausgang?${q}`);

  return (
    <>
      <Seitenkopf eyebrow="Versand" titel="Postausgang"
        unter="Jede Mail, die das System schreibt. „Versand simuliert“: Microsoft 365 ist nicht verbunden oder der Versand ausgeschaltet – sie wäre jetzt rausgegangen. „Gesendet“ heißt: im Postfach termin@ unter „Gesendete Elemente“ gefunden." />
      <div className="glass mb-5 grid grid-cols-[minmax(0,1fr)] gap-3 p-4">
        <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1 sm:flex-wrap">
          <Chip an={status === null} onClick={() => setStatus(null)} label="Alle" zahl={daten ? Object.values(daten.zaehler).reduce((a, b) => a + b, 0) : undefined} />
          {REIHE.map((s) => <Chip key={s} an={status === s} onClick={() => { setStatus(s); setLimit(50); }} label={MAILSTATUS[s].label} farbe={MAILSTATUS[s].farbe} zahl={daten?.zaehler[s] ?? 0} />)}
        </div>
        <div className="flex flex-col gap-2 sm:flex-row">
          <select value={art} onChange={(e) => setArt(e.target.value)} className="rounded-xl border border-line bg-ink-850 px-3 py-2 text-sm">
            <option value="">Alle Arten</option>
            {Object.entries(MAILART).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          <select value={quelle} onChange={(e) => setQuelle(e.target.value)} className="rounded-xl border border-line bg-ink-850 px-3 py-2 text-sm">
            <option value="tli">Nur von hier</option>
            <option value="cockpit">Aus Cockpit übernommen</option>
            <option value="">Alle</option>
          </select>
        </div>
      </div>
      {fehler && <Fehler text={fehler} />}
      <div className="mb-3 text-xs text-text-3">{daten ? `${anz(daten.gesamt, "Mail", "Mails")}` : "…"}</div>
      {daten && daten.items.length === 0 && <div className="glass p-6 text-sm text-text-2">Hier ist nichts. {status === "wartet" ? "Keine Mail wartet auf den Versand." : ""}</div>}
      <div className={`grid gap-4 ${laedt ? "opacity-50" : ""}`}>
        {Object.entries(gruppiere(daten?.items ?? [])).map(([key, liste]) => (
          <div key={key} className="glass p-4 sm:p-5">
            <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
              {liste[0].objekt_id ? <Link to={`?objekt=${liste[0].objekt_id}`} className="font-medium hover:text-champagne-200">{liste[0].adresse}</Link> : <span className="font-medium">Ohne Objekt</span>}
              {liste[0].referenz && <span className="text-xs text-text-3">{liste[0].referenz}</span>}
            </div>
            <Mails mails={liste} />
          </div>
        ))}
      </div>
      {daten && daten.items.length < daten.gesamt && (
        <div className="mt-5 flex justify-center">
          <button onClick={() => setLimit((l) => Math.min(l + 50, 200))} disabled={limit >= 200}
            className="rounded-full border border-line px-5 py-2 text-sm text-text-2 disabled:opacity-40">{limit >= 200 ? "Bitte Filter eingrenzen" : "Mehr laden"}</button>
        </div>
      )}
    </>
  );
}

function gruppiere<T extends { objekt_id: string | null; id: string }>(xs: T[]): Record<string, T[]> {
  const out: Record<string, T[]> = {};
  xs.forEach((x) => { const k = x.objekt_id ?? x.id; (out[k] ??= []).push(x); });
  return out;
}

function Chip({ an, onClick, label, farbe, zahl }: { an: boolean; onClick: () => void; label: string; farbe?: string; zahl?: number }) {
  return (
    <button onClick={onClick} aria-pressed={an}
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs ${an ? "border-champagne-400/40 bg-champagne-400/10 text-champagne-100" : "border-line text-text-2"}`}>
      {farbe && <span className="size-1.5 rounded-full" style={{ background: farbe }} />}{label}{zahl !== undefined && <span className="tabular text-text-3">{n(zahl)}</span>}
    </button>
  );
}
