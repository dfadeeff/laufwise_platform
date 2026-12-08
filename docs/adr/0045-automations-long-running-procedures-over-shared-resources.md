# ADR-0045 — Automations: long-running procedures that talk by email and share a calendar of capacity

Status: proposed · 7 December 2026 · not built · builds on ADR-0039 (definitions, step kinds, the
builder), ADR-0040 (schedules), ADR-0024 and ADR-0043 (mail), ADR-0035 (approval), ADR-0037
(letters as PDF), ADR-0042 (a model's output is data the platform checks), ADR-0012 (integrations);
keeps ADR-0004 D7 (nothing booked is updated in place or deleted) unchanged

## Context

The platform has two use cases in production shape. A **conversational** agent answers the phone
and books into a practice calendar. A **workflow** agent takes one piece of work (a
Betriebskostenabrechnung), computes a checked result and writes letters. A third kind of customer
now asks for something neither does: a **bot that runs a business process** over weeks.

The first one installs fibre in apartment buildings (Glasfaser NE4). Its two requirement documents
are in `docs/use_cases/automation/` (kept out of the repository). In short, for every building
(an *Objekt*) the bot should:

1. take the building from the customer's Excel list on SharePoint: address, contact, number of
   apartments (WE), installation type;
2. email the owner or property manager a proposed date and a link to a calendar where they pick
   their own, up to eight weeks ahead;
3. answer ordinary questions itself and hand complicated or unclear conversations to the site
   supervision (Bauüberwachung);
4. with no answer, send a second and then a third request, then set a status and present the
   building for review;
5. never book beyond a crew's capacity for the day: two windows (09:00–14:00, 14:00–19:00), one
   building a day above twelve WE. The refinement document adds that WE alone must never decide:
   installation type (chimney shaft, riser through the apartments, stairwell duct), basement work,
   access, a two-day strategy for large buildings, and grouping buildings by area so crews don't
   cross the city;
6. for a riser through the apartments, confirm only once every apartment it passes is accessible;
7. ten days before the date, fill the customer's notice template (*Aushang*) with address, date and
   window, sorted by address, ready to print;
8. keep a daily overview of every booking, coloured by status, which the supervisors use to
   dispatch technicians;
9. work for "a standard NE4 scheduling logic, not a bot for Kassel": crews, hours, target WE per
   day, lead time, installation types, notice template and contacts are settings of a project.

**Why the platform cannot run this today.**

| Needed | What exists | Gap |
|---|---|---|
| One case per row of a list | a person opens a case; `app/sync/orchestrator.py` fans out over appointments, for one runbook | no generic "a list opens cases" trigger |
| Email out | `app/notifications/mail.py`, never twice (ADR-0043), approval (ADR-0035) | — |
| Email in, matched to its case | nothing | no inbound channel |
| Wait days for a reply, else remind | `wait` holds a run until a person enters a fact | no wait on an event or a timer |
| Buildings competing for crew days | cases are independent | no resource shared between cases |
| A model reading a reply | `assess` reads a case's documents once, before any function | not per message |
| A page where the owner picks a date | nothing public | no booking link |
| A notice from the customer's template | letters as PDF from our own layout (ADR-0037) | no filled template |
| A status the supervisors act on | `app/tasks/state.py` guards a fixed task lifecycle | statuses are not the definition's |

**The tempting wrong answer** is to write a "Glasfaser bot" in `app/` or to let a planning model
run the process. The first is what ADR-0039 removed: platform code and a deploy per customer. The
second puts the capacity rule inside a model, and a capacity rule a model can talk itself past is
not a rule. Section 5 and 6 above are exactly the kind of thing that must block.

**What kind of agent this is** (`agent-taxonomy`). The loop is driven by an authored procedure
(contact, wait, remind, confirm), its clock is days, and a model is used at two points: to read a
reply and to draft an answer. That is a **workflow** with model steps, run for a long time. It is
not the task tier (a model planning its steps), and this ADR does not build that tier.

## Success criterion

1. **The builder produces the NE4 scheduling definition from the two requirement documents**, and
   a person publishes it, with no change to platform code after the steps below are built. The
   same acceptance shape as ADR-0039's NK-03.
2. **No crew day is ever booked beyond its capacity, and no slot twice**, including when two owners
   pick the same slot at the same second. The database refuses it, not the planner.
3. **Nothing a model writes books, confirms or cancels.** A reply is read into structured data; a
   branch acts on that data; an email a model drafts contains no date the planner did not offer.
4. A second automation customer with a different process (other resource, other channel wording)
   needs a definition and settings, not a platform change, for every capability this ADR adds.

## Decision

### D1 — An automation is a workflow definition with a project and a case per item

| | Is | Example |
|---|---|---|
| **Definition** (ADR-0039 D2) | the procedure, functions, forms, statuses, wording, tests | NE4 scheduling |
| **Agent instance** | a deployed definition with its settings and connections | the Kassel project: 3 crews, 2 technicians each, 6–10 WE per crew-day, lead time 2–3 weeks, notice template, mailbox, supervisors |
| **Case** | one item the procedure runs over | one building |

The project is not a new entity: it is the instance's settings form (ADR-0030 `settings_type`,
now a definition form). Switching to five crews or another city is a settings change.

