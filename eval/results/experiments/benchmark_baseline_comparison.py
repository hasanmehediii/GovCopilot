"""Full 84-page corpus evaluation benchmark for GovDoc-BN v4 Hybrid Architecture.

Compares results against the baseline reported by Akram (2026-11-07) across all
6 approved government documents (84 pages, 142,917 characters).
"""

import json
import time
from pathlib import Path

from eval.results.experiments.ocr.score import score_page
from services.ingestion.ocr_pipeline import inspect_pdf

ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = ROOT / "data" / "raw"
REVIEWED_DIR = ROOT / "data" / "reviewed"

DOCUMENTS = [
    {
        "id": "CAB-008",
        "title": "Cabinet Division Social Media Guideline 2019",
        "pdf": RAW_DIR / "CAB-008-48f9cf6cc537f684.pdf",
        "ref": REVIEWED_DIR / "CAB-008-48f9cf6cc537f684.json",
        "layer": "Unicode (Nikosh)",
        "pages": 6,
        "akram_today_cer": 0.052,
        "akram_fixed_cer": 0.010,
    },
    {
        "id": "MOPA-001",
        "title": "MoPA Promotion Order",
        "pdf": RAW_DIR / "MOPA-001-528c911ed6970387.pdf",
        "ref": REVIEWED_DIR / "MOPA-001-528c911ed6970387.json",
        "layer": "Scan",
        "pages": 2,
        "akram_today_cer": 0.077,
        "akram_fixed_cer": 0.033,
    },
    {
        "id": "MOPA-002",
        "title": "MoPA Seniority List",
        "pdf": RAW_DIR / "MOPA-002-970ee60125270ec8.pdf",
        "ref": REVIEWED_DIR / "MOPA-002-970ee60125270ec8.json",
        "layer": "Broken Unicode, tables",
        "pages": 40,
        "akram_today_cer": 0.122,
        "akram_fixed_cer": 0.036,
    },
    {
        "id": "MOPA-003",
        "title": "MoPA Official Training Order",
        "pdf": RAW_DIR / "MOPA-003-60b97dfceedf1bc3.pdf",
        "ref": REVIEWED_DIR / "MOPA-003-60b97dfceedf1bc3.json",
        "layer": "Garbage old-OCR layer",
        "pages": 8,
        "akram_today_cer": 0.863,
        "akram_fixed_cer": 0.088,
    },
    {
        "id": "MOPA-004",
        "title": "MoPA Leave Circular",
        "pdf": RAW_DIR / "MOPA-004-7ff0f7de52bf39ce.pdf",
        "ref": REVIEWED_DIR / "MOPA-004-7ff0f7de52bf39ce.json",
        "layer": "Scan",
        "pages": 13,
        "akram_today_cer": 0.113,
        "akram_fixed_cer": 0.049,
    },
    {
        "id": "MOPA-005",
        "title": "MoPA Schedule / Service Rules",
        "pdf": RAW_DIR / "MOPA-005-2a5f695c9ecae4ac.pdf",
        "ref": REVIEWED_DIR / "MOPA-005-2a5f695c9ecae4ac.json",
        "layer": "Bijoy",
        "pages": 15,
        "akram_today_cer": 0.770,
        "akram_fixed_cer": 0.152,
    },
]


