"""NK-05 allocation and verified advances through the installed workflow."""

import uuid
from copy import deepcopy

import pytest

from app.kernel.modules import workflow


def _input() -> dict:
    return {
        "unit": "Musterwohnung",
        "period_start": "2025-01-01",
        "period_end": "2025-12-31",
        "positions": [{
            "id": "U1-01",
            "label": "Müllabfuhr",
            "category": "muell",
            "source": "WEG, S. 12",
            "amount": "119.66",
            "weg_key": "personen",
            "allocation": {
                "key": "flaeche",
                "total": "1854.84",
                "numerator": "42.94",
                "denominator": "575.92",
                "source": "Flächenaufstellung, S. 1 und WEG, S. 12",
                "lease_source": "Mietvertrag, S. 3, § 5",
            },
        }],
        "tenancies": [{
            "tenant": "Testmieter",
            "start": "2020-06-01",
            "monthly_advance": "10.00",
            "advances_paid": "120.00",
        }],
        "lease": {"key": "flaeche"},
    }


def test_applies_the_documented_rental_key_to_the_cost_pool() -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    computed = module.compute(raw, {})
    assert computed.result is not None, computed
    statement, = computed.result["statements"]
    line, = statement["lines"]
    assert line["amount"] == "119.66"
    assert line["source"] == "WEG, S. 12"
    assert line["allocable"] == "138.29"
    assert statement["balance"] == "18.29"
    assert line["allocation"] == raw["positions"][0]["allocation"]
    letter, = module.drafts(raw, {}, computed.result)
    assert "1.854,84 €" in letter.enclosure
    assert "42,94 / 575,92" in letter.enclosure


def test_waits_for_credited_advances_when_required() -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    del raw["tenancies"][0]["advances_paid"]
    settings = {"require_payment_and_allocation_evidence": True}

    pending = module.compute(raw, settings)
    assert pending.result is None
    assert any("geleisteten Vorauszahlungen" in question for question in pending.questions)

    raw["tenancies"][0]["advances_paid"] = "0.00"
    no_payments = module.compute(raw, settings)
    assert no_payments.result["statements"][0]["balance"] == "138.29"

    raw["tenancies"][0]["advances_paid"] = "10.00"
    part_payment = module.compute(raw, settings)
    assert part_payment.result["statements"][0]["balance"] == "128.29"


def test_rejects_an_invalid_allocation_instead_of_using_the_weg_share() -> None:
    module = workflow("betriebskosten")[1]
    raw = deepcopy(_input())
    raw["positions"][0]["allocation"]["denominator"] = "0"

    computed = module.compute(raw, {"basis": "unit_share"})

    assert computed.result is None
    assert any("Umlagemenge" in error for error in computed.errors)


def _heating_input(already_deducted: bool) -> dict:
    raw = _input()
    raw["positions"] = [{
        "id": "U1-01",
        "label": "Heizkosten und Warmwasser",
        "category": "heizung_warmwasser",
        "source": "Heizkostenabrechnung, S. 4",
        "amount": "1050.28" if already_deducted else "1100.42",
        "weg_key": "verbrauch",
        "co2": {
            "landlord_share": "50.14",
            "tenant_share": "33.44",
            "tenant_percent": "40",
            "intensity": "39.7",
            "already_deducted": already_deducted,
            "source": "CO₂-Aufteilung, S. 3",
        },
    }]
    raw["heating"] = {"position_id": "U1-01", "base_share": "0.3"}
    return raw


def test_deducts_the_landlord_co2_share_once_and_discloses_the_split() -> None:
    module = workflow("betriebskosten")[1]
    for already_deducted in (False, True):
        raw = _heating_input(already_deducted)
        computed = module.compute(raw, {})
        assert computed.result is not None, computed
        assert module.check(raw, {}, computed.result) == []
        line = computed.result["statements"][0]["lines"][0]
        assert line["allocable"] == "1050.28"
        letter, = module.drafts(raw, {}, computed.result)
        assert "33,44 €" in letter.enclosure
        assert "39,7 kg CO₂/m²" in letter.enclosure


def test_requires_evidence_of_whether_the_co2_share_was_deducted() -> None:
    module = workflow("betriebskosten")[1]
    raw = _heating_input(False)
    raw["positions"][0]["co2"]["already_deducted"] = None

    computed = module.compute(raw, {})

    assert computed.result is None
    assert any("CO₂" in error for error in computed.errors)


