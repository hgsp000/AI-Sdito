# syntax=docker/dockerfile:1
# AI Short Drama Studio — core backend API
FROM python:3.13-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# System deps (psycopg binary wheel needs libpq at runtime; curl for healthcheck)
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 curl \
    && rm -rf /var/lib/apt/lists/*

# Dependencies first for layer caching
COPY pyproject.toml README.md ./
RUN pip install --upgrade pip \
    && pip install .

# Application code
COPY app ./app
COPY alembic.ini ./
COPY alembic ./alembic

# Non-root runtime user
RUN groupadd --system drama \
    && useradd --system --gid drama --create-home drama \
    && mkdir -p /app/logs /app/data \
    && chown -R drama:drama /app
USER drama

ENV LOG_DIR=/app/logs \
    DATA_DIR=/app/data

EXPOSE 8090

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -fsS http://localhost:8090/health || exit 1

# Migrate then serve. Override CMD in compose if needed.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8090 --workers ${WEB_CONCURRENCY:-2}"]