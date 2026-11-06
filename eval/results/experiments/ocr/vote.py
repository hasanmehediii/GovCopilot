"""Combine several OCR outputs by word-level voting and flag disagreements.

Usage: python vote.py <out_name> <pivot_method> <method> [<method> ...]

Each other method is aligned to the pivot word by word (difflib). For every pivot word the
candidates are the pivot word and the aligned word of each other method; the most common
candidate wins (ties keep the pivot). A word is "flagged" when the engines do not all agree,
which is what a human reviewer would be shown.

Writes out/<out_name>/<page>.txt and out/<out_name>/<page>.flags.json, then reports how many
reference errors remain in unflagged words (errors a reviewer would never see).
"""

import difflib
import json
import sys
from collections import Counter
from pathlib import Path

from score import normalize, score_method

E = Path(__file__).parent
CLEANUP = str.maketrans({"৷": "।", "|": "।"})


def words(method: str, page: str) -> list[str]:
    path = E / "out" / method / f"{page}.txt"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    return normalize(text.translate(CLEANUP)).split()


def vote(pivot: list[str], others: list[list[str]]) -> tuple[list[str], list[bool]]:
    options = [[w] for w in pivot]
    gap_flags = [False] * len(pivot)  # another engine read text here that the pivot lacks
    for other in others:
        aligned = [None] * len(pivot)
        matcher = difflib.SequenceMatcher(None, pivot, other, autojunk=False)
        for op, a1, a2, b1, b2 in matcher.get_opcodes():
            if op == "equal" or (op == "replace" and a2 - a1 == b2 - b1):
                for i in range(a2 - a1):
                    aligned[a1 + i] = other[b1 + i]
            elif op == "replace":  # unequal spans: give each pivot word the span text, best effort
                for i in range(a1, a2):
                    aligned[i] = " ".join(other[b1:b2]) if a2 - a1 == 1 else None
            elif op == "insert":  # pivot may have dropped text: flag both neighbours of the gap
                for i in (a1 - 1, a1):
                    if 0 <= i < len(pivot):
                        gap_flags[i] = True
        for i, word in enumerate(aligned):
            options[i].append(word)
    result, flags = [], []
    for i, candidates in enumerate(options):
        present = [c for c in candidates if c is not None]
        counts = Counter(present)
        best, n = counts.most_common(1)[0]
        if n == counts[pivot[i]]:
            best = pivot[i]
        result.append(best)
        flags.append(gap_flags[i] or len(counts) > 1 or len(present) < len(candidates))
    return result, flags


def hidden_errors(ref: list[str], result: list[str], flags: list[bool]) -> tuple[int, int]:
    """Reference words that come out wrong or missing without a flag nearby."""

    def flagged(j1, j2):  # any flag on the output span or its immediate neighbours
        return any(flags[j] for j in range(max(0, j1 - 1), min(len(flags), j2 + 1)))

    hidden = errors = 0
    matcher = difflib.SequenceMatcher(None, ref, result, autojunk=False)
    for op, a1, a2, b1, b2 in matcher.get_opcodes():
        if op == "equal":
            continue
        n = max(a2 - a1, b2 - b1)
        errors += n
        if op == "delete":  # reference text missing from the output
            hidden += 0 if flagged(b1, b1) else n
        else:
            hidden += sum(1 for j in range(b1, b2) if not flags[j])
            if a2 - a1 > b2 - b1 and not flagged(b1, b2):
                hidden += (a2 - a1) - (b2 - b1)
    return hidden, errors


if __name__ == "__main__":
    name, pivot, *rest = sys.argv[1:]
    out = E / "out" / name
    out.mkdir(parents=True, exist_ok=True)
    flagged_total = words_total = hidden_total = error_total = ref_words = 0
    for ref_file in sorted((E / "ref").glob("*.txt")):
        page = ref_file.stem
        if len(rest) == 0 and (E / "out" / pivot / f"{page}.flags.json").exists():
            result = words(pivot, page)
            flags = json.loads((E / "out" / pivot / f"{page}.flags.json").read_text()) or [
                False
            ] * len(result)
        else:
            result, flags = vote(words(pivot, page), [words(m, page) for m in rest])
            (out / f"{page}.txt").write_text(" ".join(result), encoding="utf-8")
            (out / f"{page}.flags.json").write_text(json.dumps(flags), encoding="utf-8")
        ref = normalize(ref_file.read_text(encoding="utf-8")).split()
        hidden, errors = hidden_errors(ref, result, flags)
        hidden_total += hidden
        error_total += errors
        flagged_total += sum(flags)
        words_total += len(flags)
        ref_words += len(ref)
    overall, _ = score_method(out)
    precision = error_total and (error_total - hidden_total) / max(1, flagged_total)
    print(
        f"{name}: CER {overall['cer']:.3f} WER {overall['wer']:.3f} numbers {overall['num']:.3f} "
        f"extra {overall['extra']} | flagged {flagged_total}/{words_total} "
        f"({flagged_total / words_total:.0%}) | word errors {error_total}, "
        f"hidden {hidden_total} ({hidden_total / ref_words:.1%} of text) "
        f"| flag precision ~{precision:.0%}"
    )
