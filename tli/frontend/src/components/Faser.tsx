/** A lit glass fibre: the thing TLI lays in every building, drawn as a thin strand with light running through it.
 * Decoration only (aria-hidden); it scales with its container and stops moving for „reduce motion“. */
export function FaserLinie({ className = "" }: { className?: string }) {
  const pfad = "M0 14 C 120 4, 220 24, 340 14 S 560 4, 680 14 S 900 24, 1000 12";
  return (
    <svg className={`pointer-events-none block h-7 w-full ${className}`} viewBox="0 0 1000 28" preserveAspectRatio="none" aria-hidden>
      <defs>
        <linearGradient id="faser-verlauf" x1="0" x2="1">
          <stop offset="0" stopColor="#7dd3fc" stopOpacity="0" />
          <stop offset="0.25" stopColor="#7dd3fc" stopOpacity="0.55" />
          <stop offset="0.6" stopColor="#e5c88f" stopOpacity="0.9" />
          <stop offset="1" stopColor="#e24d8b" stopOpacity="0" />
        </linearGradient>
        <filter id="faser-glow" x="-5%" y="-200%" width="110%" height="500%"><feGaussianBlur stdDeviation="3.5" /></filter>
      </defs>
      <path d={pfad} stroke="url(#faser-verlauf)" strokeWidth="7" fill="none" filter="url(#faser-glow)" opacity="0.45" vectorEffect="non-scaling-stroke" />
      <path d={pfad} stroke="url(#faser-verlauf)" strokeWidth="1.25" fill="none" vectorEffect="non-scaling-stroke" />
      <path className="fiber-pulse" d={pfad} stroke="#fff" strokeWidth="1.5" fill="none" strokeLinecap="round" opacity="0.9"
        strokeDasharray="10 290" style={{ animation: "fiber-flow 7s linear infinite" }} vectorEffect="non-scaling-stroke" />
      <path className="fiber-pulse" d={pfad} stroke="#e5c88f" strokeWidth="1.5" fill="none" strokeLinecap="round" opacity="0.8"
        strokeDasharray="6 494" style={{ animation: "fiber-flow 11s linear infinite", animationDelay: "-4s" }} vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