def test_mixed_invoice_requires_review_and_classified_owner_costs_stay_with_owner() -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    raw["positions"] = [
        {"id": "U1-01", "label": "Erbpacht", "category": "erbpacht",
         "amount": "103.20", "source": "WEG, S. 12", "weg_key": "mea"},
        {"id": "U1-02", "label": "Allgemeine Kosten", "category": "weg_allgemeine_kosten",
         "amount": "5.37", "source": "WEG, S. 12", "weg_key": "mea"},
        {"id": "U1-03", "label": "Aufzug", "category": "aufzug_betrieb",
         "amount": "333.91", "source": "WEG, S. 12", "weg_key": "wohneinheiten",
         "review": "Aufzugrechnung und Betriebskostenanteil bei der Verwaltung anfordern."},
    ]
    pending = module.compute(raw, {"basis": "unit_share"})
    assert pending.result is None
    assert len(pending.questions) == 1
    assert "Aufzugrechnung" in pending.questions[0]

    raw["positions"].pop()
    resolved = module.compute(raw, {})
    assert resolved.result["allocable_total"] == "0.00"
    assert module.check(raw, {}, resolved.result) == []


def test_reconciles_weg_rows_separately_from_the_tenant_balance() -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    raw["positions"].append({
        "id": "U1-02", "label": "Erbpacht", "category": "erbpacht",
        "amount": "103.20", "source": "WEG, S. 12", "weg_key": "mea",
    })
    raw["weg"] = {
        "total": "222.86", "recoverable": "119.66", "owner_only": "103.20",
        "paid": "200.00", "balance": "22.86", "source": "WEG, S. 11–12",
        "recoverable_ids": ["U1-01"], "owner_only_ids": ["U1-02"],
    }
    computed = module.compute(raw, {})
    assert computed.result is not None, computed
    assert computed.result["weg"] == raw["weg"]
    assert computed.result["statements"][0]["balance"] == "18.29"
    assert module.check(raw, {}, computed.result) == []
    letter, = module.drafts(raw, {}, computed.result)
    assert "22,86 €" not in (letter.enclosure + letter.text)

    raw["weg"]["balance"] = "22.85"
    inconsistent = module.compute(raw, {})
    assert inconsistent.result is None
    assert any("Hausgeld" in error for error in inconsistent.errors)


def test_weg_cases_require_credited_advances_and_reject_an_undocumented_key_change() -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    raw["weg"] = {
        "total": "119.66", "recoverable": "119.66", "owner_only": "0.00",
        "paid": "100.00", "balance": "19.66", "source": "WEG, S. 11–12",
        "recoverable_ids": ["U1-01"], "owner_only_ids": [],
    }
    del raw["positions"][0]["allocation"]
    del raw["tenancies"][0]["advances_paid"]

    computed = module.compute(raw, {"basis": "unit_share"})

    assert computed.result is None
    assert any("Umlageschlüssel" in question for question in computed.questions)
    assert any("geleisteten Vorauszahlungen" in question for question in computed.questions)


def test_rejects_a_co2_share_inconsistent_with_its_disclosed_percentage() -> None:
    module = workflow("betriebskosten")[1]
    raw = _heating_input(False)
    raw["positions"][0]["co2"]["tenant_percent"] = "10"

    computed = module.compute(raw, {})

    assert computed.result is None
    assert any("CO₂" in error for error in computed.errors)


def test_rejects_overlapping_generic_and_co2_deductions() -> None:
    module = workflow("betriebskosten")[1]
    raw = _heating_input(False)
    raw["positions"][0]["excluded"] = [{
        "amount": "50.14", "category": "verwaltung", "source": "CO₂-Aufteilung, S. 3",
    }]

    computed = module.compute(raw, {})

    assert computed.result is None
    assert any("CO₂" in error for error in computed.errors)


