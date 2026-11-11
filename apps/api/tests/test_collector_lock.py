"""Runtime fencing must fail closed without disturbing same-runtime crash recovery."""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

from services.ingestion import acquire
from services.ingestion import collector_lock as locks

SCRIPT = """
import sys
from pathlib import Path
from services.ingestion.collector_lock import collector_lock
with collector_lock(Path(sys.argv[1])) as acquired:
    print(acquired, flush=True)
    if len(sys.argv) > 2:
        sys.stdin.readline()
"""


def test_runtime_ownership_survives_release_and_blocks_other_runtime(tmp_path, monkeypatch):
    with locks.collector_lock(tmp_path) as acquired:
        assert acquired
    fence = tmp_path / "data/local/acquisition.runtime"
    assert [entry.name for entry in fence.iterdir()] == [locks.RUNTIME]
    monkeypatch.setattr(locks, "RUNTIME", "posix" if locks.RUNTIME == "windows" else "windows")
    with pytest.raises(locks.CollectorRuntimeError, match="Stop ALL"):
        with locks.collector_lock(tmp_path):
            pytest.fail("A different runtime must never enter the collector")


@pytest.mark.parametrize("kind", ["empty", "file", "unknown", "multiple", "invalid_owner"])
def test_incomplete_or_invalid_runtime_fence_fails_closed(tmp_path, kind):
    fence = tmp_path / "data/local/acquisition.runtime"
    fence.parent.mkdir(parents=True)
    if kind == "file":
        fence.write_text("broken")
    else:
        fence.mkdir()
        if kind == "unknown":
            (fence / "unknown").mkdir()
        elif kind == "multiple":
            (fence / "windows").mkdir()
            (fence / "posix").mkdir()
        elif kind == "invalid_owner":
            (fence / locks.RUNTIME).write_text("not a directory")
    with pytest.raises(locks.CollectorRuntimeError, match="incomplete"):
        with locks.collector_lock(tmp_path):
            pytest.fail("Incomplete initialization must not permit writes")
    assert not (fence.parent / "acquisition.lock").exists()


def test_simultaneous_first_use_only_one_runtime_can_enter(tmp_path):
    script = """
import sys
from pathlib import Path
from services.ingestion import collector_lock as locks
locks.RUNTIME = sys.argv[2]
try:
    with locks.collector_lock(Path(sys.argv[1])) as acquired:
        print(acquired)
except locks.CollectorRuntimeError:
    print('conflict')
"""

    def attempt(runtime):
        return subprocess.run(
            [sys.executable, "-c", script, str(tmp_path), runtime],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ["windows", "posix"]))
    assert sorted(results) == ["True", "conflict"]


def test_parallel_same_runtime_collectors_serialize(tmp_path):
    with locks.collector_lock(tmp_path) as acquired:
        assert acquired

        def attempt(_):
            with locks.collector_lock(tmp_path) as second:
                return second

        with ThreadPoolExecutor(max_workers=4) as pool:
            assert list(pool.map(attempt, range(8))) == [False] * 8
    with locks.collector_lock(tmp_path) as acquired:
        assert acquired


def test_process_crash_releases_lock_without_removing_runtime_fence(tmp_path):
    process = subprocess.Popen(
        [sys.executable, "-c", SCRIPT, str(tmp_path), "hold"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        assert process.stdout.readline().strip() == "True"
        with locks.collector_lock(tmp_path) as acquired:
            assert not acquired
    finally:
        process.kill()
        process.communicate(timeout=10)
    with locks.collector_lock(tmp_path) as acquired:
        assert acquired
        assert (tmp_path / "data/local/acquisition.runtime" / locks.RUNTIME).is_dir()


def test_exception_releases_lock(tmp_path):
    with pytest.raises(ValueError, match="synthetic failure"):
        with locks.collector_lock(tmp_path) as acquired:
            assert acquired
            raise ValueError("synthetic failure")
    with locks.collector_lock(tmp_path) as acquired:
        assert acquired


def test_cli_runtime_conflict_stops_before_network_or_output(tmp_path, monkeypatch, capsys):
    fence = tmp_path / "data/local/acquisition.runtime"
    fence.mkdir(parents=True)
    (fence / ("posix" if locks.RUNTIME == "windows" else "windows")).mkdir()
    monkeypatch.setattr(acquire, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["acquire", "discover", "--site", "cabinet"])
    monkeypatch.setattr(acquire.httpx, "Client", lambda **kw: pytest.fail("Unexpected HTTP"))
    with pytest.raises(SystemExit) as stopped:
        acquire.main()
    assert stopped.value.code == 1
    assert "Collector runtime conflict" in capsys.readouterr().err
    assert not (tmp_path / "data/processed").exists()


def test_unwritable_lock_file_is_a_clear_runtime_error(tmp_path, monkeypatch):
    # A lock file left by a pre-#30 root container: the `app` user cannot open it.
    real_open = locks.Path.open

    def denied(self, *args, **kwargs):
        if self.name == "acquisition.lock":
            raise PermissionError(13, "Permission denied", str(self))
        return real_open(self, *args, **kwargs)

    monkeypatch.setattr(locks.Path, "open", denied)
    with pytest.raises(locks.CollectorRuntimeError, match="older root container"):
        with locks.collector_lock(tmp_path):
            pass
