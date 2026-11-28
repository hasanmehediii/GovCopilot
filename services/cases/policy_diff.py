"""Comparison of explicitly supplied, attested provision pairs.

No automatic alignment, policy authority or case-impact inference is performed.
"""

from pydantic import Field, model_validator

from services.cases.contracts import Record, Source


class Provision(Record):
    clause_id: str = Field(min_length=1)
    source: Source


class AmendmentMapping(Record):
    id: str = Field(min_length=1)
    original: Provision | None
    amended: Provision | None
    synthetic: bool
    reviewed_by: str = Field(min_length=1)
    review_reference: str = Field(min_length=1)
    affected_rule_versions: tuple[str, ...] = ()
    applicability_confirmed: bool = False

    @model_validator(mode="after")
    def valid_mapping(self):
        if self.original is None and self.amended is None:
            raise ValueError("At least one provision is required.")
        for provision in (self.original, self.amended):
            if provision and not self.synthetic and provision.source.verification != "reviewed":
                raise ValueError("Real mappings require reviewed source references.")
        return self


def compare(mapping: AmendmentMapping) -> dict:
    if mapping.original is None:
        change = "added"
    elif mapping.amended is None:
        change = "removed"
    elif mapping.original.source.quote == mapping.amended.source.quote:
        change = "unchanged"
    else:
        change = "changed"
    return {
        "mapping": mapping.model_dump(mode="json"),
        "change": change,
        "applicability": "confirmed" if mapping.applicability_confirmed else "review_required",
        "affected_rule_versions": list(mapping.affected_rule_versions),
        "case_impact": "not_evaluated",
    }
