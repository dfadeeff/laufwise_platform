/** A field of lit glass fibres behind a whole page: strands that cross, splice points that glow, light that runs.
 * Decoration only (aria-hidden, pointer-events off); it covers any screen size and stops moving for „reduce motion“.
 * `hell` tunes it for the light owner pages, where it must stay quiet behind the text. */
const STRAENGE = [
  "M-50 120 C 250 60, 420 260, 700 180 S 1150 60, 1500 150",
  "M-50 300 C 200 380, 520 220, 760 330 S 1200 420, 1500 300",
  "M-50 520 C 300 460, 480 640, 820 560 S 1250 470, 1500 580",
  "M-50 760 C 260 820, 600 660, 900 760 S 1300 860, 1500 740",
  "M100 -50 C 160 220, 60 520, 220 950",
  "M1180 -50 C 1100 260, 1260 560, 1120 950",
  "M-50 640 C 380 560, 760 420, 1500 460",
];
const KNOTEN: [number, number][] = [[700, 180], [760, 330], [820, 560], [900, 760], [158, 300], [1162, 300], [1135, 560]];

export function FaserNetz({ hell = false }: { hell?: boolean }) {
  const a = hell ? 0.5 : 1;
  return (
    <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice" aria-hidden>
      <defs>
        <linearGradient id="netz-faser" x1="0" x2="1" y1="0" y2="0.3">
          <stop offset="0" stopColor={hell ? "#8fb8d8" : "#7dd3fc"} stopOpacity={0.15 * a} />
          <stop offset="0.5" stopColor={hell ? "#c4a36a" : "#e5c88f"} stopOpacity={0.55 * a} />
          <stop offset="1" stopColor={hell ? "#c98aa6" : "#e24d8b"} stopOpacity={0.15 * a} />
        </linearGradient>
        <radialGradient id="netz-knoten">
          <stop offset="0" stopColor={hell ? "#c4a36a" : "#f3dfb3"} stopOpacity={0.9 * a} />
          <stop offset="1" stopColor={hell ? "#c4a36a" : "#f3dfb3"} stopOpacity="0" />
        </radialGradient>
        <filter id="netz-glow" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="4" /></filter>
      </defs>
      <g filter="url(#netz-glow)" opacity={hell ? 0.35 : 0.5}>
        {STRAENGE.map((d, i) => <path key={i} d={d} stroke="url(#netz-faser)" strokeWidth="5" fill="none" />)}
      </g>
      {STRAENGE.map((d, i) => <path key={i} d={d} stroke="url(#netz-faser)" strokeWidth="1" fill="none" vectorEffect="non-scaling-stroke" />)}
      {STRAENGE.map((d, i) => (
        <path key={i} className="fiber-pulse" d={d} stroke={i % 2 ? (hell ? "#c4a36a" : "#e5c88f") : (hell ? "#8fb8d8" : "#ffffff")}
          strokeWidth="1.6" fill="none" strokeLinecap="round" opacity={hell ? 0.55 : 0.85} strokeDasharray={`${8 + (i % 3) * 4} ${380 + i * 40}`}
          style={{ ["--weg" as string]: `-${388 + (i % 3) * 4 + i * 40}`, animation: `netz-flow ${8 + i * 1.7}s linear infinite`, animationDelay: `${-i * 1.3}s` }} vectorEffect="non-scaling-stroke" />
      ))}
      {KNOTEN.map(([x, y], i) => (
        <g key={i}>
          <circle cx={x} cy={y} r="16" fill="url(#netz-knoten)" className="fiber-pulse" style={{ animation: `netz-atmen ${4 + i * 0.6}s ease-in-out infinite` }} />
          <circle cx={x} cy={y} r="2.2" fill={hell ? "#b39058" : "#f3dfb3"} opacity={0.9 * a} />
        </g>
      ))}
    </svg>
  );
}
