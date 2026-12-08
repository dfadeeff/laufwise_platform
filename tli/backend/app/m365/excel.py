"""The customer's Excel lists in SharePoint through Graph (Sites.Selected / Files.ReadWrite on the shared files).
Synchronous; runs in a worker thread.

Reading: the whole file is downloaded once per pass and read with openpyxl — one call gives values, formulas
and fill colours (the workbook API would need a call per row for colours). Writing: one cell or row at a time
through the workbook API, each as a step of runbooks/excel_zelle.yaml.
"""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from laufwise.adapters.base import StepOutcome, ToolNotAllowed
from laufwise.approval.base import AutoApprovalGate
from laufwise.contract.evaluator import BuiltinEvaluator
from laufwise.engine.base import StepStatus
from laufwise.engine.local import LocalEngine
from laufwise.spec.loader import load_runbook
from laufwise.state.base import StateUnavailable, StateView

from app.domain.excel_rueck import hex_norm, normal
from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar

RUNBOOK = load_runbook(Path(__file__).resolve().parents[2] / "runbooks" / "excel_zelle.yaml")


# ------------------------------------------------------------------------------ files ---

def datei_aus_link(g: Graph, url: str) -> dict:
    """A sharing link (as the disponent sends it) → the file. Graph's /shares takes the link encoded."""
    kodiert = "u!" + base64.urlsafe_b64encode(url.strip().encode()).decode().rstrip("=")
    d = g.anfrage("GET", f"/shares/{kodiert}/driveItem", params={"$select": "id,name,webUrl,parentReference,file"})
    if not d.get("file"):
        raise GraphFehler(400, "kein_file", "Der Link zeigt nicht auf eine Datei.")
    return {"name": d["name"], "web_url": d.get("webUrl") or url, "drive_id": d["parentReference"]["driveId"], "item_id": d["id"]}


def _buch(drive_id: str, item_id: str) -> str:
    return f"/drives/{drive_id}/items/{item_id}/workbook"


def blaetter(g: Graph, drive_id: str, item_id: str) -> list[str]:
    return [w["name"] for w in g.anfrage("GET", f"{_buch(drive_id, item_id)}/worksheets", params={"$select": "name"})["value"]]


def zugriff(g: Graph, drive_id: str, item_id: str) -> str:
    """schreiben | lesen | unbekannt. A workbook session that keeps changes needs edit rights; opening one writes
    nothing (it ends by itself after a few idle minutes)."""
    try:
        g.anfrage("POST", _buch(drive_id, item_id) + "/createSession", json={"persistChanges": True})
        return "schreiben"
    except GraphFehler as x:
        return "lesen" if x.status in (401, 403) else "unbekannt"
    except GraphNichtErreichbar:
        return "unbekannt"


def laden(g: Graph, drive_id: str, item_id: str) -> bytes:
    return g.herunterladen(f"/drives/{drive_id}/items/{item_id}/content")


# ------------------------------------------------------------------- reading a sheet ---

@dataclass
class Blatt:
    kopf: dict[str, int]  # header text → column (1-based), row 1
    letzte_spalte: int
    anker: dict[str, list[int]]  # anchor value → rows
    werte: dict[tuple[int, int], object]
    fuellung: dict[tuple[int, int], str | None]  # only cells that have a fill
    design: set[int] = field(default_factory=set)  # rows painted by a table style or conditional formatting

    def fuell(self, z: int, c: int) -> str | None:
        return self.fuellung.get((z, c))


def _fill(cell) -> str | None:
    f = cell.fill
    if f is None or f.fill_type != "solid":
        return None
    c = f.fgColor
    if c is not None and c.type == "rgb" and isinstance(c.rgb, str):
        return hex_norm(c.rgb)
    return f"theme{getattr(c, 'theme', '')}"  # a theme colour: a person's marking we cannot name


def lesen(daten: bytes, blatt: str, anker_spalte: str) -> Blatt:
    from openpyxl import load_workbook
    from openpyxl.utils.cell import range_boundaries
    wb = load_workbook(io.BytesIO(daten), data_only=False)
    if blatt not in wb.sheetnames:
        raise ValueError(f"Das Blatt „{blatt}“ gibt es in der Datei nicht mehr.")
    ws = wb[blatt]
    kopf: dict[str, int] = {}
    for c in ws[1]:
        if (t := normal(c.value)):
            kopf.setdefault(t, c.column)
    if anker_spalte not in kopf:
        raise ValueError(f"Die Ankerspalte „{anker_spalte}“ steht nicht in Zeile 1 von „{blatt}“.")
    letzte = max(kopf.values())
    a = kopf[anker_spalte]
    anker: dict[str, list[int]] = {}
    werte, fuellung = {}, {}
    for row in ws.iter_rows(min_row=2, max_col=letzte):
        for c in row:
            if c.value is not None:
                werte[(c.row, c.column)] = c.value
            if (f := _fill(c)) is not None:
                fuellung[(c.row, c.column)] = f
        if (k := normal(row[a - 1].value)):
            anker.setdefault(k, []).append(row[a - 1].row)
    design: set[int] = set()
    bereiche = [t.ref for t in ws.tables.values()]
    for cf in ws.conditional_formatting:
        bereiche += [str(r) for r in cf.sqref.ranges]
    for ref in bereiche:
        _, z1, _, z2 = range_boundaries(ref)
        design.update(range(max(z1 or 1, 2), (z2 or ws.max_row) + 1))
    return Blatt(kopf, letzte, anker, werte, fuellung, design)