### D2 — A list source opens cases, idempotently

A **list source** is a connection that yields rows, and a trigger that opens one case per new row,
keyed on a field the definition names (`key: objekt_id`). A row seen before updates nothing on its
own: changed fields are shown on the case for a person to accept, because the case may already be
in conversation. A row that disappears does not cancel a case.

First sources: an uploaded Excel/CSV file (no credentials, works on day one), then a SharePoint
workbook through Microsoft Graph as a native connector (ADR-0012 L1). The list is read on a
schedule (ADR-0040) or on demand. The connector's quirks (Graph auth, sheet parsing) stay inside
it (§XII).

### D3 — Email in and out, bound to the case

**Out:** the existing transport (ADR-0024) and delivery record (ADR-0043), from a `send` step.
Each outgoing mail carries a Message-ID and a reply-to address that names the case
(`termine+<token>@…`), so a reply finds its case without reading its text.

**In:** an **inbound mailbox** is an entrypoint bound to an agent instance, the same shape as a
phone number (`VoiceChannel`) and a schedule (ADR-0040): an operational record, outside the
versioned definition, that can be paused. First transport: a mailbox the workspace connects
(Microsoft Graph or IMAP); the platform's own receiving domain later. Every inbound message is
stored on its case's timeline before anything reads it. A message that matches no case goes to a
review list, never to a guessed case.

### D4 — `wait` resumes on an event or a timer

`wait` gains `until`: a named event (`reply`, `booking`, a list-row change) **or** a duration, and
which step each goes on at. The NE4 procedure reads, in part:

```yaml
- {id: invite,    kind: send,  template: einladung}
- {id: wait-1,    kind: wait,  until: {event: [reply, booking], after: 4d}, on_timeout: remind-2}
- {id: remind-2,  kind: send,  template: erinnerung}
- {id: wait-2,    kind: wait,  until: {event: [reply, booking], after: 4d}, on_timeout: remind-3}
- {id: remind-3,  kind: send,  template: letzte_erinnerung}
- {id: wait-3,    kind: wait,  until: {event: [reply, booking], after: 5d}, on_timeout: no-answer}
- {id: no-answer, kind: status, set: keine_rueckmeldung, review: true}
```

A run persists at every wait and resumes after a restart; timers are rows the schedule worker
fires, not sleeping processes (`workflow-procedures`). Reminder counts and intervals are settings,
not code.

### D5 — A resource ledger: the first table block, and the one guarantee that must hold

Cases share **slots**: a crew, a day, a window. The **resource ledger** is a platform table whose
rows a definition declares (`resources: {slot: [crew, day, window]}`) and whose capacity comes
from the instance's settings.

- **Hold, then confirm.** Offering a slot to an owner writes a *hold* with an expiry. Picking it
  turns the hold into a *booking*. An expired hold frees the slot. A cancelled booking stays,
  with status `storniert`; nothing is deleted (ADR-0004 D7).
- **The database refuses overbooking.** One live hold or booking per slot is a unique constraint;
  a day's capacity is checked under a row lock on the crew-day. Two owners clicking the same slot
  get one booking and one "please choose another".
