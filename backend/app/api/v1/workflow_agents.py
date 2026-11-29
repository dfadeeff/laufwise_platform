"""Workflow agents and their cases (ADR-0030) — HTTP only.

Every route is tenant-scoped; another workspace's agent or case is a 404. Creating an agent, a
case, or computing one needs the workflow's module to run in the workspace (ADR-0028): a module
the workspace dropped leaves its records readable, not usable.
"""

from __future__ import annotations

import json
import uuid
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Principal, current_principal, current_tenant, workspace_modules
from app.approvals import service as approvals
from app.db import repo
from app.db.models import WorkflowAgent, WorkflowCase
from app.db.session import get_session
from app.extraction.provenance import found_in, unconfirmed
from app.extraction.reader import Document, ReaderUnavailable, document_reader
from app.extraction.strict import strict
from app.extraction.text import text_of
from app.files.store import FileStoreUnavailable, blob_store
from app.kernel.modules import Module, installed, workflow as find_workflow
from app.letters.pdf import today
from app.notifications.mail import transport_for
from app.kernel.workflows import Workflow
from app.workflow_agents import service
from app.schedules import service as schedules
from app.definitions.gate import guardrails
from app.kernel.procedures import judgment_fields
from app.workflow_agents.runs import awaited, to_decide

# Every route needs a workspace, including the list of what can be created (it lost its
# dependency on the workspace's modules in ADR-0031 and with it the login check).
agents_router = APIRouter(dependencies=[Depends(current_tenant)])
cases_router = APIRouter(dependencies=[Depends(current_tenant)])


class NewAgent(BaseModel):
    workflow: str
    name: str = Field(min_length=1, max_length=120)


# A case's input and an agent's settings are typed by hand or pasted: bounded so one paste cannot
# store megabytes (red flag C11). A settlement's input is a few kilobytes.
_MAX_JSON_BYTES = 256_000


def _bounded(value: dict) -> dict:
    if len(json.dumps(value, default=str)) > _MAX_JSON_BYTES:
        raise ValueError(f"larger than {_MAX_JSON_BYTES // 1000} kB")
    return value


class Settings(BaseModel):
    settings: dict

    @field_validator("settings")
    @classmethod
    def _size(cls, value: dict) -> dict:
        return _bounded(value)


