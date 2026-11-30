"""The data a Betriebskostenabrechnung is computed from, and the settlement it produces.

`Case` is the target of extraction: whatever reads the documents (a person today, a model call
later) fills exactly these fields, and every amount carries the place it was read from. Nothing
downstream reads a document again, so a figure that is not in a `Case` cannot reach a tenant.

Money is held as `Decimal` with two places; the calculator works in whole cents.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

VACANCY = "Vermieter (Leerstand)"


@dataclass(frozen=True)
class Exclusion:
    """A part of a position's amount that belongs to another category, e.g. small repairs inside
    the caretaker's bill."""

    amount: Decimal
    category: str
    source: str


ALLOCATION_LABELS = {
    "flaeche": "Wohnfläche (m²)",
    "mea": "Miteigentumsanteile",
    "personen": "Personentage",
    "wohneinheiten": "Wohneinheiten",
}


@dataclass(frozen=True)
class Allocation:
    key: str
    total: Decimal  # total recoverable cost of the applicable building cost pool
    numerator: Decimal  # unit weight within that pool
    denominator: Decimal  # total weight of that same pool
    source: str  # fundstelle for the total and weights
    lease_source: str  # fundstelle for the applicable key


@dataclass(frozen=True)
class CO2Share:
    landlord_share: Decimal
    tenant_share: Decimal
    tenant_percent: Decimal
    intensity: Decimal  # kg CO₂ per square metre and year
    already_deducted: bool
    source: str


@dataclass(frozen=True)
class Position:
    id: str
    label: str  # as written in the source document
    amount: Decimal
    category: str | None  # catalogue key; None means nobody has classified it yet
    source: str
    # How the owners' association split this cost between units: "mea", "flaeche", "verbrauch"
    # or "direkt" (billed to this unit alone). None when the document does not say.
    weg_key: str | None = None
    excluded: tuple[Exclusion, ...] = ()
    allocation: Allocation | None = None
    co2: CO2Share | None = None
    review: str | None = None


@dataclass(frozen=True)
class Tenancy:
    """A tenancy as the documents state it, not the part of it inside the billing period: the
    calculator works that out. None: the documents do not say (a start before the period, or a
    tenancy that continues after it)."""

    tenant: str
    start: date | None
    end: date | None  # inclusive
    monthly_advance: Decimal
    advances_paid: Decimal | None = None  # None: not confirmed, the schedule is assumed paid


@dataclass(frozen=True)
class Reading:
    """The share of the year's heat consumption metered up to and including `end`, counted from
    the day after the previous reading."""

    end: date
    share: Decimal


@dataclass(frozen=True)
class Heating:
    position_id: str
    base_share: Decimal  # Grundkosten, e.g. 0.40; the rest is split by consumption
    readings: tuple[Reading, ...] = ()
    # The part of the consumption costs that is hot water, as the Messdienst states it for a
    # reading period that several parties share. Only then is it needed: heating is split by
    # degree days, hot water by time (§ 9b Abs. 2 HeizkostenV). None: not stated.
    hot_water_share: Decimal | None = None


@dataclass(frozen=True)
class Lease:
    key: str  # how the lease says non-heating costs are split, e.g. "flaeche"
    named_other_costs: tuple[str, ...] = ()  # § 2 Nr. 17 BetrKV items the lease names explicitly
    # What the case's assessment says the lease charges (ADR-0042): the cost types it assessed,
    # those of them the lease charges to the tenant, and the clause it read. None: no assessment,
    # and the lease charges every cost type of § 2 BetrKV plus the other costs it names.
    assessed: frozenset[str] | None = field(default=None, metadata={"form": False})
    covered: frozenset[str] = field(default=frozenset(), metadata={"form": False})
    clause: str = field(default="", metadata={"form": False})
    # "closed_list": only what it lists; "reference_to_betrkv": all of § 2 BetrKV, as the catalogue
    # classifies it, plus the other operating costs it names (ADR-0042).
    kind: str = field(default="", metadata={"form": False})


@dataclass(frozen=True)
class RentStep:
    """One change of the rent, as the documents give it: from when, the base rent (net, cold,
    without any surcharge), the surcharge under §§ 559-560 BGB in force from then, and why."""

    start: date
    rent: Decimal
    surcharge: Decimal = Decimal("0.00")
    basis: str = "558"  # "vertrag" (the lease), "558" (to the local rent), "559" (modernisation)


