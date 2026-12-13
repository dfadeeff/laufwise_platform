"""A copy the practice has cancelled in thevea is not the appointment.

Found live in December 2026: the practice cancelled an imported copy and booked the patient again
by hand at the time Doctolib now shows. The review kept reporting "Time differs" for the cancelled
copy, every run, because the ref lookup returned it first. And where the practice cancelled a copy
that Doctolib still had at the same time, the review said nothing at all, so a patient could arrive
for a visit thevea no longer holds. The names below are made up.
"""

from __future__ import annotations

import json

import httpx

from app.connectors.base import Appointment
from app.providers.doctolib import DoctolibConnector
from app.providers.thevea import TheveaConnector
from app.sync.orchestrator import _review

AT = "2027-01-21T08:00:00.000Z"
OLD = "2027-01-19T08:00:00.000Z"


def _termin(termin_id, start, status=None, ref="DL-1"):
    return {
        "__typename": "PatientenTermin", "id": termin_id, "from": start, "until": start,
        "bemerkung": f"Pkb · {ref}", "status": status, "mandantMitarbeiterId": 229566,
        "patientId": 7,
    }


def _thevea(termine):
    def handler(request: httpx.Request) -> httpx.Response:
        query = json.loads(request.content or b"{}").get("query") or ""
        if "Login" in query:
            response = httpx.Response(
                200,
                json={"data": {"benutzerLogin": {"__typename": "EmailBenutzerZugang", "benutzerkennung": "u"}}},
            )
            response.headers["set-cookie"] = "PHPSESSID=abc; Path=/"
            return response
        if "getTermine" in query:
            return httpx.Response(200, json={"data": {"termine": termine}})
        return httpx.Response(200, json={"data": {}})

    return TheveaConnector(
        "https://mein.thevea.de", "u", "p", search_room_ids=[208416, 229566],
        transport=httpx.MockTransport(handler),
    )


def test_the_live_copy_is_found_before_a_cancelled_one_with_the_same_ref():
    conn = _thevea([_termin(1, OLD, status="ABGESAGT"), _termin(2, AT)])
    assert conn.find_appointment("DL-1").raw["id"] == 2


class _Dest:
    def __init__(self, by_ref=None, by_slot=None):
        self._by_ref, self._by_slot = by_ref, by_slot

    def find_appointment(self, ref):
        return self._by_ref

    def find_same_slot(self, patient, start):
        return self._by_slot


SOURCE = Appointment(
    ref="DL-1", start=AT, patient="Jona Beispiel",
    raw={"first_name": "Jona", "last_name": "Beispiel", "status": "confirmed"},
)
CANCELLED_OLD = Appointment(ref="DL-1", start=OLD, raw={"id": 1, "status": "ABGESAGT"})
CANCELLED_SAME = Appointment(ref="DL-1", start=AT, raw={"id": 1, "status": "ABGESAGT"})
REBOOKED = Appointment(ref="2", start=AT, raw={"id": 2, "card_name": "Jona Beispiel"})


def test_a_cancelled_copy_rebooked_by_hand_is_not_reported_as_moved():
    (entry,) = _review(_Dest(by_ref=CANCELLED_OLD, by_slot=REBOOKED), skipped=[SOURCE], gone=[])
    assert entry["kind"] == "already_booked" and entry["dest_start"] == AT


def test_a_cancelled_copy_of_a_live_source_visit_is_reported():
    (entry,) = _review(_Dest(by_ref=CANCELLED_SAME), skipped=[SOURCE], gone=[])
    assert entry == {
        "kind": "cancelled_in_thevea",
        "ref": "DL-1",
        "patient": "Jona Beispiel",
        "source_start": AT,
        "dest_start": AT,
    }


def test_a_cancelled_copy_at_another_time_is_reported_as_cancelled_not_moved():
    (entry,) = _review(_Dest(by_ref=CANCELLED_OLD), skipped=[SOURCE], gone=[])
    assert entry["kind"] == "cancelled_in_thevea" and entry["dest_start"] == OLD


def test_one_doctolib_listing_answers_every_lookup_of_one_run():
    listings = []

    def handler(request: httpx.Request) -> httpx.Response:
        if "appointments" in request.url.path:
            listings.append(request.url.params.get("agenda_ids"))
            row = {
                "id": "a1", "agenda_id": 2570190, "status": "confirmed",
                "start_date": "2027-01-21 09:00", "end_date": "2027-01-21 09:30",
                "patient": {"first_name": "Jona", "last_name": "Beispiel"},
            }
            return httpx.Response(200, json={"data": [row], "meta": {}})
        return httpx.Response(200, json={"data": []})

    conn = DoctolibConnector(
        "https://pro.doctolib.de", "u", "p", agenda_ids="2570190",
        session_cookie="replayed", transport=httpx.MockTransport(handler),
    )
    ref = conn.list_appointments({})[0].ref
    listings.clear()
    found = [conn.get_appointment(ref) for _ in range(4)] + [conn.get_appointment("DL-unknown")]

    assert [a is not None for a in found] == [True, True, True, True, False]
    assert listings == ["2570190"]
