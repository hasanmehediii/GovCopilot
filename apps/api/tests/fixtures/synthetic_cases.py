"""Fictional study-application examples, NOT MOPA rules or Nafisha-approved labels."""

from services.cases.contracts import Application, Rule

SYNTHETIC_SOURCE = {
    "document_id": "SYNTHETIC-STUDY-POLICY",
    "version": "test-v1",
    # Fixture identifier only: no corresponding approved government PDF exists.
    "sha256": "a" * 64,
    "page": 1,
    "section": "TEST ONLY",
    "quote": "Fictional test: admission is confirmed; start precedes end; purpose is stated.",
    "verification": "synthetic",
}

RULES = tuple(Rule.model_validate({
    "id": identity, "version": "test-v1", "fact_id": fact, "operator": operator,
    "applicability_confirmed": True, "source": SYNTHETIC_SOURCE, **extra,
}) for identity, fact, operator, extra in (
    ("admission", "admission_confirmed", "equals", {"expected": True}),
    ("dates", "study_start", "on_or_before_fact", {"compare_fact_id": "study_end"}),
    ("purpose", "purpose", "present", {}),
))


def application(kind: str) -> Application:
    """Return fresh immutable inputs, without personal information or clock/random values."""
    facts = [
        {"id": "admission_confirmed", "raw": True, "attachment_id": "admission", "page": 1},
        {"id": "study_start", "raw": "2027-01-01"},
        {"id": "study_end", "raw": "2027-12-31"},
        {"id": "purpose", "raw": "সিনথেটিক উচ্চশিক্ষা আবেদন — পরীক্ষা মাত্র"},
    ]
    if kind == "incomplete":
        facts = facts[1:3] + [{"id": "purpose", "raw": ""}]
    elif kind == "contradictory":
        facts[1] = {"id": "study_start", "raw": "2028-01-01"}
    elif kind != "complete":
        raise ValueError("Unknown synthetic fixture.")
    return Application.model_validate({
        "id": f"SYNTHETIC-{kind}", "synthetic": True, "event_date": "2026-11-28",
        "facts": facts,
        "attachments": [{
            "id": "admission", "filename": "SYNTHETIC-admission-placeholder.pdf",
            "sha256": "b" * 64, "pages": 1,
        }],
    })


# Provisional engineering expectations, awaiting Nafisha's real-source rules/labels.
EXPECTED = {
    "complete": ("satisfied", "satisfied", "satisfied"),
    "incomplete": ("insufficient_information", "satisfied", "missing"),
    "contradictory": ("satisfied", "missing", "satisfied"),
}