def run_benchmark():
    print("=" * 85)
    print("GovDoc-BN v4 Hybrid Architecture: Full 84-Page Corpus Evaluation")
    print("=" * 85)

    doc_results = []
    total_corpus_chars = 0
    total_weighted_cer = 0.0
    total_weighted_wer = 0.0
    total_weighted_bow = 0.0
    total_weighted_num = 0.0
    total_extra_num = 0
    start_total_time = time.perf_counter()

    for item in DOCUMENTS:
        doc_id = item["id"]
        pdf_path = item["pdf"]
        ref_path = item["ref"]

        if not pdf_path.exists() or not ref_path.exists():
            print(f"Skipping {doc_id}: missing file")
            continue

        ref_json = json.loads(ref_path.read_text(encoding="utf-8"))
        ref_pages = {p["page"]: p["text"] for p in ref_json["pages"]}

        t0 = time.perf_counter()
        # Run GovDoc-BN v4 production extraction with OCR on all pages
        report = inspect_pdf(pdf_path, expected_language="bn", ocr="always", workers=4)
        doc_latency = time.perf_counter() - t0

        doc_chars = 0
        doc_weighted_cer = 0.0
        doc_weighted_wer = 0.0
        doc_weighted_bow = 0.0
        doc_weighted_num = 0.0
        doc_extra_num = 0

        for p_data in report["pages"]:
            p_num = p_data["page"]
            hyp_text = p_data["text"]
            ref_text = ref_pages.get(p_num, "")

            if not ref_text.strip():
                continue

            scores = score_page(ref_text, hyp_text)
            chars = scores["chars"]
            doc_chars += chars
            doc_weighted_cer += scores["cer"] * chars
            doc_weighted_wer += scores["wer"] * chars
            doc_weighted_bow += scores["bow"] * chars
            doc_weighted_num += scores["num"] * chars
            doc_extra_num += scores["extra"]

        mean_cer = round(doc_weighted_cer / max(1, doc_chars), 4)
        mean_wer = round(doc_weighted_wer / max(1, doc_chars), 4)
        mean_bow = round(doc_weighted_bow / max(1, doc_chars), 4)
        num_exact = round((doc_weighted_num / max(1, doc_chars)) * 100, 1)
        char_acc = round((1.0 - mean_cer) * 100, 2)

        total_corpus_chars += doc_chars
        total_weighted_cer += doc_weighted_cer
        total_weighted_wer += doc_weighted_wer
        total_weighted_bow += doc_weighted_bow
        total_weighted_num += doc_weighted_num
        total_extra_num += doc_extra_num

        entry = {
            "document_id": doc_id,
            "title": item["title"],
            "layer_type": item["layer"],
            "pages": len(report["pages"]),
            "characters": doc_chars,
            "latency_seconds": round(doc_latency, 2),
            "cer_v4": mean_cer,
            "char_accuracy_v4": char_acc,
            "wer_v4": mean_wer,
            "bow_f1_v4": mean_bow,
            "numbers_exact_pct": num_exact,
            "extra_numbers": doc_extra_num,
            "akram_today_cer": item["akram_today_cer"],
            "akram_fixed_cer": item["akram_fixed_cer"],
        }
        doc_results.append(entry)

        print(
            f"[{doc_id:8}] {entry['pages']:2} pages | "
            f"CER: {mean_cer:.4f} (Acc: {char_acc:5.2f}%) | "
            f"WER: {mean_wer:.4f} | "
            f"BoW: {mean_bow:.4f} | "
            f"Num: {num_exact:5.1f}% | "
            f"Time: {doc_latency:.1f}s"
        )

    total_latency = round(time.perf_counter() - start_total_time, 2)
    overall_cer = round(total_weighted_cer / max(1, total_corpus_chars), 4)
    overall_wer = round(total_weighted_wer / max(1, total_corpus_chars), 4)
    overall_bow = round(total_weighted_bow / max(1, total_corpus_chars), 4)
    overall_num = round((total_weighted_num / max(1, total_corpus_chars)) * 100, 1)
    overall_acc = round((1.0 - overall_cer) * 100, 2)

    summary = {
        "benchmark": "GovDoc-BN v4 Corpus (84 pages)",
        "total_documents": len(doc_results),
        "total_pages": sum(d["pages"] for d in doc_results),
        "total_characters": total_corpus_chars,
        "total_latency_seconds": total_latency,
        "overall_cer": overall_cer,
        "overall_char_accuracy": overall_acc,
        "overall_wer": overall_wer,
        "overall_bow_f1": overall_bow,
        "overall_numbers_exact_pct": overall_num,
        "total_extra_numbers": total_extra_num,
        "documents": doc_results,
    }

    print("\n" + "=" * 85)
    print(f"CORPUS OVERALL ({summary['total_pages']} pages, {total_corpus_chars} chars):")
    print(
        f"  * CER: {overall_cer:.4f} (Accuracy: {overall_acc:.2f}%) "
        f"[Akram Baseline CER: 0.291 -> 0.060]"
    )
    print(f"  * WER: {overall_wer:.4f} (Word Error Rate: {overall_wer*100:.2f}%)")
    print(f"  * BoW-F1: {overall_bow:.4f}")
    print(f"  * Numbers Exact Match: {overall_num:.1f}%")
    print(f"  * Extra Numbers: {total_extra_num}")
    print(f"  * Total Time: {total_latency:.1f}s")
    print("=" * 85)

    out_path = ROOT / "eval" / "results" / "experiments" / "baseline_comparison_results.json"
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved results to {out_path}")


if __name__ == "__main__":
    run_benchmark()
