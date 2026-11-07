"""Opt-in regression for the real Windows/Docker Desktop shared bind mount (#11)."""

import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

from services.common.config import ROOT

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or os.environ.get("COLLECTOR_DOCKER_TESTS") != "1",
    reason="requires Windows, Docker Desktop and COLLECTOR_DOCKER_TESTS=1",
)

SCRIPT = """
import sys
from pathlib import Path
from services.ingestion.collector_lock import CollectorRuntimeError, collector_lock
try:
    with collector_lock(Path(sys.argv[1])) as acquired:
        print('acquired' if acquired else 'busy', flush=True)
        if acquired and len(sys.argv) > 2:
            sys.stdin.readline()
except CollectorRuntimeError:
    print('runtime_conflict', flush=True)
"""


@pytest.fixture
def launch(tmp_path):
    processes, containers = [], []

    def start(runtime, hold=False):
        if runtime == "windows":
            command = [sys.executable, "-u", "-c", SCRIPT, str(tmp_path)]
        else:
            name = "govcopilot-lock-test-" + uuid.uuid4().hex
            containers.append(name)
            command = [
                "docker", "run", "--rm", "-i", "--network", "none", "--name", name,
                "--mount", f"type=bind,source={tmp_path},target=/shared",
                "--mount", f"type=bind,source={ROOT / 'services'},target=/app/services,readonly",
                "--workdir", "/app", "python:3.11-slim", "python", "-u", "-c", SCRIPT,
                "/shared",
            ]
        if hold:
            command.append("hold")
        process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        processes.append(process)
        return process

    yield start
    for process in processes:
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=20)
    for name in containers:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=30)


def result(process):
    stdout, stderr = process.communicate(timeout=30)
    assert process.returncode == 0, stderr
    return stdout.strip()


@pytest.mark.parametrize("owner,other", [("windows", "docker"), ("docker", "windows")])
def test_real_cross_runtime_fence_blocks_during_and_after_collection(launch, owner, other):
    holder = launch(owner, hold=True)
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(holder.stdout.readline).result(timeout=30).strip() == "acquired"
    assert result(launch(other)) == "runtime_conflict"
    assert result(launch(owner)) == "busy"
    holder.communicate("release\n", timeout=20)
    assert holder.returncode == 0
    assert result(launch(other)) == "runtime_conflict"
    assert result(launch(owner)) == "acquired"


def test_real_cross_runtime_first_use_race_has_one_owner(launch):
    windows, docker = launch("windows"), launch("docker")
    assert sorted([result(windows), result(docker)]) == ["acquired", "runtime_conflict"]
