"""Score extracted text against the hand-made reference bands.

Usage: python score.py <method_dir> [<method_dir> ...]
Each method dir holds <page>.txt files named like the files in ref/.

Metrics per page and overall (character-weighted):
  cer   character error rate (edit distance / reference length), reading order matters
  wer   word error rate
  bow   bag-of-words F1, ignores reading order (layout differences do not count)
  num   share of reference numbers (Bangla or ASCII digit runs) found exactly, as a multiset
  extra numbers in the output that are not in the reference (invented or misread)
"""

import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "`": "'"})
DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
NUMBER = re.compile(r"[0-9০-৯]+")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(QUOTES)
    text = text.replace("‌", "").replace("‍", "")  # ZWNJ/ZWJ carry no content here
    return " ".join(text.split())


def distance(a, b) -> int:
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def numbers(text: str) -> Counter:
    return Counter(match.translate(DIGITS) for match in NUMBER.findall(text))


def score_page(ref: str, hyp: str) -> dict:
    ref, hyp = normalize(ref), normalize(hyp)
    rw, hw = ref.split(), hyp.split()
    common = sum((Counter(rw) & Counter(hw)).values())
    precision = common / len(hw) if hw else 0.0
    recall = common / len(rw) if rw else 0.0
    rn, hn = numbers(ref), numbers(hyp)
    return {
        "chars": len(ref),
        "cer": distance(ref, hyp) / len(ref),
        "wer": distance(rw, hw) / len(rw),
        "bow": 2 * precision * recall / (precision + recall) if common else 0.0,
        "num": sum((rn & hn).values()) / max(1, sum(rn.values())),
        "extra": sum((hn - rn).values()),
    }


def score_method(method_dir: Path) -> tuple[dict, dict]:
    pages = {}
    for ref_file in sorted((HERE / "ref").glob("*.txt")):
        hyp_file = method_dir / ref_file.name
        hyp = hyp_file.read_text(encoding="utf-8") if hyp_file.exists() else ""
        pages[ref_file.stem] = score_page(ref_file.read_text(encoding="utf-8"), hyp)
    total = sum(p["chars"] for p in pages.values())
    overall = {
        k: sum(p[k] * p["chars"] for p in pages.values()) / total
        for k in ("cer", "wer", "bow", "num")
    }
    overall["extra"] = sum(p["extra"] for p in pages.values())
    return overall, pages


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        overall, pages = score_method(Path(arg))
        print(
            f"== {arg}: CER {overall['cer']:.3f}  WER {overall['wer']:.3f}  "
            f"BoW-F1 {overall['bow']:.3f}  numbers {overall['num']:.3f}  "
            f"extra-numbers {overall['extra']}"
        )
        for name, p in pages.items():
            print(
                f"   {name:14} CER {p['cer']:.3f}  WER {p['wer']:.3f}  BoW {p['bow']:.3f}  "
                f"num {p['num']:.2f}  extra {p['extra']}"
            )
