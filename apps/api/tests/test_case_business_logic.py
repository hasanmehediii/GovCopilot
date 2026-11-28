"""Independent domain tests; these do not stand in for missing case HTTP acceptance."""

from datetime import date

import pytest
from pydantic import ValidationError

from apps.api.tests.fixtures.synthetic_cases import EXPECTED, RULES, application
from services.auth.access import DEVELOPMENT_PRINCIPAL, AuthError, Principal
from services.cases.contracts import Application, Fact, Rule, Source
from services.cases.evaluation import evaluate, summarize
from services.cases.evidence import canonical_sha256, prepare_evidence
from services.cases.policy_diff import AmendmentMapping, Provision, compare
from services.cases.workflow import CaseIdentity, require_office, transition


def principal(user="author", office="A", roles=("officer",)):
    return Principal(user, user, user, office, frozenset(roles))


def case(**updates):
    return CaseIdentity.model_validate({
        "id": "synthetic-case", "office_id": "A", "created_by": "author",
        "revision": 2, "state": "submitted", **updates,
    })


def rule(**updates):
    return Rule.model_validate({**RULES[0].model_dump(), **updates})


@pytest.mark.parametrize("kind", EXPECTED)
def test_synthetic_checklist_summary_and_evidence_flow(kind):
    result = evaluate(application(kind), RULES)
    assert result.provisional
    assert tuple(item.outcome for item in result.conditions) == EXPECTED[kind]
    summary = summarize(result)
    assert len(summary) == len(result.conditions)
    for item, condition in zip(summary, result.conditions, strict=True):
        assert (item.outcome, item.reason, item.source) == (
            condition.outcome, condition.reason, condition.rule.source,
        )
    dates = result.conditions[1]
    assert dates.fact.id == "study_start"
    assert dates.compared_fact.id == "study_end"
    pack = prepare_evidence(result)
    assert pack["sha256"] == canonical_sha256(pack["content"])
    assert pack == prepare_evidence(evaluate(application(kind), RULES))


@pytest.mark.parametrize("updates,reason", [
    ({"applicability_confirmed": False}, "applicability_unconfirmed"),
    ({"operator": "interpretation", "expected": None}, "specialist_interpretation"),
    ({"effective_from": date(2027, 1, 1)}, "outside_effective_interval"),
])
def test_uncertain_rules_require_review(updates, reason):
    condition = evaluate(application("complete"), (rule(**updates),)).conditions[0]
    assert (condition.outcome, condition.reason) == ("review_required", reason)


def test_synthetic_rule_cannot_decide_real_application():
    real = Application.model_validate({**application("complete").model_dump(), "synthetic": False})
    assert evaluate(real, RULES).conditions[0].reason == "synthetic_rule_on_real_application"


def test_ambiguous_versions_are_not_selected_automatically():
    result = evaluate(application("complete"), (RULES[0], rule(version="test-v2")))
    assert all(item.reason == "multiple_rule_versions" for item in result.conditions)
    with pytest.raises(ValueError, match="Duplicate rule"):
        evaluate(application("complete"), (RULES[0], RULES[0]))


@pytest.mark.parametrize("value,outcome,reason", [
    (None, "insufficient_information", "fact_not_provided"),
    (False, "missing", "value_does_not_match"),
    (1, "missing", "value_does_not_match"),
    ("", "missing", "required_value_empty"),
])
def test_missing_false_and_integer_are_distinct(value, outcome, reason):
    app = Application(id="test", synthetic=True, event_date=None,
                      facts=(Fact(id="admission_confirmed", raw=value),))
    condition = evaluate(app, (RULES[0],)).conditions[0]
    assert (condition.outcome, condition.reason) == (outcome, reason)


@pytest.mark.parametrize("value,outcome", [("2026-11-28", "satisfied"),
                                        ("2026-11-29", "missing"),
                                        ("not a date", "insufficient_information")])
def test_date_boundary_and_invalid_input(value, outcome):
    app = Application(id="test", synthetic=True, event_date=date(2026, 11, 28),
                      facts=(Fact(id="date", raw=value),))
    check = rule(fact_id="date", operator="on_or_before", expected="2026-11-28",
                 effective_from=date(2026, 11, 28), effective_to=date(2026, 11, 28))
    assert evaluate(app, (check,)).conditions[0].outcome == outcome
    missing_date = Application.model_validate({**app.model_dump(), "event_date": None})
    assert evaluate(missing_date, (check,)).conditions[0].reason == "event_date_missing"


