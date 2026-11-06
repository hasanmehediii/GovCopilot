"""Evaluation of OCR performance on unseen Bangla, English, and Mixed resources."""

import json
import time
from pathlib import Path

from eval.results.experiments.ocr.score import score_page
from services.ingestion.tesseract_ocr import recognize_image

HERE = Path(__file__).parent


def run_test():
    scenarios = [
        {
            "id": "bangla_pure",
            "title": "Pure Bangla (Cabinet Division Ministerial Protocol Order)",
            "image": HERE / "test_bangla_p1.png",
            "ref": HERE / "ref_bangla.txt",
            "lang": "ben+eng",
        },
        {
            "id": "english_pure",
            "title": "Pure English (Ministry of Public Admin Foreign Leave GO)",
            "image": HERE / "test_english_p1.png",
            "ref": HERE / "ref_english.txt",
            "lang": "ben+eng",
        },
        {
            "id": "bangla_english_mixed",
            "title": "Bangla-English Mixed (Cabinet Division CCDS Standard Specification)",
            "image": HERE / "test_mixed_p1.png",
            "ref": HERE / "ref_mixed.txt",
            "lang": "ben+eng",
        },
    ]

    results = {}

    print("=" * 80)
    print("GovCopilot Multilingual OCR Benchmark: Bangla | English | Bangla-English Mixed")
    print("=" * 80)

    for sc in scenarios:
        img_bytes = sc["image"].read_bytes()
        ref_text = sc["ref"].read_text(encoding="utf-8")

        t0 = time.perf_counter()
        ocr_res = recognize_image(img_bytes, language=sc["lang"], dpi=300)
        latency = round(time.perf_counter() - t0, 3)

        hyp_text = ocr_res["text"]

        # Save extracted outputs
        (HERE / f"{sc['id']}_extracted.txt").write_text(hyp_text, encoding="utf-8")

        # Score against ground truth
        scores = score_page(ref_text, hyp_text)

        result_entry = {
            "title": sc["title"],
            "language_mode": sc["lang"],
            "latency_seconds": latency,
            "mean_confidence": ocr_res["mean_confidence"],
            "word_count": ocr_res["word_count"],
            "char_accuracy": round((1.0 - scores["cer"]) * 100, 2),
            "cer": round(scores["cer"], 4),
            "wer": round(scores["wer"], 4),
            "bow_f1": round(scores["bow"], 4),
            "numbers_exact_pct": round(scores["num"] * 100, 1),
            "extra_numbers": scores["extra"],
        }
        results[sc["id"]] = result_entry

        print(f"\nScenario: {sc['title']}")
        print(f"  * Mean Confidence: {result_entry['mean_confidence']}% | Latency: {latency}s")
        print(f"  * Character Accuracy: {result_entry['char_accuracy']}% "
              f"(CER: {result_entry['cer']})")
        print(f"  * Word Error Rate (WER): {result_entry['wer']*100:.2f}%")
        print(f"  * Retrieval Fidelity (BoW-F1): {result_entry['bow_f1']}")
        print(f"  * Legal Numbers Exact: {result_entry['numbers_exact_pct']}% | "
              f"Extra: {result_entry['extra_numbers']}")

    summary_path = HERE / "multilingual_benchmark_results.json"
    summary_path.write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nSaved summary to {summary_path.name}")


if __name__ == "__main__":
    run_test()
