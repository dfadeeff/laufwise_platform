"""ORM models — the ADR-0002 persisted shape (relational entities + JSONB contract body).

Templates are immutable per (name, version). The template's contract (steps with kind/tools/
conditions/approval) and parameter schema live in JSONB columns; an instance's filled parameter
values likewise. Runs reference the template version they ran under (audit, ADR-0002 #15), and the
episode log is a run_id-keyed, ordered table — the "one log, two writers" substrate (#8).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, created_at, uuid_pk


class Tenant(Base):
    __tablename__ = "tenant"

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200))
    # The Clerk organization this tenant maps to (org = tenant, ADR-0003 D2). Nullable +
    # unique: the legacy "default" tenant has none; every real tenant is keyed by its org id.
    clerk_org_id: Mapped[str | None] = mapped_column(
        String(120), unique=True, nullable=True, index=True
    )
    created_at: Mapped[datetime] = created_at()


class WorkspaceModule(Base):
    """A module this workspace runs (ADR-0028 D3). A workspace with none has not chosen yet, and
    the Studio asks before anything else; deploying a template a module owns needs that module."""

    __tablename__ = "workspace_module"
    __table_args__ = (
        UniqueConstraint("tenant_id", "module_key", name="uq_workspace_module_key"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant.id", ondelete="CASCADE"), index=True
    )
    module_key: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = created_at()


class StoredFile(Base):
    """A file a workspace uploaded (ADR-0029): a document a workflow reads, kept as it came.

    The row is the truth about the file; its bytes live in the blob store under `storage_key`
    (`<tenant>/<id>`), a key the platform makes up. `media_type` is what the bytes are, sniffed on
    upload, never what the browser claimed. One workspace stores the same content once.
    """

    __tablename__ = "stored_file"
    __table_args__ = (UniqueConstraint("tenant_id", "sha256", name="uq_stored_file_sha256"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    media_type: Mapped[str] = mapped_column(String(80))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(200))
    # A scan's word-for-word copy, made once by a vision model when it is first assessed: what its
    # quotes are checked against (app.extraction.transcribe). None until then, and for any file with text.
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = created_at()


class WorkflowAgent(Base):
    """A workflow agent a workspace created from a module's workflow (ADR-0030): a name and the
    standing decisions it computes with. Each piece of work it does is a `WorkflowCase`."""

    __tablename__ = "workflow_agent"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    module_key: Mapped[str] = mapped_column(String(40))
    workflow_key: Mapped[str] = mapped_column(String(60))
    name: Mapped[str] = mapped_column(String(120))
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    # Before `created_at`, which shadows the helper of the same name once it is assigned.
    updated_at: Mapped[datetime] = created_at()
    created_at: Mapped[datetime] = created_at()


class WorkflowCase(Base):
    """One piece of work of a workflow agent: documents in, an input a person corrects, and the
    result computed from it (ADR-0030).

    The result is only ever written by computing: saving the input clears it. `input_revision`
    counts input saves; `computed_revision` is the one the result was computed from.
    Status: draft (not computed since the last save, or the input cannot be computed), blocked
    (questions open), ready (computed and checked), failed (computed, but the check refused it).
    """

    __tablename__ = "workflow_case"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("workflow_agent.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="draft")
    input: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    input_revision: Mapped[int] = mapped_column(Integer, default=1)
    # Who wrote the current input: "person", or "extracted" by a model from the documents
    # (ADR-0033). An extracted input is not computed until a person has confirmed it by saving.
    input_source: Mapped[str] = mapped_column(String(20), default="person")
    # Values a model read that the documents' text does not contain: for the person to check.
    to_check: Mapped[list[str]] = mapped_column(JSONB, default=list)
    computed_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rules_version: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # The exact definition version the result was computed with (ADR-0039 step 2b). Published
    # versions never change, so this names everything that produced the result.
    definition_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("definition_version.id"), nullable=True
    )
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # Texts written from the result (letters, ADR-0034): {title, recipient, text} each. Present
    # only with a ready result, and only when every euro amount in them is in that result.
    drafts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    errors: Mapped[list[str]] = mapped_column(JSONB, default=list)
    questions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    assumptions: Mapped[list[str]] = mapped_column(JSONB, default=list)
    problems: Mapped[list[str]] = mapped_column(JSONB, default=list)
    # Before `created_at`, which shadows the helper of the same name once it is assigned.
    updated_at: Mapped[datetime] = created_at()
    created_at: Mapped[datetime] = created_at()


class CaseRun(Base):
    """One run of a case through its definition's procedure (ADR-0039 D3, step 3).

    `state` is the run's lifecycle: running, then succeeded or failed; or suspended at a wait
    (step 3b), until a person enters the awaited facts (running again), the case changes under it
    (cancelled), or `expires_at` passes (expired). `outcome` is what it came to: draft (the input
    cannot be computed), blocked (questions open), failed (a check refused, or a function failed),
    ready; none while it is held. They answer different questions and are kept apart. `position`
    is the next step to run, or the wait it is held at; `outputs` what each step returned; `trace`
    one entry per step run, in order."""

    __tablename__ = "case_run"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workflow_case.id", ondelete="CASCADE"), index=True
    )
    definition_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("definition_version.id"), nullable=True
    )
    input_revision: Mapped[int] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(20), default="running")
    outcome: Mapped[str | None] = mapped_column(String(20), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    outputs: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    trace: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    # While held at a wait: when its earliest due date has passed (the sweep's index).
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    started_at: Mapped[datetime] = created_at()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Who started it: a person ("manual") or a schedule ("schedule", ADR-0040).
    trigger: Mapped[str] = mapped_column(String(20), default="manual")


class Definition(Base):
    """A workflow definition's stable identity (ADR-0039 step 2b). What it does lives in its
    versions; `key` is how agents and cases name it. `tenant_id` is the workspace that owns it
    (step 5): only that workspace sees, runs and edits it. None for the platform's shipped
    templates, which every workspace may use and copy, and none may edit."""

    __tablename__ = "definition"

    id: Mapped[uuid.UUID] = uuid_pk()
    key: Mapped[str] = mapped_column(String(60), unique=True)
    module_key: Mapped[str] = mapped_column(String(40))
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tenant.id"), nullable=True, index=True)
    # The shipped template it was copied from, if any.
    template_key: Mapped[str | None] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = created_at()


class BuilderRun(Base):
    """One run of the builder on a workspace's definition (ADR-0039 D6, step 6): the instruction,
    the documents, each round's test report, and what it came to. The builder writes the draft
    and nothing else; publishing stays a person's act.

    `state`: queued, running, then succeeded (a draft was written, its cases may still fail),
    failed (no draft written: the model did not answer, or no answer could be applied), or
    interrupted (the process restarted under it)."""

    __tablename__ = "builder_run"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    definition_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("definition.id"), index=True)
    requested_by: Mapped[str] = mapped_column(String(120))
    instruction: Mapped[str] = mapped_column(Text)
    file_ids: Mapped[list[str]] = mapped_column(JSONB, default=list)
    state: Mapped[str] = mapped_column(String(20), default="queued")
    owner_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    model: Mapped[str] = mapped_column(String(80), default="")
    # One entry per round: what it changed, and how the cases came out.
    rounds: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    summary: Mapped[str] = mapped_column(Text, default="")
    # Guardrail panel answers that differ after the run: shown as such (ADR-0039 D6).
    guardrail_changes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    # Every part the run changed, as a unified diff: {part, added, removed, diff}.
    changes: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    draft_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = created_at()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DefinitionVersion(Base):
    """One version of a definition: a draft while it is edited, then published and never changed
    again. The database itself refuses to update or delete a published version (migration
    b7c1d2e3f4a5), so history is append-only by construction, not by convention.

    `content` is everything that makes it run (forms, rules, guide, function sources), in the
    form `app.kernel.definitions.read_definition` produces; `checksum` identifies it."""

    __tablename__ = "definition_version"
    __table_args__ = (
        UniqueConstraint("definition_id", "version", name="uq_definition_version"),
        Index(
            "uq_definition_one_draft",
            "definition_id",
            unique=True,
            postgresql_where=text("status = 'draft'"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    definition_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("definition.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | published
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    checksum: Mapped[str] = mapped_column(String(64))
    # The publish gate's report: every case it ran and what came out (ADR-0039 step 4). Sealed
    # with the version; none for versions published before the gate existed.
    gate: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = created_at()
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WorkflowCaseFile(Base):
    """A stored file a case reads. While attached, the file cannot be deleted (ADR-0029)."""

    __tablename__ = "workflow_case_file"

    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workflow_case.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("stored_file.id"), primary_key=True)
    created_at: Mapped[datetime] = created_at()


class ApprovalRequest(Base):
    """A request for a second person to approve one consequential action, bound to exactly what
    they approve (ADR-0035).

    `fingerprint` is a hash of the subject as it was when approval was requested: deciding is
    refused if the subject changed since. The requester can never decide, and only a workspace
    administrator can. `deliveries` records, per recipient, what executing the action did.
    Status: pending, approved, rejected, withdrawn (the subject changed), expired.
    """

    __tablename__ = "approval_request"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workflow_case.id", ondelete="CASCADE"), index=True
    )
    action: Mapped[str] = mapped_column(String(40))  # send_letters
    status: Mapped[str] = mapped_column(String(20), default="pending")
    fingerprint: Mapped[str] = mapped_column(String(64))
    # What is approved, as the approver saw it: the letters and where each goes.
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    requested_by: Mapped[str] = mapped_column(String(120))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    # Before ADR-0043: what sending did, per recipient. Copied to `letter_delivery`, no longer
    # written; kept until a later migration drops it.
    deliveries: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    created_at: Mapped[datetime] = created_at()


# A delivery that has, or may have, reached the mail server: at most one per letter (ADR-0043 D1).
LIVE_DELIVERY = ("sending", "sent", "uncertain")


class LetterDelivery(Base):
    """One attempt to send one approved letter (ADR-0043). Its id is the operation id and the
    Message-ID of the mail.

    Status: `sending` (written before the mail server is contacted), `sent`, `failed` (refused;
    nothing went out), `uncertain` (it may have gone out), `not_sent` (an administrator confirmed
    it did not arrive). The database allows one live row per approval and recipient, so the same
    letter cannot be sent twice whatever the code above it does.
    """

    __tablename__ = "letter_delivery"
    __table_args__ = (
        Index(
            "uq_letter_delivery_one_live",
            "approval_id",
            "recipient",
            unique=True,
            postgresql_where=text("status IN ('sending', 'sent', 'uncertain')"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    approval_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("approval_request.id", ondelete="CASCADE"), index=True
    )
    recipient: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320))
    title: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class WorkflowCaseEvent(Base):
    """Append-only history of a case: created, input saved, computed (with what it produced),
    file attached or detached. What was computed from which input is never overwritten here."""

    __tablename__ = "workflow_case_event"

    id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workflow_case.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = created_at()


class User(Base):
    __tablename__ = "app_user"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"))
    email: Mapped[str] = mapped_column(String(320))
    created_at: Mapped[datetime] = created_at()


class Template(Base):
    """Immutable per (name, version). `contract` and `parameters` are the JSONB bodies the Studio
    authors (Stage 3) and the compiler reads (Stage 1)."""

    __tablename__ = "template"
    __table_args__ = (UniqueConstraint("name", "version", name="uq_template_name_version"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    agent_class: Mapped[str] = mapped_column(String(40), default="conversational")
    agent_surface: Mapped[str | None] = mapped_column(String(80), nullable=True)
    risk: Mapped[str] = mapped_column(String(20), default="medium")
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | published
    contract: Mapped[dict[str, Any]] = mapped_column(JSONB)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = created_at()


class Connection(Base):
    """A configured StateProvider, tenant-scoped. `tokens_enc` holds Vault-encrypted OAuth tokens
    (Stage 5); for the Stage-1/2 simulated provider it stays null."""

    __tablename__ = "connection"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"))
    type: Mapped[str] = mapped_column(String(40))  # e.g. "calendar"
    adapter: Mapped[str] = mapped_column(String(40))  # e.g. "google" | "memory"
    tokens_enc: Mapped[str | None] = mapped_column(String, nullable=True)
    scopes: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    expiry: Mapped[datetime | None] = mapped_column(nullable=True)
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    # Set when the practice removes the connection: its login is wiped and it disappears from the
    # Studio, but the row stays, because old agent versions and runs still name it.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = created_at()


class AgentInstance(Base):
    """A template pinned at a version + filled parameters + bound connections + status. Deploying
    produces one of these (Stage 4); a Run references it."""

    __tablename__ = "agent_instance"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"))
    template_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("template.id"))
    template_version: Mapped[int] = mapped_column(Integer)
    param_values: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | deployed | paused
    phone_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = created_at()

    agent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("studio_agent.id"), nullable=True, index=True)
    revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    runtime_config: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    snapshot_kind: Mapped[str | None] = mapped_column(String(20), nullable=True)

    connections: Mapped[list["InstanceConnection"]] = relationship(
        back_populates="instance", cascade="all, delete-orphan"
    )


class InstanceConnection(Base):
    """Binds an instance's required_connections to concrete Connections (by role, e.g. 'calendar')."""

    __tablename__ = "instance_connection"

    instance_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("agent_instance.id"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(40), primary_key=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("connection.id"))

    instance: Mapped[AgentInstance] = relationship(back_populates="connections")


