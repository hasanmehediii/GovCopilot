"""Combine reviewer decisions, apply them, and check the 7 reference bands.

python qa.py   (run with the project venv from this folder)
"""

import difflib
import json
import subprocess
import sys
from pathlib import Path

W = Path(__file__).parent
OCR = W.parent / "ocr"
sys.path.insert(0, str(OCR))
from score import normalize, score_page  # noqa: E402

combined, notes = {}, {}
for path in sorted(W.glob("decisions-*.json")):
    data = json.loads(path.read_text())
    notes.update(data.pop("_notes", {}) or {})
    for page, changes in data.items():
        combined.setdefault(page, {}).update(changes)
(W / "decisions.json").write_text(json.dumps(combined, ensure_ascii=False, indent=1))
print("pages with decisions:", len(combined), "changes:", sum(len(v) for v in combined.values()))
subprocess.run([sys.executable, str(W / "merge.py"), "apply"], check=True)

# Score each reference band against the matching span of the final page text.
total_chars = total_err = 0
for ref_file in sorted((OCR / "ref").glob("*.txt")):
    ref = normalize(ref_file.read_text()).split()
    final = normalize((W / "final" / ref_file.name).read_text()).split()
    blocks = [
        b
        for b in difflib.SequenceMatcher(None, ref, final, autojunk=False).get_matching_blocks()
        if b.size >= 2
    ]
    start = max(0, blocks[0].b - blocks[0].a)
    end = blocks[-1].b + blocks[-1].size + (len(ref) - blocks[-1].a - blocks[-1].size)
    s = score_page(" ".join(ref), " ".join(final[start:end]))
    total_chars += s["chars"]
    total_err += s["cer"] * s["chars"]
    diffs = [
        (" ".join(ref[a1:a2]), " ".join(final[start:end][b1:b2]))
        for op, a1, a2, b1, b2 in difflib.SequenceMatcher(
            None, ref, final[start:end], autojunk=False
        ).get_opcodes()
        if op != "equal"
    ]
    print(
        f"{ref_file.stem:14} CER {s['cer']:.4f} WER {s['wer']:.4f} "
        f"numbers {s['num']:.2f}  diffs: {diffs[:6]}"
    )
print(f"OVERALL CER {total_err / total_chars:.4f}")
print("notes:", json.dumps(notes, ensure_ascii=False, indent=1)[:3000])
