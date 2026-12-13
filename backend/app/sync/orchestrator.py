"""Import orchestration (ADR-0004 D4) — enumerate the source, run one governed contract per
appointment, aggregate a completeness report.

This sits ABOVE the engine: it lists the source work-list, then for each appointment starts a
governed run of the `calendar_import` contract (which re-grounds against the source and enforces
idempotent, verified, append-only copy). It classifies each run's outcome and reports
source-count vs. created + skipped + failed, so nothing is silently dropped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.connections.resolve import client_from_connection
from app.connectors.base import OccupancySource, patient_from_appointment
from app.control_plane.runtime import Runtime
from app.core.errors import NotFoundError
from app.db import repo
from app.db.models import AgentInstance
from app.providers.thevea import _CANCELLED_STATUSES, TheveaError, _iso_z
from app.providers.thevea import _to_utc  # the one canonical parser for these date strings

# Source statuses meaning "this booking is off" — the doctolib API reports a cancellation as
# `deleted`, healthyfeet as `cancelled`/`rescheduled` (a move books a NEW ref and retires the old).
_GONE_STATUSES = frozenset({"deleted", "cancelled", "canceled", "rescheduled"})


@dataclass
class ImportReport:
    total: int = 0  # appointments ELIGIBLE and attempted (after every filter)
    created: list[str] = field(default_factory=list)  # source refs newly appended
    skipped: list[str] = field(default_factory=list)  # already present (append-only skip)
    failed: list[dict[str, Any]] = field(default_factory=list)  # {ref, status, reason}
    excluded: list[dict[str, str]] = field(default_factory=list)  # {ref, reason} — never imported
    # Written only after EVERY room refused as absent, by bypassing the destination's own
    # working-hours check (ADR-0005 D7). Its own bucket on purpose: an override nobody can see is
    # indistinguishable from a bug, and these are the ones the operator must look at by hand.
    forced: list[str] = field(default_factory=list)
    # Copies already in thevea that no longer match the source: moved since the import, or
    # cancelled there and still live here. Append-only cannot fix either, so the operator must —
    # {kind: moved | cancelled_in_source | already_booked | unchecked, ref, patient, source_start,
    # dest_start, ...}. `already_booked`: not imported, because the practice already has this
    # patient at this time under an entry of its own — `dest_patient` is the name on that card.
    review: list[dict[str, Any]] = field(default_factory=list)
    # ref -> patient name for the failed and forced appointments only, so those read as people
    # rather than hashes (a `DL-…` ref is unsearchable in either calendar). Created, skipped and
    # excluded appointments are not named: nothing about them needs a person to act.
    patients: dict[str, str] = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        return self.total == (
            len(self.created) + len(self.forced) + len(self.skipped) + len(self.failed)
        )


async def _bound_connector(
    session: AsyncSession, instance: AgentInstance, role: str, **opts: Any
) -> Any:
    """Build the connector for the instance's `role` connection binding."""
    for binding in instance.connections:
        if binding.role != role:
            continue
        conn = await repo.get_connection(session, binding.connection_id, instance.tenant_id)
        if conn is None:
            break
        # Reuse the same builder as the governed run (default base URL + decrypt) — do NOT
        # reimplement the base-url fallback here (that omission built an empty-URL client).
        return client_from_connection(conn, **opts)
    raise NotFoundError(f"instance has no bound {role} connection")


