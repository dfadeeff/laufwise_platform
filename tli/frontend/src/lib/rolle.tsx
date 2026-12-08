import { useEffect, useState, type ReactNode } from "react";
import { Lock } from "lucide-react";
import { hole, type Ich } from "./api";

// One request per page load: who is signed in. The server decides every write (ADR-0003); this only spares
// the office from filling in a form that will be refused.
let laden: Promise<Ich | null> | null = null;

export function useIch(): Ich | null {
  const [ich, setIch] = useState<Ich | null>(null);
  useEffect(() => {
    laden ??= hole<Ich>("me").catch(() => null);
    let aktiv = true;
    laden.then((x) => aktiv && setIch(x));
    return () => { aktiv = false; };
  }, []);
  return ich;
}

/** Until the answer is there, treat the person as not admin: nothing flashes on and off. */
export function useIstAdmin(): boolean {
  return useIch()?.rolle === "admin";
}

/** Admin-only controls: shown, but disabled for Büro, with the reason. `hinweis={false}` for small spots. */
export function NurAdmin({ children, hinweis = true }: { children: ReactNode; hinweis?: boolean }) {
  const admin = useIstAdmin();
  if (admin) return <>{children}</>;
  return (
    <>
      {hinweis && <NurAdminHinweis />}
      <fieldset disabled className="contents" title="Nur für Admins">{children}</fieldset>
    </>
  );
}

export function NurAdminHinweis({ text = "Nur ansehen – ändern dürfen hier nur Admins." }: { text?: string }) {
  return (
    <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-line bg-white/[0.03] px-3 py-1.5 text-xs text-text-2">
      <Lock className="size-3.5 text-champagne-300" />{text}
    </p>
  );
}
