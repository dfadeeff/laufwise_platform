"""Outlook calendars of Erkunder and Trupps through Graph (Calendars.ReadWrite, limited by TLI's admin to
these mailboxes). Synchronous; runs in a worker thread.

Our events carry two extended properties: the booking id and the booking version at the time of writing.
The version tells "we rebooked" (event is older than the booking) from "someone moved it in Outlook"
(event time differs, version is the current one) — ADR-0002 D4.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from laufwise.adapters.base import StepOutcome, ToolNotAllowed
from laufwise.approval.base import AutoApprovalGate
from laufwise.contract.evaluator import BuiltinEvaluator
from laufwise.engine.base import StepStatus
from laufwise.engine.local import LocalEngine
from laufwise.spec.loader import load_runbook
from laufwise.state.base import StateUnavailable, StateView

from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar

RUNBOOK = load_runbook(Path(__file__).resolve().parents[2] / "runbooks" / "kalender_termin.yaml")
_NS = "{8a6f3c52-5d1e-4b7a-9c0e-2f4d6b8a1e37}"  # our own namespace for named MAPI properties
P_BUCHUNG = f"String {_NS} Name TliBuchung"
P_VERSION = f"String {_NS} Name TliVersion"
UTC = {"Prefer": 'outlook.timezone="UTC"'}
_EXPAND = f"singleValueExtendedProperties($filter=id eq '{P_BUCHUNG}' or id eq '{P_VERSION}')"


@dataclass(frozen=True)
class Termin:
    """What the calendar event should say."""

    buchung_id: str
    version: int
    beginnt: datetime
    endet: datetime
    betreff: str
    ort: str
    text: str


@dataclass(frozen=True)
class Ereignis:
    id: str
    beginnt: datetime
    endet: datetime
    buchung_id: str | None
    version: int | None
    frei: bool  # showAs free / cancelled: does not block the resource


def _zeit(d: dict) -> datetime:
    return datetime.fromisoformat(d["dateTime"][:19]).replace(tzinfo=timezone.utc)


def _graphzeit(t: datetime) -> dict:
    return {"dateTime": t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"), "timeZone": "UTC"}


def _ereignis(e: dict) -> Ereignis:
    p = {x["id"]: x["value"] for x in e.get("singleValueExtendedProperties") or []}
    v = p.get(P_VERSION)
    return Ereignis(e["id"], _zeit(e["start"]), _zeit(e["end"]), p.get(P_BUCHUNG), int(v) if v and v.isdigit() else None,
                    e.get("showAs") == "free" or bool(e.get("isCancelled")))


def ansicht(g: Graph, postfach: str, von: datetime, bis: datetime) -> list[Ereignis]:
    """All events in the window (series expanded), ours recognisable by their booking id."""
    out, link = [], None
    params = {"startDateTime": von.astimezone(timezone.utc).isoformat(), "endDateTime": bis.astimezone(timezone.utc).isoformat(),
              "$select": "id,start,end,showAs,isCancelled", "$expand": _EXPAND, "$top": "200"}
    while True:
        d = g.anfrage("GET", link) if link else g.anfrage("GET", f"/users/{postfach}/calendarView", params=params, kopf=UTC)
        out += [_ereignis(e) for e in d.get("value", [])]
        link = d.get("@odata.nextLink")
        if not link:
            return out


def _koerper(t: Termin) -> dict:
    return {"subject": t.betreff, "start": _graphzeit(t.beginnt), "end": _graphzeit(t.endet),
            "location": {"displayName": t.ort}, "body": {"contentType": "Text", "content": t.text},
            "showAs": "busy", "isReminderOn": True, "reminderMinutesBeforeStart": 60,
            "singleValueExtendedProperties": [{"id": P_BUCHUNG, "value": t.buchung_id}, {"id": P_VERSION, "value": str(t.version)}]}


class KalenderZustand:
    def __init__(self, g: Graph, postfach: str, t: Termin):
        self.g, self.postfach, self.t = g, postfach, t

    def query(self, name: str, params: dict | None = None) -> StateView:
        if ((params or {}).get("query") or name) != "ereignis":
            raise StateUnavailable(f"unbekannte Bindung {name}")
        try:
            d = self.g.anfrage("GET", f"/users/{self.postfach}/events", kopf=UTC, params={
                "$filter": f"singleValueExtendedProperties/Any(ep: ep/id eq '{P_BUCHUNG}' and ep/value eq '{self.t.buchung_id}')",
                "$expand": _EXPAND, "$select": "id,start,end,showAs,isCancelled"})
        except (GraphNichtErreichbar, GraphFehler) as x:
            raise StateUnavailable(f"Kalender nicht lesbar: {x}") from None
        es = [_ereignis(e) for e in d.get("value", [])]
        passt = len(es) == 1 and (es[0].beginnt, es[0].endet, es[0].version) == (self.t.beginnt, self.t.endet, self.t.version)
        return StateView({"anzahl": len(es), "passt": passt, "ids": [e.id for e in es]})


class KalenderSchreiben:
    def __init__(self, g: Graph, postfach: str, t: Termin, ereignis_id: str | None):
        self.g, self.postfach, self.t, self.ereignis_id = g, postfach, t, ereignis_id
        self.neue_id: str | None = None
        self.fehler: str | None = None

    def execute(self, step, allowlist: list[str]) -> StepOutcome:
        tool = step.execute.tool if step.execute else None
        if tool not in allowlist:
            raise ToolNotAllowed(f"{tool!r} not in {allowlist}")
        basis = f"/users/{self.postfach}/events"
        try:
            if tool == "graph.termin_eintragen":
                self.neue_id = self.g.schreiben("POST", basis, json=_koerper(self.t))["id"]
            elif tool == "graph.termin_verschieben":
                self.g.schreiben("PATCH", f"{basis}/{self.ereignis_id}", json={
                    k: v for k, v in _koerper(self.t).items() if k in ("start", "end", "subject", "location", "body", "singleValueExtendedProperties")})
            elif tool == "graph.termin_austragen":
                self.g.schreiben("DELETE", f"{basis}/{self.ereignis_id}")
            return StepOutcome(ok=True)
        except (GraphFehler, GraphNichtErreichbar) as x:
            self.fehler = str(x)
            return StepOutcome(ok=False, note=self.fehler)


@dataclass
class Ergebnis:
    status: str  # ok | block | unbestaetigt | nicht_erreichbar
    grund: str | None
    ereignis_id: str | None
    beleg: dict


class _Spur:
    def event(self, **f) -> None:
        pass

    def close(self) -> None:
        pass


def schritt(g: Graph, postfach: str, welcher: str, t: Termin, ereignis_id: str | None = None) -> Ergebnis:
    """Run one step of runbooks/kalender_termin.yaml (eintragen | verschieben | austragen). Blocking."""
    adapter = KalenderSchreiben(g, postfach, t, ereignis_id)
    engine = LocalEngine(KalenderZustand(g, postfach, t), BuiltinEvaluator(), _Spur(), AutoApprovalGate(), adapter)
    step = next(x for x in RUNBOOK.steps if x.id == welcher)
    r = engine.run_step(RUNBOOK, step)
    beleg = {"runbook": RUNBOOK.runbook, "schritt": welcher, "status": str(r.status), "grund": r.reason,
             "vorher": r.state_hash_before, "nachher": r.state_hash_after, "werkzeuge": r.tool_calls}
    if r.status == StepStatus.OK:
        return Ergebnis("ok", None, adapter.neue_id or ereignis_id, beleg)
    if r.status == StepStatus.BLOCK:
        return Ergebnis("block", r.reason, ereignis_id, beleg)
    if r.status == StepStatus.STATE_UNAVAILABLE and not r.tool_calls:
        return Ergebnis("nicht_erreichbar", r.reason, ereignis_id, beleg)
    return Ergebnis("unbestaetigt", adapter.fehler or r.reason, adapter.neue_id or ereignis_id, beleg)