@dataclass(frozen=True)
class RentIncrease:
    """A rent increase under § 558 BGB the landlord wants, with the facts it rests on."""

    tenant: str
    area_sqm: Decimal
    local_rent_per_sqm: Decimal | None  # the Mietspiegel's figure for the flat; None: not in the documents
    delivered: date  # when the request reaches the tenant
    rents: tuple[RentStep, ...]
    # The cap the assessment found to apply, in percent (§ 558 Abs. 3 BGB: 20, or 15 where a
    # state regulation names the area), and the passage it rests on (ADR-0042).
    cap_percent: Decimal | None = field(default=None, metadata={"form": False})
    cap_basis: str = field(default="", metadata={"form": False})


@dataclass(frozen=True)
class LatePosition:
    """For one position of a settlement made after its deadline: whether the landlord is
    responsible for its being late (§ 556 Abs. 3 Satz 3 BGB), and from when he could first have
    billed it, if he is not (a retroactive notice, say)."""

    position_id: str
    responsible: bool
    could_bill_from: date | None = None
    obstacle: str | None = None  # what kept it from being billed in time: a fact, the law is applied in code


@dataclass(frozen=True)
class LateAssessment:
    """What the assessment says about a settlement made after its deadline (ADR-0042)."""

    positions: tuple[LatePosition, ...]
    damages_claim: bool = False  # a claim against a third party for what is lost: a person decides
    lesson: str = ""  # one rule that keeps it from happening again, in the model's words


@dataclass(frozen=True)
class WegAccounting:
    total: Decimal
    recoverable: Decimal  # labelled recoverable by the WEG
    owner_only: Decimal
    paid: Decimal
    balance: Decimal
    source: str
    recoverable_ids: tuple[str, ...]
    owner_only_ids: tuple[str, ...]


@dataclass(frozen=True)
class Case:
    unit: str
    period_start: date
    period_end: date
    positions: tuple[Position, ...]
    tenancies: tuple[Tenancy, ...]
    lease: Lease
    heating: Heating | None = None
    today: date | None = None  # the working day the task names: how long the deadline still runs
    rent_increase: RentIncrease | None = None
    late: LateAssessment | None = field(default=None, metadata={"form": False})
    # The period the association's statement says it covers, as it says it: one for another year
    # than the period settled is a question, never settled as if it were this one.
    statement_from: date | None = None
    statement_to: date | None = None
    weg: WegAccounting | None = None
    review_questions: tuple[str, ...] = ()


@dataclass(frozen=True)
class Policy:
    """Decisions a person takes once per workspace, not per settlement.

    `basis`: what to do when the association split a cost by a different key than the lease
    names. None asks every time; "unit_share" takes the association's figure for the unit as the
    unit's cost and says so in the settlement.
    """

    basis: str | None = None
    # The letters (ADR-0033): who signs them, and how long a tenant has to pay.
    sender: str = ""
    sender_address: str = ""  # one line on the letterhead, e.g. "Musterstraße 1, 90402 Nürnberg"
    payment_days: int = 30
    require_payment_and_allocation_evidence: bool = False


@dataclass(frozen=True)
class Line:
    position_id: str
    label: str
    amount: Decimal  # the position's amount as billed to the unit
    allocable: Decimal  # the part of it tenants can be charged for, whole year
    share: Decimal  # this party's part of `allocable`
    key: str  # how `share` was reached, in words
    # Billed after the deadline: the part of `share` still claimable; None when billed in time.
    claimable: Decimal | None = None
    allocation: Allocation | None = None
    co2: CO2Share | None = None
    source: str = ""


@dataclass(frozen=True)
class Statement:
    party: str
    start: date
    end: date
    lines: tuple[Line, ...]
    total: Decimal
    advances: Decimal
    # Positive: the tenant pays; negative: the tenant is refunded. None while a share of this
    # party's costs is open (`final` is False): no balance is stated that might still change.
    balance: Decimal | None
    final: bool = True
    # Billed after the deadline (§ 556 Abs. 3 Satz 3 BGB): what is lost of the claim, what the
    # claimable positions come to, and what is paid (positive) or refunded (negative) after all.
    lost: Decimal | None = None
    claimable: Decimal | None = None
    payable: Decimal | None = None


