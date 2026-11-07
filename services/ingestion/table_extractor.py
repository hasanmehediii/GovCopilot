"""Table Intelligence: Native and cell-level table extraction for government documents."""

import re
from dataclasses import asdict, dataclass

import pymupdf

from services.ingestion.legal_normalizer import normalize_bengali_legal_text
from services.ingestion.tesseract_ocr import recognize_image


@dataclass
class TableCell:
    row_index: int
    col_index: int
    bbox: tuple[float, float, float, float]
    raw_text: str
    normalized_text: str
    language: str
    confidence: float = 100.0


@dataclass
class ExtractedTable:
    table_id: str
    page_number: int
    bbox: tuple[float, float, float, float]
    row_count: int
    col_count: int
    rows: list[list[str]]
    cells: list[TableCell]

    def to_reading_order_text(self) -> str:
        """Convert table into natural reading-order plain text without markdown table pipes."""
        lines = []
        for row in self.rows:
            clean_cells = [
                c.strip() for c in row
                if c.strip() and c.strip() not in {"*", "•", ""}
            ]
            if clean_cells:
                lines.append(" ".join(clean_cells))
        return "\n".join(lines)

    def to_markdown(self) -> str:
        """Convert extracted table rows into standard Markdown format."""
        if not self.rows:
            return ""

        lines = []
        # Header row
        header = self.rows[0]
        clean_header = [c.replace("\n", " ").strip() for c in header]
        lines.append("| " + " | ".join(clean_header) + " |")
        lines.append("| " + " | ".join("---" for _ in clean_header) + " |")

        # Body rows
        for row in self.rows[1:]:
            padded_row = row + [""] * (self.col_count - len(row))
            clean_cells = [c.replace("\n", " ").strip() for c in padded_row[: self.col_count]]
            lines.append("| " + " | ".join(clean_cells) + " |")

        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {
            "table_id": self.table_id,
            "page_number": self.page_number,
            "bbox": list(self.bbox),
            "row_count": self.row_count,
            "col_count": self.col_count,
            "rows": self.rows,
            "cells": [asdict(c) for c in self.cells],
            "markdown": self.to_markdown(),
            "reading_order_text": self.to_reading_order_text(),
        }


def detect_cell_script(text: str, expected_language: str | None = None) -> str:
    """Heuristic script detection: ben, eng, or ben+eng.

    Ensures Bengali documents and Bijoy-encoded cells are never degraded to eng.
    """
    if expected_language in {"en", "eng"}:
        return "eng"

    from services.ingestion.ocr_pipeline import broken_bengali_sequences, is_bijoy_like

    if expected_language in {"bn", "ben"}:
        if not text:
            return "ben+eng"
        bn_count = sum(1 for c in text if "\u0980" <= c <= "\u09ff" and c.isalpha())
        en_count = sum(1 for c in text if "a" <= c.lower() <= "z")
        total = bn_count + en_count
        if total > 0 and bn_count / total >= 0.85:
            return "ben"
        return "ben+eng"

    if not text:
        return "ben+eng"

    if is_bijoy_like(text) or broken_bengali_sequences(text) > 0:
        return "ben+eng"

    bn_count = sum(1 for c in text if "\u0980" <= c <= "\u09ff" and c.isalpha())
    en_count = sum(1 for c in text if "a" <= c.lower() <= "z")
    total = bn_count + en_count
    if total == 0:
        return "ben+eng"
    if bn_count / total >= 0.85:
        return "ben"
    if en_count / total >= 0.85:
        return "eng"
    return "ben+eng"


def extract_tables_from_page(
    page: pymupdf.Page,
    page_number: int = 1,
    dpi: int = 300,
    force_cell_ocr: bool = True,
    expected_language: str | None = None,
) -> list[ExtractedTable]:
    """Detect and extract structured tables from a page using PyMuPDF and cell-level OCR."""
    tables_found = page.find_tables()
    if not tables_found or not tables_found.tables:
        # Fallback: attempt borderless whitespace gutter table detection
        try:
            tables_found = page.find_tables(
                vertical_strategy="text", horizontal_strategy="text"
            )
        except Exception:
            tables_found = None

    if not tables_found or not tables_found.tables:
        return []

    # Check overall page native text health
    from services.ingestion.ocr_pipeline import broken_bengali_sequences, is_bijoy_like

    page_native = page.get_text("text").strip()
    page_broken = broken_bengali_sequences(page_native)
    page_bijoy = is_bijoy_like(page_native)
    should_ocr_cells = force_cell_ocr or (not page_native) or (page_broken >= 2) or page_bijoy

    effective_expected_lang = expected_language
    if not effective_expected_lang and (page_bijoy or page_broken >= 2):
        effective_expected_lang = "bn"

    results = []
    for t_idx, tab in enumerate(tables_found.tables, 1):
        table_id = f"table_p{page_number}_{t_idx}"
        rows_data = []
        cell_objects = []

        for r_idx, row in enumerate(tab.rows):
            row_texts = []
            for c_idx, cell_bbox in enumerate(row.cells):
                if not cell_bbox:
                    row_texts.append("")
                    continue

                x0, y0, x1, y1 = cell_bbox
                cell_rect = pymupdf.Rect(x0, y0, x1, y1)
                native_cell_text = page.get_text("text", clip=cell_rect).strip()

                if should_ocr_cells:
                    pad = 2
                    clip = pymupdf.Rect(
                        max(0, x0 - pad),
                        max(0, y0 - pad),
                        min(page.rect.width, x1 + pad),
                        min(page.rect.height, y1 + pad),
                    )
                    cell_pix = page.get_pixmap(dpi=dpi, clip=clip)
                    lang = detect_cell_script(
                        native_cell_text, expected_language=effective_expected_lang
                    )
                    try:
                        ocr_res = recognize_image(cell_pix.tobytes("png"), language=lang, dpi=dpi)
                        raw_text = ocr_res["text"].strip()
                        conf = ocr_res["mean_confidence"]
                    except RuntimeError:
                        raw_text = native_cell_text
                        conf = 100.0 if raw_text else 0.0
                else:
                    raw_text = native_cell_text
                    lang = detect_cell_script(raw_text, expected_language=effective_expected_lang)
                    conf = 100.0

                # Clean cell bullet artifacts and normalize
                norm_text = normalize_bengali_legal_text(raw_text)
                norm_text = re.sub(r"^[=»\"*•\uf0a7\s]+", "", norm_text)
                norm_text = re.sub(r"^\s*Ul\s+", "৬। ", norm_text)
                norm_text = re.sub(r"^\s*bl\s+", "৮। ", norm_text)

                row_texts.append(norm_text)
                cell_objects.append(
                    TableCell(
                        row_index=r_idx,
                        col_index=c_idx,
                        bbox=(x0, y0, x1, y1),
                        raw_text=raw_text,
                        normalized_text=norm_text,
                        language=lang,
                        confidence=conf,
                    )
                )
            rows_data.append(row_texts)

        results.append(
            ExtractedTable(
                table_id=table_id,
                page_number=page_number,
                bbox=tuple(tab.bbox),
                row_count=tab.row_count,
                col_count=tab.col_count,
                rows=rows_data,
                cells=cell_objects,
            )
        )

    return results