def test_correction_preserves_raw_value_and_attachment_provenance():
    payload = application("complete").model_dump()
    payload["facts"] = list(payload["facts"])
    payload["facts"][0].update(raw="YES", normalized=True, correction_by="synthetic-officer",
                                correction_reason="Synthetic normalization")
    result = evaluate(Application.model_validate(payload), RULES)
    fact = result.conditions[0].fact
    assert (fact.raw, fact.normalized, fact.attachment_id, fact.page) == (
        "YES", True, "admission", 1,
    )
    first_hash = prepare_evidence(result)["sha256"]
    payload["facts"][0]["raw"] = "yes"
    changed = prepare_evidence(evaluate(Application.model_validate(payload), RULES))
    assert changed["sha256"] != first_hash
    payload["facts"][0]["page"] = 2
    with pytest.raises(ValidationError, match="attachment/page"):
        Application.model_validate(payload)


def test_request_cannot_supply_office_and_review_claim_requires_reference():
    with pytest.raises(ValidationError):
        Application.model_validate({**application("complete").model_dump(), "office_id": "B"})
    with pytest.raises(ValidationError, match="reviewer and review reference"):
        Source.model_validate({**RULES[0].source.model_dump(), "verification": "reviewed"})
    with pytest.raises(ValidationError):
        case(revision=True)


def test_d11_own_draft_review_domain_policy():
    with pytest.raises(AuthError) as error:
        transition(case(), principal(roles=("reviewer",)), 2, "review")
    assert (error.value.status, error.value.code) == (403, "own_draft_review")


def test_d12_cross_office_lookup_domain_policy():
    with pytest.raises(AuthError) as error:
        require_office(case(office_id="B"), principal(roles=("reviewer",)))
    assert (error.value.status, error.value.code) == (404, "case_not_found")


@pytest.mark.parametrize("actor", [principal(roles=("operator",)), DEVELOPMENT_PRINCIPAL])
def test_case_role_and_office_fail_closed(actor):
    with pytest.raises(AuthError) as error:
        require_office(case(), actor)
    assert error.value.status == 403


@pytest.mark.parametrize("revision", [True, 0, "2", None])
def test_domain_write_requires_an_explicit_integer_revision(revision):
    with pytest.raises(ValueError, match="positive integer"):
        transition(case(), principal(), revision, "submit")


def test_missing_comparison_fact_is_insufficient_not_a_false_failure():
    app = Application(id="test", synthetic=True, event_date=None,
                      facts=(Fact(id="study_start", raw="2027-01-01"),))
    condition = evaluate(app, (RULES[1],)).conditions[0]
    assert condition.outcome == "insufficient_information"
    assert condition.reason == "comparison_fact_not_provided"


def test_workflow_author_reviewer_stale_and_invalid_states():
    assert transition(case(state="draft"), principal(), 2, "submit") == "submitted"
    reviewer = principal("other", roles=("reviewer",))
    assert transition(case(), reviewer, 2, "review") == "reviewed"
    assert transition(case(), reviewer, 2, "return") == "returned"
    assert transition(case(state="returned"), principal(), 2, "edit") == "draft"
    assert case().revision == 2  # Policy never mutates the input or pretends to persist a revision.
    for snapshot, actor, revision, action, code in [
        (case(), principal(), 1, "edit", "stale_revision"),
        (case(), principal(), 2, "submit", "invalid_transition"),
        (case(), principal("other"), 2, "edit", "forbidden"),
        (case(), principal("other"), 2, "review", "forbidden"),
    ]:
        with pytest.raises(AuthError) as error:
            transition(snapshot, actor, revision, action)
        assert error.value.code == code


@pytest.mark.parametrize("kind", ["added", "removed", "changed", "unchanged"])
def test_explicit_policy_mapping_preserves_references_without_case_impact(kind):
    original = Provision(clause_id="synthetic-clause", source=RULES[0].source)
    amended = Provision(clause_id="synthetic-clause", source=Source.model_validate({
        **RULES[0].source.model_dump(), "version": "test-v2", "page": 2,
        "quote": RULES[0].source.quote if kind == "unchanged" else "Fictional replacement.",
    }))
    mapping = AmendmentMapping(id="synthetic-pair", original=None if kind == "added" else original,
                               amended=None if kind == "removed" else amended, synthetic=True,
                               reviewed_by="SYNTHETIC-TEST-ACTOR", review_reference="TEST-ONLY",
                               affected_rule_versions=("admission@test-v1",))
    result = compare(mapping)
    assert result["change"] == kind
    assert result["applicability"] == "review_required"
    assert result["case_impact"] == "not_evaluated"
    assert result["mapping"]["original"] == (
        None if kind == "added" else original.model_dump(mode="json")
    )
    with pytest.raises(ValidationError, match="reviewed source"):
        AmendmentMapping.model_validate({**mapping.model_dump(), "synthetic": False})