@dataclass(frozen=True)
class Finding:
    """One entry of the Prüfprotokoll: a position not, or only partly, passed on, or passed on by
    a special key."""

    position_id: str
    label: str
    treatment: str
    amount: Decimal  # the amount this finding is about
    reason: str
    citation: str


@dataclass(frozen=True)
class OpenItem:
    """A part of a position the norm splits by a method, where one fact for the method is
    missing: what it is, who must supply it and by when. The rest of the settlement stands."""

    position_id: str
    start: date
    end: date
    amount: Decimal  # not yet split between the parties of `start`–`end`
    what: str
    addressee: str
    due: date
    method: str  # the norm that splits it once the fact is in


@dataclass(frozen=True)
class Proposal:
    tenant: str
    current: Decimal
    basis_total: Decimal
    proposed: Decimal
    reasoning: str


@dataclass(frozen=True)
class RentIncreaseResult:
    """What § 558 BGB allows, every step of the way."""

    tenant: str
    delivered: date
    consent_by: date  # § 558b Abs. 2 BGB: the end of the second month after it reached the tenant
    effective: date  # § 558b Abs. 1 BGB: the start of the third month after it reached the tenant
    base_date: date  # three years before it takes effect
    base_rent: Decimal  # the base rent then, without surcharges
    cap_percent: Decimal
    cap_limit: Decimal  # base_rent raised by cap_percent
    local_rent: Decimal  # area × the Mietspiegel's figure
    current_rent: Decimal  # the base rent now, without surcharges
    surcharge: Decimal  # under §§ 559-560 BGB: left out of the cap, kept on top
    current_total: Decimal
    new_rent: Decimal  # the lower of cap_limit and local_rent
    new_total: Decimal  # new_rent + surcharge
    increase: Decimal  # new_rent − current_rent
    binding: str  # "Kappungsgrenze" or "ortsübliche Vergleichsmiete"
    unchanged_since: date  # the last change not under §§ 559-560 BGB
    months_unchanged: int  # at `effective`: at least 15 (§ 558 Abs. 1 BGB)
    formal: tuple[str, ...]
    reasoning: str


@dataclass(frozen=True)
class Claim:
    """A position still claimable after the deadline, and the last day to claim it."""

    position_id: str
    label: str
    amount: Decimal
    could_bill_from: date
    claim_by: date


@dataclass(frozen=True)
class Recommendation:
    priority: int  # 1 first
    due: date
    what: str


@dataclass(frozen=True)
class LateResult:
    """A settlement made after its deadline: what is lost, what can still be claimed and by when,
    what to do, and what a person decides."""

    deadline: date
    today: date
    claims: tuple[Claim, ...]
    recommendations: tuple[Recommendation, ...]
    lesson: str
    for_a_person: tuple[str, ...]


@dataclass(frozen=True)
class ReviewPosition:
    position_id: str
    label: str
    category: str | None
    source: str
    owner_amount: Decimal
    weg_key: str | None
    allocation: Allocation | None
    co2: CO2Share | None
    net_heating_cost: Decimal | None
    review: str | None


@dataclass(frozen=True)
class ReviewAdvance:
    tenant: str
    monthly: Decimal
    paid: Decimal | None


@dataclass(frozen=True)
class Review:
    weg: WegAccounting
    deadline: date
    positions: tuple[ReviewPosition, ...]
    advances: tuple[ReviewAdvance, ...]


@dataclass(frozen=True)
class Settlement:
    statements: tuple[Statement, ...]  # one per tenant, then the vacancy share if there is one
    protocol: tuple[Finding, ...]
    allocable_total: Decimal
    proposal: Proposal | None
    deadline: date  # § 556 Abs. 3 BGB: the tenants must have it by then
    assumptions: tuple[str, ...]
    questions: tuple[str, ...] = field(default=())  # anything here blocks the settlement
    open_items: tuple[OpenItem, ...] = field(default=())  # these do not
    deadline_days_left: int | None = None  # from the case's `today` to `deadline`
    rent_increase: RentIncreaseResult | None = None
    letter_strategy: str = ""  # whether the settlement and the rent increase go in one letter, and why
    late: LateResult | None = None
    weg: WegAccounting | None = None
    review: Review | None = None

    @property
    def ready(self) -> bool:
        return not self.questions


class CaseError(ValueError):
    """The input cannot be settled as it stands; `messages` say what to correct (red flags C1,
    C2, C5, C6). Raised by `parse_case`, before anything is computed."""

    def __init__(self, messages: list[str]) -> None:
        super().__init__("; ".join(messages))
        self.messages = messages


