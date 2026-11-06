"""Cut the part of a full-page OCR output that corresponds to the reference band."""

import difflib
import sys
from pathlib import Path

from score import normalize

E = Path(__file__).parent
src, dst = E / "out" / sys.argv[1], E / "out" / sys.argv[2]
dst.mkdir(parents=True, exist_ok=True)
for ref_file in sorted((E / "ref").glob("*.txt")):
    ref = normalize(ref_file.read_text()).split()
    full = normalize((src / ref_file.name).read_text().replace("৷", "।")).split()
    blocks = [
        b
        for b in difflib.SequenceMatcher(None, ref, full, autojunk=False).get_matching_blocks()
        if b.size >= 2
    ]
    start = blocks[0].b - blocks[0].a if blocks else 0
    end = (
        blocks[-1].b + blocks[-1].size + (len(ref) - blocks[-1].a - blocks[-1].size)
        if blocks
        else 0
    )
    (dst / ref_file.name).write_text(" ".join(full[max(0, start) : end]))
