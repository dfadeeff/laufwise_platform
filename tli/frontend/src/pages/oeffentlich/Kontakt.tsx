import { useEffect, useState } from "react";
import { Mail, Phone } from "lucide-react";
import { holeOeffentlich } from "../../lib/api";

export type Kontakt = { firma: string | null; kontakt_telefon: string | null; kontakt_email: string | null; impressum_url: string | null; datenschutz_url: string | null };

export function useKontakt(): Kontakt | null {
  const [k, setK] = useState<Kontakt | null>(null);
  useEffect(() => { holeOeffentlich<Kontakt>("kontakt").then(setK, () => setK(null)); }, []);
  return k;
}

/** How to reach the office, for owner pages that cannot help on their own (a dead or unknown link).
 * Without a configured phone or mail it still says what to do, so the page never ends in nothing. */
export function KontaktWege({ k }: { k: Kontakt | null }) {
  if (k && !k.kontakt_telefon && !k.kontakt_email) {
    return <p className="mt-3 text-[15px] text-[#4d5566]">Antworten Sie einfach auf die E-Mail, mit der Sie den Link bekommen haben – wir melden uns.</p>;
  }
  return (
    <div className="mt-4 grid gap-2">
      {k?.kontakt_telefon && <a href={`tel:${k.kontakt_telefon.replace(/[^+\d]/g, "")}`} className="inline-flex items-center gap-2 rounded-xl border border-[#e5dfd3] px-4 py-3 font-medium"><Phone className="size-4 text-[#8a7350]" />{k.kontakt_telefon}</a>}
      {k?.kontakt_email && <a href={`mailto:${k.kontakt_email}`} className="inline-flex items-center gap-2 break-all rounded-xl border border-[#e5dfd3] px-4 py-3 font-medium"><Mail className="size-4 shrink-0 text-[#8a7350]" />{k.kontakt_email}</a>}
    </div>
  );
}
