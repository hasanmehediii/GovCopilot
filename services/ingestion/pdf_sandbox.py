"""Run collector PDF/OCR work outside the durable worker, with fail-closed limits."""

import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

EXTRACTION_TIMEOUT_SECONDS = 180
EXTRACTION_CPU_SECONDS = 120
EXTRACTION_MEMORY_BYTES = 1024 * 1024 * 1024
MAX_REPORT_BYTES = 64 * 1024 * 1024
_WINDOWS_JOB = None  # Keep the job alive until child exit; its descendants die with it.


def _windows_limits(memory_bytes: int, cpu_seconds: int) -> None:
    """Use a Job Object so Tesseract descendants share the committed-memory cap.

    Structures/flags follow Microsoft's JOBOBJECT_EXTENDED_LIMIT_INFORMATION and
    JOBOBJECT_BASIC_LIMIT_INFORMATION definitions (winnt.h).
    """
    import ctypes
    from ctypes import wintypes

    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("process_time", ctypes.c_longlong),
            ("job_time", ctypes.c_longlong),
            ("flags", wintypes.DWORD),
            ("min_working_set", ctypes.c_size_t),
            ("max_working_set", ctypes.c_size_t),
            ("active_processes", wintypes.DWORD),
            ("affinity", ctypes.c_size_t),
            ("priority", wintypes.DWORD),
            ("scheduling", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("basic", BasicLimits),
            ("io_counters", ctypes.c_ulonglong * 6),
            ("process_memory", ctypes.c_size_t),
            ("job_memory", ctypes.c_size_t),
            ("peak_process_memory", ctypes.c_size_t),
            ("peak_job_memory", ctypes.c_size_t),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateJobObjectW(None, None)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    limits = ExtendedLimits()
    # JOB_TIME | JOB_MEMORY | KILL_ON_JOB_CLOSE | DIE_ON_UNHANDLED_EXCEPTION
    limits.basic.flags = 0x4 | 0x200 | 0x2000 | 0x400
    limits.basic.job_time = cpu_seconds * 10_000_000
    limits.job_memory = memory_bytes
    if not kernel.SetInformationJobObject(handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        error = ctypes.WinError(ctypes.get_last_error())
        kernel.CloseHandle(handle)
        raise error
    if not kernel.AssignProcessToJobObject(handle, kernel.GetCurrentProcess()):
        error = ctypes.WinError(ctypes.get_last_error())
        kernel.CloseHandle(handle)
        raise error
    global _WINDOWS_JOB
    _WINDOWS_JOB = handle


def apply_limits(memory_bytes=EXTRACTION_MEMORY_BYTES, cpu_seconds=EXTRACTION_CPU_SECONDS):
    if os.name == "nt":
        _windows_limits(memory_bytes, cpu_seconds)
    elif os.name == "posix":
        import resource

        try:
            resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
        except (ValueError, OSError):
            pass
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_REPORT_BYTES, MAX_REPORT_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    else:
        raise RuntimeError("PDF extraction resource limits are unsupported on this platform.")


def _stop(process):
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif process.poll() is None:
        # The child owns a kill-on-close Job Object, which also terminates OCR children.
        process.kill()
    process.wait()


def write_extraction(path: Path, output_dir: Path, expected_language=None, **options) -> dict:
    """Publish exports only after a limited child succeeds; failures are terminal jobs."""
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if progress := options.pop("progress", None):
        progress("Extracting PDF in an isolated process")
    if isinstance(options.get("selected_pages"), set):
        options["selected_pages"] = sorted(options["selected_pages"])
    with tempfile.TemporaryDirectory(prefix=".extract-", dir=output_dir) as temporary:
        request = Path(temporary) / "request.json"
        request.write_text(
            json.dumps(
                {
                    "path": str(path.resolve()),
                    "output": temporary,
                    "language": expected_language,
                    "options": options,
                }
            ),
            encoding="utf-8",
        )
        process = subprocess.Popen(
            [sys.executable, "-m", "services.ingestion.pdf_sandbox", str(request.resolve())],
            cwd=Path(__file__).resolve().parents[2],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=os.name == "posix",
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        try:
            try:
                code = process.wait(timeout=EXTRACTION_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired as error:
                raise ValueError("PDF extraction exceeded the wall-clock deadline.") from error
            if code != 0:
                error_file = Path(temporary) / "error.json"
                if error_file.exists():
                    message = json.loads(error_file.read_text(encoding="utf-8"))["message"]
                    raise ValueError(message)
                raise ValueError("PDF extraction failed or exceeded CPU/memory limits.")
        finally:
            _stop(process)
        report_file = Path(temporary) / f"{path.stem}.json"
        if report_file.stat().st_size > MAX_REPORT_BYTES:
            raise ValueError("PDF extraction report exceeds the output limit.")
        report = json.loads(report_file.read_text(encoding="utf-8"))
        for suffix in (".json", ".pages.jsonl", ".txt"):
            artifact = Path(temporary) / f"{path.stem}{suffix}"
            artifact.replace(output_dir / artifact.name)
        return report


def main():
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    try:
        # Set limits before importing the PDF engine or inspecting any untrusted bytes.
        apply_limits()
        from services.ingestion.ocr_pipeline import write_extraction as extract

        options = request["options"]
        if options.get("selected_pages") is not None:
            options["selected_pages"] = set(options["selected_pages"])
        extract(Path(request["path"]), Path(request["output"]), request["language"], **options)
    except Exception as error:
        # Keep parser/OS exception text out of logs. Expected validation failures remain
        # useful; memory/native failures get the generic bounded-extraction message.
        message = (
            str(error)
            if isinstance(error, ValueError)
            else ("PDF extraction failed or could not establish CPU/memory limits.")
        )
        (Path(request["output"]) / "error.json").write_text(
            json.dumps({"message": message}), encoding="utf-8"
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
