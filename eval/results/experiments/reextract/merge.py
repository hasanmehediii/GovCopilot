"""Merge three OCR engines (and the Bijoy text layer where trusted) into reviewed page text.

  python merge.py build [<page>...]   vote; write merged/<page>.json and review/<page>.png
  python merge.py apply               apply decisions.json to merged pages -> final/<page>.txt

Policy per pivot word (pivot = Bijoy text layer when the page router trusts it, else qwen3-VL):
  - all engines agree                                   -> accept
  - Surya agrees with the winning word, no digits in it  -> accept (independent error families)
  - anything else (digits, VLMs vs Surya, all differ,
    gaps where another engine read extra words)         -> human review
"""

import difflib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pymupdf

W = Path(__file__).parent
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "৷": "।", "|": "।"})
DIGIT = re.compile(r"[0-9০-৯]")
ENGINES = ("qwen3vl", "qwen25vl", "surya")


def norm(word: str) -> str:
    return unicodedata.normalize("NFC", word).translate(QUOTES).replace("‌", "").replace("‍", "")


def tokens(text: str) -> list[str]:
    return [norm(w) for w in text.split()]


def read(engine: str, page: str) -> str:
    path = W / "out" / engine / f"{page}.txt"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def align(pivot: list[str], other: list[str]):
    """Per pivot index: the other engine's word or None; and extra words the pivot lacks."""
    aligned, extra = [None] * len(pivot), {}
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(
        None, pivot, other, autojunk=False
    ).get_opcodes():
        if op == "equal" or (op == "replace" and a2 - a1 == b2 - b1):
            for i in range(a2 - a1):
                aligned[a1 + i] = other[b1 + i]
        elif op == "replace" and a2 - a1 == 1:
            aligned[a1] = " ".join(other[b1:b2])
        elif op == "insert":
            extra[max(0, a1 - 1)] = " ".join(other[b1:b2])
    return aligned, extra


def build(page: str, pivot_engine: str) -> dict:
    engines = [e for e in ENGINES if e != pivot_engine]
    pivot_lines = [ln for ln in read(pivot_engine, page).splitlines() if ln.strip()]
    pivot, line_of = [], []
    for n, line in enumerate(pivot_lines):
        for w in tokens(line):
            pivot.append(w)
            line_of.append(n)
    columns, extras = {}, {}
    for engine in engines:
        columns[engine], extra = align(pivot, tokens(read(engine, page)))
        for i, text in extra.items():
            extras.setdefault(i, {})[engine] = text
    words, items = [], []
    for i, word in enumerate(pivot):
        cands = {pivot_engine: word, **{e: columns[e][i] for e in engines}}
        present = [c for c in cands.values() if c is not None]
        counts = Counter(present)
        best, n = counts.most_common(1)[0]
        if n == counts[word]:
            best = word
        unanimous = len(counts) == 1 and len(present) == len(cands)
        surya_backs = n >= 2 and cands.get("surya") == best and not DIGIT.search(best)
        if (
            pivot_engine == "bijoy"
        ):  # trusted exact layer: review only if both OCR engines agree against it
            others = [cands[e] for e in engines]
            auto = not (others[0] is not None and others[0] == others[1] != word)
            best = word if auto else best
        else:
            auto = unanimous or surya_backs
        if i in extras:
            auto = False
        words.append(best)
        if not auto:
            items.append(
                {
                    "i": i,
                    "line": line_of[i],
                    "choice": best,
                    "candidates": cands,
                    "extra_after": extras.get(i, {}),
                }
            )
    lines = [[] for _ in pivot_lines]
    for i, w in enumerate(words):
        lines[line_of[i]].append(w)
    return {
        "page": page,
        "pivot": pivot_engine,
        "lines": [" ".join(x) for x in lines],
        "words": words,
        "line_of": line_of,
        "review": items,
    }


