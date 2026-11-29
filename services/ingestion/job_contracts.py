"""Validated, bounded requests for the existing official-source collector."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from services.ingestion.source_policy import attachment_url, publisher_url
from services.ingestion.source_registry import SOURCE_ID, SourceUnavailable, resolve


class AcquisitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["discover", "download"]
    # A registered source ID (services/ingestion/source_registry.py), e.g. "mopa".
    site: str = Field(pattern=SOURCE_ID)
    max_pages: int = Field(default=3, ge=1, le=100)
    source_page_url: str | None = Field(default=None, max_length=2048)
    pdf_url: str | None = Field(default=None, max_length=2048)
    source_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$")
    run_ocr: bool = False
    idempotency_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$")

    @model_validator(mode="after")
    def source_boundary(self):
        try:
            site = resolve(self.site)
        except SourceUnavailable as error:
            raise ValueError(str(error)) from None
        if self.kind == "discover":
            if self.source_page_url or self.pdf_url or self.source_id or self.run_ocr:
                raise ValueError(
                    "Discovery takes a site and page limit, not a download or OCR request."
                )
            if site.method != "discovery":
                raise ValueError("This source is collected by explicit download requests only.")
        else:
            if not self.source_id or not self.source_page_url or not self.pdf_url:
                raise ValueError(
                    "Download requires source ID, official page URL and linked PDF URL."
                )
            if not publisher_url(self.source_page_url, site):
                raise ValueError("Publisher page is outside the selected official source.")
            if not attachment_url(self.pdf_url, self.source_page_url, site):
                raise ValueError("PDF URL is outside the official attachment policy.")
        return self