def extract_page_with_table_awareness(
    page: pymupdf.Page,
    page_number: int = 1,
    dpi: int = 300,
    force_cell_ocr: bool = False,
    format_mode: str = "reading_order",
    expected_language: str | None = None,
) -> dict:
    """Extract a complete page preserving table structures in reading order."""
    tables = extract_tables_from_page(
        page,
        page_number=page_number,
        dpi=dpi,
        force_cell_ocr=force_cell_ocr,
        expected_language=expected_language,
    )
    from services.ingestion.ocr_pipeline import resolve_ocr_language

    page_native = page.get_text("text", sort=True).strip()
    page_lang = resolve_ocr_language(expected_language, page_native)

    if not tables:
        if page_native and not force_cell_ocr:
            return {
                "page": page_number,
                "has_tables": False,
                "table_count": 0,
                "tables": [],
                "text": page_native,
                "mean_confidence": 100.0,
                "word_count": len(page_native.split()),
            }
        try:
            pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
            res = recognize_image(pix.tobytes("pnm"), language=page_lang, dpi=dpi)
            return {
                "page": page_number,
                "has_tables": False,
                "table_count": 0,
                "tables": [],
                "text": res["text"],
                "mean_confidence": res["mean_confidence"],
                "word_count": res["word_count"],
            }
        except RuntimeError:
            return {
                "page": page_number,
                "has_tables": False,
                "table_count": 0,
                "tables": [],
                "text": page_native,
                "mean_confidence": 100.0 if page_native else 0.0,
                "word_count": len(page_native.split()),
            }

    # If tables are present, extract non-table sections and insert table content
    page_segments = []
    current_y = 0.0

    for table in tables:
        t_y0, t_y1 = table.bbox[1], table.bbox[3]
        if t_y0 > current_y + 10:
            # Segment above table
            clip = pymupdf.Rect(0, current_y, page.rect.width, t_y0)
            native_seg = page.get_text("text", clip=clip).strip()
            if native_seg and not force_cell_ocr:
                seg_text = native_seg
            else:
                try:
                    seg_lang = resolve_ocr_language(expected_language, native_seg)
                    pix = page.get_pixmap(
                        dpi=dpi, clip=clip, colorspace=pymupdf.csGRAY, alpha=False
                    )
                    res = recognize_image(pix.tobytes("pnm"), language=seg_lang, dpi=dpi)
                    seg_text = res["text"].strip()
                except RuntimeError:
                    seg_text = native_seg
            if seg_text:
                page_segments.append(seg_text)

        # Insert table text according to format_mode
        if format_mode == "markdown":
            page_segments.append(table.to_markdown())
        else:
            page_segments.append(table.to_reading_order_text())
        current_y = t_y1

    # Segment below last table
    if current_y + 10 < page.rect.height:
        clip = pymupdf.Rect(0, current_y, page.rect.width, page.rect.height)
        native_seg = page.get_text("text", clip=clip).strip()
        if native_seg and not force_cell_ocr:
            seg_text = native_seg
        else:
            try:
                seg_lang = resolve_ocr_language(expected_language, native_seg)
                pix = page.get_pixmap(dpi=dpi, clip=clip, colorspace=pymupdf.csGRAY, alpha=False)
                res = recognize_image(pix.tobytes("pnm"), language=seg_lang, dpi=dpi)
                seg_text = res["text"].strip()
            except RuntimeError:
                seg_text = native_seg
        if seg_text:
            page_segments.append(seg_text)

    full_text = "\n\n".join(page_segments)
    all_cells = [cell for tab in tables for cell in tab.cells]
    mean_conf = (
        round(sum(c.confidence for c in all_cells) / len(all_cells), 2)
        if all_cells
        else 0.0
    )

    return {
        "page": page_number,
        "has_tables": True,
        "table_count": len(tables),
        "tables": [t.to_dict() for t in tables],
        "text": full_text,
        "mean_confidence": mean_conf,
        "word_count": len(full_text.split()),
    }
