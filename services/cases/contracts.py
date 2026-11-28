"""Versioned, explicit evidence inputs for Farhan's case evaluation slice."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, model_validator

# Dates in fact evidence stay explicit ISO strings; do not coerce numbers into dates.
Value = StrictStr | StrictInt | StrictBool


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Fact(Record):
    id: str = Field(min_length=1)
    raw: Value | None
    normalized: Value | None = None
    attachment_id: str | None = None
    page: int | None = Field(default=None, ge=1)
    correction_by: str | None = None
    correction_reason: str | None = None


class Attachment(Record):
    id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    pages: int = Field(ge=1)


class Application(Record):
    id: str = Field(min_length=1)
    synthetic: bool
    event_date: date | None
    facts: tuple[Fact, ...]
    attachments: tuple[Attachment, ...] = ()

    @model_validator(mode="after")
    def unique_references(self):
        if len({fact.id for fact in self.facts}) != len(self.facts):
            raise ValueError("Duplicate fact identifier.")
        attachments = {item.id: item for item in self.attachments}
        if len(attachments) != len(self.attachments):
            raise ValueError("Duplicate attachment identifier.")
        for fact in self.facts:
            if fact.attachment_id is not None:
                attachment = attachments.get(fact.attachment_id)
                if attachment is None or fact.page is None or fact.page > attachment.pages:
                    raise ValueError("Fact attachment/page reference is invalid.")
            elif fact.page is not None:
                raise ValueError("Fact page requires an attachment.")
            if bool(fact.correction_by) != bool(fact.correction_reason):
                raise ValueError("A correction requires both actor and reason.")
        return self


class Source(Record):
    document_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    page: int = Field(ge=1)
    section: str = Field(min_length=1)
    quote: str = Field(min_length=1)
    verification: Literal["synthetic", "reviewed"]
    reviewed_by: str | None = None
    review_reference: str | None = None

    @model_validator(mode="after")
    def review_attestation(self):
        if self.verification == "reviewed" and not (self.reviewed_by and self.review_reference):
            raise ValueError("Reviewed evidence requires reviewer and review reference.")
        return self


class Rule(Record):
    id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    fact_id: str = Field(min_length=1)
    operator: Literal["present", "equals", "on_or_before", "on_or_before_fact", "interpretation"]
    compare_fact_id: str | None = Field(default=None, min_length=1)
    expected: Value | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    applicability_confirmed: bool = False
    source: Source

    @model_validator(mode="after")
    def valid_rule(self):
        if self.operator == "on_or_before_fact" and not self.compare_fact_id:
            raise ValueError("Fact comparison requires a second fact identifier.")
        if self.operator != "on_or_before_fact" and self.compare_fact_id is not None:
            raise ValueError("Second fact only applies to fact comparison.")
        if self.effective_from and self.effective_to and self.effective_from > self.effective_to:
            raise ValueError("Invalid effective interval.")
        if self.operator in {"equals", "on_or_before"} and self.expected is None:
            raise ValueError("Comparison requires an expected value.")
        if self.operator == "on_or_before":
            date.fromisoformat(str(self.expected))
        return self


Outcome = Literal["satisfied", "missing", "insufficient_information", "review_required"]


class ConditionResult(Record):
    rule: Rule
    fact: Fact | None
    compared_fact: Fact | None = None
    outcome: Outcome
    reason: str


class Checklist(Record):
    application: Application
    conditions: tuple[ConditionResult, ...]
    provisional: bool


class SummaryItem(Record):
    rule_id: str
    rule_version: str
    fact_id: str
    outcome: Outcome
    reason: str
    source: Source
