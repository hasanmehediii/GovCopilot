# Pinned by digest so a re-tagged upstream image cannot change builds silently (#30).
FROM python:3.11-slim@sha256:65bd3d9f1d7fa268dd1909973ba7eb4bdf41f6dcf2cfbe76ba9528b170f3fd79 AS base
COPY --from=ghcr.io/astral-sh/uv:0.11.24@sha256:99ea34acedc870ba4ad11a1f540a1c04267c9f30aadc465a94406f52dfda2c36 /uv /uvx /bin/
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY apps/api ./apps/api
COPY services ./services
RUN uv sync --frozen --no-dev --no-editable
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 GOVCOPILOT_ROOT=/app
# Containers parse untrusted PDFs/HTML: run as an unprivileged user. UID 1000 matches the
# usual first Linux user, so files written to the ./data bind mount stay owned by them.
RUN useradd --uid 1000 --create-home --shell /usr/sbin/nologin app

FROM base AS ocr
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr tesseract-ocr-ben tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
USER app

FROM ocr AS test
USER root
RUN uv sync --frozen --no-editable
COPY eval ./eval
COPY data/source_register.csv ./data/source_register.csv
COPY data/source_registry.json ./data/source_registry.json
# The amendment map is tested against the reviewed pages it quotes.
COPY data/amendment_map.csv ./data/amendment_map.csv
COPY data/reviewed ./data/reviewed
COPY scripts/phase1_smoke.py ./scripts/phase1_smoke.py
COPY docker-compose.yml .dockerignore ./
USER app
CMD ["python", "-m", "pytest", "-q"]

FROM base AS runtime
USER app
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
