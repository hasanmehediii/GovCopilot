"""Stage 4: Adaptive OCR Engine with Word Bounding Boxes and Multi-PSM Execution."""

import csv
import io
import os
import subprocess

from services.ingestion.tesseract_ocr import (
    check_languages,
    resolve_tessdata_dir,
    tesseract_binary,
)


def run_tesseract_tsv(
    image_bytes: bytes,
    language: str = "ben+eng",
    dpi: int = 300,
    psm: int = 3,
    whitelist: str | None = None,
) -> list[dict]:
    """Execute Tesseract and parse full word-level TSV data."""
    binary = tesseract_binary()
    check_languages(language)
    tessdata = resolve_tessdata_dir()
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    if tessdata:
        env["TESSDATA_PREFIX"] = tessdata
    else:
        env.pop("TESSDATA_PREFIX", None)

    cmd = [
        binary,
        "stdin",
        "stdout",
        "-l",
        language,
        "--dpi",
        str(dpi),
        "--oem",
        "1",
        "--psm",
        str(psm),
    ]
    if whitelist:
        cmd.extend(["-c", f"tessedit_char_whitelist={whitelist}"])
    cmd.append("tsv")

    try:
        proc = subprocess.run(
            cmd,
            input=image_bytes,
            capture_output=True,
            timeout=90,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired as err:
        raise RuntimeError("Tesseract OCR timeout") from err

    tsv_content = proc.stdout.decode("utf-8", errors="replace")
    reader = csv.DictReader(io.StringIO(tsv_content), delimiter="\t", quoting=csv.QUOTE_NONE)
    
    words = []
    for row in reader:
        text = (row.get("text") or "").strip()
        conf = float(row.get("conf", -1))
        # Keep words with valid text
        if text and conf >= 0:
            words.append({
                "text": text,
                "conf": conf,
                "left": int(row.get("left", 0)),
                "top": int(row.get("top", 0)),
                "width": int(row.get("width", 0)),
                "height": int(row.get("height", 0)),
                "line_num": int(row.get("line_num", 0)),
                "par_num": int(row.get("par_num", 0)),
                "block_num": int(row.get("block_num", 0)),
            })
    return words
