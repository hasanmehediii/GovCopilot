"""Benchmark script for testing 6 newly downloaded online Bangladesh government documents.

This script executes the GovDoc-BN v4 hybrid pipeline on a balanced set of 6 brand-new,
previously untested official government documents across four difficulty tiers:
  - Easy: Digital Born-Unicode Vector SRO (NBR SRO-213)
  - Easy-Medium: Digital Extraordinary Gazette Notification (Cabinet Holiday Order)
  - Medium: Clean Scanned Official Letterhead Circular (MoPA Fuel Allocation)
  - Hard: Scanned Mobile/CamScanner Circular with Tables (MoF Contractual Pay & Benefits)
  - Hard: High-Res Scanned Appointment Notice with Non-Standard Font Layer (BPSC Notice)
  - Difficult: Multi-Column Tabular Gazette Schedule (NCSA Cyber Security Recruitment Rules)
"""

import json
import time
from pathlib import Path

import pymupdf

from services.ingestion.legal_normalizer import (
    normalize_bengali_legal_text,
    validate_legal_entities,
)
from services.ingestion.ocr_pipeline import inspect_pdf
from services.ingestion.quality_assessment import assess_image_quality
from services.ingestion.region_routing import segment_page_into_regions
from services.ingestion.table_extractor import extract_tables_from_page

EVAL_DIR = Path("data/new_eval")
OUT_DIR = Path("eval/results/experiments/online_eval")
OUT_DIR.mkdir(parents=True, exist_ok=True)

RESOURCES = [
    {
        "id": "NEW-01",
        "tier": "Easy",
        "difficulty_desc": "Digital Born-Unicode Vector SRO",
        "filename": "NEW-01_NBR-SRO-213-IncomeTax-2026.pdf",
        "agency": "National Board of Revenue (NBR)",
        "title": "SRO 213 - Income Tax Exemption Notification (June 2026)",
        "eval_pages": None,  # all pages (1 page)
    },
    {
        "id": "NEW-02",
        "tier": "Easy-Medium",
        "difficulty_desc": "Digital Extraordinary Gazette Notification",
        "filename": "NEW-02_Cabinet-Holiday-Declaration-2026.pdf",
        "agency": "Cabinet Division / BGPress",
        "title": "National Revolution & Solidarity Day Holiday Order (Nov 2026)",
        "eval_pages": None,  # all pages (1 page)
    },
    {
        "id": "NEW-03",
        "tier": "Medium",
        "difficulty_desc": "Scanned Official Letterhead Circular (200 DPI Monochrome)",
        "filename": "NEW-03_MoPA-Fuel-Allocation-Circular.pdf",
        "agency": "Ministry of Public Administration (MoPA)",
        "title": "Senior Secretary Fuel Allocation Determination Circular",
        "eval_pages": None,  # all pages (1 page)
    },
    {
        "id": "NEW-04",
        "tier": "Hard",
        "difficulty_desc": "Scanned Mobile CamScanner Document with Tables & Watermarks",
        "filename": "NEW-04_MoF-Contractual-Pay-Benefits.pdf",
        "agency": "Ministry of Finance (Finance Division)",
        "title": "Contractual Employment Pay and Benefits Determination (Oct 2026)",
        "eval_pages": None,  # all pages (2 pages)
    },
    {
        "id": "NEW-05",
        "tier": "Hard",
        "difficulty_desc": "Degraded High-Res Scan with Broken Font Mapping Underneath",
        "filename": "NEW-05_BPSC-Appointment-Notice-2026.pdf",
        "agency": "Bangladesh Public Service Commission (BPSC)",
        "title": "Computer Operator Appointment & Recommendation Notice (Sept 2026)",
        "eval_pages": None,  # all pages (2 pages)
    },
    {
        "id": "NEW-06",
        "tier": "Difficult",
        "difficulty_desc": "Extraordinary Gazette Multi-Column Tabular Recruitment Schedule",
        "filename": "NEW-06_NCSA-Cyber-Security-Recruitment-Rules.pdf",
        "agency": "BGPress / Ministry of Posts, Telecom & ICT",
        "title": "National Cyber Security Agency Recruitment Rules Schedule (Nov 2026)",
        "eval_pages": [1, 2, 3, 4, 5, 6],  # representative rules & initial schedule pages
    },
]