async def run_import(
    session: AsyncSession,
    runtime: Runtime,
    instance: AgentInstance,
    window: dict[str, Any],
    on_progress: Callable[[ImportReport], Awaitable[None]] | None = None,
) -> ImportReport:
    """List the source appointments for `window` and copy each through the governed contract.

    `on_progress`, if given, is awaited once the eligible total is known and again after each
    appointment — the hook the background worker uses to persist live progress to the job row."""
    source = await _bound_connector(session, instance, "source")
    try:
        appointments = source.list_appointments(window)
    finally:
        source.close()

    report = ImportReport()

    # Window filter: import only bookings whose start date falls in [from, to].
    appointments = [a for a in appointments if _in_window(a, window)]
    # Names are kept only for the appointments the operator has to act on (failed, forced; a review
    # entry carries its own): a report must not become a permanent list of every patient seen.
    names = {a.ref: a.patient for a in appointments if a.patient}
    gone = [a for a in appointments if _source_status(a) in _GONE_STATUSES]

    # SAFETY FILTER (unconditional, VERY IMPORTANT): a real migration copies ONLY confirmed,
    # future appointments — never cancelled/rescheduled/new bookings, never past ones. Every
    # excluded appointment is recorded with its reason so nothing is silently dropped.
    now = datetime.now(timezone.utc)
    eligible: list[Any] = []
    for appt in appointments:
        reason = _exclude_reason(appt, now)
        if reason:
            report.excluded.append({"ref": appt.ref, "reason": reason})
        else:
            eligible.append(appt)
    appointments = eligible

    # Then an optional `limit` (import the first N) — the safety valve for a first real run.
    params = instance.param_values or {}
    limit = _as_int(params.get("limit"))
    if limit:
        appointments = appointments[:limit]
    requested = _rooms(params)
    rooms = _writable(requested)  # balance created appointments across these room ids (round-robin)
    # Where an existing copy is looked for: every room asked for, closed ones included.
    searched = list(dict.fromkeys(_searched_rooms(params, requested) + rooms))

    report.total = len(appointments)
    if on_progress:
        await on_progress(report)  # publish the total before the first appointment lands
    pairs = _room_pairs()
    turn = 0  # the round-robin position, for appointments in no paired calendar
    # What each room already holds, read from thevea once per day: a room that is taken at the
    # appointment's time goes to the back of the line, so a free neighbour is used before two
    # patients are put into one room.
    occupancy = _Occupancy(
        await _bound_connector(session, instance, "destination") if appointments else None, rooms
    )
    for appt in appointments:
        base_case = {
            "appointment": {"ref": appt.ref, **appt.raw},
            "rooms": searched,  # the full set to SEARCH for idempotency (room-independent)
            "window": window,
        }
        # Placement ladder (ADR-0005 D6): the round-robin room, then the others if that one is
        # absent, then one forced attempt. Every rung is a FULL governed run, so the idempotency
        # precondition is re-evaluated and a retry cannot produce a duplicate.
        assigned = _paired_room(appt, pairs, rooms)
        if assigned is None:
            assigned = rooms[turn % len(rooms)]
            turn += 1
        span = _span(appt)
        for room_id, forced in _placement_plan(rooms, assigned, occupancy.taken(span)):
            result = await runtime.run_instance(
                session, instance, {**base_case, "room_id": room_id, "force": forced}
            )
            status = _overall(result)
            if not _should_try_another_room(status):
                break
        if status == "ok" and span:
            occupancy.add(room_id, span)  # the next appointment sees the one just placed

        if status == "ok":
            (report.forced if forced else report.created).append(appt.ref)
            if forced and appt.ref in names:
                report.patients[appt.ref] = names[appt.ref]
        elif status == "blocked":
            # The idempotency precondition blocked -> already in thevea -> a skip, not a failure.
            report.skipped.append(appt.ref)
        else:  # rejected | state_unavailable
            reason = next((s.reason for s in result.steps if s.reason), None)
            report.failed.append({"ref": appt.ref, "status": status, "reason": reason})
            if appt.ref in names:
                report.patients[appt.ref] = names[appt.ref]
        if on_progress:
            await on_progress(report)

    # Read-only, after every run: what the skips and the source's cancellations look like in
    # thevea. Same window and rooms the idempotency check searched, so it sees the same copies.
    skipped = set(report.skipped)
    to_check = [a for a in appointments if a.ref in skipped]
    occupancy.close()
    if to_check or gone:
        dest = await _bound_connector(
            session,
            instance,
            "destination",
            window_from=window.get("from"),
            window_until=window.get("to"),
            search_room_ids=searched,
        )
        try:
            report.review = _review(dest, skipped=to_check, gone=gone)
        finally:
            dest.close()
        if on_progress:
            await on_progress(report)
    return report


