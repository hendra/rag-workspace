# python:3.12-slim (trixie, 3.12.16) pinned for reproducible/security-reviewed builds.
# Update: docker buildx imagetools inspect python:3.12-slim
#         then update digest + this comment and re-run make verify + trivy scan.
FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install dependencies first for layer caching
COPY apps/api/pyproject.toml apps/api/uv.lock* apps/api/README.md ./
RUN uv sync --frozen --no-dev || uv sync --no-dev

COPY apps/api/ .
# Ensure container-built venv is used (host .venv must never leak in)
RUN rm -rf /app/.venv && (uv sync --frozen --no-dev || uv sync --no-dev)


FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

RUN apt-get update && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir --upgrade 'setuptools>=78.1.1' \
    && rm -rf /root/.cache

WORKDIR /app

COPY --from=builder /app /app

RUN mkdir -p /app/storage && useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