# Each conversion names the field it reads (`at`, e.g. "positions[3].co2.tenant_percent"), so a
# value the reader wrote in the wrong notation is reported where it stands (NK-05: "40 %" was
# reported as a bare decimal.ConversionSyntax, and nobody could tell which field held it).


def _money(value: Any, at: str) -> Decimal:
    """A euro amount as written: finite, at most two decimal places. A third place is refused
    rather than rounded, so 268.405 never silently becomes 268.40."""
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        amount = Decimal("NaN")
    if not amount.is_finite():
        raise CaseError([f"{at}: „{value}“ ist kein Betrag."])
    if amount != amount.quantize(Decimal("0.01")):
        raise CaseError([f"{at}: „{value}“ hat mehr als zwei Nachkommastellen."])
    return amount.quantize(Decimal("0.01"))


def _number(value: Any, at: str) -> Decimal:
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        number = Decimal("NaN")
    if not number.is_finite():
        raise CaseError([f"{at}: „{value}“ ist keine Zahl."])
    return number


def _day(value: Any, at: str) -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise CaseError([f"{at}: „{value}“ ist kein Datum (JJJJ-MM-TT)."]) from None


def _maybe_day(value: Any, at: str) -> date | None:
    return None if value in (None, "") else _day(value, at)


def parse_case(raw: dict[str, Any]) -> Case:
    """Build a `Case` from its plain-data form (YAML or JSON, as extraction will emit it), and
    refuse one the calculator could not settle honestly (`CaseError`)."""
    case = _build(raw)
    problems = _problems(case)
    if problems:
        raise CaseError(problems)
    return case


# HeizkostenV § 7 Abs. 1: at least 50 % of the heating cost is split by consumption, so the base
# part is at most half. A lower base part than 30 % is lawful by agreement (§ 10).
_MAX_BASE_SHARE = Decimal("0.5")


