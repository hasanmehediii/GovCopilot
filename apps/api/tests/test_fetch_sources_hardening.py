from pathlib import Path

import pytest

from eval.results.experiments.reextract.fetch_sources import safe_local_path


def test_safe_local_path_valid(tmp_path: Path):
    res = safe_local_path(tmp_path, "doc.pdf")
    assert res == tmp_path / "doc.pdf"


def test_safe_local_path_traversal(tmp_path: Path):
    with pytest.raises(ValueError, match="Unsafe filename"):
        safe_local_path(tmp_path, "../outside.pdf")

    with pytest.raises(ValueError, match="Unsafe filename"):
        safe_local_path(tmp_path, "sub/dir.pdf")
