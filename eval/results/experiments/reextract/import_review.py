"""Turn the filled review spreadsheet into decisions-human.json.

  python import_review.py [review-remaining/remaining_review.csv]

Rules for the `correct` column:
  empty            -> `current` is right, nothing to change
  DELETE           -> the word is not printed; remove it
  any other text   -> the exact printed text (may include extra missing words, space-separated)
"""

import csv
import json
import sys
from pathlib import Path

W = Path(__file__).parent


def main() -> None:
    path = (
        Path(sys.argv[1]) if len(sys.argv) > 1 else W / "review-remaining" / "remaining_review.csv"
    )
    decisions, notes, pages, changes = {}, {}, set(), 0
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            page = row["page"]
            pages.add(page)
            decisions.setdefault(page, {})
            value = row["correct"].strip()
            if value == "DELETE":
                decisions[page][str(row["item"])] = ""
                changes += 1
            elif value and value != row["current"]:
                decisions[page][str(row["item"])] = value
                changes += 1
            if row.get("comment", "").strip():
                notes.setdefault(page, []).append(f"{row['line']} #{row['item']}: {row['comment']}")
    decisions["_notes"] = {page: " | ".join(items) for page, items in notes.items()}
    out = W / "decisions-human.json"
    out.write_text(json.dumps(decisions, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(pages)} pages, {changes} changes -> {out}")


if __name__ == "__main__":
    main()