class Run(Base):
    """One execution of a template (optionally via a deployed instance). Records the template
    version it ran under (ADR-0002 #15)."""

    __tablename__ = "run"

    id: Mapped[uuid.UUID] = uuid_pk()
    instance_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("agent_instance.id"), nullable=True
    )
    # Who the run belongs to, whether or not it went through a deployed instance. A run with no
    # owner is unattributable, so it is readable by nobody rather than by everybody.
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenant.id"), nullable=True, index=True
    )
    template_name: Mapped[str] = mapped_column(String(200))
    template_version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20))  # ok | blocked | rejected
    # An external action may have happened before a crash. Never infer a completed run from it.
    lifecycle: Mapped[str] = mapped_column(String(20), default="completed", server_default="completed")
    trace_ref: Mapped[str | None] = mapped_column(String, nullable=True)
    started_at: Mapped[datetime] = created_at()

    events: Mapped[list["EpisodeEvent"]] = relationship(
        back_populates="run", cascade="all, delete-orphan", order_by="EpisodeEvent.seq"
    )


class EpisodeEvent(Base):
    """Append-only, run_id-keyed, ordered. The shared episode log written by the engine (and, in
    Stage 6, the conversational surface). `seq` is the authoritative ordering key (ADR-0002 #8)."""

    __tablename__ = "episode_event"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("run.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    writer: Mapped[str] = mapped_column(String(20))  # engine | surface
    kind: Mapped[str] = mapped_column(String(20))  # step | phase
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)

    run: Mapped[Run] = relationship(back_populates="events")


