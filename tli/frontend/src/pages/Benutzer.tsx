import { useState } from "react";
import { KeyRound, ShieldCheck, UserPlus } from "lucide-react";
import { Fehler, Karte, Seitenkopf } from "../components/ui";
import { ApiFehler, sende, useDaten } from "../lib/api";
import { relativ } from "../lib/format";

type B = { id: string; version: number; email: string; name: string; rolle: "admin" | "buero"; aktiv: boolean; verbunden: boolean; angelegt_von: string; zuletzt_am: string | null };
const ROLLE = { admin: "Admin", buero: "Büro" } as const;
const feld = "rounded-xl border border-line bg-ink-850 px-3 py-2 text-sm";

export default function Benutzer() {
  const [neu, setNeu] = useState(0);
  const { daten, fehler } = useDaten<B[]>("benutzer", neu);
  const [meldung, setMeldung] = useState<string | null>(null);
  const aendern = async (b: B, rolle: B["rolle"], aktiv: boolean) => {
    setMeldung(null);
    try { await sende("PUT", `benutzer/${b.id}`, { version: b.version, rolle, aktiv }); setNeu((x) => x + 1); } catch (e) { setMeldung((e as Error).message); }
  };
  return (
    <>
      <Seitenkopf eyebrow="System" titel="Zugänge"
        unter="Angemeldet wird mit dem Microsoft-Konto von TLI – nur, wer hier eingeladen ist. Büro: die tägliche Arbeit. Admin: zusätzlich Einstellungen, Team, Feiertage, Projekte, Excel-Listen, Freigabe der Vorlagen und diese Seite. Wer gesperrt wird, ist sofort abgemeldet." />
      {fehler && <Fehler text={fehler} />}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,380px)]">
        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-3">
          {daten?.map((b) => (
            <div key={b.id} className={`glass flex flex-wrap items-center gap-3 p-4 ${b.aktiv ? "" : "opacity-60"}`}>
              <div className="grid size-10 shrink-0 place-items-center rounded-full bg-champagne-300/15 text-champagne-200">
                {b.rolle === "admin" ? <ShieldCheck className="size-5" /> : <KeyRound className="size-5" />}
              </div>
              <div className="min-w-0 flex-1">
                <div className="truncate font-medium">{b.name}</div>
                <div className="truncate text-xs text-text-3">{b.email} · {b.zuletzt_am ? `zuletzt ${relativ(b.zuletzt_am)}` : b.verbunden ? "verbunden" : "noch nie angemeldet"} · eingeladen von {b.angelegt_von}</div>
              </div>
              <select aria-label={`Rolle von ${b.name}`} value={b.rolle} onChange={(e) => aendern(b, e.target.value as B["rolle"], b.aktiv)} className={feld}>
                <option value="buero">Büro</option><option value="admin">Admin</option>
              </select>
              <button onClick={() => aendern(b, b.rolle, !b.aktiv)} className="rounded-full border border-line px-3 py-1.5 text-xs">{b.aktiv ? "Sperren" : "Wieder freischalten"}</button>
            </div>
          ))}
          {meldung && <p role="status" className="text-sm text-[#ff9d9d]">{meldung}</p>}
        </div>
        <Einladen fertig={() => setNeu((x) => x + 1)} />
      </div>
    </>
  );
}

function Einladen({ fertig }: { fertig: () => void }) {
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [rolle, setRolle] = useState<keyof typeof ROLLE>("buero");
  const [f, setF] = useState<Record<string, string>>({});
  const [meldung, setMeldung] = useState<string | null>(null);
  const senden = async () => {
    setF({}); setMeldung(null);
    try { await sende("POST", "benutzer", { email, name, rolle }); setEmail(""); setName(""); setMeldung(`${name} kann sich jetzt mit dem Microsoft-Konto anmelden.`); fertig(); }
    catch (e) { if (e instanceof ApiFehler && Object.keys(e.felder).length) setF(e.felder); else setMeldung((e as Error).message); }
  };
  return (
    <Karte titel="Einladen">
      <div className="grid gap-3">
        <label className="grid gap-1 text-xs text-text-3">Name<input value={name} onChange={(e) => setName(e.target.value)} className={feld} /></label>
        <label className="grid gap-1 text-xs text-text-3">E-Mail (Microsoft-Konto bei TLI)<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="vorname.name@tli-technik.de" className={feld} />
          {f.email && <span className="text-[#ff9d9d]">{f.email}</span>}</label>
        <label className="grid gap-1 text-xs text-text-3">Rolle<select value={rolle} onChange={(e) => setRolle(e.target.value as keyof typeof ROLLE)} className={feld}>
          {Object.entries(ROLLE).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
        <button disabled={!email || !name} onClick={senden} className="inline-flex w-fit items-center gap-1.5 rounded-full bg-champagne-300 px-4 py-2 text-sm font-medium text-ink-950 disabled:opacity-40"><UserPlus className="size-4" />Einladen</button>
        {meldung && <p role="status" className="text-sm text-text-2">{meldung}</p>}
        <p className="text-xs text-text-3">Es geht keine Mail raus: die Person öffnet die App und meldet sich mit Microsoft an. Der zweite Faktor kommt von Microsoft.</p>
      </div>
    </Karte>
  );
}
