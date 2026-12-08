import { useRef, useState } from "react";
import { ImageUp, Trash2 } from "lucide-react";
import { ApiFehler, sende, useDaten } from "../lib/api";

type Logo = { content_type: string; groesse: number; sha256: string; geaendert_am: string; geaendert_von: string; im_mailkopf: boolean } | null;
const TITEL = { links: "Logo links (Netzbetreiber)", rechts: "Logo rechts (Firma)" } as const;

/** Spec 05 S2 „Logos auf Aushang und E-Mail“: saves at once, not with „Absender speichern“. */
export default function LogoKarte() {
  const [neu, setNeu] = useState(0);
  const { daten } = useDaten<Record<"links" | "rechts", Logo>>("einstellungen/logos", neu);
  return (
    <div className="glass mb-5 grid gap-4 p-5 sm:p-6">
      <div>
        <h3 className="font-semibold">Logos auf Aushang und E-Mail</h3>
        <p className="mt-1 text-sm text-text-2">PNG oder SVG, höchstens 500 kB. Ohne Logo bleibt die Stelle leer. Im Kopf der E-Mails erscheint ein Logo nur als PNG bis 300 kB – ein SVG steht nur auf dem Aushang.</p>
        <p className="mt-1 text-xs text-text-3">Logos fremder Firmen (z. B. des Netzbetreibers) nur verwenden, wenn der Vertrag es erlaubt.</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {(["links", "rechts"] as const).map((p) => <Kachel key={p} pos={p} logo={daten?.[p] ?? null} geaendert={() => setNeu((x) => x + 1)} />)}
      </div>
    </div>
  );
}

function Kachel({ pos, logo, geaendert }: { pos: "links" | "rechts"; logo: Logo; geaendert: () => void }) {
  const eingabe = useRef<HTMLInputElement>(null);
  const [laedt, setLaedt] = useState(false);
  const [fehler, setFehler] = useState<string | null>(null);

  async function hochladen(f: File) {
    setFehler(null);
    const typ = f.type || (f.name.toLowerCase().endsWith(".svg") ? "image/svg+xml" : f.name.toLowerCase().endsWith(".png") ? "image/png" : "");
    if (!["image/png", "image/svg+xml"].includes(typ)) return setFehler("Bitte ein PNG oder SVG wählen.");
    if (f.size === 0) return setFehler("Die Datei ist leer.");
    if (f.size > 500 * 1024) return setFehler("Das Logo ist größer als 500 kB.");
    setLaedt(true);
    try {
      const b64 = await new Promise<string>((ok, nein) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] ?? ""); r.onerror = nein; r.readAsDataURL(f); });
      await sende("PUT", `einstellungen/logos/${pos}`, { content_type: typ, inhalt_b64: b64 });
      geaendert();
    } catch (e) { setFehler(e instanceof ApiFehler ? (Object.values(e.felder)[0] ?? e.message) : "Hochladen ging nicht."); }
    finally { setLaedt(false); if (eingabe.current) eingabe.current.value = ""; }
  }
  async function entfernen() {
    setLaedt(true); setFehler(null);
    try { await sende("DELETE", `einstellungen/logos/${pos}`); geaendert(); }
    catch (e) { setFehler(e instanceof ApiFehler ? e.message : "Entfernen ging nicht."); } finally { setLaedt(false); }
  }

  return (
    <div className="grid gap-3 rounded-xl border border-line p-4">
      <div className="text-sm font-medium">{TITEL[pos]}</div>
      <div className="grid h-24 place-items-center rounded-lg bg-white/[0.94] p-3">
        {logo ? <img src={`/api/v1/einstellungen/logos/${pos}/bild?v=${logo.sha256}`} alt={TITEL[pos]} className="max-h-full max-w-full object-contain" />
          : <span className="text-xs text-black/45">Kein Logo</span>}
      </div>
      {logo && <div className="text-xs text-text-3">{logo.content_type === "image/png" ? "PNG" : "SVG"} · {(logo.groesse / 1024).toLocaleString("de-DE", { maximumFractionDigits: 1 })} kB · {logo.im_mailkopf ? "steht im Mailkopf" : "nur auf dem Aushang"}</div>}
      {fehler && <div className="text-xs text-st-kritisch">{fehler}</div>}
      <div className="flex flex-wrap gap-2">
        <input ref={eingabe} type="file" accept="image/png,image/svg+xml,.png,.svg" className="hidden" onChange={(e) => e.target.files?.[0] && hochladen(e.target.files[0])} />
        <button disabled={laedt} onClick={() => eingabe.current?.click()} className="inline-flex items-center gap-1.5 rounded-full border border-line px-3.5 py-1.5 text-xs text-text-2 hover:text-text disabled:opacity-40">
          <ImageUp className="size-3.5" />{laedt ? "Lädt …" : logo ? "Ersetzen" : "Hochladen"}</button>
        {logo && <button disabled={laedt} onClick={entfernen} className="inline-flex items-center gap-1.5 rounded-full border border-rose-400/40 px-3.5 py-1.5 text-xs text-rose-300 disabled:opacity-40"><Trash2 className="size-3.5" />Entfernen</button>}
      </div>
    </div>
  );
}