# -------------------------------------------------------------- one write, governed ---

@dataclass(frozen=True)
class Schreiben:
    """One write: a value into `zelle`, or a colour (None = remove) over `bereiche`, judged at `zelle`."""

    art: str  # wert | farbe
    zelle: str  # A1 address
    ist: str | None
    soll: str | None
    bereiche: tuple[str, ...] = ()


def _range(blatt: str, adresse: str) -> str:
    return f"/worksheets/{quote(blatt, safe='')}/range(address='{adresse}')"


def _graph_wert(v, zahlformat: str | None) -> str:
    if isinstance(v, (int, float)) and not isinstance(v, bool) and zahlformat and any(x in zahlformat.lower() for x in ("d", "y", "j")) \
            and "@" not in zahlformat:
        return normal(datetime(1899, 12, 30) + timedelta(days=float(v)))  # a date cell: Excel's serial number
    return normal(v)


class ExcelZustand:
    def __init__(self, g: Graph, buch: str, blatt: str, w: Schreiben):
        self.g, self.buch, self.blatt, self.w = g, buch, blatt, w

    def query(self, name: str, params: dict | None = None) -> StateView:
        if ((params or {}).get("query") or name) != "zelle":
            raise StateUnavailable(f"unbekannte Bindung {name}")
        try:
            if self.w.art == "wert":
                d = self.g.anfrage("GET", self.buch + _range(self.blatt, self.w.zelle), params={"$select": "values,numberFormat"})
                jetzt = _graph_wert(d["values"][0][0], (d.get("numberFormat") or [[None]])[0][0])
                gelesen = jetzt == (self.w.ist or "")
            else:
                d = self.g.anfrage("GET", self.buch + _range(self.blatt, self.w.zelle) + "/format/fill")
                jetzt = hex_norm(d.get("color"))
                gelesen = jetzt == self.w.ist or (self.w.ist or "").startswith("theme")
        except (GraphNichtErreichbar, GraphFehler) as x:
            raise StateUnavailable(f"Excel nicht lesbar: {x}") from None
        return StateView({"wie_gelesen": gelesen, "wie_soll": jetzt == (self.w.soll if self.w.art == "farbe" else self.w.soll or ""),
                          "jetzt": jetzt})


class ExcelSchreiben:
    def __init__(self, g: Graph, buch: str, blatt: str, w: Schreiben):
        self.g, self.buch, self.blatt, self.w = g, buch, blatt, w
        self.fehler: str | None = None

    def execute(self, step, allowlist: list[str]) -> StepOutcome:
        tool = step.execute.tool if step.execute else None
        if tool not in allowlist:
            raise ToolNotAllowed(f"{tool!r} not in {allowlist}")
        try:
            if tool == "graph.excel_wert":
                # as text ("@"): Excel would turn 07.12.2026 into a date in one locale and not in another
                self.g.schreiben("PATCH", self.buch + _range(self.blatt, self.w.zelle),
                                 json={"values": [[self.w.soll or ""]], "numberFormat": [["@"]]})
            elif tool == "graph.excel_farbe":
                for b in self.w.bereiche:
                    if self.w.soll:
                        self.g.schreiben("PATCH", self.buch + _range(self.blatt, b) + "/format/fill", json={"color": self.w.soll})
                    else:
                        self.g.schreiben("POST", self.buch + _range(self.blatt, b) + "/format/fill/clear")
            return StepOutcome(ok=True)
        except (GraphFehler, GraphNichtErreichbar) as x:
            self.fehler = str(x)
            return StepOutcome(ok=False, note=self.fehler)


class _Spur:
    def event(self, **f) -> None:
        pass

    def close(self) -> None:
        pass


@dataclass
class Ergebnis:
    status: str  # ok | geaendert | unbestaetigt | nicht_erreichbar
    grund: str | None
    beleg: dict


def schreiben(g: Graph, drive_id: str, item_id: str, blatt: str, w: Schreiben) -> Ergebnis:
    buch = _buch(drive_id, item_id)
    adapter = ExcelSchreiben(g, buch, blatt, w)
    engine = LocalEngine(ExcelZustand(g, buch, blatt, w), BuiltinEvaluator(), _Spur(), AutoApprovalGate(), adapter)
    step = next(x for x in RUNBOOK.steps if x.id == w.art)
    r = engine.run_step(RUNBOOK, step)
    beleg = {"runbook": RUNBOOK.runbook, "schritt": w.art, "status": str(r.status), "grund": r.reason,
             "vorher": r.state_hash_before, "nachher": r.state_hash_after}
    if r.status == StepStatus.OK:
        return Ergebnis("ok", None, beleg)
    if r.status == StepStatus.BLOCK:
        return Ergebnis("geaendert", r.reason, beleg)
    if r.status == StepStatus.STATE_UNAVAILABLE and not r.tool_calls:
        return Ergebnis("nicht_erreichbar", r.reason, beleg)
    return Ergebnis("unbestaetigt", adapter.fehler or r.reason, beleg)
