import { FaserLinie } from "./Faser";
import type { ReactNode } from "react";
import { BUCHUNG, STATUS, n } from "../lib/format";

export function StatusChip({ status, klein = false }: { status: string; klein?: boolean }) {
  const s = STATUS[status] ?? { label: status, farbe: "var(--color-st-neutral)" };
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-line bg-white/[0.03] ${klein ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-xs"} text-text-2`}>
      <span className="size-1.5 rounded-full" style={{ background: s.farbe, boxShadow: `0 0 8px ${s.farbe}` }} />
      {s.label}
    </span>
  );
}

export function BuchungChip({ status }: { status: string }) {
  const s = BUCHUNG[status] ?? { label: status, farbe: "var(--color-st-neutral)" };
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-line px-2 py-0.5 text-[11px] text-text-2">
      <span className="size-1.5 rounded-full" style={{ background: s.farbe }} />
      {s.label}
    </span>
  );
}

export function StatTile({ titel, wert, unter, akzent = false }: { titel: string; wert: number | string; unter?: ReactNode; akzent?: boolean }) {
  return (
    <div className="glass rise p-5">
      <div className="eyebrow">{titel}</div>
      <div className={`mt-3 text-3xl font-semibold tracking-tight sm:text-[2.1rem] ${akzent ? "gold-text" : "text-text"}`}>
        {typeof wert === "number" ? n(wert) : wert}
      </div>
      {unter && <div className="mt-1.5 text-xs text-text-2">{unter}</div>}
    </div>
  );
}

export function Karte({ titel, aktion, children, className = "" }: { titel?: ReactNode; aktion?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`glass rise p-5 sm:p-6 ${className}`}>
      {(titel || aktion) && (
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 className="text-[15px] font-medium tracking-tight">{titel}</h2>
          {aktion}
        </div>
      )}
      {children}
    </section>
  );
}

export function Seitenkopf({ eyebrow, titel, unter, rechts }: { eyebrow: string; titel: ReactNode; unter?: ReactNode; rechts?: ReactNode }) {
  return (
    <div className="mb-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="eyebrow">{eyebrow}</div>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{titel}</h1>
          {unter && <p className="mt-2 max-w-2xl text-sm text-text-2">{unter}</p>}
        </div>
        {rechts}
      </div>
      <FaserLinie className="mt-4 -mb-3 opacity-80" />
    </div>
  );
}

export function Laden() {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {Array.from({ length: 4 }).map((_, i) => (
        <div key={i} className="glass h-28 animate-pulse" />
      ))}
    </div>
  );
}

export function Fehler({ text }: { text: string }) {
  return <div className="glass border-st-kritisch/40 p-5 text-sm text-text-2">Daten konnten nicht geladen werden: {text}</div>;
}