def _review(dest: Any, *, skipped: list[Any], gone: list[Any]) -> list[dict[str, Any]]:
    """The copies in thevea that the source has since moved (`skipped`) or cancelled (`gone`).

    Reports only — nothing here writes. A thevea read that fails marks this and every remaining
    appointment `unchecked` rather than clean: a check that could not run must not read as "all in
    order", and retrying a system that just failed only adds load to it.
    """
    review: list[dict[str, Any]] = []
    failure: str | None = None
    for kind, appt in [("moved", a) for a in skipped] + [("cancelled_in_source", a) for a in gone]:
        entry: dict[str, Any] = {"ref": appt.ref, "patient": appt.patient}
        by_hand = False
        if failure is None:
            try:
                copy = dest.find_appointment(appt.ref)
                if kind == "moved" and copy is not None and _is_cancelled(copy):
                    # The practice cancelled our copy. If it booked the visit again by hand, that
                    # entry is the appointment; if not, thevea no longer holds a visit the source
                    # still has, and only a person can say which side is right.
                    cancelled_copy, copy = copy, _same_slot(dest, appt)
                    by_hand = copy is not None
                    if copy is None:
                        kind, copy = "cancelled_in_thevea", cancelled_copy
                elif copy is None:
                    copy = _same_slot(dest, appt)
                    by_hand = copy is not None
            except Exception as exc:  # noqa: BLE001 — recorded on the entry, never swallowed
                failure = str(exc)[:300]
        if failure is not None:
            review.append({"kind": "unchecked", **entry, "reason": failure})
            continue
        if copy is None:
            continue  # never imported (or not in this window) — nothing stale to clean up
        try:
            source_start, dest_start = _iso_z(_to_utc(appt.start)), _iso_z(_to_utc(copy.start))
        except Exception:  # noqa: BLE001 — one odd date must not cost the rest of the report
            review.append({"kind": "unchecked", **entry, "reason": "unparseable start date"})
            continue
        times = {"source_start": source_start, "dest_start": dest_start}
        if by_hand:
            times["dest_patient"] = (copy.raw or {}).get("card_name") or ""
        if kind == "moved" and by_hand:
            review.append({"kind": "already_booked", **entry, **times})
        elif kind == "moved" and source_start != dest_start:
            review.append({"kind": kind, **entry, **times})
        elif kind == "cancelled_in_thevea":
            review.append({"kind": kind, **entry, **times})
        elif kind == "cancelled_in_source":
            if _is_cancelled(copy):
                continue  # already cancelled in thevea too
            review.append({"kind": kind, **entry, **times, "source_status": _source_status(appt)})
    return review


def _is_cancelled(copy: Any) -> bool:
    return str((copy.raw or {}).get("status") or "").upper() in _CANCELLED_STATUSES


def _same_slot(dest: Any, appt: Any) -> Any:
    """The practice's own entry for this patient at this time, if the destination can tell."""
    find = getattr(dest, "find_same_slot", None)
    if find is None or not appt.start:
        return None
    return find(patient_from_appointment(appt), appt.start)


def _source_status(appt: Any) -> str:
    return str((appt.raw or {}).get("status") or "").strip().lower()


