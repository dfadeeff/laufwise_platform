import { useEffect, useRef, useState } from "react";
import { Building2, Search } from "lucide-react";
import { StatusChip } from "./ui";
import { hole, type ObjektSeite, type ObjektZeile } from "../lib/api";

/** ⌘K / Strg+K: find an object by street, name, mail, phone or OXG-ID from anywhere. */
export default function Suchpalette({ schliessen, waehle }: { schliessen: () => void; waehle: (id: string) => void }) {
  const [q, setQ] = useState("");
  const [treffer, setTreffer] = useState<ObjektZeile[] | null>(null);
  const [fehler, setFehler] = useState(false);
  const [aktiv, setAktiv] = useState(0);
  const feld = useRef<HTMLInputElement>(null);

  useEffect(() => { feld.current?.focus(); }, []);
  useEffect(() => {
    const t = q.trim();
    if (t.length < 2) { setTreffer(null); return; }
    let gueltig = true;
    const h = setTimeout(() => {
      hole<ObjektSeite>(`objekte?limit=8&q=${encodeURIComponent(t)}`).then(
        (r) => { if (gueltig) { setTreffer(r.items); setAktiv(0); setFehler(false); } },
        () => gueltig && setFehler(true));
    }, 200);
    return () => { gueltig = false; clearTimeout(h); };
  }, [q]);

  function taste(e: React.KeyboardEvent) {
    if (e.key === "Escape") schliessen();
    if (!treffer?.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setAktiv((a) => (a + 1) % treffer.length); }
    if (e.key === "ArrowUp") { e.preventDefault(); setAktiv((a) => (a - 1 + treffer.length) % treffer.length); }
    if (e.key === "Enter") waehle(treffer[aktiv].id);
  }

  const zuKurz = q.trim().length < 2;
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center px-3 pt-[10vh]" role="dialog" aria-modal aria-label="Objekt suchen">
      <div className="absolute inset-0 bg-ink-950/75 backdrop-blur-sm" onClick={schliessen} />
      <div className="relative w-full max-w-xl overflow-hidden rounded-2xl border border-line bg-ink-850 shadow-2xl" style={{ animation: "rise .25s ease both" }}>
        <div className="flex items-center gap-3 border-b border-line px-4">
          <Search className="size-4 shrink-0 text-text-3" />
          <input ref={feld} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={taste} role="combobox" aria-expanded={!!treffer?.length}
            placeholder="Adresse, Name, Mail, Telefon oder OXG-ID" className="min-w-0 flex-1 bg-transparent py-4 text-base outline-none placeholder:text-text-3" />
          <kbd className="hidden rounded border border-line px-1.5 text-[10px] text-text-3 sm:block">Esc</kbd>
        </div>
        <div className="max-h-[60vh] overflow-y-auto p-2">
          {zuKurz && <p className="px-3 py-4 text-sm text-text-3">Mindestens zwei Zeichen: Straße, Name, Mail, Telefonnummer oder OXG-ID.</p>}
          {!zuKurz && fehler && <p className="px-3 py-4 text-sm text-text-2">Die Suche hat nicht geklappt. Bitte noch einmal.</p>}
          {!zuKurz && !fehler && treffer === null && <p className="px-3 py-4 text-sm text-text-3">Suche läuft …</p>}
          {!zuKurz && treffer?.length === 0 && <p className="px-3 py-4 text-sm text-text-2">Kein Objekt gefunden. Prüfen Sie die Schreibweise oder suchen Sie nach der Telefonnummer.</p>}
          <ul role="listbox">
            {treffer?.map((o, i) => (
              <li key={o.id} role="option" aria-selected={i === aktiv}>
                <button onMouseEnter={() => setAktiv(i)} onClick={() => waehle(o.id)}
                  className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left ${i === aktiv ? "bg-white/[0.06]" : ""}`}>
                  <Building2 className="size-4 shrink-0 text-text-3" />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm">{o.strasse}</span>
                    <span className="block truncate text-xs text-text-3">{o.plz} {o.ort}{o.kontakt ? ` · ${o.kontakt}` : ""} · {o.we} WE</span>
                  </span>
                  <span className="hidden sm:block"><StatusChip status={o.status} klein /></span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