def test_weg_review_keeps_itemization_but_releases_no_tenant_letter() -> None:
    from app.approvals.service import SENDABLE, Refused, request
    from app.db.models import WorkflowAgent, WorkflowCase
    from app.workflow_agents.runs import run_case

    module = workflow("betriebskosten")[1]
    raw = _input()
    raw["assessment"] = {"lease": {"kind": "reference_to_betrkv", "categories": []}}
    raw["weg"] = {
        "total": "119.66", "recoverable": "119.66", "owner_only": "0.00",
        "paid": "100.00", "balance": "19.66", "source": "WEG, S. 11–12",
        "recoverable_ids": ["U1-01"], "owner_only_ids": [],
    }
    del raw["tenancies"][0]["advances_paid"]
    case = WorkflowCase(id=uuid.uuid4(), tenant_id=uuid.uuid4(), agent_id=uuid.uuid4(),
                        input=raw, input_revision=1, questions=[], assumptions=[], problems=[], errors=[], drafts=[])
    agent = WorkflowAgent(id=case.agent_id, tenant_id=case.tenant_id, settings={})

    run_case(case, agent, module)

    assert case.status == "blocked" and case.status not in SENDABLE
    assert case.drafts == []
    assert set(case.result) == {"review"}
    review = case.result["review"]
    assert review["deadline"] == "2026-12-31"
    assert review["weg"]["balance"] == "19.66"
    assert review["positions"][0]["source"] == "WEG, S. 12"
    assert review["positions"][0]["allocation"]["denominator"] == "575.92"
    assert review["advances"][0]["paid"] is None
    with pytest.raises(Refused, match="only a ready case"):
        request(None, case, [], "reviewer", {"Testmieter": "tenant@example.com"})

    changed = deepcopy(case.result)
    changed["review"]["weg"]["balance"] = "19.65"
    assert module.check(raw, {}, changed, review=True)

    raw["tenancies"][0]["advances_paid"] = "120.00"
    case.input_revision += 1
    run_case(case, agent, module)
    assert case.status == "ready"
    assert case.result["statements"][0]["balance"] == "18.29"
    assert len(case.drafts) == 1


def test_an_unresolved_lease_conflict_blocks_even_complete_costs_and_payments() -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    ready = module.compute(raw, {})
    assert ready.result is not None
    raw["review_questions"] = ["Welcher Mietvertrag galt im Abrechnungsjahr?"]

    pending = module.compute(raw, {})

    assert pending.questions == ("Welcher Mietvertrag galt im Abrechnungsjahr?",)
    assert pending.result is None
    assert module.check(raw, {}, ready.result)


def test_weg_review_does_not_need_an_assumed_tenant_when_leases_conflict() -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    raw["weg"] = {
        "total": "119.66", "recoverable": "119.66", "owner_only": "0.00",
        "paid": "100.00", "balance": "19.66", "source": "WEG, S. 11–12",
        "recoverable_ids": ["U1-01"], "owner_only_ids": [],
    }
    raw["tenancies"] = []
    raw["review_questions"] = ["Welcher Mietvertrag gilt?"]

    pending = module.compute(raw, {})

    assert pending.review is not None
    assert pending.review["review"]["advances"] == []
    assert pending.result is None and pending.questions


@pytest.mark.parametrize("bad", ["Mietvertrag fehlt", [1]])
def test_malformed_open_questions_are_input_errors(bad) -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    raw["review_questions"] = bad

    outcome = module.compute(raw, {})

    assert outcome.result is None
    assert outcome.errors == ("Offene Nachweise müssen als Liste von Fragen angegeben werden.",)


def test_blank_optional_values_do_not_erase_the_settlement_or_mean_zero() -> None:
    module = workflow("betriebskosten")[1]
    raw = _heating_input(False)
    raw["heating"]["hot_water_share"] = ""
    raw["tenancies"][0]["advances_paid"] = ""

    outcome = module.compute(raw, {})

    assert not outcome.errors
    assert outcome.result["statements"][0]["advances"] == "120.00"
    strict_outcome = module.compute(raw, {"require_payment_and_allocation_evidence": True})
    assert strict_outcome.questions and strict_outcome.result is None


def test_unit_cost_table_alone_is_not_an_owner_settlement() -> None:
    module = workflow("betriebskosten")[1]
    raw = _input()
    raw["weg"] = {
        "total": "119.66", "recoverable": "", "owner_only": "", "paid": "", "balance": "",
        "source": "Kostentabelle", "recoverable_ids": [], "owner_only_ids": [],
    }

    outcome = module.compute(raw, {})

    assert outcome.result is not None and outcome.result["weg"] is None
    raw["weg"]["paid"] = "100.00"
    partial = module.compute(raw, {})
    assert partial.result is None
    assert any("Hausgeld" in error for error in partial.errors)


def test_co2_fraction_is_normalized_only_if_the_amounts_reconcile() -> None:
    module = workflow("betriebskosten")[1]
    raw = _heating_input(False)
    raw["positions"][0]["co2"]["tenant_percent"] = "0.40"

    computed = module.compute(raw, {})

    assert computed.result is not None
    line = computed.result["statements"][0]["lines"][0]
    assert line["allocable"] == "1050.28"
    assert line["co2"]["tenant_percent"] == "40.00"

    raw["positions"][0]["co2"]["tenant_percent"] = "0.10"
    assert module.compute(raw, {}).errors