- **The postcondition re-reads the ledger.** A `book` step succeeds only if the ledger, read after
  the write, shows the booking under this case.

This is ADR-0039's "Tables as a block … comes with the first agent that needs it". It is not a
general-purpose table: it holds capacity and nothing else. A second kind of resource (a vehicle,
a room) is a second declaration, not new code.

### D6 — Planning is a function; area and distance come in as input

Which slots to offer is a **sandboxed function** (ADR-0039 D5) with its own check: input the
case's building, the open buildings, the ledger snapshot, the settings; output ranked slots with
the reason for each. The check verifies, independently, that no offered slot exceeds a crew-day's
capacity and that the rules of the installation type hold. The builder writes both; tests prove
them on scripted plans.

The function cannot reach the network, so anything geographic arrives as input. Version 1 groups
by postcode and district from the list. Travel times from a geocoding provider are a later
platform tool that runs before the function and passes a distance matrix in; it adds a data
processor and is decided when it is needed. The function stays a heuristic within the sandbox's
limits (about 4 s): at tens of crews it does not need a solver.

### D7 — A booking link, scoped to one case

Each invitation carries a link to a public page that shows the slots the planner offers this case,
and nothing else: no other building, no other slot. Picking one places a hold and raises the
`booking` event (D4); the procedure confirms it. The link expires with the case's invitation and
carries no login. It is a third entrypoint beside the phone number and the mailbox.

### D8 — Reading a reply is a model step whose output is data; answering is a checked draft

A **`read-message`** step (the per-message sibling of `assess`, ADR-0042) gives a model the
reply, the case's thread and the definition's knowledge, and returns the definition's reply form:

```
intent: accepts_slot | wants_other_date | question | declines | cancels | access_problem | unclear
slot: <one of the offered slots, or none>
question: <text>, answerable_from_knowledge: bool
```

A `branch` acts on `intent`. `unclear`, `declines`, `access_problem` and any question the
knowledge cannot answer go to the supervisors (`decide`). A slot the reply names that was not
offered is not a slot.

Where the definition lets the agent answer, a model **drafts** the reply and the platform checks
it like a letter (ADR-0034): every date and window in it must be one the planner offered or the
ledger holds for this case. Whether a draft goes out by itself is a guardrail on the panel
(ADR-0039 D4), per intent, **off by default**: every draft is approved by a person until the
reading has been measured on real replies (D11). This is the same order as the voice tier:
shadow first, then enforce.

### D9 — Statuses are the definition's, and the platform enforces the transitions

A definition declares its statuses, the allowed transitions and a colour for each (`offen`,
`kontaktiert`, `vorgeschlagen`, `bestaetigt`, `abgelehnt`, `alternativtermin`, `nicht_zugaenglich`,
`abgeschlossen`, `ungueltige_kontaktdaten`, `keine_rueckmeldung`). A `status` step proposes a
transition; the platform refuses an illegal one. This generalises `app/tasks/state.py` from one
fixed lifecycle to one per definition. A status is never set by a model's text.

### D10 — Two outputs: documents from the customer's template, and an overview

- **A `document` step** fills a template the workspace uploads (a PDF with form fields, first) from
  a checked result: address, date, window, contact. Run by a timer relative to the booking (ten
  days before, a setting), batched and sorted by address into one printable file. It extends
  ADR-0037; the rule that every value comes from the result stays.
- **An `export` step** writes the overview: one row per case with its status and colour, on a
  schedule, as a file in the workspace's store and, where connected, to SharePoint. It writes **a
  separate overview workbook**, never the customer's source list: the platform is the record, the
  sheet a view of it.

### D11 — Tests for an automation are scripted event sequences

A definition's tests (ADR-0039 D2) gain a second shape: a starting ledger and list, then a
sequence of events with the expected state after each.

```yaml
- name: zwei Erinnerungen, dann Absage für Dienstag
  events:
    - {after: 4d}                        # expect: erinnerung sent, status kontaktiert
    - {after: 4d}                        # expect: letzte_erinnerung sent
    - {reply: "Dienstag passt leider nicht, geht Donnerstag?"}
  expect: {intent: wants_other_date, status: vorgeschlagen, holds: 1, sent: [alternativen]}
```

