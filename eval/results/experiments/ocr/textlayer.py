"""Text-layer extraction with Bijoy (SutonnyMJ-style) to Unicode conversion per span.

Usage: python textlayer.py <out_dir> [--reorder]
--reorder also moves visually ordered pre-base vowel signs (ি ে ৈ) after their consonant,
a common defect of broken Unicode text layers.
"""

import glob
import json
import re
import sys
from pathlib import Path

import pymupdf
from bijoytounicode import bijoy2unicode

E = Path(__file__).parent
BENGALI = re.compile(r"[ঀ-৿]")
# Bijoy text is ASCII/Latin-1 bytes: these marks, or runs of Latin letters, signal it.
BIJOY_MARKS = re.compile(r"[‡†ˆ¨©¯³Ö÷¶Š•ª¤¦§«»¬®°±²´µ·¸¹º¼½¾¿À-ÿ~`]|[A-Za-z]{2,}")
LATIN_FONTS = ("times", "arial", "calibri", "helvetica", "cambria", "verdana")


def is_bijoy(span) -> bool:
    font, text = span["font"].lower(), span["text"]
    if BENGALI.search(text):
        return False
    if "mj" in font or "sutonny" in font:
        return True
    if any(name in font for name in LATIN_FONTS):
        return False
    return bool(BIJOY_MARKS.search(text))


PRE = "িেৈ"
CONS = "কখগঘঙচছজঝঞটঠডঢণতথদধনপফবভমযরলশষসহড়ঢ়য়ৎ"


def reorder(text: str) -> str:
    """ "িক" (vowel sign before its consonant or conjunct) -> "কি"."""
    return re.sub(rf"([{PRE}])((?:[{CONS}]়?্)*[{CONS}]়?)", r"\2\1", text)


def extract(page, clip, do_reorder: bool) -> str:
    lines = []
    for block in page.get_text("dict", clip=clip, sort=True)["blocks"]:
        for line in block.get("lines", []):
            parts = []
            for span in line["spans"]:
                text = span["text"]
                if is_bijoy(span):
                    text = bijoy2unicode(
                        text.replace("ÿ", "¶")
                    )  # SutonnyMJ ক্ষ variant the library misses
                elif do_reorder and BENGALI.search(text):
                    text = reorder(text)
                parts.append(text)
            lines.append("".join(parts))
    return "\n".join(lines)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    bands = json.load(open(E / "bands.json"))
    for key, (y0, y1) in bands.items():
        src, p = key.rsplit("-p", 1)
        page = pymupdf.open(glob.glob(f"data/raw/{src}-*.pdf")[0])[int(p) - 1]
        r = page.rect
        clip = pymupdf.Rect(0.04 * r.width, y0 * r.height, 0.96 * r.width, y1 * r.height)
        (out / f"{key}.txt").write_text(
            extract(page, clip, "--reorder" in sys.argv), encoding="utf-8"
        )
