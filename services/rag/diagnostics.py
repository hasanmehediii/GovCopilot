"""Stable codes only: exception messages and model output are never diagnostics."""


class GroundingError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class RetrievalUnavailable(RuntimeError):
    """Evidence acquisition failed; this must never become a not-found answer."""


class LocalInferenceBusy(RuntimeError):
    """A timed-out local inference may still occupy the bounded CPU worker."""


class ModelRevisionMismatch(RuntimeError):
    """The selected local model does not match the evaluation/deployment pin."""


def unique_codes(*groups: list[str]) -> list[str]:
    return list(dict.fromkeys(code for group in groups for code in group))