class Approval(Base):
    """A human-in-the-loop decision point (handoff escalation or version upgrade). Stage 8 fills
    in the resolve flow; the table exists from Stage 2."""

    __tablename__ = "approval"

    id: Mapped[uuid.UUID] = uuid_pk()
    run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("run.id"), nullable=True)
    kind: Mapped[str] = mapped_column(String(40))  # booking_urgent | version_upgrade | ...
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|approved|denied
    note: Mapped[str | None] = mapped_column(String, nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(320), nullable=True)
    requested_at: Mapped[datetime] = created_at()
    decided_at: Mapped[datetime | None] = mapped_column(nullable=True)


class DoctolibLogin(Base):
    """A doctolib sign-in, whose browser the schedule worker runs (app/connections/
    doctolib_login_jobs.py). The API queues it and serves its polls; the emailed code reaches the
    browser through this row. Everything secret is Fernet-sealed with the connection key and wiped
    once the sign-in has its outcome, or after 20 minutes at the latest."""

    __tablename__ = "doctolib_login"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    # queued | starting | awaiting_code | finishing | done | failed
    username: Mapped[str] = mapped_column(String(320))
    agenda_ids: Mapped[str] = mapped_column(String, default="")
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)  # label, calendar mapping
    refresh_connection_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    secrets_enc: Mapped[str | None] = mapped_column(Text, nullable=True)  # password, PIN, trust
    code_enc: Mapped[str | None] = mapped_column(Text, nullable=True)  # the emailed code, once typed
    result_enc: Mapped[str | None] = mapped_column(Text, nullable=True)  # the session it captured
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    refused: Mapped[str | None] = mapped_column(String(20), nullable=True)  # password | pin
    connection_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(120), nullable=True)  # its worker
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ImportJob(Base):
    """A background calendar-import run (ADR-0004 D4). Created when POST /import is accepted, then
    a background worker updates it incrementally so the UI can poll progress. Durable so the report
    survives the request lifetime — the client can disconnect and reconnect to a long migration
    (imagine 500 appointments) without losing it.

    The per-appointment refs live in JSONB lists; progress is len(created)+len(skipped)+len(failed)
    out of `total`. `error` is set only if the whole job crashes (a single appointment failing is
    recorded in `failed`, not here)."""

    __tablename__ = "import_job"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    instance_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_instance.id"), index=True)
    task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("task.id"), nullable=True, index=True
    )
    # LIFECYCLE, not governance outcome — `Run.status` (ok|blocked|rejected) answers the other
    # question and the two must not be collapsed. A job is `queued` until the schedule worker
    # takes it (never the API process, so a deploy of the API cannot cut one off). A worker that
    # stops or dies hands it back to `queued`; after the last attempt it becomes `interrupted`, so
    # one orphan cannot wedge the concurrency guard forever (0010 D5).
    status: Mapped[str] = mapped_column(String(20), default="queued")
    # queued | running | completed | failed | interrupted
    # Who started it: the Studio button or the backend clock (ADR-0010 D6). Without this, "did the
    # schedule actually fire?" has no answer from the record.
    trigger: Mapped[str] = mapped_column(String(20), default="manual")  # manual | schedule
    total: Mapped[int] = mapped_column(Integer, default=0)  # eligible count (0 until known)
    created: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    skipped: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    failed: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    excluded: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    # Written only after every room refused, by bypassing the destination's own working-hours
    # check (ADR-0005 D7). Its own bucket so the override is visible — these are the ones an
    # operator has to resolve by hand.
    forced: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    # Copies in thevea the source has since moved or cancelled — append-only can't fix them, so
    # they are listed for the operator. And ref -> patient name for the failed and forced ones only.
    review: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    patients: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    # What the worker needs to run it again on another node: the days it covers ({"from","to"}),
    # how often it has been started, and which worker holds it now (its writes are fenced on it).
    window: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # The run this one queued after itself: a calendar import hands the same days to the doctolib
    # block mirror (ADR-0044 D7) — {instance_id, job_id, template_version}, so the Studio can show
    # it under the import that started it.
    followed_by: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    locked_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Task(Base):
    """Durable operational work. Lifecycle is separate from governed Run outcomes."""

    __tablename__ = "task"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    instance_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_instance.id"), index=True)
    task_type: Mapped[str] = mapped_column(String(80), index=True)
    trigger_type: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    context: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    events: Mapped[list["TaskEvent"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", order_by="TaskEvent.seq"
    )


class TaskEvent(Base):
    """Append-only task timeline used for audit, replay, and future eval assertions."""

    __tablename__ = "task_event"
    __table_args__ = (UniqueConstraint("task_id", "seq", name="uq_task_event_task_seq"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("task.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = created_at()

    task: Mapped[Task] = relationship(back_populates="events")


class Conversation(Base):
    """One human-facing session; governed actions remain separate Run records."""

    __tablename__ = "conversation"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    instance_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_instance.id"), index=True)
    channel: Mapped[str] = mapped_column(String(20))
    direction: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(30), default="initiated", index=True)
    external_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    metadata_: Mapped[dict[str, Any]] = mapped_column("metadata", JSONB, default=dict)
    started_at: Mapped[datetime] = created_at()
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    events: Mapped[list["ConversationEvent"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ConversationEvent.seq",
    )


class ConversationEvent(Base):
    """Ordered surface timeline; payloads may carry latency, turns, and governed run references."""

    __tablename__ = "conversation_event"
    __table_args__ = (
        UniqueConstraint("conversation_id", "seq", name="uq_conversation_event_conversation_seq"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversation.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = created_at()

    conversation: Mapped[Conversation] = relationship(back_populates="events")


class StudioAgent(Base):
    """Stable customer identity; draft edits never modify a published instance."""
    __tablename__ = "studio_agent"
    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    draft: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    generation: Mapped[int] = mapped_column(Integer, default=1)
    published_instance_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = created_at()


class VoiceChannel(Base):
    """One verified number has one owner, even while paused."""
    __tablename__ = "voice_channel"
    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studio_agent.id"), unique=True)
    instance_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_instance.id"))
    connection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("connection.id"))
    phone_number: Mapped[str] = mapped_column(String(40), unique=True)
    active: Mapped[bool] = mapped_column(default=False)


class CallerMemory(Base):
    """A returning caller's lookup key — never what is in their calendar (ADR-0011 D1).

    What is absent matters more than what is here. No appointment start, type or reference: those
    are calendar content, which ADR-0002 #11 forbids persisting, and reading them live every call
    is also the only way a remembered appointment can never be out of date. No date of birth,
    because that is the *check* — storing it beside the number would let whoever holds the phone
    skip it. No raw number, so this table is not a list of patients' phone numbers.
    """

    __tablename__ = "caller_memory"
    __table_args__ = (
        UniqueConstraint("tenant_id", "agent_id", "caller_hash", name="uq_caller_memory_scope"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    # Memory never crosses agents: two agents in one practice do not pool their callers.
    agent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("studio_agent.id"), index=True)
    caller_hash: Mapped[str] = mapped_column(String(64))
    patient_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    locale: Mapped[str | None] = mapped_column(String(5), nullable=True)
    # An OUTCOME_* constant from the previous call, never free text: free text drifts into PHI.
    last_outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # When a date-of-birth check last actually passed. The binding exists because of this.
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    call_count: Mapped[int] = mapped_column(Integer, default=0)
    last_seen_at: Mapped[datetime] = created_at()
    created_at: Mapped[datetime] = created_at()


class VoiceCallToken(Base):
    """A call that has been admitted but whose audio has not arrived yet.

    The webhook that admits a call and the socket that carries its audio are two requests, and
    behind a load balancer or across a redeploy they reach different processes. So the admission
    is a row, not a dict in one process. Only the token's hash is kept, and the socket deletes the
    row in the same statement that reads it, so a token works once across every replica.
    """

    __tablename__ = "voice_call_token"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    conversation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("conversation.id"), unique=True)
    language: Mapped[str] = mapped_column(String(5))
    rehearsal: Mapped[bool]
    caller_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    # The returning-caller paragraph the webhook composed (ADR-0011 D6). Lives only until the
    # socket opens, or the token expires.
    recall: Mapped[str | None] = mapped_column(Text, nullable=True)
    caller_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    agent_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    # A Studio test on a real calendar (ADR-0018): which mode, and which account it reads.
    calendar_mode: Mapped[str] = mapped_column(String(10), default="sandbox")
    connection_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("connection.id"), nullable=True
    )


class PhoneNumber(Base):
    """A number from the platform's Twilio pool that one practice has claimed.

    Owning a number and answering it are separate: a practice claims a number here, and an agent's
    `VoiceChannel` then answers it. The primary key is the number itself, so two practices racing
    for the same one cannot both win.
    """

    __tablename__ = "phone_number"

    number: Mapped[str] = mapped_column(String(20), primary_key=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    twilio_sid: Mapped[str] = mapped_column(String(64))
    claimed_at: Mapped[datetime] = created_at()


class KnowledgeDocument(Base):
    """A document a practice wrote for its agents: an FAQ, insurance rules, "what to bring".

    Owned by the workspace, not by an agent (ADR-0017): an agent chooses which documents it knows,
    and publishing copies their content into the snapshot. Editing a row here therefore never
    changes what a live agent says until the practice publishes again.
    """

    __tablename__ = "knowledge_document"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    # "text" (pasted) or "pdf" (uploaded, text extracted). The original file is not kept.
    source: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    # Before `created_at`, which shadows the helper of the same name once it is assigned.
    updated_at: Mapped[datetime] = created_at()
    created_at: Mapped[datetime] = created_at()


class WorkspaceService(Base):
    """A service the practice offers, as its agents may book it (ADR-0025).

    Owned by the workspace, like its documents: publishing copies the catalogue into the agent's
    snapshot, so editing a row never changes a live agent until the practice publishes again.

    A service is bookable by phone only when the practice switched it on AND linked it to its
    calendar system's own service id (`external_id`, e.g. a Thevea price-list position) — the
    specification's release gate. Anything else is offered as a callback, never booked.
    """

    __tablename__ = "workspace_service"
    __table_args__ = (UniqueConstraint("tenant_id", "key", name="uq_workspace_service_key"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    key: Mapped[str] = mapped_column(String(80))
    name: Mapped[str] = mapped_column(String(160))
    # The calendar system's own id for it (Thevea: price-list position). Empty: not linked.
    external_id: Mapped[str] = mapped_column(String(80), default="")
    # As verified by the practice. Recorded now; enforced on availability with #140.
    duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # How callers say it, per language: {"de": [...], "en": [...], "ru": [...]} (#131).
    aliases: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    bookable: Mapped[bool] = mapped_column(Boolean, default=True)
    # Offered when the caller cannot say what they need (e.g. an initial consultation).
    consultation: Mapped[bool] = mapped_column(Boolean, default=False)
    # Payment category keys it may be booked with (ADR-0027); empty means any.
    payment_categories: Mapped[list[str]] = mapped_column(JSONB, default=list)
    # The row of the workspace's website price list that is this service's price, by the name the
    # page gives it (ADR-0032). Empty: no price from the website.
    price_label: Mapped[str] = mapped_column(String(200), default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
    # Before `created_at`, which shadows the helper of the same name once it is assigned.
    updated_at: Mapped[datetime] = created_at()
    created_at: Mapped[datetime] = created_at()


class PriceList(Base):
    """A workspace's prices as its own website publishes them (ADR-0032, Mia spec #6).

    One page per workspace, read on a schedule. `rows` keeps every row ever read, each with when
    it was last seen on the page: a failed read changes nothing but `attempted_at` and `error`,
    and a row that disappears keeps its last price, so a cached price is never deleted. A call
    reads this at its start; nothing here is pinned into a published agent, because a price change
    on the website must not need a republish.
    """

    __tablename__ = "price_list"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenant.id", ondelete="CASCADE"), primary_key=True
    )
    url: Mapped[str] = mapped_column(String(500))
    # [{label, text, amount, kind, detail, seen_at}] — see app/prices/sync.py.
    rows: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    # The last read that found prices, the last read at all, and why the last read failed.
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")


class AgentSchedule(Base):
    """When one of a workspace's agents runs, and with what input (ADR-0040 D3). Operational, not
    versioned: enabling or pausing it needs no publish. It runs an explicit published version;
    publishing a newer one does not move it. Never deleted, only marked so, because its
    occurrences are the history of what it did.

    `rule` is one of the presets in `app.schedules.rules`; `next_run_at` is the dispatcher's
    index, NULL while it is paused. `revision` counts configuration changes, and every
    occurrence records the one it ran with."""

    __tablename__ = "agent_schedule"

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    # What it runs: the kind names the dispatch target (`app.schedules.targets`), the id is that
    # kind's agent (a WorkflowAgent for "workflow"), always of the same workspace.
    target_kind: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[uuid.UUID] = mapped_column(index=True)
    target_version_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    rule: Mapped[dict[str, Any]] = mapped_column(JSONB)
    timezone: Mapped[str] = mapped_column(String(60))
    input: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    created_by: Mapped[str] = mapped_column(String(120))
    updated_by: Mapped[str] = mapped_column(String(120))
    # The administrator it runs for: whoever last created, edited or resumed it. The worker checks
    # that this person is still an admin, so another admin resuming it takes it over.
    run_as: Mapped[str] = mapped_column(String(120))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Before `created_at`, which shadows the helper of the same name once it is assigned.
    updated_at: Mapped[datetime] = created_at()
    created_at: Mapped[datetime] = created_at()


class ScheduleOccurrence(Base):
    """One due time of a schedule, and what came of it (ADR-0040 D5): the history, and the queue
    the workers claim from. At most one per due time, by the schema.

    `status`: queued, claimed (a worker holds its lease), then succeeded (the run was started and
    finished; its own outcome is `outcome`), failed, skipped_busy (the agent was already
    running), skipped_missed (due while nothing ran; a later one ran instead), or cancelled
    (paused before it started). What it ran with is copied in, so a later edit of the schedule
    cannot change what it says it did."""

    __tablename__ = "schedule_occurrence"
    __table_args__ = (
        UniqueConstraint("schedule_id", "scheduled_for", name="uq_schedule_occurrence_due"),
        Index("ix_schedule_occurrence_status", "status", "scheduled_for"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    schedule_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_schedule.id"), index=True)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    origin: Mapped[str] = mapped_column(String(20), default="schedule")  # schedule | run_now
    schedule_revision: Mapped[int] = mapped_column(Integer)
    target_kind: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[uuid.UUID] = mapped_column()
    target_version_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    input: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    locked_by: Mapped[str | None] = mapped_column(String(80), nullable=True)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # What it started ("case:<id>") and how that run came out (the case's status).
    run_ref: Mapped[str | None] = mapped_column(String(80), nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(20), nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = created_at()
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ScheduleWorker(Base):
    """A running schedule worker, as its last tick saw it (ADR-0040 D9, operations). The Studio
    reads it to say whether schedules can run at all: a schedule saved while no worker runs is
    kept, and nothing fires it."""

    __tablename__ = "schedule_worker"

    node: Mapped[str] = mapped_column(String(80), primary_key=True)
    started_at: Mapped[datetime] = created_at()
    last_tick_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DoctolibBlock(Base):
    """A block ("Abwesenheit") the doctolib block mirror created in a doctolib agenda (ADR-0044).

    doctolib has no endpoint that lists blocks, so this ledger is how the mirror knows which ones
    are its own: it reads each back by id, and it deletes only blocks recorded here — never one the
    practice set by hand. Times only; no patient, no reason. `removed_at` marks a block the mirror
    deleted or found deleted; the row stays as the record of what it did."""

    __tablename__ = "doctolib_block"
    __table_args__ = (
        UniqueConstraint("connection_id", "event_id", name="uq_doctolib_block_event"),
        # What a run reads: one connection's live blocks on one day.
        Index(
            "ix_doctolib_block_live_day", "connection_id", "day",
            postgresql_where=text("removed_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenant.id"), index=True)
    connection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("connection.id"))
    event_id: Mapped[str] = mapped_column(String(40))
    agenda_id: Mapped[str] = mapped_column(String(40))
    day: Mapped[str] = mapped_column(String(10))  # the practice's day, YYYY-MM-DD
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created_at()
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
