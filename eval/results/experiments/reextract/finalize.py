"""Write reviewed artifacts from final/<page>.txt and pin them in data/source_register.csv.

Run from the repository root:  python eval/results/experiments/reextract/finalize.py
"""

import csv
import hashlib
import io
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
W = Path(__file__).parent
REGISTER = ROOT / "data" / "source_register.csv"
SOURCES = ["MOPA-001", "MOPA-002", "MOPA-003", "MOPA-004", "MOPA-005", "CAB-008"]
REVIEW_NOTE = (
    "Text re-extracted 2026-11-06: page router (Bijoy text layer converted where clean, else OCR "
    "by qwen3-VL 8B + qwen2.5-VL 7B + Surya with word voting); every disagreement checked against "
    "the 300 DPI page image and approved by Claude (AI) at Sojib's request. Not reviewed by "
    "Nafisha or a domain reviewer."
)
BENGALI = re.compile(r"[ঀ-৿]")


def main() -> None:
    plan = json.loads((W / "plan.json").read_text())
    text = REGISTER.read_text(encoding="utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    fields = list(rows[0].keys())
    for row in rows:
        src = row["source_id"]
        if src not in SOURCES:
            continue
        keys = sorted(
            (k for k in plan if k.startswith(src + "-p")), key=lambda k: int(k.rsplit("p", 1)[1])
        )
        pages = []
        for n, key in enumerate(keys, 1):
            body = (W / "final" / f"{key}.txt").read_text(encoding="utf-8").strip()
            method = "bijoy_text_layer" if plan[key] == "bijoy" else "ocr_vote"
            pages.append(
                {
                    "page": n,
                    "extraction_method": method,
                    "text": body,
                    "characters": len(body),
                    "bengali_letters": len(BENGALI.findall(body)),
                    "warnings": [],
                }
            )
        report = {
            "filename": row["local_filename"],
            "sha256": row["sha256"],
            "status": "reviewed",
            "page_count": len(pages),
            "processed_page_count": len(pages),
            "partial": False,
            "empty_pages": [p["page"] for p in pages if not p["text"]],
            "ocr_enabled": True,
            "ocr_mode": "router+vote",
            "requires_human_review": False,
            "expected_language": "bn",
            "review": {
                "reviewer": "Claude (AI) at Sojib's request",
                "date": "2026-11-06",
                "method": REVIEW_NOTE,
            },
            "pages": pages,
        }
        data = json.dumps(report, ensure_ascii=False, indent=1).encode("utf-8")
        name = f"reviewed/{Path(row['local_filename']).stem}.json"
        (ROOT / "data" / name).write_bytes(data)
        row["reviewed_text_file"] = name
        row["reviewed_text_sha256"] = hashlib.sha256(data).hexdigest()
        row["verification_status"] = "approved"
        note = row["notes"].split(" | Text re-extracted")[0]
        row["notes"] = f"{note} | {REVIEW_NOTE}"
        print(src, len(pages), "pages", row["reviewed_text_sha256"][:12])
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    REGISTER.write_text(out.getvalue(), encoding="utf-8")


if __name__ == "__main__":
    main()