class NewCase(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class InputSave(BaseModel):
    revision: int
    input: dict

    @field_validator("input")
    @classmethod
    def _size(cls, value: dict) -> dict:
        return _bounded(value)


class Decision(BaseModel):
    value: str = Field(max_length=200)
    reason: str = Field(max_length=4000)


class DecisionsTake(BaseModel):
    revision: int
    # The judgment's field (as the case names it) -> the answer taken, and why.
    decisions: dict[str, Decision] = Field(max_length=20)


class FactsSupply(BaseModel):
    revision: int
    # The awaited field (as the case names it) -> the value its party sent.
    facts: dict[str, str | int | float | bool]

    @field_validator("facts")
    @classmethod
    def _size(cls, value: dict) -> dict:
        return _bounded(value)


class Attach(BaseModel):
    file_id: str


def _uuid(value: str, what: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no such {what}") from exc


def _workflow(key: str, tenant=None) -> tuple[Module, Workflow]:
    found = find_workflow(key)
    # Another workspace's own definition does not exist here (ADR-0039 step 5).
    if found is None or (tenant is not None and not found[1].visible_to(tenant.id)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no workflow '{key}'")
    return found


def _usable(module: Module, running: list[Module]) -> None:
    if module.key not in {m.key for m in running}:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            f"this workflow comes with the {module.label} module, which this workspace does not run",
        )


async def _agent(session, agent_id: str, tenant) -> WorkflowAgent:
    agent = await repo.get_workflow_agent(session, _uuid(agent_id, "agent"), tenant.id)
    if agent is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such agent")
    return agent


async def _case(session, case_id: str, tenant, *, lock: bool = False) -> WorkflowCase:
    case = await repo.get_workflow_case(session, _uuid(case_id, "case"), tenant.id, lock=lock)
    if case is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such case")
    return case


def _agent_summary(agent: WorkflowAgent) -> dict:
    found = find_workflow(agent.workflow_key)
    return {
        "id": str(agent.id),
        "name": agent.name,
        "module": agent.module_key,
        "workflow": found[1].public() if found else {"key": agent.workflow_key},
        "created_at": agent.created_at.isoformat() if agent.created_at else None,
    }


def _case_summary(case: WorkflowCase) -> dict:
    return {
        "id": str(case.id),
        "title": case.title,
        "status": case.status,
        "input_revision": case.input_revision,
        "computed_revision": case.computed_revision,
        "updated_at": case.updated_at.isoformat() if case.updated_at else None,
        "created_at": case.created_at.isoformat() if case.created_at else None,
    }


def _file(row) -> dict:
    return {
        "id": str(row.id),
        "name": row.name,
        "media_type": row.media_type,
        "size_bytes": row.size_bytes,
    }


def delivery_view(delivery) -> dict:
    return {
        "id": str(delivery.id),
        "recipient": delivery.recipient,
        "email": delivery.email,
        "status": approvals.status_of(delivery),
        "error": delivery.error,
        "note": delivery.note,
        "resolved_at": delivery.resolved_at.isoformat() if delivery.resolved_at else None,
        "at": delivery.updated_at.isoformat(),
    }


def approval_view(
    approval, principal: Principal | None, case=None, deliveries: list | None = None
) -> dict | None:
    if approval is None:
        return None
    me = principal.user_id if principal else None
    return {
        "id": str(approval.id),
        "status": approval.status,
        "letters": approval.payload.get("letters", []),
        "requested_by_me": approval.requested_by == me,
        "requested_at": approval.created_at.isoformat() if approval.created_at else None,
        "expires_at": approval.expires_at.isoformat() if approval.expires_at else None,
        "decided_by_me": approval.decided_by == me if approval.decided_by else None,
        "decided_at": approval.decided_at.isoformat() if approval.decided_at else None,
        "note": approval.note,
        # Each letter's latest attempt (ADR-0043).
        "deliveries": [delivery_view(d) for d in approvals.latest(approval, deliveries or [])],
        # Whether it is about the case as it is now: after a correction, an earlier approval
        # still shows what was sent, but no longer describes these letters.
        "current": (
            case is not None
            and approvals.fingerprint(case, approval.payload) == approval.fingerprint
        ),
        # The server decides again when it is asked; this only spares a button that would fail.
        "can_decide": (
            approval.status == "pending"
            and principal is not None
            and principal.is_admin
            and approval.requested_by != me
        ),
    }


async def _case_detail(
    session: AsyncSession, case: WorkflowCase, tenant, principal: Principal | None = None
) -> dict:
    agent = await repo.get_workflow_agent(session, case.agent_id, tenant.id)
    history = await repo.case_approvals(session, case.id, tenant.id)
    latest = history[0] if history else None
    deliveries = (
        (await repo.letter_deliveries(session, [latest.id], tenant.id))[latest.id] if latest else []
    )
    found = find_workflow(agent.workflow_key) if agent else None
    events = await repo.workflow_case_events(session, case.id)
    return {
        **_case_summary(case),
        "agent": _agent_summary(agent) if agent else None,
        "schemas": (
            {k: v for k, v in found[1].schemas().items() if k != "settings"} if found else None
        ),
        "input": case.input,
        "input_source": case.input_source,
        "to_check": case.to_check,
        "rules_version": case.rules_version,
        "definition_version_id": str(case.definition_version_id) if case.definition_version_id else None,
        # The latest run through the procedure: where it is, what it came to, the steps it ran,
        # and while it is held at a wait, what it waits for and when that wait ends.
        "run": (
            {
                "id": str(run.id),
                "state": run.state,
                "outcome": run.outcome,
                "steps": run.trace,
                "waiting_for": awaited(run),
                "deciding": to_decide(run),
                "expires_at": run.expires_at.isoformat() if run.expires_at else None,
            }
            if (run := await repo.latest_case_run(session, case.id))
            else None
        ),
        "result": case.result,
        "drafts": case.drafts,
        "errors": case.errors,
        "questions": case.questions,
        "assumptions": case.assumptions,
        "problems": case.problems,
        "files": [_file(f) for f in await repo.workflow_case_files(session, case.id)],
        "approval": approval_view(latest, principal, case, deliveries),
        # The history without the results it recorded: those are read from the event itself.
        "events": [
            {
                "kind": e.kind,
                "created_at": e.created_at.isoformat() if e.created_at else None,
                **{k: v for k, v in (e.payload or {}).items() if k in ("revision", "status", "name", "model", "sent", "failed", "definition_version", "facts", "decisions")},
            }
            for e in events
        ],
    }


# --- agents ---------------------------------------------------------------------------------


@agents_router.get("/workflows")
async def list_workflows(tenant=Depends(current_tenant)) -> list[dict]:
    """What a workflow agent can be created from: every installed module's shipped workflows and
    the workspace's own published ones. A workspace picks a kind of agent and then a workflow,
    never a domain first (ADR-0031)."""
    return [
        {**w.public(), "module": m.key, "own": w.owner is not None}
        for m in installed().values()
        for w in m.workflows
        if w.visible_to(tenant.id)
    ]


@agents_router.get("")
async def list_agents(
    session: AsyncSession = Depends(get_session), tenant=Depends(current_tenant)
) -> list[dict]:
    return [_agent_summary(a) for a in await repo.list_workflow_agents(session, tenant.id)]


@agents_router.post("", status_code=status.HTTP_201_CREATED)
async def create_agent(
    req: NewAgent,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    running: list[Module] = Depends(workspace_modules),
) -> dict:
    module, workflow = _workflow(req.workflow, tenant)
    # Choosing the workflow is choosing its module: the workspace runs it from now on.
    await repo.add_workspace_module(session, tenant.id, module.key)
    agent = service.new_agent(tenant.id, module.key, workflow, req.name.strip())
    session.add(agent)
    await session.commit()
    return _agent_summary(agent)


@agents_router.get("/{agent_id}")
async def get_agent(
    agent_id: str, session: AsyncSession = Depends(get_session), tenant=Depends(current_tenant)
) -> dict:
    agent = await _agent(session, agent_id, tenant)
    found = find_workflow(agent.workflow_key)
    return {
        **_agent_summary(agent),
        "settings": agent.settings,
        "settings_schema": found[1].schemas()["settings"] if found else None,
        # The guardrails of the version it runs, as the Studio shows them (ADR-0039 D4).
        "guardrails": guardrails(found[1]) if found else [],
        # Whether it can run on a schedule, and with which input (ADR-0040).
        "schedule": await schedules.schedulability(session, tenant.id, "workflow", agent.id),
        "cases": [
            _case_summary(c) for c in await repo.list_workflow_cases(session, agent.id, tenant.id)
        ],
    }


@agents_router.put("/{agent_id}/settings")
async def save_settings(
    agent_id: str,
    req: Settings,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
) -> dict:
    agent = await _agent(session, agent_id, tenant)
    agent.settings = req.settings
    await session.commit()
    return {"settings": agent.settings}


@agents_router.post("/{agent_id}/cases", status_code=status.HTTP_201_CREATED)
async def create_case(
    agent_id: str,
    req: NewCase,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    running: list[Module] = Depends(workspace_modules),
) -> dict:
    agent = await _agent(session, agent_id, tenant)
    module, workflow = _workflow(agent.workflow_key)
    _usable(module, running)
    case = service.new_case(session, agent, workflow, req.title.strip())
    await service.created(session, case)
    await session.commit()
    return _case_summary(case)


# --- cases ----------------------------------------------------------------------------------


@cases_router.get("/{case_id}")
async def get_case(
    case_id: str,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
) -> dict:
    return await _case_detail(session, await _case(session, case_id, tenant), tenant, principal)


async def _refuse_while_unsettled(session: AsyncSession, case: WorkflowCase, tenant) -> None:
    """A case does not change while one of its letters is being sent or may have gone out
    (ADR-0043 D8)."""
    history = await repo.case_approvals(session, case.id, tenant.id)
    try:
        approvals.ensure_settled(
            await repo.letter_deliveries(session, [a.id for a in history], tenant.id)
        )
    except approvals.Refused as exc:
        raise HTTPException(exc.status, str(exc)) from exc


@cases_router.put("/{case_id}/input")
async def save_input(
    case_id: str,
    req: InputSave,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
) -> dict:
    case = await _case(session, case_id, tenant, lock=True)
    await _refuse_while_unsettled(session, case, tenant)
    try:
        service.save_input(
            session, case, req.revision, req.input, await repo.latest_case_run(session, case.id),
            await _judgments(session, case, tenant),
        )
        approvals.withdraw_pending(
            session, case, await repo.case_approvals(session, case.id, tenant.id)
        )
    except (service.StaleInput, service.JudgmentInInput) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    await session.commit()
    return await _case_detail(session, case, tenant, principal)


@cases_router.post("/{case_id}/compute")
async def compute_case(
    case_id: str,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
    running: list[Module] = Depends(workspace_modules),
) -> dict:
    case = await _case(session, case_id, tenant, lock=True)
    agent = await repo.get_workflow_agent(session, case.agent_id, tenant.id)
    module, workflow = _workflow(agent.workflow_key)
    _usable(module, running)
    try:
        service.compute(session, case, agent, workflow, await repo.latest_case_run(session, case.id))
    except service.UnconfirmedInput as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    await session.commit()
    return await _case_detail(session, case, tenant, principal)


async def _judgments(session: AsyncSession, case: WorkflowCase, tenant) -> set[str]:
    agent = await repo.get_workflow_agent(session, case.agent_id, tenant.id)
    found = find_workflow(agent.workflow_key) if agent else None
    return judgment_fields(found[1].procedure) if found else set()


@cases_router.post("/{case_id}/decisions")
async def take_decisions(
    case_id: str,
    req: DecisionsTake,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
    running: list[Module] = Depends(workspace_modules),
) -> dict:
    """Take the judgments a case is held for (ADR-0039 step 3c): one of the answers its decide
    step allows, with a reason, recorded with who took it. Then the case is computed again."""
    case = await _case(session, case_id, tenant, lock=True)
    agent = await repo.get_workflow_agent(session, case.agent_id, tenant.id)
    module, workflow = _workflow(agent.workflow_key)
    _usable(module, running)
    try:
        await service.decide(
            session, case, agent, workflow, await repo.latest_case_run(session, case.id),
            req.revision, {k: v.model_dump() for k, v in req.decisions.items()}, principal.user_id,
        )
    except (service.StaleInput, service.NotAwaited) as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except approvals.Refused as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    await session.commit()
    return await _case_detail(session, case, tenant, principal)


@cases_router.post("/{case_id}/facts")
async def supply_facts(
    case_id: str,
    req: FactsSupply,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
    running: list[Module] = Depends(workspace_modules),
) -> dict:
    """Enter what a waiting case waits for, as its party sent it (ADR-0039 step 3b). Once nothing
    is missing, the run goes on from its wait, on the version it started on."""
    case = await _case(session, case_id, tenant, lock=True)
    agent = await repo.get_workflow_agent(session, case.agent_id, tenant.id)
    module, workflow = _workflow(agent.workflow_key)
    _usable(module, running)
    try:
        await service.supply_facts(
            session, case, agent, workflow, await repo.latest_case_run(session, case.id),
            req.revision, req.facts,
        )
    except service.StaleInput as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except service.NotAwaited as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except approvals.Refused as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    await session.commit()
    return await _case_detail(session, case, tenant, principal)


@cases_router.post("/{case_id}/extract")
async def extract_case(
    case_id: str,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
    running: list[Module] = Depends(workspace_modules),
) -> dict:
    """Read the attached documents into the input (ADR-0033). The model only fills the form; every
    amount and date it read is looked up in the documents' own text, and the input is not computed
    until a person has checked and saved it."""
    case = await _case(session, case_id, tenant)
    read_from = case.input_revision
    agent = await repo.get_workflow_agent(session, case.agent_id, tenant.id)
    module, workflow = _workflow(agent.workflow_key)
    _usable(module, running)
    files = await repo.workflow_case_files(session, case.id)
    if not files:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "attach the documents to read first"
        )
    try:
        reader = document_reader()
        store = blob_store()
        documents = [
            Document(f.name, f.media_type, await store.get(f.storage_key)) for f in files
        ]
        form = workflow.schemas()["input"]
        data = await reader.read(strict(form), workflow.extraction_guide, documents, about=case.title)
    except (ReaderUnavailable, FileStoreUnavailable) as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from exc
    to_check = unconfirmed(data, form, found_in([text_of(d) for d in documents]))
    # The model takes its time, and no lock is held while it reads (C3 locks are for writes).
    # Take it now, and refuse to replace an input someone saved in the meantime.
    await session.refresh(case, with_for_update=True)
    if case.input_revision != read_from:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "the input was saved while the documents were being read; read them again",
        )
    await _refuse_while_unsettled(session, case, tenant)
    service.apply_extraction(
        session, case, data, to_check, reader.model, files, await repo.latest_case_run(session, case.id),
        judgment_fields(workflow.procedure),
    )
    approvals.withdraw_pending(session, case, await repo.case_approvals(session, case.id, tenant.id))
    await session.commit()
    return await _case_detail(session, case, tenant, principal)