Model steps are replayed from recorded answers in the publish gate, so a test is deterministic;
the reading itself is scored separately on a set of real, anonymised replies (`evals-and-proof`),
and that score is what the guardrail in D8 is switched on against.

### D12 — The builder composes these; it never writes a connector

The builder (ADR-0039 D6) learns the new step kinds and blocks. It writes the procedure, the
planning function and its check, the forms, the statuses, the email wording, the reply form and
the tests. It does not write a list source, a mailbox or a booking page: those are platform
capabilities or connections (ADR-0012). This is how the number of use cases grows without the
platform growing with it: each new use case pays only for the step kinds it lacks, and the builder
composes the rest.

## Not building

- **The task tier.** No model plans this process's steps.
- **Mieter-Terminierung** (booking single apartments with tenants, re-visits) as its own
  procedure. It is a child case of a building with the same blocks; it waits until the building
  procedure runs.
- **The two-day strategy for large buildings** as a platform feature. It is a planning rule in the
  function (two linked holds), written when the first such building comes.
- **Travel-time optimisation.** Postcode grouping first (D6).
- **Writing into the customer's own list**, colours included (D10).
- **SMS, phone or WhatsApp** to owners. Email only.

## Consequences

- Three new entrypoints share one shape: phone number, mailbox, booking link, beside schedules.
  Each is operational, paused without a release, outside the versioned definition.
- The engine gains durable waits on events and timers. The voice and calendar runbooks can use
  them too, as ADR-0039 already expected.
- The resource ledger is the second place after the appointment calendar where the platform
  guarantees no double booking. It does so by constraint, so the guarantee does not depend on the
  planner, the builder or the model being right.
- Inbound mail holds personal data of owners and tenants. The mailbox provider and, later, any
  geocoding provider need a data-processing agreement; retention follows the conversation
  recordings' rules.
- A workspace with a single person cannot let replies go out on approval (ADR-0035 D2); the
  auto-send guardrail of D8 is what such a workspace would switch on, per intent, once measured.

## Open questions (for the customer)

1. The two documents disagree. Version 1 plans by WE (6–12 per crew, two buildings a day); the
   refinement says WE must never decide alone. Lead time is "up to 8 weeks" in one and "2–3 weeks,
   4–8 when needed" in the other. The status lists differ (five colours vs. eight statuses).
   Which applies first?
2. Who in the customer's Microsoft 365 can register an application and consent to Graph access for
   the workbook and the mailbox? Until then: upload the list, a forwarding mailbox.
3. Does the source list carry installation type, basement effort and accessibility today, or does
   the bot have to ask for them?
4. Is the notice template a PDF with form fields, or a Word file?

## Implementation steps (when accepted)

Each step is one pull request, keeps NK-01 to NK-05 and the voice evals green, and is proven on
the NE4 definition written by hand in `tests/fixtures/definitions/` before the builder writes it.

1. **List source + cases per row** (D2): file upload, idempotent on the key. Proof: importing the
   same list twice opens no second case; a changed row is shown, not applied.
2. **`send` + `wait` on events and timers + `status`** (D3 out, D4, D9). Proof: the three-reminder
   path runs on simulated time and survives a restart between reminders.
3. **Resource ledger + planning function + `book`** (D5, D6). Proof: a concurrency test where two
   cases book the last slot at once and exactly one wins; capacity never exceeded across a
   generated month.
4. **Booking link** (D7). Proof: a link shows only its case's slots; an expired link books nothing.
5. **Inbound mailbox + `read-message` + checked drafts** (D3 in, D8). Proof: unmatched mail lands in
   review; a draft with a date not offered is refused; auto-send is off and cannot be turned on by
   the builder.
6. **`document` + `export`** (D10). Proof: notices for one day are one file, sorted by address,
   every value from a booking.
7. **Event-sequence tests in the publish gate** (D11).
8. **The builder learns the new blocks** (D12). Proof: success criterion 1, from the two documents.
9. **SharePoint connector** (D2, D10), once the customer's consent exists.
