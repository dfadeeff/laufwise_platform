"use client";

// The configuration cockpit (Stage 4, ADR-0002 #3/#9): select a published template,
// fill the form auto-rendered from its `parameters` schema, bind connections
// (simulated in v1), deploy a governed AgentInstance — then test-run it and watch
// the enforced loop rule on the case.

import Link from "next/link";
import { type ReactNode, use, useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ParameterField } from "@/components/studio/ParameterField";
import { StudioHeader } from "@/components/studio/StudioHeader";
import { StudioTrail } from "@/components/studio/WorkspaceShell";
import {
  Field,
  Notice,
  RiskBadge,
  SectionTitle,
  StatusChip,
  ViolationsPanel,
  inputCls,
} from "@/components/studio/ui";
import { ApiError, api } from "@/lib/api";
import { SchedulesSection } from "@/features/schedules/SchedulesSection";
import { DoctolibSignIn } from "@/features/connections/DoctolibSignIn";
import type {
  ConnectionPreview,
  ConnectionSummary,
  DoctolibLoginStatus,
  ImportJob,
  InstanceSummary,
  RunResult,
  StepDef,
  StepResult,
  TemplateDetail,
} from "@/types";

// Queued until the platform's worker takes it, then running: either way it is not done yet.
const inFlight = (status?: string) => status === "queued" || status === "running";

// The runbooks a workspace schedule can run (app/sync/jobs.SCHEDULABLE_TEMPLATES).
const SCHEDULED_RUNBOOKS = new Set(["calendar_import", "availability_mirror", "doctolib_block_mirror"]);

/** `YYYY-MM-DD`, `offset` days from today, in the operator's own timezone — the practice means the
 *  date on its wall, and `toISOString()` would hand back UTC's, which is the previous day all
 *  evening in Berlin. `sv-SE` formats exactly as the contract wants. */
const _day = (offset: number): string => {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return d.toLocaleDateString("sv-SE");
};

