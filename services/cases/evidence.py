"""Canonical evidence serialization for a supplied revision, without a persistence claim."""

import hashlib
import json

from services.cases.contracts import Checklist
from services.cases.evaluation import summarize


def canonical_sha256(value: dict) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def prepare_evidence(checklist: Checklist) -> dict:
    """Produce evaluation content for the future revision store to persist/export.

    Does not accept arbitrary reviewer claims or attach unverified audit references.
    A durable case/revision envelope must come from the reviewed case repository.
    """
    content = {
        "schema_version": "case-evaluation-v1",
        "checklist": checklist.model_dump(mode="json"),
        "summary": [item.model_dump(mode="json") for item in summarize(checklist)],
    }
    return {"content": content, "sha256": canonical_sha256(content)}