def _placement_plan(
    rooms: list[int], assigned: int, taken: set[int] | None = None
) -> list[tuple[int, bool]]:
    """The rooms to try for one appointment, as `(room_id, forced)` in order.

    The assigned room first, then the remaining ones (a room refuses only because it is absent —
    another may be free), and finally ONE forced attempt back in the assigned room, so an
    appointment nobody can take still lands somewhere the operator will see it (ADR-0005 D6).

    A room already `taken` at that time goes behind every free one: the paired room if it is free,
    else a free neighbour, and two patients share a room only when every room is taken — then the
    assigned one, as before.
    """
    taken = taken or set()
    ordered = [assigned] + [r for r in rooms if r != assigned]
    ordered = [r for r in ordered if r not in taken] + [r for r in ordered if r in taken]
    return [(room, False) for room in ordered] + [(assigned, True)]


_BERLIN = ZoneInfo("Europe/Berlin")
_DEFAULT_MINUTES = 30  # an appointment with no end holds one slot


def _span(appt: Any) -> tuple[datetime, datetime] | None:
    """The appointment's time as UTC, or None if its start cannot be read."""
    try:
        start = _to_utc(str(appt.start))
        end = _to_utc(str(appt.end)) if appt.end else start + timedelta(minutes=_DEFAULT_MINUTES)
    except (TypeError, ValueError):
        return None
    return (start, end) if end > start else None


class _Occupancy:
    """Which rooms are taken when, read from the destination once per practice day.

    Only an ordering hint for the placement ladder: if thevea cannot be read, or the destination
    cannot say when its rooms are taken, every room counts as free and the ladder is the one it
    always was — never a reason to fail the import."""

    def __init__(self, dest: Any, rooms: list[int]) -> None:
        self._dest, self._rooms = dest, rooms
        self._reads = isinstance(dest, OccupancySource)
        self._days: dict[str, dict[int, list[tuple[datetime, datetime]]]] = {}

    def _day(self, day: str) -> dict[int, list[tuple[datetime, datetime]]]:
        if day not in self._days:
            busy: dict[int, list[tuple[datetime, datetime]]] = {}
            try:
                for b in self._dest.list_busy(day, self._rooms) if self._reads else []:
                    busy.setdefault(int(b.room), []).append((_to_utc(b.start), _to_utc(b.end)))
            except TheveaError:
                busy = {}
            self._days[day] = busy
        return self._days[day]

    def taken(self, span: tuple[datetime, datetime] | None) -> set[int]:
        if span is None:
            return set()
        start, end = span
        day = self._day(start.astimezone(_BERLIN).date().isoformat())
        return {room for room, ranges in day.items() if any(s < end and start < e for s, e in ranges)}

    def add(self, room: int, span: tuple[datetime, datetime]) -> None:
        self._day(span[0].astimezone(_BERLIN).date().isoformat()).setdefault(room, []).append(span)

    def close(self) -> None:
        if self._dest:
            self._dest.close()


def _should_try_another_room(status: str) -> bool:
    """Whether a failed placement is worth retrying in a different room.

    We deliberately do NOT try to identify the destination's `ABWESENHEIT` here: a tool's note
    never reaches the orchestrator — the engine reports a rejected step with the *postcondition's*
    reason (`laufwise/engine/local.py:241`), by design, since the check is what ruled. So the
    orchestrator retries on the only signal it actually has:

    - `rejected`  -> the write did not land. An absent room is the expected cause and another room
                     may well take it; any other cause simply fails again, one room later.
    - `ok`        -> placed.
    - `blocked`   -> already imported (idempotency) — a skip, not a placement problem.
    - `state_unavailable` -> the system is unreachable; another room cannot fix that, and retrying
                     would hammer a system that is already failing.
    """
    return status == "rejected"


def _exclude_reason(appt: Any, now: datetime) -> str | None:
    """Why this source appointment must NOT be imported, or None if it is eligible.

    A migration copies only CONFIRMED, FUTURE bookings. Anything else — a cancelled, rescheduled
    or still-'new' booking, or one whose start is already in the past — is excluded (and reported).
    Conservative on ambiguity: an unparseable start date is excluded, not guessed into the future.
    """
    status = _source_status(appt)
    if status != "confirmed":
        return f"not confirmed (status={status or 'unknown'})"
    try:
        start = _to_utc(appt.start)
    except Exception:
        return "unparseable start date"
    if start < _today_start(now):
        return "in the past"
    return None