def _problems(case: Case) -> list[str]:
    problems: list[str] = []
    if case.period_start > case.period_end:
        problems.append("Der Abrechnungszeitraum endet vor seinem Beginn.")
    if len({p.id for p in case.positions}) != len(case.positions):
        problems.append("Jede Kostenposition braucht eine eindeutige Nummer.")
    co2_rows = [p for p in case.positions if p.co2 is not None]
    if len(co2_rows) > 1:
        problems.append("Die CO₂-Aufteilung nur einmal für die Einzelabrechnung erfassen.")
    for p in case.positions:
        if p.co2 is not None:
            co2 = p.co2
            if p.category != "heizung_warmwasser" or p.allocation is not None:
                problems.append(f"„{p.label}“: CO₂-Aufteilung gehört zur Heizkostenabrechnung der Wohnung.")
            total_co2 = co2.tenant_share + co2.landlord_share
            included = co2.tenant_share if co2.already_deducted else total_co2
            percentage_amount = total_co2 * co2.tenant_percent / 100
            if abs(co2.tenant_share - percentage_amount) > Decimal("0.01"):
                problems.append(f"„{p.label}“: CO₂-Mieteranteil und Prozentsatz stimmen nicht überein.")
            if p.excluded:
                problems.append(
                    f"„{p.label}“: CO₂-Abzug und weitere Abzüge getrennt anhand der Heizkostenbelege klären."
                )
            if (
                not isinstance(co2.source, str) or not co2.source.strip()
                or min(co2.landlord_share, co2.tenant_share, co2.intensity) < 0
                or not 0 <= co2.tenant_percent <= 100
                or included > p.amount
            ):
                problems.append(f"„{p.label}“: CO₂-Aufteilung, Heizkostenbetrag und Fundstelle prüfen.")
        a = p.allocation
        if a is not None:
            if a.key not in ALLOCATION_LABELS:
                problems.append(f"„{p.label}“: unbekannter Umlageschlüssel.")
            if not Decimal(0) <= a.numerator <= a.denominator or a.denominator <= 0:
                problems.append(f"„{p.label}“: die Umlagemenge muss zwischen 0 und der positiven Gesamtmenge liegen.")
            if a.total < 0 or not all(
                isinstance(source, str) and source.strip() for source in (a.source, a.lease_source)
            ):
                problems.append(f"„{p.label}“: Umlagekosten und Fundstellen für Maßstab und Schlüssel angeben.")
            if p.excluded:
                problems.append(
                    f"„{p.label}“: bei einer Neuberechnung die Abzüge auf Gebäudeebene klären "
                    "und den umlagefähigen Gesamtbetrag mit Fundstelle angeben."
                )
        if p.amount < 0:
            problems.append(f"„{p.label}“: der Betrag darf nicht negativ sein.")
        for e in p.excluded:
            if e.amount <= 0:
                problems.append(f"„{p.label}“: ein Abzug muss ein positiver Betrag sein.")
    if case.weg is not None:
        problems += _weg_problems(case.weg, case.positions)
    names = [t.tenant.strip() for t in case.tenancies]
    for name in sorted({n for n in names if names.count(n) > 1}):
        problems.append(
            f"„{name}“ steht mehrfach als Mieter; bitte jedes Mietverhältnis eindeutig benennen."
        )
    if VACANCY in names:
        problems.append(f"„{VACANCY}“ ist für den Leerstand reserviert.")
    for t in case.tenancies:
        if t.monthly_advance < 0 or (t.advances_paid is not None and t.advances_paid < 0):
            problems.append(f"{t.tenant}: Vorauszahlungen dürfen nicht negativ sein.")
        if t.start is not None and t.end is not None and t.start > t.end:
            problems.append(f"{t.tenant}: das Mietverhältnis endet vor seinem Beginn.")
    if case.heating is not None:
        h = case.heating
        if not Decimal(0) <= h.base_share <= _MAX_BASE_SHARE:
            problems.append(
                "Der Grundkostenanteil der Heizkosten muss zwischen 0 und 0,5 liegen "
                "(§ 7 Abs. 1 HeizkostenV: mindestens 50 % nach Verbrauch)."
            )
        previous = None
        for r in sorted(h.readings, key=lambda r: r.end):
            if not case.period_start <= r.end <= case.period_end:
                problems.append(f"Die Ablesung zum {r.end:%d.%m.%Y} liegt außerhalb des Zeitraums.")
            if previous is not None and r.end == previous:
                problems.append(f"Zwei Ablesungen zum {r.end:%d.%m.%Y}.")
            if not Decimal(0) < r.share <= 1:
                problems.append(f"Der Verbrauchsanteil zum {r.end:%d.%m.%Y} muss über 0 und höchstens 1 sein.")
            previous = r.end
        if h.hot_water_share is not None and not Decimal(0) <= h.hot_water_share <= 1:
            problems.append("Der Warmwasseranteil muss zwischen 0 und 1 liegen.")
    return problems


def _lease(raw: dict[str, Any]) -> Lease:
    """The lease, and what the case's assessment says it charges, when there is one."""
    named = tuple(raw["lease"].get("named_other_costs", ()))
    assessed = (raw.get("assessment") or {}).get("lease")
    if not assessed:
        return Lease(key=raw["lease"]["key"], named_other_costs=named)
    rows = assessed.get("categories") or []
    return Lease(
        key=raw["lease"]["key"],
        named_other_costs=named,
        assessed=frozenset(r["category"] for r in rows),
        covered=frozenset(r["category"] for r in rows if r.get("covered")),
        clause=str((assessed.get("basis") or {}).get("quote") or ""),
        kind=str(assessed.get("kind") or ""),
    )


def _base_rents(steps: list[RentStep]) -> tuple[RentStep, ...]:
    """A § 559 step adds a surcharge and leaves the base rent as it was: its rent is the step
    before's, whether the documents state it with the surcharge or without (read both ways from
    one document, NK-03). A stated rent that is neither cannot be settled as it stands."""
    out: list[RentStep] = []
    for step in steps:
        if step.basis == "559" and out:
            before = out[-1].rent
            if step.rent not in (before, before + step.surcharge):
                raise CaseError([
                    f"Die Miete ab {step.start:%d.%m.%Y} (§ 559 BGB) ist {step.rent:.2f} €: weder die bisherige "
                    f"Nettokaltmiete ({before:.2f} €) noch diese zuzüglich des Zuschlags ({before + step.surcharge:.2f} €)."
                ])
            step = RentStep(step.start, before, step.surcharge, step.basis)
        out.append(step)
    return tuple(out)


