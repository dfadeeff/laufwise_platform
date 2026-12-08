import { FaserNetz } from "../../components/FaserNetz";
import { FaserLinie } from "../../components/Faser";
import { KontaktWege, useKontakt } from "./Kontakt";

// Someone clicked a link from a mail of the old system (termin.tli-tech.de/booking/…). Those links cannot be
// resolved any more; every live appointment got a mail with its new link (vorgang/umstellung.py).
export default function Altlink() {
  const k = useKontakt();
  return (
    <div className="relative min-h-dvh overflow-hidden bg-[#f6f3ee] text-[#1c2230]" style={{ colorScheme: "light" }}>
      <FaserNetz hell />
      <div className="relative z-10 mx-auto max-w-xl px-5 pb-16 pt-8 sm:pt-14">
        <div className="text-xs font-medium uppercase tracking-[0.18em] text-[#8a7350]">{k?.firma ?? "Glasfaser-Ausbau"}</div>
        <h1 className="mt-2 text-[1.7rem] font-semibold leading-tight tracking-tight sm:text-3xl">Dieser Link gilt nicht mehr</h1>
          <FaserLinie className="mt-3 opacity-80" />
        <div className="mt-6 rounded-2xl border border-[#e5dfd3] bg-white p-5 text-[15px] leading-relaxed shadow-sm">
          <p>Wir haben unser Terminsystem umgestellt. Links aus älteren E-Mails funktionieren deshalb nicht mehr.</p>
          <p className="mt-3"><strong>Hatten Sie schon einen Termin, bleibt er bestehen.</strong> Dazu haben Sie von uns eine neue E-Mail mit dem aktuellen Link bekommen. Bitte schauen Sie auch im Spam-Ordner nach.</p>
          <p className="mt-3">Finden Sie die E-Mail nicht, melden Sie sich bitte bei uns:</p>
          <KontaktWege k={k} />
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
