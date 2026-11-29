"""Workflow agents and their cases (ADR-0030).

The forms come from the module's own dataclasses; a person corrects the input, never the result;
the kernel runs the workflow's check on every result and never shows one it refuses; questions
block figures; every save and computation is in the case's history; a file a case reads cannot be
deleted; another workspace sees nothing.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Awaitable, Callable

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.deps import current_tenant
from app.api.v1 import workflow_agents as routes
from app.config import settings
from app.db import repo
from app.db.models import StoredFile, Tenant, WorkflowAgent, WorkflowCase
from app.files import store as store_module
from app.files.store import LocalBlobStore
from app.kernel.definitions import DefinitionError, check_content
from app.kernel.modules import Module, ModuleError, validated, workflow
from app.kernel.schema import object_schema, plain
from app.kernel.workflows import Workflow
from app.main import app

BACKEND = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures" / "umlage"  # the demo definition's cases


# --- forms from dataclasses, and the registry --------------------------------------------


def test_a_value_becomes_json_without_floats() -> None:
    @dataclass
    class Money:
        amount: Decimal
        on: date
        parts: tuple[Decimal, ...]

    assert plain(Money(Decimal("1.10"), date(2025, 1, 2), (Decimal("0.10"),))) == {
        "amount": "1.10", "on": "2025-01-02", "parts": ["0.10"],
    }


def test_a_type_with_no_form_is_refused() -> None:
    @dataclass
    class Floaty:
        rate: float

    with pytest.raises(TypeError, match="has no form"):
        object_schema(Floaty)


def test_a_field_the_code_derives_is_no_part_of_the_form() -> None:
    # What an assessment says (ADR-0042) sits beside the facts a person enters, never among them.
    from dataclasses import field

    @dataclass
    class Lease:
        key: str
        covered: frozenset[str] = field(default=frozenset(), metadata={"form": False})

    assert list(object_schema(Lease)["properties"]) == ["key"]


def _workflow(key: str) -> Workflow:
    form = {"type": "object", "properties": {}}
    return Workflow(
        key=key, label=key, summary="", version=1, forms={"input": form, "settings": form, "result": form},
        rules={"version": 1}, rules_version="v1", extraction_guide="", bundle=Path("/nonexistent"),
        functions=("compute", "check"),
    )


def _module(key: str, *workflows: Workflow) -> Module:
    return Module(key=key, label=key, summary="", pitch=(), intro="", workflows=workflows)


def test_a_definition_that_cannot_run_is_refused() -> None:
    """Whether read from files, stored, or about to be published: here, one with no check."""
    form = {"type": "object", "properties": {}}
    content = {
        "key": "w", "functions": ["compute"], "sources": {"functions/compute.py": ""},
        "forms": {"input": form, "settings": form, "result": form}, "rules": {"version": 1},
    }
    with pytest.raises(DefinitionError, match="no check function"):
        check_content(content)


def test_two_modules_cannot_offer_one_workflow() -> None:
    with pytest.raises(ModuleError, match="offered by a and b"):
        validated(
            [_module("a", _workflow("w")), _module("b", _workflow("w"))],
            ("a", "b"),
        )


# --- the API, against the database ---------------------------------------------------------


def _run_db(fn: Callable[[AsyncSession], Awaitable]):
    async def go():
        engine = create_async_engine(settings.sqlalchemy_url)
        try:
            async with async_sessionmaker(engine, expire_on_commit=False)() as session:
                return await fn(session)
        finally:
            await engine.dispose()

    return asyncio.run(go())


def _db_reachable() -> bool:
    try:
        _run_db(lambda s: s.execute(select(1)))
        return True
    except Exception:
        return False


db = pytest.mark.skipif(not _db_reachable(), reason="Supabase DB not reachable")
client = TestClient(app)
_PROPERTY, _PRACTICE = "org_test_wf_property", "org_test_wf_practice"
# The demo agent's standing decision: an unclassified item counts as a service.
SETTINGS = {"default_category": "dienstleistung"}


def _as(org: str, module: str):
    async def dep() -> Tenant:
        engine = create_async_engine(settings.sqlalchemy_url)
        try:
            async with async_sessionmaker(engine, expire_on_commit=False)() as s:
                tenant = await repo.tenant_for_org(s, org, name=org)
                await repo.add_workspace_module(s, tenant.id, module)
                await s.commit()
                return tenant
        finally:
            await engine.dispose()

    return dep


def _cleanup() -> None:
    async def go(s: AsyncSession):
        for org in (_PROPERTY, _PRACTICE):
            tenant = (
                await s.execute(select(Tenant).where(Tenant.clerk_org_id == org))
            ).scalar_one_or_none()
            if tenant is None:
                continue
            await s.execute(delete(WorkflowCase).where(WorkflowCase.tenant_id == tenant.id))
            await s.execute(delete(WorkflowAgent).where(WorkflowAgent.tenant_id == tenant.id))
            await s.execute(delete(StoredFile).where(StoredFile.tenant_id == tenant.id))
            await s.delete(tenant)
        await s.commit()

    _run_db(go)


@pytest.fixture
def property_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(store_module, "_store", LocalBlobStore(tmp_path))
    _cleanup()
    app.dependency_overrides[current_tenant] = _as(_PROPERTY, "demo")
    yield
    app.dependency_overrides.pop(current_tenant, None)
    _cleanup()


def _fixture(name: str) -> dict:
    raw = yaml.safe_load((FIXTURES / f"{name}.yaml").read_text(encoding="utf-8"))
    return json.loads(json.dumps(raw, default=str))  # dates as the editor sends them


def _agent(name: str = "Umlagen Lindenstraße") -> dict:
    res = client.post("/api/v1/workflow-agents", json={"workflow": "umlage", "name": name})
    assert res.status_code == 201, res.text
    return res.json()


def _case(agent_id: str, title: str = "Treppenhaus · 2025") -> dict:
    res = client.post(f"/api/v1/workflow-agents/{agent_id}/cases", json={"title": title})
    assert res.status_code == 201, res.text
    return client.get(f"/api/v1/cases/{res.json()['id']}").json()


def _save(case: dict, data: dict) -> dict:
    res = client.put(
        f"/api/v1/cases/{case['id']}/input", json={"revision": case["input_revision"], "input": data}
    )
    assert res.status_code == 200, res.text
    return res.json()


def _compute(case: dict) -> dict:
    res = client.post(f"/api/v1/cases/{case['id']}/compute")
    assert res.status_code == 200, res.text
    return res.json()


@db
def test_every_workspace_is_offered_every_workflow_and_choosing_one_brings_its_module(
    property_workspace,
) -> None:
    """ADR-0031: the kind of agent first, then the workflow — no domain is declared up front."""
    # Every installed workflow, in every workspace: a module's second workflow (ADR-0036) is
    # offered without a change to the Studio or this route.
    every = ["umlage"]
    assert [w["key"] for w in client.get("/api/v1/workflow-agents/workflows").json()] == every
    app.dependency_overrides[current_tenant] = _as(_PRACTICE, "praxis")
    assert [w["key"] for w in client.get("/api/v1/workflow-agents/workflows").json()] == every
    created = client.post(
        "/api/v1/workflow-agents", json={"workflow": "umlage", "name": "x"}
    )
    assert created.status_code == 201
    running = [m["key"] for m in client.get("/api/v1/workspace/modules").json()["running"]]
    assert "demo" in running


@db
def test_a_case_goes_from_blank_input_to_a_checked_result(property_workspace) -> None:
    agent = _agent()
    case = _case(agent["id"])
    assert case["status"] == "draft" and case["input"]["items"] == []

    blank = _compute(case)
    assert blank["status"] == "draft" and blank["errors"] and blank["result"] is None

    saved = _save(blank, _fixture("u1"))
    assert saved["input_revision"] == 2

    # An item nobody classified: asked, not assumed.
    asked = _compute(saved)
    assert asked["status"] == "blocked" and asked["result"] is None
    assert "keiner Kategorie" in asked["questions"][0]

    # Answered once, as the agent's standing decision.
    client.put(
        f"/api/v1/workflow-agents/{agent['id']}/settings",
        json={"settings": SETTINGS},
    )
    ready = _compute(asked)
    assert ready["status"] == "ready"
    assert ready["rules_version"] == "demo rules v1"
    assert ready["result"]["total"] == "211.40"
    assert ready["result"]["statements"][0]["balance"] == "171.40"
    assert ready["assumptions"]
    assert [e["kind"] for e in ready["events"]] == [
        "created", "computed", "input_saved", "computed", "computed",
    ]


@db
def test_saving_the_input_clears_the_result_and_a_stale_save_is_refused(
    property_workspace,
) -> None:
    agent = _agent()
    client.put(
        f"/api/v1/workflow-agents/{agent['id']}/settings",
        json={"settings": SETTINGS},
    )
    case = _compute(_save(_case(agent["id"]), _fixture("u2")))
    assert case["status"] == "ready" and len(case["result"]["statements"]) == 3

    stale = client.put(
        f"/api/v1/cases/{case['id']}/input", json={"revision": 1, "input": _fixture("u2")}
    )
    assert stale.status_code == 409

    edited = _save(case, {**_fixture("u2"), "title": "Treppenhaus 2025, korrigiert"})
    assert edited["status"] == "draft" and edited["result"] is None


@db
def test_a_result_the_check_refuses_is_never_shown(property_workspace, monkeypatch) -> None:
    agent = _agent()
    client.put(
        f"/api/v1/workflow-agents/{agent['id']}/settings",
        json={"settings": SETTINGS},
    )
    case = _save(_case(agent["id"]), _fixture("u1"))
    module, real = workflow("umlage")

    class Broken(Workflow):
        def check(self, input, settings, result, function="check"):
            return ["shares do not add up"]

    broken = Broken(**{f.name: getattr(real, f.name) for f in dataclasses.fields(real)})
    monkeypatch.setattr(routes, "find_workflow", lambda key: (module, broken))

    failed = _compute(case)

    assert failed["status"] == "failed"
    assert failed["result"] is None
    assert failed["problems"] == ["shares do not add up"]


@db
def test_a_file_a_case_reads_cannot_be_deleted_until_detached(property_workspace) -> None:
    case = _case(_agent()["id"])
    pdf = (Path(__file__).parents[2] / "docs/use_cases/real_estate/bo/NK-Test-01 Auftrag.pdf")
    data = pdf.read_bytes() if pdf.exists() else b"%PDF-1.7\n%%EOF\n"
    file_id = client.post(
        "/api/v1/files", params={"name": "Hausgeld.pdf"}, content=data
    ).json()["id"]

    attached = client.post(f"/api/v1/cases/{case['id']}/files", json={"file_id": file_id}).json()
    assert [f["id"] for f in attached["files"]] == [file_id]
    assert client.delete(f"/api/v1/files/{file_id}").status_code == 409

    client.delete(f"/api/v1/cases/{case['id']}/files/{file_id}")
    assert client.delete(f"/api/v1/files/{file_id}").status_code == 200


@db
def test_another_workspace_sees_no_agent_and_no_case(property_workspace) -> None:
    agent = _agent()
    case = _case(agent["id"])

    app.dependency_overrides[current_tenant] = _as(_PRACTICE, "demo")
    assert client.get("/api/v1/workflow-agents").json() == []
    assert client.get(f"/api/v1/workflow-agents/{agent['id']}").status_code == 404
    assert client.get(f"/api/v1/cases/{case['id']}").status_code == 404
    assert client.post(f"/api/v1/cases/{case['id']}/compute").status_code == 404


# --- red flags C3, C4, C8, C11 (docs/RED_FLAGS_2026-10-19.md) ------------------------------------


def _ready_case() -> tuple[dict, dict]:
    agent = _agent()
    client.put(
        f"/api/v1/workflow-agents/{agent['id']}/settings",
        json={"settings": SETTINGS},
    )
    return agent, _compute(_save(_case(agent["id"]), _fixture("u2")))


@db
def test_c4_a_computation_keeps_the_input_and_settings_it_was_computed_from(
    property_workspace,
) -> None:
    _, case = _ready_case()
    _save(case, {**_fixture("u2"), "title": "Treppenhaus 2025, korrigiert"})

    async def computed(s: AsyncSession):
        events = await repo.workflow_case_events(s, uuid.UUID(case["id"]))
        return [e.payload for e in events if e.kind == "computed"][-1]

    payload = _run_db(computed)
    assert payload["input"]["title"] == _fixture("u2")["title"]  # not the later correction
    assert payload["settings"] == SETTINGS


@db
def test_c3_a_second_save_of_one_revision_waits_and_is_then_refused(property_workspace) -> None:
    """Two editors at the same revision: the second waits for the first's row lock, then sees the
    new revision. Before, both passed the revision check and the second silently overwrote."""
    from app.workflow_agents import service

    _, case = _ready_case()
    case_id, revision = uuid.UUID(case["id"]), case["input_revision"]

    async def race():
        engine = create_async_engine(settings.sqlalchemy_url)
        make = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with make() as first, make() as second:
                tenant_id = (
                    await first.execute(select(Tenant.id).where(Tenant.clerk_org_id == _PROPERTY))
                ).scalar_one()
                mine = await repo.get_workflow_case(first, case_id, tenant_id, lock=True)
                service.save_input(first, mine, revision, {"title": "first"})

                theirs = asyncio.ensure_future(
                    repo.get_workflow_case(second, case_id, tenant_id, lock=True)
                )
                await asyncio.sleep(0.3)
                waited = not theirs.done()
                await first.commit()
                row = await theirs
                with pytest.raises(service.StaleInput):
                    service.save_input(second, row, revision, {"title": "second"})
                return waited
        finally:
            await engine.dispose()

    assert asyncio.run(race()) is True



@db
def test_c8_a_document_behind_a_standing_result_cannot_be_detached(property_workspace) -> None:
    agent = _agent()
    client.put(f"/api/v1/workflow-agents/{agent['id']}/settings", json={"settings": SETTINGS})
    case = _case(agent["id"])
    file_id = client.post(
        "/api/v1/files", params={"name": "Hausgeld.pdf"}, content=b"%PDF-1.7\n%%EOF\n"
    ).json()["id"]
    assert client.post(f"/api/v1/cases/{case['id']}/files", json={"file_id": file_id}).status_code == 200
    case = _compute(_save(case, _fixture("u2")))
    assert case["status"] == "ready"

    assert client.delete(f"/api/v1/cases/{case['id']}/files/{file_id}").status_code == 409

    _save(case, _fixture("u2"))  # the input changes: no result stands any more
    assert client.delete(f"/api/v1/cases/{case['id']}/files/{file_id}").status_code == 200


@db
def test_c11_an_oversized_input_is_refused(property_workspace) -> None:
    case = _case(_agent()["id"])
    huge = {"title": "x" * 300_000}

    res = client.put(
        f"/api/v1/cases/{case['id']}/input", json={"revision": case["input_revision"], "input": huge}
    )

    assert res.status_code == 422


@db
def test_a_computed_case_shows_its_run_through_the_procedure(property_workspace) -> None:
    _, case = _ready_case()
    run = case["run"]
    assert (run["state"], run["outcome"]) == ("succeeded", "ready")
    assert [s["step"] for s in run["steps"]] == ["compute", "check", "disputed", "letters", "payment"]
    assert run["waiting_for"] == [] and run["expires_at"] is None
    assert case["events"][-1]["kind"] == "computed"


@db
def test_evidence_cannot_change_behind_a_blocked_review(property_workspace) -> None:
    case = _case(_agent()["id"])
    path = f"/api/v1/cases/{case['id']}"
    files = [
        client.post("/api/v1/files", params={"name": f"{n}.txt"}, content=n.encode()).json()["id"]
        for n in ("original", "additional")
    ]
    assert client.post(f"{path}/files", json={"file_id": files[0]}).status_code == 200

    async def seed_review(session):
        row = await session.get(WorkflowCase, uuid.UUID(case["id"]))
        row.status = "blocked"
        row.result = {"review": {"verified": "source evidence"}}
        row.computed_revision = row.input_revision
        await session.commit()

    _run_db(seed_review)
    assert client.delete(f"{path}/files/{files[0]}").status_code == 409
    assert client.post(f"{path}/files", json={"file_id": files[1]}).status_code == 409
    current = client.get(path).json()
    assert [file["id"] for file in current["files"]] == files[:1]
    _save(current, _fixture("u1"))
    assert client.delete(f"{path}/files/{files[0]}").status_code == 200
