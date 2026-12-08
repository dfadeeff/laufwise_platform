"""Experience tables (docs/paritaet/03 S7, R75; audit 06 #18) — pure functions.

Median person-hours per Leitungsweg × WE class × storey class, with p25–p75 as spread. A cell is used only from
`mindest_vergleichsobjekte` objects on; below that the rule of thumb stays. Cockpit showed the screen but never
had a table, and the surveyors' values were 55 % of its rule of thumb (F14) — this is how that gap closes.
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median, quantiles

from app.domain.aufwand import Schaetzung


@dataclass(frozen=True)
class Zeile:
    leitungsweg: str
    we: int
    geschosse: int
    stunden: float


def we_klasse(we: int) -> str:
    return "1-6" if we <= 6 else "7-12" if we <= 12 else "13+"


def geschoss_klasse(g: int) -> str:
    return "1-2" if g <= 2 else "3-4" if g <= 4 else "5+"


def _q(werte: list[float]) -> tuple[float, float]:
    if len(werte) < 2:
        return werte[0], werte[0]
    q = quantiles(werte, n=4, method="inclusive")
    return round(q[0], 1), round(q[2], 1)


def zellen(zeilen: list[Zeile]) -> list[dict]:
    gruppen: dict[tuple[str, str, str], list[float]] = {}
    for z in zeilen:
        gruppen.setdefault((z.leitungsweg, we_klasse(z.we), geschoss_klasse(z.geschosse)), []).append(z.stunden)
    out = []
    for (lw, wk, gk), werte in sorted(gruppen.items()):
        p25, p75 = _q(sorted(werte))
        out.append({"leitungsweg": lw, "we_klasse": wk, "geschoss_klasse": gk, "median": round(median(werte), 1),
                    "p25": p25, "p75": p75, "anzahl": len(werte)})
    return out


def nachschlagen(zellen: list[dict], leitungsweg: str, we: int, geschosse: int, *, mindest: int) -> Schaetzung | None:
    for z in zellen:
        if (z["leitungsweg"], z["we_klasse"], z["geschoss_klasse"]) == (leitungsweg, we_klasse(we), geschoss_klasse(geschosse)):
            return Schaetzung(z["median"], "erfahrung", z["anzahl"]) if z["anzahl"] >= mindest else None
    return None