def _require_editable_evidence(case: WorkflowCase) -> None:
    if case.result is not None or case.status in (*approvals.SENDABLE, "assessing", "deciding"):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "the case is using these documents; save the input before changing the attachments",
        )


@cases_router.post("/{case_id}/files")
async def attach_file(
    case_id: str,
    req: Attach,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
) -> dict:
    case = await _case(session, case_id, tenant, lock=True)
    file = await repo.get_stored_file(session, _uuid(req.file_id, "file"), tenant.id)
    if file is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such file")
    if file.id not in {f.id for f in await repo.workflow_case_files(session, case.id)}:
        _require_editable_evidence(case)
        service.attach(session, case, file)
        try:
            await session.commit()
        except IntegrityError:  # attached concurrently: the file is there either way
            await session.rollback()
    return await _case_detail(session, case, tenant, principal)


@cases_router.delete("/{case_id}/files/{file_id}")
async def detach_file(
    case_id: str,
    file_id: str,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
) -> dict:
    case = await _case(session, case_id, tenant, lock=True)
    file = await repo.get_stored_file(session, _uuid(file_id, "file"), tenant.id)
    if file is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such file")
    _require_editable_evidence(case)
    await service.detach(session, case, file)
    await session.commit()
    return await _case_detail(session, case, tenant, principal)