def _late(raw: dict[str, Any]) -> LateAssessment | None:
    assessed = (raw.get("assessment") or {}).get("late_billing")
    if not assessed:
        return None
    return LateAssessment(
        positions=tuple(
            LatePosition(
                p["position_id"], bool(p.get("responsible")),
                _maybe_day(p.get("could_bill_from"), f"assessment.late_billing.positions[{i}].could_bill_from"),
                p.get("obstacle") or None,
            )
            for i, p in enumerate(assessed.get("positions") or [])
        ),
        damages_claim=bool((assessed.get("damages_claim") or {}).get("possible")),
        lesson=str((assessed.get("lesson") or {}).get("text") or ""),
    )


def _rent_increase(raw: dict[str, Any]) -> RentIncrease | None:
    r = raw.get("rent_increase")
    if not r:
        return None
    assessed = (raw.get("assessment") or {}).get("rent_increase") or {}
    rents = _base_rents(
        [RentStep(_day(s["start"], f"rent_increase.rents[{i}].start"), _money(s["rent"], f"rent_increase.rents[{i}].rent"),
                  _money(s.get("surcharge") or "0", f"rent_increase.rents[{i}].surcharge"), s.get("basis") or "558")
         for i, s in sorted(enumerate(r["rents"]), key=lambda e: e[1]["start"])]
    )
    return RentIncrease(
        tenant=r["tenant"],
        area_sqm=_number(r["area_sqm"], "rent_increase.area_sqm"),
        local_rent_per_sqm=(
            _money(r["local_rent_per_sqm"], "rent_increase.local_rent_per_sqm")
            if r.get("local_rent_per_sqm") not in (None, "") else None
        ),
        delivered=_day(r["delivered"], "rent_increase.delivered"),
        rents=rents,
        cap_percent=(
            _number(assessed["cap_percent"], "assessment.rent_increase.cap_percent")
            if assessed.get("cap_percent") not in (None, "") else None
        ),
        cap_basis=str((assessed.get("basis") or {}).get("quote") or ""),
    )


def _allocation(raw: dict[str, Any] | None, at: str) -> Allocation | None:
    if raw is None:
        return None
    return Allocation(
        key=raw["key"],
        total=_money(raw["total"], f"{at}.total"),
        numerator=_number(raw["numerator"], f"{at}.numerator"),
        denominator=_number(raw["denominator"], f"{at}.denominator"),
        source=raw["source"],
        lease_source=raw["lease_source"],
    )


def _co2(raw: dict[str, Any] | None, at: str) -> CO2Share | None:
    if raw is None:
        return None
    already_deducted = raw.get("already_deducted")
    if not isinstance(already_deducted, bool):
        raise CaseError(["Bitte belegen, ob der CO₂-Vermieteranteil bereits abgezogen wurde."])
    landlord_share = _money(raw["landlord_share"], f"{at}.landlord_share")
    tenant_share = _money(raw["tenant_share"], f"{at}.tenant_share")
    percentage = _number(raw["tenant_percent"], f"{at}.tenant_percent")
    total = landlord_share + tenant_share
    cent = Decimal("0.01")
    # Accept the reader's fraction notation only when the separately documented shares identify it.
    if (
        0 < percentage <= 1
        and abs(tenant_share - total * percentage / 100) > cent
        and abs(tenant_share - total * percentage) <= cent
    ):
        percentage = (percentage * 100).quantize(cent)
    return CO2Share(
        landlord_share=landlord_share,
        tenant_share=tenant_share,
        tenant_percent=percentage,
        intensity=_number(raw["intensity"], f"{at}.intensity"),
        already_deducted=already_deducted,
        source=raw["source"],
    )


def _weg_problems(weg: WegAccounting, positions: tuple[Position, ...]) -> list[str]:
    problems = []
    if not isinstance(weg.source, str) or not weg.source.strip() or weg.paid < 0:
        problems.append("Für die Hausgeldabrechnung bitte Zahlung und Fundstelle prüfen.")
    if weg.recoverable + weg.owner_only != weg.total or weg.total - weg.paid != weg.balance:
        problems.append("Summen und Saldo der Hausgeldabrechnung stimmen nicht überein.")
    by_id = {position.id: position.amount for position in positions}
    ids = (*weg.recoverable_ids, *weg.owner_only_ids)
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= by_id.keys():
        problems.append("Die Positionen der Hausgeldabrechnung müssen eindeutig zugeordnet sein.")
    elif (
        sum(by_id[pid] for pid in weg.recoverable_ids) != weg.recoverable
        or sum(by_id[pid] for pid in weg.owner_only_ids) != weg.owner_only
    ):
        problems.append("Die Positionen der Hausgeldabrechnung ergeben nicht die angegebenen Zwischensummen.")
    return problems


