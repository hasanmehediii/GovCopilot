"""Data models for GovDoc-BN v2 document intelligence and OCR pipeline."""

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class DocumentClass(str, Enum):
    CLEAN_UNICODE = "clean_unicode"
    LEGACY_BIJOY = "legacy_bijoy"
    BROKEN_ENCODING = "broken_encoding"
    INVISIBLE_GARBAGE_OCR = "invisible_garbage_ocr"
    SCANNED_DOCUMENT = "scanned_document"
    MIXED_CONTENT = "mixed_content"
    UNKNOWN = "unknown"


class ProcessingRoute(str, Enum):
    ROUTE_A_DIRECT_UNICODE = "direct_unicode"
    ROUTE_B_BIJOY_TRANSCODE = "bijoy_transcode"
    ROUTE_C_ADAPTIVE_OCR = "adaptive_ocr"


class QualityState(str, Enum):
    GREEN = "green"    # Eligible for automatic acceptance
    YELLOW = "yellow"  # Human review required
    RED = "red"        # Processing failure / unreadable


class RegionType(str, Enum):
    HEADER = "header"
    SEAL = "seal"
    MINISTRY = "ministry"
    MEMO = "memo"
    DATE = "date"
    SUBJECT = "subject"
    CLAUSE = "clause"
    BODY = "body"
    TABLE = "table"
    SIGNATURE = "signature"
    FOOTER = "footer"


class CorrectionRecord(BaseModel):
    original_token: str
    proposed_token: str
    rule_name: str
    evidence: str
    confidence: float = 1.0
    status: str = "proposed"  # "proposed", "automatic", "human_approved"


class WordToken(BaseModel):
    text: str
    raw_text: str
    bbox: list[int]  # [x0, y0, x1, y1]
    confidence: float
    line_num: int
    block_num: int
    par_num: int
    is_corrected: bool = False
    correction_rule: str | None = None


class ZoneRegion(BaseModel):
    region_type: RegionType
    bbox: list[int]  # [x0, y0, x1, y1]
    reading_order: int
    raw_text: str
    normalized_text: str
    tokens: list[WordToken] = Field(default_factory=list)
    confidence: float = 0.0


class PageExtractionResult(BaseModel):
    document_id: str
    source_sha256: str
    page: int
    predicted_class: DocumentClass
    selected_route: ProcessingRoute
    classification_evidence: dict[str, Any] = Field(default_factory=dict)
    raw_text: str
    normalized_text: str
    zones: list[ZoneRegion] = Field(default_factory=list)
    corrections: list[CorrectionRecord] = Field(default_factory=list)
    quality_state: QualityState
    quality_reasons: list[str] = Field(default_factory=list)
    latency_seconds: float = 0.0
    peak_memory_mb: float = 0.0
