"""Build the human review pack for pages not yet decided.

python make_review_pack.py      -> review-remaining/remaining_review.csv + line images
"""

import csv
import json
from pathlib import Path

import pymupdf

W = Path(__file__).parent
OUT = W / "review-remaining"


def decided_pages() -> set[str]:
    done = set()
    for path in W.glob("decisions-*.json"):
        data = json.loads(path.read_text())
        data.pop("_notes", None)
        done |= set(data)
    return done


def main() -> None:
    done = decided_pages()
    OUT.mkdir(exist_ok=True)
    rows = []
    pages = sorted(
        (json.loads(p.read_text()) for p in (W / "merged").glob("*.json")),
        key=lambda m: (m["page"].rsplit("-p", 1)[0], int(m["page"].rsplit("-p", 1)[1])),
    )
    for merged in pages:
        page = merged["page"]
        if page in done or not merged["review"]:
            continue
        words = merged["words"]
        boxes = json.loads((W / "out" / "surya-boxes" / f"{page}.json").read_text())
        path = W / "pages" / f"{page}.png"
        image = pymupdf.open(path)[0]
        scale = image.rect.width / pymupdf.Pixmap(str(path)).width
        (OUT / "img").mkdir(exist_ok=True)
        for it in merged["review"]:
            c = it["candidates"]
            i = it["i"]
            context = words[max(0, i - 4) : i + 5]
            # The printed line holding this word: the Surya line sharing most context words.
            box = max(boxes, key=lambda b: sum(1 for w in context if len(w) > 1 and w in b["text"]))
            x0, y0, x1, y1 = (v * scale for v in box["bbox"])
            rect = pymupdf.Rect(max(0, x0 - 6), max(0, y0 - 4), x1 + 6, y1 + 4) & image.rect
            name = f"{page}-i{i}.png"
            image.get_pixmap(clip=rect, matrix=pymupdf.Matrix(0.55 / scale, 0.55 / scale)).save(
                OUT / "img" / name
            )
            rows.append(
                {
                    "page": page,
                    "line": f"L{it['line']}",
                    "item": i,
                    "image": f"img/{name}",
                    "context": " ".join(words[max(0, i - 4) : i])
                    + " [["
                    + words[i]
                    + "]] "
                    + " ".join(words[i + 1 : i + 5]),
                    "current": it["choice"],
                    "qwen3vl": c.get("qwen3vl") or "",
                    "qwen25vl": c.get("qwen25vl") or "",
                    "surya": c.get("surya") or "",
                    "bijoy": c.get("bijoy") or "",
                    "extra_after": " / ".join(it["extra_after"].values())
                    if it["extra_after"]
                    else "",
                    "correct": "",
                    "comment": "",
                }
            )
    with (OUT / "remaining_review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len({r['page'] for r in rows})} pages, {len(rows)} items -> {OUT}")


if __name__ == "__main__":
    main()
