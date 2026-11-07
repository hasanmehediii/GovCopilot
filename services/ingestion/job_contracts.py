"""Validated, bounded requests for the existing official-source collector."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from services.ingestion.source_policy import SITES, attachment_url, publisher_url


class AcquisitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["discover", "download"]
    site: Literal["cabinet", "mopa"]
    max_pages: int = Field(default=3, ge=1, le=100)
    source_page_url: str | None = Field(default=None, max_length=2048)
    pdf_url: str | None = Field(default=None, max_length=2048)
    source_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$")
    run_ocr: bool = False
    idempotency_key: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,128}$")

    @model_validator(mode="after")
    def source_boundary(self):
        if self.kind == "discover":
            if self.source_page_url or self.pdf_url or self.source_id or self.run_ocr:
                raise ValueError(
                    "Discovery takes a site and page limit, not a download or OCR request."
                )
        else:
            if not self.source_id or not self.source_page_url or not self.pdf_url:
                raise ValueError(
                    "Download requires source ID, official page URL and linked PDF URL."
                )
            if not publisher_url(self.source_page_url, SITES[self.site]):
                raise ValueError("Publisher page is outside the selected official source.")
            if not attachment_url(self.pdf_url, self.source_page_url):
                raise ValueError("PDF URL is outside the official attachment policy.")
        return self
