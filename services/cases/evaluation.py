"""Deterministic conditions and an extractive summary of the same results."""

from datetime import date

from services.cases.contracts import (
    Application,
    Checklist,
    ConditionResult,
    Fact,
    Rule,
    SummaryItem,
)


def evaluate_condition(application: Application, rule: Rule, fact: Fact | None) -> ConditionResult:
    compared = next((item for item in application.facts if item.id == rule.compare_fact_id), None)

    def result(outcome, reason):
        return ConditionResult(
            rule=rule, fact=fact, compared_fact=compared, outcome=outcome, reason=reason,
        )

    if rule.source.verification == "synthetic" and not application.synthetic:
        return result("review_required", "synthetic_rule_on_real_application")
    if not rule.applicability_confirmed:
        return result("review_required", "applicability_unconfirmed")
    if rule.effective_from or rule.effective_to:
        if application.event_date is None:
            return result("insufficient_information", "event_date_missing")
        if ((rule.effective_from and application.event_date < rule.effective_from)
                or (rule.effective_to and application.event_date > rule.effective_to)):
            return result("review_required", "outside_effective_interval")
    if rule.operator == "interpretation":
        return result("review_required", "specialist_interpretation")
    if fact is None or fact.raw is None:
        return result("insufficient_information", "fact_not_provided")
    value = fact.normalized if fact.normalized is not None else fact.raw
    if isinstance(value, str) and not value.strip():
        return result("missing", "required_value_empty")
    if rule.operator == "present":
        return result("satisfied", "required_value_present")
    if rule.operator == "equals":
        # bool is an int subclass in Python, but an attestation is not a count.
        matched = type(value) is type(rule.expected) and value == rule.expected
        return result("satisfied" if matched else "missing", "value_matches" if matched
                      else "value_does_not_match")
    expected = rule.expected
    if rule.operator == "on_or_before_fact":
        if compared is None or compared.raw is None:
            return result("insufficient_information", "comparison_fact_not_provided")
        expected = compared.normalized if compared.normalized is not None else compared.raw
    try:
        matched = date.fromisoformat(str(value)) <= date.fromisoformat(str(expected))
    except ValueError:
        return result("insufficient_information", "invalid_date")
    return result("satisfied" if matched else "missing", "date_within_limit" if matched
                  else "date_after_limit")


def evaluate(application: Application, rules: tuple[Rule, ...]) -> Checklist:
    identities = [(rule.id, rule.version) for rule in rules]
    if len(set(identities)) != len(identities):
        raise ValueError("Duplicate rule version.")
    facts = {fact.id: fact for fact in application.facts}
    conditions = []
    for rule in rules:
        # Multiple versions of the same rule require an explicit applicability decision.
        if sum(item.id == rule.id for item in rules) > 1:
            conditions.append(ConditionResult(
                rule=rule, fact=facts.get(rule.fact_id), outcome="review_required",
                reason="multiple_rule_versions",
            ))
        else:
            conditions.append(evaluate_condition(application, rule, facts.get(rule.fact_id)))
    return Checklist(
        application=application, conditions=tuple(conditions),
        provisional=application.synthetic or any(
            rule.source.verification == "synthetic" for rule in rules
        ),
    )


def summarize(checklist: Checklist) -> tuple[SummaryItem, ...]:
    """Structured Simplify draft with no model call or additional conclusions."""
    return tuple(SummaryItem(
        rule_id=item.rule.id, rule_version=item.rule.version, fact_id=item.rule.fact_id,
        outcome=item.outcome, reason=item.reason, source=item.rule.source,
    ) for item in checklist.conditions)