class ApprovalAsk(BaseModel):
    # Recipient as the letter names them -> where the letter goes.
    emails: dict[str, str]


@cases_router.post("/{case_id}/approval", status_code=status.HTTP_201_CREATED)
async def request_approval(
    case_id: str,
    req: ApprovalAsk,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
    principal: Principal = Depends(current_principal),
) -> dict:
    """Put the case's letters up for a second person's approval (ADR-0035)."""
    # Locked like every change to a case (red flag C3): two requests cannot both be pending.
    case = await _case(session, case_id, tenant, lock=True)
    if await transport_for(session, tenant.id) is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "the platform cannot send mail yet; nothing to approve until it can",
        )
    try:
        approvals.request(
            session,
            case,
            await repo.case_approvals(session, case.id, tenant.id),
            principal.user_id,
            req.emails,
        )
    except approvals.Refused as exc:
        raise HTTPException(exc.status, str(exc)) from exc
    await session.commit()
    return await _case_detail(session, case, tenant, principal)


@cases_router.get("/{case_id}/letters/{index}/pdf")
async def letter_pdf(
    case_id: str,
    index: int,
    session: AsyncSession = Depends(get_session),
    tenant=Depends(current_tenant),
) -> Response:
    """One of a ready case's letters as a PDF, dated today: what the tenant would receive if it
    were sent now (ADR-0037). Only a ready or waiting case has letters; nothing else to render."""
    case = await _case(session, case_id, tenant)
    if case.status not in approvals.SENDABLE or not 0 <= index < len(case.drafts or []):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such letter")
    draft = case.drafts[index]
    return Response(
        content=approvals.letter_as_pdf(draft, today()),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(approvals.pdf_name(draft))}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
