import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

/** Opens the global object panel and keeps the page's own filters in the URL. */
export function useOeffneObjekt() {
  const [, setParams] = useSearchParams();
  return useCallback((id: string) => setParams((p) => { const n = new URLSearchParams(p); n.set("objekt", id); return n; }), [setParams]);
}
