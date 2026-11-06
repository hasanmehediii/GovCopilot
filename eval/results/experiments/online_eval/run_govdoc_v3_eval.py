"""GovDoc-BN v3 Benchmark Evaluation across Bangla, English, and Mixed Scenarios."""

import json
import time
from pathlib import Path

import pymupdf

from eval.results.experiments.ocr.score import score_page
from services.ingestion.ocr_pipeline import inspect_pdf
from services.ingestion.table_extractor import extract_page_with_table_awareness

HERE = Path(__file__).parent


def run_benchmark():
    scenarios = [
        {
            "id": "scenario_1_bangla",
            "title": "Scenario 1: Pure Bangla Ministerial Protocol (Cabinet Division)",
            "pdf": HERE / "online_circular_1.pdf",
            "page_num": 1,
            "ref": HERE / "ref_bangla.txt",
            "type": "scanned_text",
        },
        {
            "id": "scenario_2_english",
            "title": "Scenario 2: Pure English Government Order (MoPA / DPP Notice 1653)",
            "pdf": HERE / "english_notice.pdf",
            "page_num": 1,
            "ref": HERE / "ref_english.txt",
            "type": "scanned_order",
        },
        {
            "id": "scenario_3_mixed_table",
            "title": "Scenario 3: Bangla-English Mixed Table (CCDS Technical Specification)",
            "pdf": Path("data/raw/CAB-010-79274dd4e803bf3b.pdf"),
            "page_num": 6,
            "ref": HERE / "ref_mixed.txt",
            "type": "vector_table",
        },
    ]

    results = {}

    print("=" * 85)
    print("GovDoc-BN v3 Adaptive, Evidence-Gated Evaluation Benchmark")
    print("=" * 85)

    for sc in scenarios:
        pdf_path = sc["pdf"]
        ref_text = sc["ref"].read_text(encoding="utf-8")
        doc = pymupdf.open(pdf_path)
        page = doc[sc["page_num"] - 1]

        t0 = time.perf_counter()

        if sc["type"] == "vector_table":
            # GovDoc-BN v3 Table Intelligence with cell-level script gating
            extracted_md = extract_page_with_table_awareness(
                page,
                page_number=sc["page_num"],
                format_mode="markdown",
            )
            extracted_txt = extract_page_with_table_awareness(
                page,
                page_number=sc["page_num"],
                format_mode="text",
            )
            # Save markdown representation
            (HERE / f"{sc['id']}_v3_table.md").write_text(extracted_md["text"], encoding="utf-8")
            hyp_text = extracted_txt["text"]
            table_count = extracted_md["table_count"]
            detected_script = "mixed"
            has_stamp = False
            has_sig = False
        else:
            # GovDoc-BN v3 Full Pipeline with script gating & stamp/signature isolation
            report = inspect_pdf(pdf_path, ocr="always", selected_pages={sc["page_num"]})
            page_data = report["pages"][0]
            hyp_text = page_data["text"]
            table_count = page_data.get("table_count", 0)
            detected_script = page_data.get("detected_script", "unknown")
            has_stamp = page_data.get("has_stamp", False)
            has_sig = page_data.get("has_signature", False)

        latency = round(time.perf_counter() - t0, 3)

        # Save output
        (HERE / f"{sc['id']}_v3_extracted.txt").write_text(hyp_text, encoding="utf-8")

        # Score against reference
        scores = score_page(ref_text, hyp_text)

        entry = {
            "title": sc["title"],
            "latency_seconds": latency,
            "detected_script": detected_script,
            "table_count": table_count,
            "has_stamp": has_stamp,
            "has_signature": has_sig,
            "char_accuracy": round((1.0 - scores["cer"]) * 100, 2),
            "cer": round(scores["cer"], 4),
            "wer": round(scores["wer"], 4),
            "bow_f1": round(scores["bow"], 4),
            "numbers_exact_pct": round(scores["num"] * 100, 1),
            "extra_numbers": scores["extra"],
        }
        results[sc["id"]] = entry

        print(f"\n[{entry['title']}]")
        print(f"  * Detected Script: {entry['detected_script']} | Tables: {entry['table_count']}")
        print(
            f"  * Stamp Detected: {entry['has_stamp']} | "
            f"Signature Detected: {entry['has_signature']}"
        )
        print(f"  * Latency: {entry['latency_seconds']}s")
        print(f"  * Character Accuracy: {entry['char_accuracy']}% (CER: {entry['cer']})")
        print(f"  * Word Error Rate: {entry['wer']*100:.2f}%")
        print(f"  * Retrieval Fidelity (BoW-F1): {entry['bow_f1']}")
        print(
            f"  * Legal Numbers Exact Match: {entry['numbers_exact_pct']}% "
            f"(Spurious: {entry['extra_numbers']})"
        )

    out_file = HERE / "govdoc_v3_benchmark_results.json"
    out_file.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n" + "=" * 85)
    print(f"Benchmark completed successfully. Results saved to {out_file.name}")


if __name__ == "__main__":
    run_benchmark()
