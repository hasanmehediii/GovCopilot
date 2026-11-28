"""Case transition policy only; persistence, atomic audit and retries belong to the API store.

Callers must lock/read the current snapshot and authorize on every request, including
idempotent replays. This module does not store cases or claim to commit audit events.
"""

from typing import Literal

from pydantic import Field

from services.auth.access import AuthError, Principal
from services.cases.contracts import Record

State = Literal["draft", "submitted", "returned", "reviewed"]


class CaseIdentity(Record):
    id: str = Field(min_length=1)
    office_id: str = Field(min_length=1)
    created_by: str = Field(min_length=1)
    revision: int = Field(strict=True, ge=1)
    state: State


def require_case_worker(principal: Principal) -> None:
    if not principal.roles & {"officer", "reviewer"} or not principal.office_id:
        raise AuthError(403, "forbidden", "An officer or reviewer with an office is required.")


def require_office(case: CaseIdentity, principal: Principal) -> None:
    require_case_worker(principal)
    if case.office_id != principal.office_id:
        raise AuthError(404, "case_not_found", "Case not found.")


def transition(case: CaseIdentity, principal: Principal, revision: int, action: str) -> State:
    """Validate a transition; never change the input snapshot."""
    require_office(case, principal)
    if type(revision) is not int or revision < 1:
        raise ValueError("Revision must be a positive integer.")
    if action in {"return", "review"}:
        if "reviewer" not in principal.roles:
            raise AuthError(403, "forbidden", "Reviewer role required.")
        if case.created_by == principal.user_id:
            raise AuthError(403, "own_draft_review", "You cannot review your own draft.")
    elif case.created_by != principal.user_id:
        raise AuthError(403, "forbidden", "Only the author can change or submit the draft.")
    if revision != case.revision:
        raise AuthError(409, "stale_revision", "The case revision has changed.")
    if action == "edit" and case.state in {"draft", "returned"}:
        return "draft"
    if action == "submit" and case.state == "draft":
        return "submitted"
    if action == "return" and case.state == "submitted":
        return "returned"
    if action == "review" and case.state == "submitted":
        return "reviewed"
    raise AuthError(409, "invalid_transition", "This action is not allowed in the current state.")
