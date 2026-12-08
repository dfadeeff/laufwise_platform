import { Component, type ErrorInfo, type ReactNode } from "react";
import { AlertTriangle } from "lucide-react";

/** One broken screen must not take the whole app down (audit 06 wave 4): the menu, search and other pages keep working. */
export class Fehlergrenze extends Component<{ children: ReactNode; bereich: string }, { fehler: Error | null }> {
  state: { fehler: Error | null } = { fehler: null };

  static getDerivedStateFromError(fehler: Error) {
    return { fehler };
  }

  componentDidCatch(fehler: Error, info: ErrorInfo) {
    console.error(`Fehler im Bereich ${this.props.bereich}`, fehler, info.componentStack);
  }

  render() {
    if (!this.state.fehler) return this.props.children;
    return (
      <div role="alert" className="glass mx-auto mt-10 max-w-lg p-6 text-sm">
        <div className="flex items-center gap-2 font-medium"><AlertTriangle className="size-4 text-[#f3c26b]" />Dieser Bereich lässt sich gerade nicht anzeigen.</div>
        <p className="mt-2 text-text-2">Die anderen Bereiche funktionieren weiter. Es wurde nichts gespeichert oder verschickt, was Sie nicht bestätigt haben.</p>
        <p className="mt-2 break-words font-mono text-xs text-text-3">{this.state.fehler.message}</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <button onClick={() => window.location.reload()} className="rounded-full bg-champagne-300 px-4 py-2 font-medium text-ink-950">Neu laden</button>
          <a href="/support" className="rounded-full border border-line px-4 py-2 text-text-2 hover:text-text">Support-Meldung schreiben</a>
        </div>
      </div>
    );
  }
}
