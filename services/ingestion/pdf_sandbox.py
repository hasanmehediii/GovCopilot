"""Extract untrusted PDFs in a bounded process with per-job filesystem access."""

import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import uuid
from contextlib import ExitStack
from pathlib import Path

EXTRACTION_TIMEOUT_SECONDS = 180
EXTRACTION_CPU_SECONDS = 120
EXTRACTION_MEMORY_BYTES = 1024 * 1024 * 1024
MAX_REPORT_BYTES = 64 * 1024 * 1024
MAX_ERROR_BYTES = 4096
ROOT = Path(__file__).resolve().parents[2]


def apply_limits(memory_bytes=EXTRACTION_MEMORY_BYTES, cpu_seconds=EXTRACTION_CPU_SECONDS):
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_REPORT_BYTES, MAX_REPORT_BYTES))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _extract_linux(request):
    scratch = request.parent
    env = {
        k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "TESSDATA_PREFIX") if k in os.environ
    }
    env.update(
        TMPDIR=str(scratch),
        HOME=str(scratch),
        PYTHONDONTWRITEBYTECODE="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_THREAD_LIMIT="1",
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "services.ingestion.pdf_sandbox", str(request)],
        cwd=ROOT,
        env=env,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        return process.wait(timeout=EXTRACTION_TIMEOUT_SECONDS)
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()


def _extract_container(pdf, scratch):
    # Desktop hosts run the Linux parser in a fresh networkless container. The
    # host Docker client never opens the PDF and the parser receives no Docker socket.
    docker = shutil.which("docker")
    if not docker:
        raise ValueError("PDF extraction on this platform requires Docker and the tools image.")
    name = "govcopilot-extract-" + uuid.uuid4().hex
    cmd = [
        docker,
        "run",
        "--rm",
        "--pull=never",
        "--name",
        name,
        "--network",
        "none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        f"{os.getuid()}:{os.getgid()}" if sys.platform == "darwin" else "1000:1000",
        "--pids-limit=64",
        "--memory=1g",
        "--memory-swap=1g",
        "--ulimit",
        f"fsize={MAX_REPORT_BYTES}:{MAX_REPORT_BYTES}",
        "--env",
        "HOME=/job",
        "--env",
        "TMPDIR=/job",
        "--env",
        "PYTHONDONTWRITEBYTECODE=1",
        "--env",
        "OPENBLAS_NUM_THREADS=1",
        "--env",
        "OMP_THREAD_LIMIT=1",
        "--volume",
        f"{pdf}:/input/{pdf.name}:ro",
        "--volume",
        f"{scratch}:/job:rw",
        "--volume",
        f"{ROOT / 'services'}:/app/services:ro",
    ]
    if prefix := os.environ.get("TESSDATA_PREFIX"):
        models = Path(prefix).resolve()
    else:
        models = ROOT / "data/tessdata"
    for lang in ("ben", "eng"):
        model = models / f"{lang}.traineddata"
        if model.is_file():
            cmd.extend(["--volume", f"{model}:/app/data/tessdata/{model.name}:ro"])
    cmd += [
        "govcopilot-tools:latest",
        # Also expire the job if the host worker disappears before it can clean up.
        "timeout",
        "--signal=KILL",
        str(EXTRACTION_TIMEOUT_SECONDS),
        "python",
        "-m",
        "services.ingestion.pdf_sandbox",
        "/job/request.json",
    ]
    try:
        result = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=EXTRACTION_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        subprocess.run(
            [docker, "rm", "--force", name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )
        raise
    if result.returncode == 125:
        raise ValueError(
            "PDF sandbox unavailable. Start Docker and run docker compose build tools."
        )
    return result.returncode


def _check_file(path, limit):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
        raise ValueError("PDF extraction produced an invalid or oversized output file.")


def write_extraction(path: Path, output_dir: Path, expected_language=None, **options) -> dict:
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if progress := options.pop("progress", None):
        progress("Extracting PDF in an isolated process")
    if isinstance(options.get("selected_pages"), set):
        options["selected_pages"] = sorted(options["selected_pages"])
    pdf = path.resolve(strict=True)
    native = sys.platform.startswith("linux")
    with ExitStack() as cleanup:
        publish = Path(cleanup.enter_context(
            tempfile.TemporaryDirectory(prefix=".extract-", dir=output_dir)
        ))
        scratch = publish
        if native:
            # Landlock cannot reliably read files or write outputs on Windows bind mounts.
            # Copy bytes in the parent and keep the staged input outside the child's read/write
            # area. Only validated artifacts are copied back onto the destination filesystem.
            from services.ingestion.ocr_pipeline import MAX_PDF_BYTES

            staging = Path(cleanup.enter_context(tempfile.TemporaryDirectory(prefix="pdf-job-")))
            if not pdf.is_file():
                raise ValueError("PDF extraction requires a regular input file.")
            with pdf.open("rb") as stream:
                data = stream.read(MAX_PDF_BYTES + 1)
            if len(data) > MAX_PDF_BYTES:
                raise ValueError("PDF exceeds the supported size limit.")
            staged_pdf = staging / pdf.name
            staged_pdf.write_bytes(data)
            pdf = staged_pdf
            scratch = staging / "output"
            scratch.mkdir()
        request = scratch / "request.json"
        request.write_text(
            json.dumps(
                {
                    "path": str(pdf) if native else f"/input/{pdf.name}",
                    "output": str(scratch) if native else "/job",
                    "language": expected_language,
                    "options": options,
                }
            ),
            encoding="utf-8",
        )
        try:
            code = _extract_linux(request) if native else _extract_container(pdf, scratch)
        except subprocess.TimeoutExpired as error:
            raise ValueError("PDF extraction exceeded the wall-clock deadline.") from error
        if code:
            error_file = scratch / "error.json"
            if error_file.exists():
                _check_file(error_file, MAX_ERROR_BYTES)
                raise ValueError(json.loads(error_file.read_bytes())["message"])
            raise ValueError("PDF extraction failed or exceeded CPU/memory limits.")
        artifacts = [scratch / f"{pdf.stem}{s}" for s in (".json", ".pages.jsonl", ".txt")]
        for artifact in artifacts:
            _check_file(artifact, MAX_REPORT_BYTES)
        report = json.loads(artifacts[0].read_bytes())
        if native:
            artifacts = [Path(shutil.copyfile(path, publish / path.name)) for path in artifacts]
        for artifact in artifacts:
            artifact.replace(output_dir / artifact.name)
        return report


def main():
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    output = Path(request["output"])
    path = Path(request["path"])
    try:
        apply_limits()
        from services.ingestion.linux_sandbox import restrict_parser

        restrict_parser(path, output)
        from services.ingestion.ocr_pipeline import write_extraction as extract

        options = request["options"]
        if options.get("selected_pages") is not None:
            options["selected_pages"] = set(options["selected_pages"])
        extract(path, output, request["language"], **options)
    except Exception as error:
        message = (
            str(error)[:500]
            if isinstance(error, ValueError)
            else "PDF extraction failed or could not establish sandbox limits."
        )
        (output / "error.json").write_text(json.dumps({"message": message}), encoding="utf-8")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
