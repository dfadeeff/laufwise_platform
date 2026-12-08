"""Reading termin@'s inbox (Mail.Read). Read only: nothing is moved, flagged or deleted in the mailbox."""

from __future__ import annotations

from app.m365.graph import Graph

FELDER = "id,receivedDateTime,subject,from,body,internetMessageId,internetMessageHeaders"
NUR_TEXT = {"Prefer": 'outlook.body-content-type="text"'}


def delta_seite(g: Graph, postfach: str, link: str | None) -> tuple[list[str], str | None, str | None]:
    """One page of changes: (new/changed message ids, nextLink, deltaLink). Removals are ignored —
    a mail deleted in Outlook stays in our record."""
    d = g.anfrage("GET", link) if link else g.anfrage(
        "GET", f"/users/{postfach}/mailFolders/inbox/messages/delta", params={"$select": "id,receivedDateTime"})
    ids = [m["id"] for m in d.get("value", []) if "@removed" not in m]
    return ids, d.get("@odata.nextLink"), d.get("@odata.deltaLink")


def nachricht(g: Graph, postfach: str, mid: str) -> dict | None:
    """The full message, body as plain text. None when it was deleted meanwhile."""
    from app.m365.graph import GraphFehler
    try:
        return g.anfrage("GET", f"/users/{postfach}/messages/{mid}", params={"$select": FELDER}, kopf=NUR_TEXT)
    except GraphFehler as x:
        if x.status == 404:
            return None
        raise
