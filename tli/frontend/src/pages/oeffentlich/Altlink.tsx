import { FaserNetz } from "../../components/FaserNetz";
import { FaserLinie } from "../../components/Faser";
import { useEffect, useState } from "react";
import { Mail, Phone } from "lucide-react";
import { holeOeffentlich } from "../../lib/api";

// Someone clicked a link from a mail of the old system (termin.tli-tech.de/booking/…). Those links cannot be
// resolved any more; every live appointment got a mail with its new link (vorgang/umstellung.py).
type Kontakt = { firma: string | null; kontakt_telefon: string | null; kontakt_email: string | null; impressum_url: string | null; datenschutz_url: string | null };

export default function Altlink() {
  const [k, setK] = useState<Kontakt | null>(null);
  useEffect(() => { holeOeffentlich<Kontakt>("kontakt").then(setK, () => setK(null)); }, []);
  return (
    <div className="relative min-h-dvh overflow-hidden bg-[#f6f3ee] text-[#1c2230]" style={{ colorScheme: "light" }}>
      <FaserNetz hell />
      <div className="relative z-10 mx-auto max-w-xl px-5 pb-16 pt-8 sm:pt-14">
        <div className="text-xs font-medium uppercase tracking-[0.18em] text-[#8a7350]">{k?.firma ?? "Glasfaser-Ausbau"}</div>
        <h1 className="mt-2 text-[1.7rem] font-semibold leading-tight tracking-tight sm:text-3xl">Dieser Link gilt nicht mehr</h1>
          <FaserLinie className="mt-3 opacity-80" />
        <div className="mt-6 rounded-2xl border border-[#e5dfd3] bg-white p-5 text-[15px] leading-relaxed shadow-sm">
          <p>Wir haben unser Terminsystem umgestellt. Links aus älteren E-Mails funktionieren deshalb nicht mehr.</p>
          <p className="mt-3"><strong>Ihr Termin bleibt bestehen.</strong> Sie haben von uns eine neue E-Mail mit dem aktuellen Link bekommen. Bitte schauen Sie auch im Spam-Ordner nach.</p>
          <p className="mt-3">Finden Sie die E-Mail nicht, melden Sie sich bitte bei uns:</p>
          <div className="mt-4 grid gap-2">
            {k?.kontakt_telefon && <a href={`tel:${k.kontakt_telefon.replace(/[^+\d]/g, "")}`} className="inline-flex items-center gap-2 rounded-xl border border-[#e5dfd3] px-4 py-3 font-medium"><Phone className="size-4 text-[#8a7350]" />{k.kontakt_telefon}</a>}
            {k?.kontakt_email && <a href={`mailto:${k.kontakt_email}`} className="inline-flex items-center gap-2 break-all rounded-xl border border-[#e5dfd3] px-4 py-3 font-medium"><Mail className="size-4 shrink-0 text-[#8a7350]" />{k.kontakt_email}</a>}
          </div>
        </div>
        {(k?.impressum_url || k?.datenschutz_url) && (
          <footer className="mt-8 flex gap-4 text-xs text-[#6b7280]">
            {k.impressum_url && <a href={k.impressum_url} className="underline">Impressum</a>}
            {k.datenschutz_url && <a href={k.datenschutz_url} className="underline">Datenschutz</a>}
          </footer>
        )}
      </div>
    </div>
  );
}