def review_sheet(page: str, merged: dict, per_sheet: int = 5) -> None:
    """Crop the page lines that hold review items into review/<page>-<k>.png (labelled L<n>)
    and write review/<page>.txt listing every item with the engines' readings."""
    boxes_file = W / "out" / "surya-boxes" / f"{page}.json"
    if not merged["review"]:
        return
    boxes = json.loads(boxes_file.read_text()) if boxes_file.exists() else []
    path = W / "pages" / f"{page}.png"
    image = pymupdf.open(path)[0]
    scale = image.rect.width / pymupdf.Pixmap(str(path)).width  # points per pixel
    zoom = pymupdf.Matrix(1 / scale, 1 / scale)
    (W / "review").mkdir(exist_ok=True)
    lines = sorted({it["line"] for it in merged["review"]})
    crops = []
    for n in lines:
        text = merged["lines"][n]
        if not boxes:
            continue
        box = max(boxes, key=lambda b: difflib.SequenceMatcher(None, text, b["text"]).ratio())
        x0, y0, x1, y1 = (v * scale for v in box["bbox"])
        rect = pymupdf.Rect(
            max(0, x0 - 5), max(0, y0 - 4), min(image.rect.x1, x1 + 5), min(image.rect.y1, y1 + 4)
        )
        if rect.width >= 3 and rect.height >= 3:
            crops.append((n, image.get_pixmap(clip=rect, matrix=zoom)))
    for k in range(0, len(crops), per_sheet):
        chunk = crops[k : k + per_sheet]
        width = max(p.width for _, p in chunk) + 160
        height = sum(p.height + 16 for _, p in chunk)
        doc = pymupdf.open()
        sheet = doc.new_page(width=width, height=height)
        y = 0
        for n, pix in chunk:
            sheet.insert_text((8, y + pix.height / 2 + 14), f"L{n}", fontsize=40)
            sheet.insert_image(pymupdf.Rect(150, y, 150 + pix.width, y + pix.height), pixmap=pix)
            y += pix.height + 16
        sheet.get_pixmap().save(W / "review" / f"{page}-{k // per_sheet}.png")
    out = []
    for n in lines:
        out.append(f"L{n}: {merged['lines'][n]}")
        for it in (x for x in merged["review"] if x["line"] == n):
            c = it["candidates"]
            reading = " | ".join(f"{e}={c.get(e)!s}" for e in c)
            extra = f"  EXTRA-AFTER: {it['extra_after']}" if it["extra_after"] else ""
            out.append(f"   #{it['i']} choice={it['choice']}  [{reading}]{extra}")
    (W / "review" / f"{page}.txt").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cmd = sys.argv[1]
    plan = json.loads((W / "plan.json").read_text())  # page -> pivot engine
    (W / "merged").mkdir(exist_ok=True)
    if cmd == "build":
        total = flagged = 0
        for page in sys.argv[2:] or sorted(plan):
            merged = build(page, plan[page])
            (W / "merged" / f"{page}.json").write_text(
                json.dumps(merged, ensure_ascii=False, indent=1)
            )
            review_sheet(page, merged)
            total += len(merged["words"])
            flagged += len(merged["review"])
        print(f"words {total}, review items {flagged} ({flagged / max(1, total):.1%})")
    elif cmd == "apply":
        decisions = json.loads((W / "decisions.json").read_text())
        (W / "final").mkdir(exist_ok=True)
        for path in sorted((W / "merged").glob("*.json")):
            merged = json.loads(path.read_text())
            words = list(merged["words"])
            for i, value in decisions.get(merged["page"], {}).items():
                words[int(i)] = value  # "" deletes a word; a value with spaces adds words
            lines = [[] for _ in merged["lines"]]
            for i, w in enumerate(words):
                if w:
                    lines[merged["line_of"][i]].append(w)
            (W / "final" / f"{merged['page']}.txt").write_text(
                "\n".join(" ".join(x) for x in lines) + "\n"
            )
        print("applied")