def _today_start(now: datetime) -> datetime:
    """Midnight of the practice's current day, in UTC — the cutoff for "already past".

    Not `now`: asking for today means the whole of today. An appointment at 09:00 is still the
    reason an invoice gets written at 11:00, and this import exists to save that retyping
    (ADR-0005) — refusing it because the hour has passed makes the tool useless for exactly the
    appointments the practice is billing. Still bounded to one day, so a wide window cannot
    back-fill months of history by accident.

    The practice's day, not UTC's: at 01:00 Berlin those are different dates, and the operator
    means the one on their wall.
    """
    berlin = now.astimezone(ZoneInfo("Europe/Berlin"))
    return berlin.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)


def _as_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _rooms(params: dict[str, Any]) -> list[int]:
    """The destination room ids to balance appointments across (round-robin). From the instance's
    `rooms` param (comma-separated, e.g. "208413,208414"); defaults to MA 1 only."""
    raw = str(params.get("rooms") or "208413")
    ids = [_as_int(x) for x in raw.replace(" ", "").split(",") if x]
    return [i for i in ids if i] or [208413]


def _writable(requested: list[int]) -> list[int]:
    """The requested rooms the server allows writing into (`settings.import_write_rooms`).

    When none of them is allowed, the allowed rooms themselves: the operator wanted the import to
    run, and the allowed rooms are where the practice books now."""
    allowed = [_as_int(x) for x in settings.import_write_rooms.replace(" ", "").split(",") if x]
    allowed = [i for i in allowed if i]
    if not allowed:
        return requested
    return [r for r in requested if r in allowed] or allowed


def _room_pairs() -> dict[str, int]:
    """`settings.import_room_by_calendar` as {source calendar id: thevea room id}."""
    pairs: dict[str, int] = {}
    for item in settings.import_room_by_calendar.replace(" ", "").split(","):
        calendar, _, room = item.partition(":")
        if calendar and _as_int(room):
            pairs[calendar] = _as_int(room)
    return pairs


def _paired_room(appt: Any, pairs: dict[str, int], rooms: list[int]) -> int | None:
    """The writable room paired with a calendar the appointment was read from, if any."""
    for calendar in (appt.raw or {}).get("source_calendars") or []:
        room = pairs.get(str(calendar))
        if room in rooms:
            return room
    return None


def _searched_rooms(params: dict[str, Any], rooms: list[int]) -> list[int]:
    """The rooms an existing copy is looked for in: the written ones plus `search_rooms`.

    Wider than the written set on purpose. A room the practice stops writing to still holds the
    appointments imported into it, and an idempotency check that stops looking there would import
    every one of them a second time."""
    extra = [_as_int(x) for x in str(params.get("search_rooms") or "").replace(" ", "").split(",") if x]
    return list(dict.fromkeys(rooms + [i for i in extra if i]))


def _in_window(appt: Any, window: dict[str, Any]) -> bool:
    """Keep an appointment if its start date is within [from, to] (either bound optional).
    Dates compare on the YYYY-MM-DD prefix, so window bounds are plain dates."""
    lo, hi = window.get("from"), window.get("to")
    if not lo and not hi:
        return True
    day = (str(appt.start)[:10]) if appt.start else ""
    if not day:
        return True
    if lo and day < str(lo)[:10]:
        return False
    if hi and day > str(hi)[:10]:
        return False
    return True


def _overall(result: Any) -> str:
    """The run's overall status from its step results (worst-of)."""
    order = ["state_unavailable", "blocked", "rejected"]
    statuses = {s.status.value if hasattr(s.status, "value") else s.status for s in result.steps}
    for bad in order:
        if bad in statuses:
            return bad
    return "ok"