export default function ConfigurePage({
  params,
}: {
  params: Promise<{ template: string }>;
}) {
  const { template: templateName } = use(params);
  const name = decodeURIComponent(templateName);

  const [template, setTemplate] = useState<TemplateDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [violations, setViolations] = useState<string[]>([]);
  const [deploying, setDeploying] = useState(false);
  const [instance, setInstance] = useState<InstanceSummary | null>(null);
  // The tenant's connected accounts, so a bound role can name the system it is actually bound to
  // and when it was connected — a session that expired is invisible otherwise.
  const [accounts, setAccounts] = useState<ConnectionSummary[]>([]);
  // role -> bound connection id (a connected system of record). Unbound roles fall back to the
  // simulated connection on deploy.
  const [connections, setConnections] = useState<Record<string, string>>({});
  // Only a conversational agent can answer a call, so only it gets a number.
  const [phoneNumber, setPhoneNumber] = useState("");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        // The latest version may be a draft (editing forks v+1); the cockpit only
        // configures published contracts, so walk down to the newest published one.
        const summaries = await api.listTemplates();
        const published = summaries
          .filter((t) => t.name === name && t.status === "published")
          .sort((a, b) => b.version - a.version)[0];
        if (!published) throw new Error(`no published version of '${name}'`);
        const detail = await api.getTemplate(name, published.version);
        if (cancelled) return;
        if (detail.agent_class === "conversational") { window.location.replace("/studio"); return; }
        setTemplate(detail);
        const defaults: Record<string, unknown> = {};
        for (const [key, spec] of Object.entries(detail.contract.parameters ?? {})) {
          if (spec.default !== null && spec.default !== undefined) defaults[key] = spec.default;
        }
        setValues(defaults);

        // Pick up an instance already deployed for this template, so a return visit lands on the
        // import panel instead of asking for a redeploy — and so its settings are not retyped.
        // Deliberately non-fatal: the page still configures a fresh deploy if this lookup fails.
        try {
          const [instances, connected] = await Promise.all([
            api.listInstances(),
            api.listConnections(),
          ]);
          if (cancelled) return;
          // A mail account (ADR-0024) is never a calendar source or destination.
          setAccounts(connected.filter((c) => c.type !== "email"));
          const existing = instances
            .filter((i) => i.template === name)
            .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))[0];
          if (!existing) return;
          // Carry over only what the template treats as CONFIGURATION — the parameters it gives a
          // default for. A parameter with no default is a per-run input (here: the import window),
          // and silently refilling the last deploy's date is how you import a window that closed
          // last week and read "0 eligible" as a bug. Only from a deployment of THIS version: a new
          // version's defaults are deliberate (availability_mirror v3 narrowed its rooms to MA 2
          // and MA 3), and carrying the old deployment's value over would silently undo them.
          const carried: Record<string, unknown> = {};
          const sameVersion = existing.template_version === detail.version;
          for (const [key, spec] of Object.entries(detail.contract.parameters ?? {})) {
            if (sameVersion && spec.default !== null && spec.default !== undefined && key in existing.param_values)
              carried[key] = existing.param_values[key];
          }
          setValues({ ...defaults, ...carried });
          setConnections(existing.connections);
          setPhoneNumber(existing.phone_number ?? "");
          // Adopted only if it matches the published version. An older one is left behind: its
          // contract is immutable, so the next run deploys the current one rather than quietly
          // continuing on a version nobody chose today.
          if (existing.template_version === detail.version) setInstance(existing);
        } catch {
          /* no instance list — fall through to the normal deploy flow */
        }
      } catch (e) {
        if (!cancelled) setLoadError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [name]);

  /** The settings on screen, put into effect — reusing the deployed configuration when it already
   *  matches, so repeating an import does not pile up identical deployments. Comparison is
   *  deliberately loose (string-compared values): being wrong costs one redundant deploy, while
   *  the opposite error runs the import against something the operator did not choose. */
  const ensureDeployed = useCallback(async (): Promise<InstanceSummary> => {
    if (!template) throw new Error("template not loaded");
    const same =
      instance &&
      instance.template_version === template.version &&
      JSON.stringify(instance.connections) === JSON.stringify(connections) &&
      Object.keys(template.contract.parameters ?? {}).every(
        (k) => String(instance.param_values[k] ?? "") === String(values[k] ?? ""),
      ) &&
      // The number has to be part of "is this already deployed?", or typing one into an
      // otherwise-unchanged instance silently skips the deploy and never reaches the backend —
      // the field shows it, the phone still rings nowhere.
      (instance.phone_number ?? "") === (phoneNumber.trim() || "");
    if (same && instance) return instance;
    const deployed = await api.deployInstance({
      template: template.name,
      version: template.version,
      param_values: values,
      connections,
      phone_number: phoneNumber.trim() || null,
    });
    setInstance(deployed);
    return deployed;
  }, [template, instance, values, connections, phoneNumber]);

  // The two accounts this import runs between — and, when they are the practice's website and
  // thevea, everything the availability mirror needs to run straight after it (ADR-0009 D5): the
  // same period and rooms, with the roles the other way round (thevea is read, the website written).
  const sourceAccount = accounts.find((c) => c.id === connections.source);
  const destinationAccount = accounts.find((c) => c.id === connections.destination);
  // What the run button reads from and writes to, in the template's own role names: the import's
  // are source → destination, the mirror's occupancy → site. Hard-wiring the import's names left
  // the mirror's button disabled for good.
  const [readRole, writeRole] = template?.contract.required_connections ?? [];
  const readAccount = accounts.find((c) => c.id === connections[readRole]);
  const writeAccount = accounts.find((c) => c.id === connections[writeRole]);
  const mirror =
    template?.name === "calendar_import" &&
    sourceAccount?.adapter === "healthyfeet" &&
    destinationAccount?.adapter === "thevea"
      ? { params: values, occupancyId: destinationAccount.id, siteId: sourceAccount.id }
      : null;

  const deploy = useCallback(async () => {
    if (!template) return;
    setDeploying(true);
    setViolations([]);
    try {
      const deployed = await api.deployInstance({
        template: template.name,
        version: template.version,
        param_values: values,
        connections,
        phone_number: phoneNumber.trim() || null,
      });
      setInstance(deployed);
    } catch (e) {
      if (e instanceof ApiError && e.violations.length) setViolations(e.violations);
      else setViolations([e instanceof Error ? e.message : String(e)]);
    } finally {
      setDeploying(false);
    }
  }, [template, values, connections, phoneNumber]);

  return (
    <div className="min-h-screen bg-background text-foreground">
      <StudioHeader active="studio" />
      <main className="mx-auto max-w-4xl px-5 py-8 sm:px-6">
        <StudioTrail
          crumbs={[
            { label: "Agents", href: "/studio" },
            { label: template?.name ?? "Workflow" },
          ]}
        />

        {loadError && (
          <div className="mt-6">
            <Notice tone="error">{loadError}</Notice>
          </div>
        )}
        {!template && !loadError && (
          <p className="mt-6 text-sm text-muted-foreground">Loading template…</p>
        )}

        {template && (
          <>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <h1 className="font-display text-2xl tracking-tight text-ink">
                {template.name}
              </h1>
              <span className="rounded-md border border-border bg-muted px-2 py-0.5 font-mono text-[11px] text-muted-foreground">
                v{template.version}
              </span>
              <StatusChip status={template.status} />
              <RiskBadge risk={template.risk} />
            </div>
            <p className="mt-1 text-sm text-muted-foreground">
              {template.agent_class}
              {template.agent_surface ? ` · ${template.agent_surface}` : ""} ·{" "}
              {template.step_count} steps
            </p>

            <EnforcedLoopStrip steps={template.contract.steps} />

            {/* The parameter form — auto-rendered from the template's schema (#9). */}
            <section className="mt-8 rounded-xl border border-border bg-surface p-5">
              <SectionTitle>Configure</SectionTitle>
              {/* A period is what the operator actually has in mind; two YYYY-MM-DD fields are how
                  the contract happens to express it. Offered only when this template really does
                  take a window, so the shortcut never lies about what it sets. */}
              {"window_from" in (template.contract.parameters ?? {}) &&
                "window_to" in (template.contract.parameters ?? {}) && (
                  <div className="mt-3 flex flex-wrap gap-2">
                    {(
                      [
                        ["Today", 0, 0],
                        ["Tomorrow", 1, 1],
                        ["Next 7 days", 0, 7],
                      ] as const
                    ).map(([label, from, to]) => (
                      <button
                        key={label}
                        type="button"
                        onClick={() =>
                          setValues((prev) => ({
                            ...prev,
                            window_from: _day(from),
                            window_to: _day(to),
                          }))
                        }
                        className="rounded-md border border-border px-2.5 py-1 font-mono text-[11px] text-muted-foreground hover:text-ink"
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                )}
              <div className="mt-4 space-y-4">
                {Object.keys(template.contract.parameters ?? {}).length === 0 && (
                  <p className="text-sm text-muted-foreground">
                    This template declares no parameters.
                  </p>
                )}
                {Object.entries(template.contract.parameters ?? {}).map(([key, spec]) => (
                  <ParameterField
                    key={key}
                    name={key}
                    spec={spec}
                    value={values[key]}
                    onChange={(v) => setValues((prev) => ({ ...prev, [key]: v }))}
                  />
                ))}
              </div>
            </section>

            {template.agent_class === "conversational" && (
              <section className="mt-6 rounded-xl border border-border bg-surface p-5">
                <SectionTitle>Phone number</SectionTitle>
                <p className="mt-2 text-sm text-muted-foreground">
                  Calls to this number reach this agent. Point your Twilio number&rsquo;s voice
                  webhook at <code className="font-mono text-xs">{api._baseUrl}/telephony/incoming</code>.
                </p>
                <Field label="Number (E.164)" className="mt-3 max-w-xs">
                  <input
                    value={phoneNumber}
                    onChange={(e) => setPhoneNumber(e.target.value)}
                    placeholder="+4915112345678"
                    className={inputCls}
                  />
                </Field>
              </section>
            )}

            <section className="mt-6 rounded-xl border border-border bg-surface p-5">
              <SectionTitle>Connections</SectionTitle>
              <div className="mt-3 space-y-2">
                {template.contract.required_connections.length === 0 && (
                  <p className="text-sm text-muted-foreground">
                    This template requires no connections.
                  </p>
                )}
                {template.contract.required_connections.map((role) => (
                  <ConnectionRow
                    key={role}
                    role={role}
                    boundId={connections[role]}
                    bound={accounts.find((c) => c.id === connections[role])}
                    options={accounts}
                    onBound={(id) => {
                      setConnections((prev) => ({ ...prev, [role]: id }));
                      // A just-created connection is not in the list this page loaded with, so the
                      // row would show a generic "connected" with no system and no date — exactly
                      // when knowing which system it is matters most.
                      api.listConnections().then((list) => setAccounts(list.filter((c) => c.type !== "email"))).catch(() => {});
                    }}
                    onUnbind={() =>
                      setConnections((prev) => {
                        const next = { ...prev };
                        delete next[role];
                        return next;
                      })
                    }
                  />
                ))}
              </div>
            </section>

            {violations.length > 0 && (
              <div className="mt-6">
                <ViolationsPanel title="deploy refused" violations={violations} />
              </div>
            )}

            {/* A workflow template needs no deploy step of its own: the run deploys what is on
                screen. "Instance" is the platform's word, not the operator's — what they chose is
                a source, a destination and a period, and that is all this page now asks for. */}
            {template.agent_class === "workflow" ? (
              <>
                <ImportPanel
                  ensureDeployed={ensureDeployed}
                  source={readAccount}
                  destination={writeAccount}
                  templateName={template.name}
                  templateVersion={template.version}
                  mirror={mirror}
                />
                {SCHEDULED_RUNBOOKS.has(template.name) && (
                  <SchedulesSection
                    kind="runbook"
                    targetId={instance?.instance_id ?? null}
                    ensureTarget={async () => (await ensureDeployed()).instance_id}
                    group={template.name}
                    intro="Run this on its own at set times, through the same governed steps as the button. A schedule runs the settings above as they are when you create it; to use changed settings, create a new schedule. Each run covers the days ahead you choose, counted from the day it runs."
                  />
                )}
              </>
            ) : (
              <>
                {/* Always offered, not just before the first deploy: an already-deployed agent
                    still needs its settings changed — a phone number above all — and a form with
                    no save button is a form that silently discards what you typed. */}
                <button
                  type="button"
                  onClick={deploy}
                  disabled={deploying}
                  className="mt-6 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
                >
                  {deploying
                    ? "Deploying…"
                    : instance
                      ? "Update instance"
                      : "Deploy instance"}
                </button>
                {instance && (
                  <>
                    <div className="mt-6">
                      <Notice tone="success">
                        Deployed instance{" "}
                        <span className="font-mono text-[13px]">{instance.instance_id}</span> —
                        pinned to {instance.template}@v{instance.template_version}
                        {instance.phone_number ? ` · ${instance.phone_number}` : " · no number"}.
                      </Notice>
                    </div>
                    <TestRunPanel template={template} instance={instance} />
                  </>
                )}
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}

/** Which systems may serve which role. The import reads a practice's existing admin system into
 *  thevea; the mirror reads thevea's occupancy back onto the booking website (ADR-0009) — the same
 *  two systems, the roles the other way round. Keyed by role so a template gets the right connect
 *  form from its own contract, instead of the page assuming the import's direction. */
const ROLE_ADAPTERS: Record<string, string[]> = {
  // In order of preference: the first is the default. The practice imports from doctolib today.
  source: ["doctolib", "healthyfeet"],
  destination: ["thevea"],
  occupancy: ["thevea"],
  site: ["healthyfeet"],
  // The doctolib block mirror (ADR-0044) sets Abwesenheiten in doctolib for what thevea has taken.
  blocks: ["doctolib"],
};

/** One required connection: connect a real thevea account (credentials encrypted server-side),
 *  or leave it to fall back to the simulated connection at deploy. */
function ConnectionRow({
  role,
  boundId,
  bound,
  options = [],
  onBound,
  onUnbind,
}: {
  role: string;
  boundId?: string;
  /** The account this role is bound to, when it is one of the tenant's known connections. */
  bound?: ConnectionSummary;
  /** Every account the tenant has connected — the ones eligible for this role are selectable. */
  options?: ConnectionSummary[];
  onBound: (id: string) => void;
  onUnbind: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [agendaIds, setAgendaIds] = useState("");
  const [pin, setPin] = useState("");
  const [code, setCode] = useState("");
  const [login, setLogin] = useState<DoctolibLoginStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<ConnectionPreview | null>(null);
  const [previewing, setPreviewing] = useState(false);

  // The destination is always thevea. The source can be the practice's existing admin system
  // (healthyfeet, username/password) or doctolib Pro. doctolib is a two-step server-side headless
  // login (username/password, then the emailed code on a new device); the others are one-shot
  // credential connections. All are encrypted server-side.
  const allowed = ROLE_ADAPTERS[role] ?? ["thevea"];
  // Only the import's source has a choice of system; every other role is served by exactly one.
  const picksSystem = allowed.length > 1;
  const [chosenAdapter, setChosenAdapter] = useState(allowed[0] ?? "thevea");
  const adapter = picksSystem ? chosenAdapter : allowed[0] ?? "thevea";
  const isDoctolib = adapter === "doctolib";
  // Preview reads a calendar the way the import would; it exists for the source role only.
  const canPreview = role === "source";
  const label =
    adapter === "thevea"
      ? "thevea"
      : isDoctolib
        ? "doctolib"
        : role === "site"
          ? "website admin"
          : "source admin";
  const awaitingCode = login?.status === "awaiting_code";
  // agenda ids are optional for doctolib — auto-discovered from the account after login.
  const ready = !!username && !!password;
  // Accounts eligible for THIS role — thevea is the destination, every other calendar a source —
  // reduced to the NEWEST per system. Listing every past connection made a dead one selectable
  // next to a live one, and picking the dead one is exactly how an import fails with "reconnect
  // doctolib" right after the operator reconnected. One row per system, so the choice is which
  // SYSTEM feeds this role, never which of several logins into it.
  const picks = Object.values(
    options
      .filter((c) => c.type === "calendar" && allowed.includes(c.adapter))
      .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))
      .reduce<Record<string, ConnectionSummary>>(
        (newest, c) => (newest[c.adapter] ? newest : { ...newest, [c.adapter]: c }),
        {},
      ),
  ).sort((a, b) => allowed.indexOf(a.adapter) - allowed.indexOf(b.adapter));

  const reset = () => {
    setOpen(false);
    setPassword("");
    setPin("");
    setCode("");
    setLogin(null);
  };

  // Poll a doctolib login job until it reaches one of `targets` (or times out).
  const pollLogin = async (jobId: string, targets: string[], maxMs = 150000) => {
    const start = Date.now();
    let st = await api.pollDoctolibLogin(jobId);
    while (!targets.includes(st.status) && Date.now() - start < maxMs) {
      await new Promise((r) => setTimeout(r, 2000));
      st = await api.pollDoctolibLogin(jobId);
    }
    return st;
  };

  const finish = (st: DoctolibLoginStatus) => {
    setLogin(st);
    if (st.status === "done" && st.connection_id) {
      onBound(st.connection_id);
      reset();
    } else if (st.status === "failed") {
      setError(st.error || "doctolib login failed");
    }
  };

  const connectDoctolib = async () => {
    setBusy(true);
    setError(null);
    try {
      const started = await api.startDoctolibLogin({
        username,
        password,
        agenda_ids: agendaIds.trim(),
        pin,
      });
      finish(await pollLogin(started.job_id, ["awaiting_code", "done", "failed"]));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const submitCode = async () => {
    if (!login) return;
    setBusy(true);
    setError(null);
    try {
      await api.submitDoctolibCode(login.job_id, code.trim());
      finish(await pollLogin(login.job_id, ["done", "failed"]));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const connect = async () => {
    if (isDoctolib) return connectDoctolib();
    setBusy(true);
    setError(null);
    try {
      const conn = await api.createConnection({
        type: "calendar",
        adapter,
        credentials: { username, password },
      });
      onBound(conn.id);
      reset();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const doPreview = async () => {
    if (!boundId) return;
    setPreviewing(true);
    setPreview(null);
    try {
      setPreview(await api.previewConnection(boundId));
    } catch (e) {
      setPreview({ ok: false, count: 0, raw: null, error: e instanceof Error ? e.message : String(e) });
    } finally {
      setPreviewing(false);
    }
  };

  return (
    <div className="rounded-md border border-border bg-background/60 px-3 py-2">
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5">
        <span className="font-mono text-sm text-ink">{role}</span>
        {boundId ? (
          <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
            {/* Name the system actually bound and the day it was connected. The label used to come
                from the adapter dropdown's default, so a role bound to doctolib could read
                "source admin", and nothing hinted at HOW OLD the stored session was — the one fact
                that explains an expired-session import failure. */}
            <span className="rounded-md border border-success/20 bg-success/10 px-2 py-0.5 font-mono text-[11px] text-success">
              {bound?.adapter ?? label} — connected
              {bound ? ` ${new Date(bound.created_at).toLocaleDateString()}` : ""}
            </span>
            <button
              type="button"
              onClick={() => setOpen((v) => !v)}
              className="font-mono text-[11px] text-primary hover:underline"
            >
              {open ? "cancel" : bound?.adapter === "doctolib" ? "other account →" : "reconnect →"}
            </button>
            {canPreview && (
              <button
                type="button"
                onClick={doPreview}
                disabled={previewing}
                className="font-mono text-[11px] text-primary hover:underline disabled:opacity-50"
              >
                {previewing ? "reading…" : "preview →"}
              </button>
            )}
            <button
              type="button"
              onClick={onUnbind}
              className="font-mono text-[11px] text-muted-foreground hover:text-danger"
            >
              disconnect
            </button>
          </span>
        ) : (
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            className="font-mono text-[11px] text-primary hover:underline"
          >
            {open ? "cancel" : `connect ${label} →`}
          </button>
        )}
      </div>

      {/* Pick among the accounts already connected, instead of re-entering credentials to switch.
          The practice syncs from BOTH its own site and doctolib, so which system feeds this role
          is a per-deploy choice — not something to re-authenticate every time. thevea is the
          destination; anything else can be a source. */}
      {picks.length > 1 && (
        <label className="mt-2 flex items-center gap-2 text-xs text-muted-foreground">
          <span className="font-mono uppercase tracking-widest">read from</span>
          <select
            className={`${inputCls} w-auto`}
            value={boundId ?? ""}
            onChange={(e) => (e.target.value ? onBound(e.target.value) : onUnbind())}
          >
            <option value="">— none —</option>
            {picks.map((c) => (
              <option key={c.id} value={c.id}>
                {c.adapter} · connected {new Date(c.created_at).toLocaleDateString()}
              </option>
            ))}
          </select>
        </label>
      )}

      {/* The usual fix for an expired doctolib session: one click with the stored login, on the
          SAME connection — no re-typing, nothing to re-bind. */}
      {bound?.adapter === "doctolib" && !open && (
        <div className="mt-3">
          <DoctolibSignIn connection={bound} />
        </div>
      )}

      {bound?.adapter === "doctolib" && bound.device_trusted === false && (
        <p className="mt-2 text-xs text-warning">
          This connection kept only part of Doctolib&apos;s browser data, so every expired session
          asks for a new e-mailed code. Reconnect once with the code — the server now keeps the
          whole Doctolib browser state.
        </p>
      )}
      {bound?.adapter === "doctolib" && bound.device_trusted === true && (
        <p className="mt-2 font-mono text-[11px] text-muted-foreground">
          The server keeps Doctolib&apos;s browser state — a re-login should not need a code.
        </p>
      )}

      {!boundId && !open && (
        <p className="mt-1 font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
          not connected
        </p>
      )}

      {/* Also open while BOUND: a stored session expires, and replacing it is the fix. Requiring
          "disconnect" first made the only recovery path look like a destructive act. Connecting
          binds the new account over the old one. */}
      {open && (
        <div className="mt-3 space-y-2">
          {picksSystem && (
            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              <span className="font-mono uppercase tracking-widest">source system</span>
              <select
                className={`${inputCls} w-auto`}
                value={chosenAdapter}
                onChange={(e) => setChosenAdapter(e.target.value)}
              >
                <option value="doctolib">doctolib Pro (login)</option>
                <option value="healthyfeet">healthyfeet (admin login)</option>
              </select>
            </label>
          )}
          {isDoctolib ? (
            <>
              <p className="text-xs text-muted-foreground">
                Enter the Doctolib Pro login. We sign in on the server (credentials encrypted at
                rest); on a new device Doctolib emails a 6-digit code you&apos;ll enter next.
                Read-only — never writes to Doctolib.
              </p>
              <input
                className={inputCls}
                placeholder="Doctolib Pro email"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="off"
                disabled={awaitingCode}
              />
              <input
                className={inputCls}
                type="password"
                placeholder="Doctolib Pro password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="off"
                disabled={awaitingCode}
              />
              <input
                className={inputCls}
                type="password"
                inputMode="numeric"
                maxLength={4}
                placeholder="Doctolib PIN (4 digits) — blank keeps the stored one"
                value={pin}
                onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
                autoComplete="off"
                disabled={awaitingCode}
              />
              <input
                className={inputCls}
                placeholder="agendas — leave blank to import all (or pin ids: 2570190,2557171)"
                value={agendaIds}
                onChange={(e) => setAgendaIds(e.target.value)}
                autoComplete="off"
                disabled={awaitingCode}
              />
              {awaitingCode && (
                <>
                  <p className="font-mono text-[11px] uppercase tracking-widest text-primary">
                    enter the 6-digit code Doctolib emailed you
                  </p>
                  <input
                    className={inputCls}
                    placeholder="6-digit code"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    inputMode="numeric"
                    autoComplete="off"
                  />
                </>
              )}
            </>
          ) : (
            <>
              <p className="text-xs text-muted-foreground">
                Enter the {label} login. Credentials are encrypted at rest and used only to act on
                this calendar.
              </p>
              <input
                className={inputCls}
                placeholder={`${label} username or email`}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="off"
              />
              <input
                className={inputCls}
                type="password"
                placeholder={`${label} password`}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="off"
              />
            </>
          )}
          {error && <Notice tone="error">{error}</Notice>}
          {awaitingCode ? (
            <button
              type="button"
              onClick={submitCode}
              disabled={busy || code.trim().length < 6}
              className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
            >
              {busy ? "Verifying…" : "Confirm code"}
            </button>
          ) : (
            <button
              type="button"
              onClick={connect}
              disabled={busy || !ready}
              className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
            >
              {busy ? (isDoctolib ? "Logging in…" : "Connecting…") : "Connect"}
            </button>
          )}
        </div>
      )}

      {preview && (
        <div className="mt-3 space-y-2">
          {preview.ok ? (
            <>
              <p className="font-mono text-[11px] uppercase tracking-widest text-success">
                read {preview.count} record(s) — the agent can access the calendar (read-only)
              </p>
              <pre className="max-h-64 overflow-auto rounded-md border border-border bg-background p-3 font-mono text-[11px] text-muted-foreground">
                {JSON.stringify(preview.raw, null, 2)}
              </pre>
            </>
          ) : (
            <Notice tone="error">{preview.error || "preview failed"}</Notice>
          )}
        </div>
      )}
    </div>
  );
}

/** Start a governed calendar import as a background job, then poll it for live progress. */
function ImportPanel({
  ensureDeployed,
  source,
  destination,
  templateName,
  templateVersion,
  mirror,
}: {
  /** Puts the settings above into effect and returns what the run is pinned to. Called by the
   *  import itself: a separate "redeploy" step was the single biggest source of wrong runs —
   *  the form said one system, the import used the previously deployed one, and nothing on
   *  screen tied the two together. */
  ensureDeployed: () => Promise<InstanceSummary>;
  source?: ConnectionSummary;
  destination?: ConnectionSummary;
  templateName: string;
  templateVersion: number;
  /** Present when the same two accounts can also run the reverse direction, so one press covers
   *  both: bookings into thevea, then thevea's occupancy back onto the website (ADR-0009 D5). */
  mirror?: { params: Record<string, unknown>; occupancyId: string; siteId: string } | null;
}) {
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [job, setJob] = useState<ImportJob | null>(null);
  // The second half of the press: its own governed template, its own job, its own report. Kept
  // separate because it is a separate process — a failed mirror must not read as a failed import.
  const [mirrorJob, setMirrorJob] = useState<ImportJob | null>(null);
  const [mirrorOn, setMirrorOn] = useState<InstanceSummary | null>(null);
  const [mirrorError, setMirrorError] = useState<string | null>(null);

  // The doctolib block mirror the server queued after this import (ADR-0044 D7): it runs whether
  // or not this page stays open, so the page only follows it.
  const [blocksJob, setBlocksJob] = useState<ImportJob | null>(null);
  const [blocksError, setBlocksError] = useState<string | null>(null);
  const follow = job?.followed_by ?? null;

  // The import job the mirror has already been started for, so re-rendering cannot start it twice.
  const chainedFor = useRef<string | null>(null);
  // What the run that is on screen was actually pinned to — recorded when it started, so the
  // result can never be read against settings that have been edited since.
  const [ranOn, setRanOn] = useState<InstanceSummary | null>(null);

  const running = inFlight(job?.status);
  const isMirror = templateName === "availability_mirror";
  // The doctolib block mirror (ADR-0044): also a sync, from thevea into doctolib's agendas.
  const isBlocks = templateName === "doctolib_block_mirror";

  const start = async () => {
    setStarting(true);
    setError(null);
    setJob(null);
    setMirrorJob(null);
    setMirrorError(null);
    setBlocksJob(null);
    setBlocksError(null);
    chainedFor.current = null;
    try {
      const pinned = await ensureDeployed();
      setRanOn(pinned);
      setJob(await api.startImport(pinned.instance_id));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setStarting(false);
    }
  };

  /** Publish thevea's occupancy for the same period onto the website. Runs after the import so a
   *  booking that just landed in thevea is already part of what the website is told. */
  const startMirror = useCallback(async () => {
    if (!mirror) return;
    try {
      const deployed = await api.deployInstance({
        template: "availability_mirror",
        param_values: {
          window_from: mirror.params.window_from,
          window_to: mirror.params.window_to,
          ...(mirror.params.rooms ? { rooms: mirror.params.rooms } : {}),
        },
        connections: { occupancy: mirror.occupancyId, site: mirror.siteId },
      });
      setMirrorOn(deployed);
      setMirrorJob(await api.startImport(deployed.instance_id));
    } catch (e) {
      setMirrorError(e instanceof Error ? e.message : String(e));
    }
  }, [mirror]);

  // One press, two governed processes: as soon as the import finishes, hand the same period to the
  // mirror. Leaving the page mid-import skips it — the scheduled run (next step) is what removes
  // that; a manual re-press is the workaround until then.
  useEffect(() => {
    if (!mirror || job?.status !== "completed" || chainedFor.current === job.job_id) return;
    chainedFor.current = job.job_id;
    void startMirror();
  }, [job?.job_id, job?.status, mirror, startMirror]);

  // Follow the block mirror the import queued until it finishes.
  useEffect(() => {
    if (!follow) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = async () => {
      try {
        const next = await api.getImportJob(follow.instance_id, follow.job_id);
        if (cancelled) return;
        setBlocksJob(next);
        if (inFlight(next.status)) timer = setTimeout(poll, 1500);
      } catch (e) {
        if (!cancelled) setBlocksError(e instanceof Error ? e.message : String(e));
      }
    };
    void poll();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [follow?.instance_id, follow?.job_id]);

  // The mirror's own progress poll — same shape as the import's, its own job id.
  useEffect(() => {
    if (!mirrorJob || !inFlight(mirrorJob.status) || !mirrorOn) return;
    let cancelled = false;
    const timer = setInterval(async () => {
      try {
        const next = await api.getImportJob(mirrorOn.instance_id, mirrorJob.job_id);
        if (!cancelled) setMirrorJob(next);
      } catch (e) {
        if (!cancelled) setMirrorError(e instanceof Error ? e.message : String(e));
      }
    }, 1500);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [mirrorJob?.job_id, mirrorJob?.status, mirrorOn?.instance_id]);

  // While the job is running, poll its progress every 1.5s. The effect re-subscribes only when the
  // job id or status changes, so a progress update (still running) keeps the same interval going;
  // reaching completed/failed tears it down.
  useEffect(() => {
    if (!job || !inFlight(job.status) || !ranOn) return;
    let cancelled = false;
    const timer = setInterval(async () => {
      try {
        const next = await api.getImportJob(ranOn.instance_id, job.job_id);
        if (!cancelled) setJob(next);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      }
    }, 1500);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [job?.job_id, job?.status, ranOn?.instance_id]);

  const pct = job && job.total > 0 ? Math.round((job.done / job.total) * 100) : 0;

  return (
    <section className="mt-6 rounded-xl border border-border bg-surface p-5">
      <SectionTitle>
        {isBlocks ? "Sync doctolib" : isMirror ? "Sync the website" : "Import appointments"}
      </SectionTitle>
      {isBlocks ? (
        <p className="mt-1 text-sm text-muted-foreground">
          Reads, day by day, which thevea rooms are taken and sets an Abwesenheit for those times in
          the paired doctolib agenda, leaving every doctolib booking open. It removes only the
          blocks it set itself, never one set by hand. With <strong>write = no</strong> it only
          reports what it would set and remove. Runs in the background — you can leave this page
          and come back.
        </p>
      ) : isMirror ? (
        <p className="mt-1 text-sm text-muted-foreground">
          Reads, day by day, which of the rooms above are taken in thevea and publishes that to the
          booking website, so it stops offering times that are already gone. Times and rooms only —
          no patient data leaves thevea. A day that already matches is skipped. Runs in the
          background — you can leave this page and come back.
        </p>
      ) : (
        <p className="mt-1 text-sm text-muted-foreground">
          Reads the source calendar and appends each appointment into thevea — every one verified
          against thevea&apos;s own read, idempotent, and <strong>append-only (never replaces)</strong>.
          Only <strong>confirmed, future</strong> appointments are imported; cancelled, rescheduled,
          still-new, and past bookings are excluded and listed below. Runs in the background — you can
          leave this page and come back.
        </p>
      )}
      {mirror && (
        <p className="mt-2 text-sm text-muted-foreground">
          Then the same press sends thevea&apos;s occupancy for those days <strong>back to the
          website</strong>, so times already taken in the practice stop being offered online. Times
          and rooms only — no patient data leaves thevea.
        </p>
      )}
      {mirror && (
        <p className="mt-2 text-sm text-muted-foreground">
          To keep the website in sync on its own, schedule the <strong>Availability mirror</strong>:
          open it under Agents and add a schedule (for example every 30 minutes).
        </p>
      )}
      {templateName === "calendar_import" && (
        <p className="mt-2 text-sm text-muted-foreground">
          When the import finishes, the deployed <strong>Doctolib block mirror</strong> runs over
          the same days, so what is taken in thevea is closed in doctolib too — from this button and
          from a schedule alike.
        </p>
      )}
      {/* What this button will do, in the terms the operator chose it in. No binding to reconcile:
          pressing it puts the settings above into effect first. */}
      <p className="mt-3 font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
        {source ? source.adapter : `no ${isMirror || isBlocks ? "practice calendar" : "source"} selected`} →{" "}
        {destination ? destination.adapter : `no ${isBlocks ? "doctolib" : isMirror ? "website" : "destination"} selected`}
      </p>
      <button
        type="button"
        onClick={start}
        disabled={starting || running || !source || !destination}
        className="mt-3 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
      >
        {starting ? "Starting…" : running ? (isMirror || isBlocks ? "Syncing…" : "Importing…") : isMirror || isBlocks ? "Run sync" : "Run import"}
      </button>
      {/* Stated after the fact, which is when it is useful: which contract version this run is
          held to. Before the run it is noise; afterwards it is the audit trail. */}
      {ranOn && (
        <p className="mt-2 font-mono text-[11px] text-muted-foreground">
          running under {templateName}@v{ranOn.template_version}
          {ranOn.template_version !== templateVersion ? " (a newer version exists)" : ""}
        </p>
      )}

      {error && (
        <div className="mt-4">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
      {job && (
        <div className="mt-4 space-y-3">
          {running && (
            <div>
              <div className="mb-1 flex justify-between text-xs text-muted-foreground">
                <span>{job.status === "queued" ? "Waiting for the platform to start it…" : "Importing…"}</span>
                <span>
                  {job.done}
                  {job.total > 0 ? ` / ${job.total}` : ""}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-primary transition-all duration-500"
                  style={{ width: job.total > 0 ? `${pct}%` : "15%" }}
                />
              </div>
            </div>
          )}
          <div className="flex flex-wrap gap-2 text-xs">
            <ReportPill label={`${job.total} eligible`} />
            <ReportPill label={`${job.created.length} created`} dot="bg-success" />
            {(job.forced?.length ?? 0) > 0 && (
              <ReportPill label={`${job.forced!.length} forced`} dot="bg-warning" />
            )}
            <ReportPill label={`${job.skipped.length} skipped`} dot="bg-warning" />
            {/* Of the skips, the ones the practice had already booked by hand: never folded
                silently into "skipped", because a wrong match there is a lost appointment. */}
            {(job.review ?? []).some((r) => r.kind === "already_booked") && (
              <ReportPill
                label={`${(job.review ?? []).filter((r) => r.kind === "already_booked").length} already booked by the practice`}
                dot="bg-warning"
              />
            )}
            <ReportPill label={`${job.failed.length} failed`} dot="bg-danger" />
            {job.excluded.length > 0 && (
              <ReportPill label={`${job.excluded.length} excluded`} dot="bg-muted-foreground" />
            )}
          </div>
          {(job.forced?.length ?? 0) > 0 && (
            <Notice tone="warning">
              {job.forced!.length} appointment(s) were written even though every room refused them
              — they fall outside the practice&apos;s working hours. They are in the calendar,
              marked <span className="font-mono">ausserhalb Arbeitszeit</span>, and need you to
              decide what to do with them.
            </Notice>
          )}
          {job.status === "failed" && (
            <Notice tone="error">import failed{job.error ? `: ${job.error}` : ""}</Notice>
          )}
          <ImportReview job={job} />
          {job.excluded.length > 0 && (
            <details className="text-[13px]">
              <summary className="cursor-pointer text-muted-foreground">
                {isBlocks
                  ? `${job.excluded.length} day(s) would change — preview (write = no), nothing written`
                  : `${job.excluded.length} excluded (not confirmed / in the past)`}
              </summary>
              <ul className="mt-1 space-y-1">
                {job.excluded.map((x) => (
                  <ReviewRow key={x.ref} job={job} refId={x.ref} tone="text-muted-foreground">
                    {x.reason}
                  </ReviewRow>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}

      {(blocksJob || blocksError) && <BlocksReport job={blocksJob} error={blocksError} version={follow?.template_version} />}

      {mirror && (mirrorJob || mirrorError) && (
        <div className="mt-5 border-t border-border pt-4">
          <p className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
            thevea → website · availability
          </p>
          {mirrorError && (
            <div className="mt-3">
              <Notice tone="error">{mirrorError}</Notice>
            </div>
          )}
          {mirrorJob && (
            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              <ReportPill label={`${mirrorJob.total} days`} />
              <ReportPill label={`${mirrorJob.created.length} updated`} dot="bg-success" />
              <ReportPill
                label={`${mirrorJob.skipped.length} already in sync`}
                dot="bg-warning"
              />
              <ReportPill label={`${mirrorJob.failed.length} failed`} dot="bg-danger" />
              {inFlight(mirrorJob.status) && (
                <ReportPill label={mirrorJob.status === "queued" ? "waiting to start…" : "publishing…"} />
              )}
            </div>
          )}
          {mirrorJob?.status === "failed" && (
            <div className="mt-3">
              <Notice tone="error">
                availability sync failed{mirrorJob.error ? `: ${mirrorJob.error}` : ""}
              </Notice>
            </div>
          )}
          {mirrorJob && mirrorJob.failed.length > 0 && (
            <ul className="mt-2 space-y-1">
              {mirrorJob.failed.map((f) => (
                <li key={f.ref} className="font-mono text-[13px] text-danger">
                  {f.ref}: {f.status}
                  {f.reason ? ` — ${f.reason}` : ""}
                </li>
              ))}
            </ul>
          )}
          {mirrorOn && (
            <p className="mt-2 font-mono text-[11px] text-muted-foreground">
              running under availability_mirror@v{mirrorOn.template_version}
            </p>
          )}
        </div>
      )}
    </section>
  );
}

/** The doctolib block mirror that ran after the import, over the same days (ADR-0044 D7). With
 *  write = no it writes nothing and lists, per day, the Abwesenheiten it would set (+) and remove (−);
 *  2570190 is Behandlungsraum 1, 2557171 Behandlungsraum 2. */
function BlocksReport({ job, error, version }: { job: ImportJob | null; error: string | null; version?: number }) {
  return (
    <div className="mt-5 border-t border-border pt-4">
      <p className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
        thevea → doctolib · Abwesenheiten
      </p>
      {error && (
        <div className="mt-3">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
      {job && (
        <div className="mt-3 flex flex-wrap gap-2 text-xs">
          <ReportPill label={`${job.created.length} days updated`} dot="bg-success" />
          <ReportPill label={`${job.skipped.length} already in sync`} dot="bg-warning" />
          {job.excluded.length > 0 && (
            <ReportPill label={`${job.excluded.length} would change (preview)`} dot="bg-muted-foreground" />
          )}
          <ReportPill label={`${job.failed.length} failed`} dot="bg-danger" />
          {inFlight(job.status) && (
            <ReportPill label={job.status === "queued" ? "waiting to start…" : "syncing…"} />
          )}
        </div>
      )}
      {job?.status === "failed" && (
        <div className="mt-3">
          <Notice tone="error">doctolib sync failed{job.error ? `: ${job.error}` : ""}</Notice>
        </div>
      )}
      {job && job.excluded.length > 0 && (
        <div className="mt-3">
          <Notice tone="warning">
            Preview only (write = no): nothing was written to doctolib. Set write = yes on the
            doctolib block mirror once these read right.
          </Notice>
          <ul className="mt-2 space-y-1">
            {job.excluded.map((x) => (
              <li key={x.ref} className="font-mono text-[13px] text-muted-foreground">
                {x.ref}: {x.reason}
              </li>
            ))}
          </ul>
        </div>
      )}
      {job && job.failed.length > 0 && (
        <ul className="mt-2 space-y-1">
          {job.failed.map((f) => (
            <li key={f.ref} className="font-mono text-[13px] text-danger">
              {f.ref}: {f.status}
              {f.reason ? ` — ${f.reason}` : ""}
            </li>
          ))}
        </ul>
      )}
      {version !== undefined && (
        <p className="mt-2 font-mono text-[11px] text-muted-foreground">
          running under doctolib_block_mirror@v{version}
        </p>
      )}
    </div>
  );
}

/** The import's problem buckets, by patient: what the operator still has to fix by hand. */
function ImportReview({ job }: { job: ImportJob }) {
  const review = job.review ?? [];
  const moved = review.filter((r) => r.kind === "moved");
  const cancelled = review.filter((r) => r.kind === "cancelled_in_source");
  const cancelledHere = review.filter((r) => r.kind === "cancelled_in_thevea");
  const booked = review.filter((r) => r.kind === "already_booked");
  const unchecked = review.filter((r) => r.kind === "unchecked");
  const forced = job.forced ?? [];
  if (
    !moved.length &&
    !cancelled.length &&
    !cancelledHere.length &&
    !booked.length &&
    !unchecked.length &&
    !job.failed.length &&
    !forced.length
  ) {
    return null;
  }
  return (
    <div className="space-y-3 rounded-lg border border-border bg-background/60 p-3 sm:p-4">
      <p className="font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
        Needs your attention
      </p>
      <ReviewGroup
        title="Time differs — moved in the source after it was imported"
        hint="thevea still has the old time. Move it there by hand."
        count={moved.length}
      >
        {moved.map((r) => (
          <ReviewRow key={r.ref} job={job} refId={r.ref} name={r.patient}>
            source {formatBerlin(r.source_start)} · thevea {formatBerlin(r.dest_start)}
          </ReviewRow>
        ))}
      </ReviewGroup>
      <ReviewGroup
        title="Cancelled in the source, still in thevea"
        hint="Cancel it in thevea by hand."
        count={cancelled.length}
      >
        {cancelled.map((r) => (
          <ReviewRow key={r.ref} job={job} refId={r.ref} name={r.patient}>
            thevea {formatBerlin(r.dest_start)} · source status {r.source_status}
          </ReviewRow>
        ))}
      </ReviewGroup>
      <ReviewGroup
        title="Cancelled in thevea, still booked in the source"
        hint="The practice cancelled this copy, but the patient is still booked in the source. Cancel it there too, or book it again in thevea."
        count={cancelledHere.length}
      >
        {cancelledHere.map((r) => (
          <ReviewRow key={r.ref} job={job} refId={r.ref} name={r.patient}>
            source {formatBerlin(r.source_start)} · thevea {formatBerlin(r.dest_start)} (cancelled)
          </ReviewRow>
        ))}
      </ReviewGroup>
      <ReviewGroup
        title="Already booked in thevea by the practice"
        hint="Not imported: the same patient is in thevea at this time under an entry of the practice's own. Check it is the same visit."
        count={booked.length}
      >
        {booked.map((r) => (
          <ReviewRow key={r.ref} job={job} refId={r.ref} name={r.patient}>
            thevea {formatBerlin(r.dest_start)} · {r.dest_patient}
          </ReviewRow>
        ))}
      </ReviewGroup>
      <ReviewGroup title="Import failed" hint="Not written to thevea." count={job.failed.length}>
        {job.failed.map((f) => (
          <ReviewRow key={f.ref} job={job} refId={f.ref} tone="text-danger">
            {f.status}
            {f.reason ? ` — ${f.reason}` : ""}
          </ReviewRow>
        ))}
      </ReviewGroup>
      <ReviewGroup
        title="Written outside working hours"
        hint="Every room refused; marked ausserhalb Arbeitszeit."
        count={forced.length}
      >
        {forced.map((ref) => (
          <ReviewRow key={ref} job={job} refId={ref} />
        ))}
      </ReviewGroup>
      <ReviewGroup
        title="Could not be checked"
        hint="thevea could not be read — check these by hand."
        count={unchecked.length}
      >
        {unchecked.map((r) => (
          <ReviewRow key={r.ref} job={job} refId={r.ref} name={r.patient}>
            {r.reason}
          </ReviewRow>
        ))}
      </ReviewGroup>
    </div>
  );
}

function ReviewGroup({
  title,
  hint,
  count,
  children,
}: {
  title: string;
  hint: string;
  count: number;
  children: ReactNode;
}) {
  if (count === 0) return null;
  return (
    <div>
      <p className="text-sm font-medium text-ink">
        {title} <span className="text-muted-foreground">({count})</span>
      </p>
      <p className="text-xs text-muted-foreground">{hint}</p>
      <ul className="mt-1.5 space-y-1.5">{children}</ul>
    </div>
  );
}

/** One appointment, named by its patient — a `DL-…` ref alone can't be found in either calendar. */
function ReviewRow({
  job,
  refId,
  name,
  tone = "text-ink",
  children,
}: {
  job: ImportJob;
  refId: string;
  name?: string | null;
  tone?: string;
  children?: ReactNode;
}) {
  const patient = name || job.patients?.[refId];
  return (
    <li className={`break-words text-[13px] ${tone}`}>
      {patient ? <span className="font-medium">{patient} — </span> : null}
      {children ? <span>{children}</span> : null}
      <span className="ml-1.5 font-mono text-[11px] text-muted-foreground">{refId}</span>
    </li>
  );
}

/** A UTC instant as the practice reads it on its wall: Berlin time, weekday and date. */
function formatBerlin(iso?: string): string {
  if (!iso) return "?";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("de-DE", {
    timeZone: "Europe/Berlin",
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function ReportPill({ label, dot }: { label: string; dot?: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-border bg-background/60 px-2.5 py-1 text-muted-foreground">
      {dot && <span className={`h-1.5 w-1.5 rounded-full ${dot}`} aria-hidden />}
      {label}
    </span>
  );
}

/** The contract at a glance: each enforced step as precondition -> tool -> postcondition. */
function EnforcedLoopStrip({ steps }: { steps: StepDef[] }) {
  const enforced = steps.filter((s) => s.kind === "enforced");
  if (enforced.length === 0) return null;
  return (
    <section className="mt-6 rounded-xl border border-border bg-surface p-5">
      <SectionTitle>The enforced loop</SectionTitle>
      <div className="mt-3 space-y-3">
        {enforced.map((step) => (
          <div key={step.id} className="rounded-md border border-border bg-background/60 p-3">
            <div className="font-mono text-sm text-ink">{step.id}</div>
            <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
              {(step.preconditions ?? []).map((c, i) => (
                <span
                  key={`pre-${i}`}
                  className="rounded-md border border-border bg-muted px-1.5 py-0.5 font-mono text-muted-foreground"
                >
                  pre: {c.expr}
                </span>
              ))}
              {(step.tools ?? []).map((t) => (
                <span
                  key={t}
                  className="rounded-md border border-primary/30 bg-primary/10 px-1.5 py-0.5 font-mono text-primary"
                >
                  tool: {t}
                </span>
              ))}
              {(step.postconditions ?? []).map((c, i) => (
                <span
                  key={`post-${i}`}
                  className="rounded-md border border-border bg-muted px-1.5 py-0.5 font-mono text-muted-foreground"
                >
                  post: {c.expr}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

/** Manually trigger a governed run of the deployed instance and render the verdicts. */
function TestRunPanel({
  template,
  instance,
}: {
  template: TemplateDetail;
  instance: InstanceSummary;
}) {
  const initialCase = useMemo(() => {
    // A plausible case fixture: one empty object per declared state binding.
    const fixture: Record<string, unknown> = {};
    for (const binding of Object.keys(template.contract.state ?? {})) fixture[binding] = {};
    return JSON.stringify(fixture, null, 2);
  }, [template]);

  const [caseText, setCaseText] = useState(initialCase);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RunResult | null>(null);

  const run = async () => {
    setRunning(true);
    setError(null);
    setResult(null);
    try {
      const parsed: unknown = JSON.parse(caseText);
      if (parsed === null || typeof parsed !== "object" || Array.isArray(parsed)) {
        throw new Error("the case must be a JSON object keyed by state binding");
      }
      setResult(await api.runInstance(instance.instance_id, parsed as Record<string, unknown>));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setRunning(false);
    }
  };

  return (
    <section className="mt-6 rounded-xl border border-border bg-surface p-5">
      <SectionTitle>Test run</SectionTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        Trigger a governed run against a case fixture — the engine rules on every enforced
        step and the run lands in{" "}
        <Link href="/studio/history?tab=runs" className="underline hover:text-ink">
          Runs
        </Link>
        .
      </p>
      <Field label="case (state per binding)" className="mt-4">
        <textarea
          value={caseText}
          onChange={(e) => setCaseText(e.target.value)}
          rows={8}
          spellCheck={false}
          className={`${inputCls} font-mono text-[13px]`}
        />
      </Field>
      <button
        type="button"
        onClick={run}
        disabled={running}
        className="mt-3 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
      >
        {running ? "Running…" : "Run"}
      </button>

      {error && (
        <div className="mt-4">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
      {result && (
        <div className="mt-4 space-y-2">
          <div className="font-mono text-xs text-muted-foreground">
            run {result.run_id.slice(0, 8)}
          </div>
          {result.steps.map((step) => (
            <StepVerdict key={step.step_id} step={step} />
          ))}
        </div>
      )}
    </section>
  );
}

const VERDICT_STYLE: Record<string, { chip: string; label: string }> = {
  ok: { chip: "border-success/20 bg-success/10 text-success", label: "OK" },
  blocked: { chip: "border-danger/20 bg-danger/10 text-danger", label: "BLOCKED" },
  rejected: { chip: "border-warning/20 bg-warning/10 text-warning", label: "REJECTED" },
  state_unavailable: {
    chip: "border-warning/20 bg-warning/10 text-warning",
    label: "STATE UNAVAILABLE",
  },
};

function StepVerdict({ step }: { step: StepResult }) {
  const style = VERDICT_STYLE[step.status] ?? VERDICT_STYLE.ok;
  return (
    <div className="rounded-md border border-border bg-background/60 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded-md border px-2 py-0.5 font-mono text-[11px] ${style.chip}`}>
          {style.label}
        </span>
        <span className="font-mono text-sm text-ink">{step.step_id}</span>
      </div>
      {step.reason && <p className="mt-2 text-sm text-foreground">{step.reason}</p>}
      {step.expr && (
        <p className="mt-1 font-mono text-[13px] text-muted-foreground">{step.expr}</p>
      )}
      {step.blocked_tool && (
        <p className="mt-1 font-mono text-[13px] text-danger">
          blocked tool: {step.blocked_tool}
        </p>
      )}
    </div>
  );
}