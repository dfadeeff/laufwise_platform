import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { FaserNetz } from "../../components/FaserNetz";

/** The door to the office app: a quiet field of lit fibres and one button to Microsoft. Calls no office API. */
export default function Anmelden() {
  const [params] = useSearchParams();
  const ziel = params.get("ziel");
  const sicher = ziel && ziel.startsWith("/") && !ziel.startsWith("//") ? ziel : "/";
  const abgemeldet = params.get("abgemeldet") === "1";
  const h = new Date().getHours();
  const gruss = h < 11 ? "Guten Morgen" : h < 18 ? "Guten Tag" : "Guten Abend";
  const [modus, setModus] = useState<string | null>(null);
  const [passwort, setPasswort] = useState("");
  const [fehler, setFehler] = useState<string | null>(null);
  const [laeuft, setLaeuft] = useState(false);
  useEffect(() => { fetch("/auth/modus").then((r) => r.json()).then((d) => setModus(d.modus), () => setModus("microsoft")); }, []);
  async function vorschau(e: React.FormEvent) {
    e.preventDefault(); setLaeuft(true); setFehler(null);
    const r = await fetch("/auth/vorschau", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ passwort }) });
    setLaeuft(false);
    if (r.ok) window.location.href = sicher; else setFehler("Das Passwort stimmt nicht.");
  }
  return (
    <div className="relative grid min-h-dvh place-items-center overflow-hidden bg-ink-950 px-5 py-10 text-text">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(900px_500px_at_50%_35%,rgb(229_200_143/0.10),transparent)]" />
      <FaserNetz />
      <main className="glass rise relative z-10 w-full max-w-md p-8 text-center sm:p-10">
        <svg viewBox="0 0 64 64" className="mx-auto size-14" aria-hidden>
          <defs><linearGradient id="anm-lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#f3dfb3" /><stop offset="1" stopColor="#b8925a" /></linearGradient></defs>
          <rect width="64" height="64" rx="16" fill="#0e1526" stroke="rgb(255 255 255 / 0.08)" />
          <path d="M12 40 C 24 40, 26 22, 38 22 S 52 30, 52 30" fill="none" stroke="url(#anm-lg)" strokeWidth="4" strokeLinecap="round" />
          <circle cx="12" cy="40" r="4" fill="#7dd3fc" /><circle cx="52" cy="30" r="4" fill="#f3dfb3" />
        </svg>
        <div className="eyebrow mt-6">NE4 · OXG Glasfaser</div>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight">{gruss}.<span className="gold-text block">TLI Terminierung</span></h1>
        <p className="mt-3 text-sm text-text-2">Erkundung und Installation in Duisburg, Krefeld und Oberhausen – Termine, Antworten und Trupps an einem Ort.</p>
        {abgemeldet && <p role="status" className="mt-5 rounded-xl border border-line bg-white/[0.03] px-4 py-2.5 text-sm text-text-2">Sie sind abgemeldet.</p>}
        {modus === "vorschau" ? (
          <form onSubmit={vorschau} className="mt-7 grid gap-3 text-left">
            <p className="rounded-xl border border-champagne-400/30 bg-champagne-400/[0.06] px-4 py-2.5 text-sm text-text-2">Vorschau mit erfundenen Beispieldaten. Es wird nichts verschickt.</p>
            <input type="password" autoComplete="current-password" value={passwort} onChange={(e) => setPasswort(e.target.value)} placeholder="Vorschau-Passwort" aria-label="Vorschau-Passwort"
              className="w-full rounded-full border border-line bg-ink-850 px-5 py-3 text-[15px] outline-none focus:border-champagne-400/50" />
            {fehler && <p role="alert" className="text-sm text-[#ff9d9d]">{fehler}</p>}
            <button disabled={!passwort || laeuft} className="w-full rounded-full bg-champagne-300 px-6 py-3 text-[15px] font-medium text-ink-950 shadow-[0_0_40px_-8px_rgb(229_200_143/0.6)] transition hover:bg-champagne-200 disabled:opacity-50">Vorschau öffnen</button>
          </form>
        ) : <>
        <a href={`/auth/login?ziel=${encodeURIComponent(sicher)}`}
          className="mt-7 inline-flex w-full items-center justify-center gap-2.5 rounded-full bg-champagne-300 px-6 py-3 text-[15px] font-medium text-ink-950 shadow-[0_0_40px_-8px_rgb(229_200_143/0.6)] transition hover:bg-champagne-200">
          <svg viewBox="0 0 21 21" className="size-4" aria-hidden><rect x="1" y="1" width="9" height="9" fill="#f25022" /><rect x="11" y="1" width="9" height="9" fill="#7fba00" /><rect x="1" y="11" width="9" height="9" fill="#00a4ef" /><rect x="11" y="11" width="9" height="9" fill="#ffb900" /></svg>
          Mit Microsoft anmelden
        </a>
        <p className="mt-5 inline-flex items-center gap-1.5 text-xs text-text-3"><ShieldCheck className="size-3.5" />Mit Ihrem Firmenkonto und zweitem Faktor</p>
        </>}
      </main>
    </div>
  );
}