def _weg(raw: dict[str, Any] | None) -> WegAccounting | None:
    if raw is None:
        return None
    # A cost table can print a total without settling the owner's paid Hausgeld.
    if all(raw.get(key) in (None, "") for key in ("recoverable", "owner_only", "paid", "balance")):
        return None
    if any(raw.get(key) in (None, "") for key in ("total", "recoverable", "owner_only", "paid", "balance")):
        raise CaseError(["Für die Hausgeldabrechnung fehlen Gesamtkosten, Zwischensummen, Zahlungen oder Saldo."])
    return WegAccounting(
        total=_money(raw["total"], "weg.total"),
        recoverable=_money(raw["recoverable"], "weg.recoverable"),
        owner_only=_money(raw["owner_only"], "weg.owner_only"),
        paid=_money(raw["paid"], "weg.paid"),
        balance=_money(raw["balance"], "weg.balance"),
        source=raw["source"],
        recoverable_ids=tuple(raw["recoverable_ids"]),
        owner_only_ids=tuple(raw["owner_only_ids"]),
    )


def _build(raw: dict[str, Any]) -> Case:
    questions = raw.get("review_questions", ())
    if not isinstance(questions, (list, tuple)) or not all(isinstance(q, str) for q in questions):
        raise CaseError(["Offene Nachweise müssen als Liste von Fragen angegeben werden."])
    heating = raw.get("heating")
    if heating and heating.get("base_share") in (None, "") and not heating.get("readings"):
        heating = None  # the bill is named, not how it splits: nothing to split it by (NK-04)
    return Case(
        unit=raw["unit"],
        period_start=_day(raw["period_start"], "period_start"),
        period_end=_day(raw["period_end"], "period_end"),
        statement_from=_maybe_day(raw.get("statement_from"), "statement_from"),
        statement_to=_maybe_day(raw.get("statement_to"), "statement_to"),
        weg=_weg(raw.get("weg")),
        review_questions=tuple(question.strip() for question in questions if question.strip()),
        positions=tuple(
            Position(
                id=p["id"],
                label=p["label"],
                amount=_money(p["amount"], f"positions[{i}].amount"),
                category=p.get("category"),
                source=p["source"],
                weg_key=p.get("weg_key"),
                allocation=_allocation(p.get("allocation"), f"positions[{i}].allocation"),
                co2=_co2(p.get("co2"), f"positions[{i}].co2"),
                review=(p.get("review") or "").strip() or None,
                excluded=tuple(
                    Exclusion(_money(e["amount"], f"positions[{i}].excluded[{j}].amount"), e["category"], e["source"])
                    for j, e in enumerate(p.get("excluded", ()))
                ),
            )
            for i, p in enumerate(raw["positions"])
        ),
        tenancies=tuple(
            Tenancy(
                tenant=t["tenant"],
                start=_maybe_day(t.get("start"), f"tenancies[{i}].start"),
                end=_maybe_day(t.get("end"), f"tenancies[{i}].end"),
                monthly_advance=_money(t["monthly_advance"], f"tenancies[{i}].monthly_advance"),
                advances_paid=(
                    _money(t["advances_paid"], f"tenancies[{i}].advances_paid")
                    if t.get("advances_paid") not in (None, "") else None
                ),
            )
            for i, t in enumerate(raw["tenancies"])
        ),
        lease=_lease(raw),
        heating=(
            Heating(
                position_id=heating["position_id"],
                base_share=_number(heating["base_share"], "heating.base_share"),
                readings=tuple(
                    Reading(_day(r["end"], f"heating.readings[{i}].end"), _number(r["share"], f"heating.readings[{i}].share"))
                    for i, r in enumerate(heating.get("readings", ()))
                ),
                hot_water_share=(
                    _number(heating["hot_water_share"], "heating.hot_water_share")
                    if heating.get("hot_water_share") not in (None, "")
                    else None
                ),
            )
            if heating
            else None
        ),
        today=_maybe_day(raw.get("today"), "today"),
        rent_increase=_rent_increase(raw),
        late=_late(raw),
    )
