"""Sending one mail from termin@ as a laufwise runbook step.

Two phases, so a crash can never send twice:
  1. `entwurf_anlegen` puts the mail into the mailbox as a draft and returns its ids. Harmless: a draft
     goes nowhere. The caller stores the ids before step 2.
  2. `senden` runs runbooks/mail_senden.yaml: precondition "not in Sent Items yet, still a draft",
     execute "send the draft", postcondition "found in Sent Items under its Internet-Message-ID".
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from pathlib import Path

from laufwise.adapters.base import StepOutcome, ToolNotAllowed
from laufwise.approval.base import AutoApprovalGate
from laufwise.contract.evaluator import BuiltinEvaluator
from laufwise.engine.base import StepStatus
from laufwise.engine.local import LocalEngine
from laufwise.spec.loader import load_runbook
from laufwise.state.base import StateUnavailable, StateView

from app.m365.graph import Graph, GraphFehler, GraphNichtErreichbar

RUNBOOK = load_runbook(Path(__file__).resolve().parents[2] / "runbooks" / "mail_senden.yaml")
KOPFZEILE = "X-TLI-Mail"


@dataclass(frozen=True)
class Entwurf:
    id: str
    internet_message_id: str


@dataclass
class Ergebnis:
    status: str  # gesendet | schon_gesendet | kein_entwurf | unbestaetigt | nicht_erreichbar
    grund: str | None
    spur: list[dict] = field(default_factory=list)


def _pfad(postfach: str) -> str:
    return f"/users/{postfach}"


def entwurf_anlegen(g: Graph, postfach: str, *, mail_id: str, an: str, betreff: str, text: str,
                    ics: str | None = None, ics_name: str = "Termin.ics", html: str | None = None,
                    logos: list[tuple[str, str, bytes]] = (), dateien: list[tuple[str, str, bytes]] = ()) -> Entwurf:
    """`html` replaces the text body when given; `logos` are (contentId, content type, bytes), sent inline."""
    nachricht = {
        "subject": betreff,
        "body": {"contentType": "HTML", "content": html} if html else {"contentType": "Text", "content": text},
        "toRecipients": [{"emailAddress": {"address": an}}],
        "internetMessageHeaders": [{"name": KOPFZEILE, "value": mail_id}],
    }
    anhaenge = []
    if ics:
        anhaenge.append({"@odata.type": "#microsoft.graph.fileAttachment", "name": ics_name,
                         "contentType": "text/calendar", "contentBytes": base64.b64encode(ics.encode()).decode()})
    if html:
        anhaenge += [{"@odata.type": "#microsoft.graph.fileAttachment", "name": f"{cid}.png", "contentType": ct, "isInline": True,
                      "contentId": cid, "contentBytes": base64.b64encode(daten).decode()} for cid, ct, daten in logos]
    anhaenge += [{"@odata.type": "#microsoft.graph.fileAttachment", "name": name, "contentType": ct,
                  "contentBytes": base64.b64encode(daten).decode()} for name, ct, daten in dateien]
    if anhaenge:
        nachricht["attachments"] = anhaenge
    d = g.schreiben("POST", f"{_pfad(postfach)}/messages", json=nachricht)
    return Entwurf(id=d["id"], internet_message_id=d["internetMessageId"])


class MailZustand:
    """The mailbox as the system of record for one mail. 404 on the draft means "no longer a draft"
    (sent drafts move to Sent Items under a new id); not being able to ask is StateUnavailable."""

    def __init__(self, g: Graph, postfach: str, e: Entwurf):
        self.g, self.postfach, self.e = g, postfach, e

    def query(self, name: str, params: dict | None = None) -> StateView:
        q = (params or {}).get("query") or name
        try:
            if q == "entwurf":
                try:
                    return StateView(self.g.anfrage("GET", f"{_pfad(self.postfach)}/messages/{self.e.id}", params={"$select": "id,isDraft"}))
                except GraphFehler as x:
                    if x.status == 404:
                        return StateView(None)
                    raise StateUnavailable(f"Entwurf nicht lesbar: {x}") from None
            if q == "gesendet":
                imid = self.e.internet_message_id.replace("'", "''")
                d = self.g.anfrage("GET", f"{_pfad(self.postfach)}/mailFolders/sentitems/messages",
                                   params={"$filter": f"internetMessageId eq '{imid}'", "$select": "id,internetMessageId,sentDateTime"})
                return StateView(d.get("value", []))
        except GraphNichtErreichbar as x:
            raise StateUnavailable(str(x)) from None
        except GraphFehler as x:
            raise StateUnavailable(f"Postfach nicht lesbar: {x}") from None
        raise StateUnavailable(f"unbekannte Bindung {q}")


class MailSenden:
    """The only place a mail leaves. Claims nothing: the postcondition looks into Sent Items."""

    def __init__(self, g: Graph, postfach: str, e: Entwurf):
        self.g, self.postfach, self.e = g, postfach, e
        self.fehler: str | None = None

    def execute(self, step, allowlist: list[str]) -> StepOutcome:
        if step.execute is None or step.execute.tool not in allowlist:
            raise ToolNotAllowed(f"{step.execute and step.execute.tool!r} not in {allowlist}")  # before any side effect
        try:
            self.g.schreiben("POST", f"{_pfad(self.postfach)}/messages/{self.e.id}/send")
            return StepOutcome(ok=True)
        except (GraphFehler, GraphNichtErreichbar) as x:
            self.fehler = str(x)
            return StepOutcome(ok=False, note=self.fehler)


class _Spur:
    def __init__(self):
        self.ereignisse: list[dict] = []

    def event(self, **f) -> None:
        self.ereignisse.append(f)

    def close(self) -> None:
        pass


def senden(g: Graph, postfach: str, e: Entwurf) -> Ergebnis:
    """Blocking; call from a worker thread."""
    spur = _Spur()
    adapter = MailSenden(g, postfach, e)
    engine = LocalEngine(MailZustand(g, postfach, e), BuiltinEvaluator(), spur, AutoApprovalGate(), adapter)
    [schritt] = RUNBOOK.steps
    r = engine.run_step(RUNBOOK, schritt)
    beleg = {"runbook": RUNBOOK.runbook, "version": RUNBOOK.version, "status": str(r.status), "grund": r.reason,
             "vorher": r.state_hash_before, "nachher": r.state_hash_after, "werkzeuge": r.tool_calls}
    if r.status == StepStatus.OK:
        return Ergebnis("gesendet", None, [beleg])
    if r.status == StepStatus.BLOCK:
        return Ergebnis(r.reason or "blockiert", None, [beleg])  # schon_gesendet | kein_entwurf: nothing was sent now
    if r.status == StepStatus.STATE_UNAVAILABLE and not r.tool_calls:
        return Ergebnis("nicht_erreichbar", r.reason, [beleg])  # could not even look: nothing was sent
    return Ergebnis("unbestaetigt", adapter.fehler or r.reason, [beleg])  # sent maybe; only re-checking may decide
