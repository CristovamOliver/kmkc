# =============================================================================
# KMKC Notas - Dockerfile Backend (Multi-Stage + Non-Root)
# =============================================================================

# Stage 1: Dependency builder
FROM python:3.12-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --upgrade pip \
    && /opt/venv/bin/pip install -r requirements.txt

# Stage 2: Minimal runtime image
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    STORAGE_BASE_DIR="/app/storage"

WORKDIR /app

# Create non-root user and storage directory
RUN groupadd --gid 10001 kmkc \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/sh kmkc \
    && mkdir -p /app/storage \
    && chown -R kmkc:kmkc /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=kmkc:kmkc alembic.ini ./
COPY --chown=kmkc:kmkc alembic ./alembic
COPY --chown=kmkc:kmkc scripts ./scripts
COPY --chown=kmkc:kmkc app ./app
COPY --chown=kmkc:kmkc tests ./tests
COPY --chown=kmkc:kmkc pyproject.toml ./

RUN chmod +x /app/scripts/entrypoint.sh

USER kmkc

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