def benchmark_document(resource: dict) -> dict:
    pdf_path = EVAL_DIR / resource["filename"]
    print("\n=======================================================")
    print(f"Benchmarking {resource['id']}: {resource['title']}")
    print(f"Tier: {resource['tier']} | Desc: {resource['difficulty_desc']}")
    print(f"File: {pdf_path}")
    print("=======================================================")

    t0 = time.perf_counter()
    doc = pymupdf.open(pdf_path)
    total_pages = len(doc)
    eval_pages = resource["eval_pages"] or list(range(1, total_pages + 1))

    # 1. Page-level structural analysis
    page_results = []
    total_tables = 0
    total_regions = 0
    detected_scripts = set()
    quality_summaries = []

    for p_num in eval_pages:
        page = doc[p_num - 1]

        # Quality assessment
        qa = assess_image_quality(page, dpi=300)
        qa_dict = qa.to_dict() if qa else {"status": "none"}
        quality_summaries.append(qa_dict)

        # Build word tokens for region routing
        raw_words = page.get_text("words")
        tokens = [
            {
                "text": w[4],
                "conf": 95.0,
                "left": int(w[0]),
                "top": int(w[1]),
                "width": int(max(1, w[2] - w[0])),
                "height": int(max(1, w[3] - w[1])),
                "line_key": (w[5], w[6], w[7]) if len(w) >= 8 else (0, 0, 0),
            }
            for w in raw_words
        ]
        regions = segment_page_into_regions(tokens)
        total_regions += len(regions)
        for r in regions:
            detected_scripts.add(r.script)

        # Table extraction
        tables = extract_tables_from_page(page, page_number=p_num)
        total_tables += len(tables)

        page_results.append({
            "page_number": p_num,
            "quality": qa_dict,
            "region_count": len(regions),
            "table_count": len(tables),
            "tables": [t.to_dict() for t in tables],
        })

    # 2. Run GovDoc-BN pipeline (inspect_pdf)
    ocr_mode = "auto"
    selected_set = set(eval_pages)
    t_pipeline_start = time.perf_counter()
    pipeline_res = inspect_pdf(
        pdf_path,
        expected_language="ben",
        ocr=ocr_mode,
        selected_pages=selected_set,
        enable_two_pass=True,
    )
    pipeline_duration = time.perf_counter() - t_pipeline_start

    # 3. Legal normalization and entity validation
    extracted_text = ""
    for p in pipeline_res.get("pages", []):
        extracted_text += p.get("text", "") + "\n"

    norm_text = normalize_bengali_legal_text(extracted_text)
    entities = validate_legal_entities(norm_text)
    entity_dicts = [e.to_dict() for e in entities]

    total_duration = time.perf_counter() - t0

    result = {
        "id": resource["id"],
        "title": resource["title"],
        "agency": resource["agency"],
        "tier": resource["tier"],
        "difficulty_desc": resource["difficulty_desc"],
        "filename": resource["filename"],
        "file_size_kb": round(pdf_path.stat().st_size / 1024, 1),
        "total_doc_pages": total_pages,
        "evaluated_pages": eval_pages,
        "evaluated_page_count": len(eval_pages),
        "total_duration_sec": round(total_duration, 2),
        "pipeline_duration_sec": round(pipeline_duration, 2),
        "throughput_pages_per_sec": round(len(eval_pages) / max(0.01, total_duration), 2),
        "mean_ocr_confidence": pipeline_res.get("ocr_mean_confidence"),
        "raw_character_count": len(extracted_text),
        "normalized_character_count": len(norm_text),
        "tables_detected": total_tables,
        "regions_detected": total_regions,
        "scripts_detected": sorted(list(detected_scripts)),
        "legal_entities_validated": len(entity_dicts),
        "high_confidence_entities": sum(1 for e in entity_dicts if e["confidence"] >= 0.85),
        "quality_assessments": quality_summaries,
        "pages_detail": page_results,
        "sample_extracted_text": extracted_text[:400].strip(),
        "sample_normalized_text": norm_text[:400].strip(),
        "entity_samples": entity_dicts[:5],
    }

    print(f"Results for {resource['id']}:")
    t_pps = result['throughput_pages_per_sec']
    print(f"   Evaluated: {len(eval_pages)} pages in {total_duration:.2f}s ({t_pps} p/s)")
    print(f"   Characters: {len(norm_text)} | OCR Mean Conf: {result['mean_ocr_confidence']}")
    print(
        f"   Tables: {total_tables} | Regions: {total_regions} | "
        f"Scripts: {result['scripts_detected']}"
    )
    print(f"   Entities: {len(entity_dicts)} (High Conf: {result['high_confidence_entities']})")

    return result


def main():
    print("Starting GovDoc-BN v4 Benchmark on 6 Brand-New Online Resources...")
    all_results = []
    for res in RESOURCES:
        out = benchmark_document(res)
        all_results.append(out)

    out_file = OUT_DIR / "benchmark_new_resources_report.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)

    print(f"\nAll 6 resources evaluated successfully! Report saved to {out_file}")


if __name__ == "__main__":
    main()
