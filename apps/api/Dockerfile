# syntax=docker/dockerfile:1.6
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_SYSTEM_PYTHON=1 \
    UV_COMPILE_BYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential curl git \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

WORKDIR /app

# Copy only dep spec first for better layer caching
COPY pyproject.toml ./
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY apps/orchestrator/pyproject.toml apps/orchestrator/pyproject.toml
COPY apps/worker/pyproject.toml apps/worker/pyproject.toml

RUN uv pip install --system --no-cache \
      "langchain>=0.3.20" "langchain-anthropic>=0.3.0" "langgraph>=1.0.0" \
      "langgraph-checkpoint-postgres>=2.0.0" "crewai>=0.95.0" \
      "qdrant-client>=1.12.0" "sentence-transformers>=3.3.0" "rank-bm25>=0.2.2" \
      "fastapi>=0.115.0" "uvicorn[standard]>=0.32.0" "pydantic>=2.10.0" \
      "pydantic-settings>=2.7.0" "asyncpg>=0.30.0" "sqlalchemy[asyncio]>=2.0.35" \
      "redis>=5.2.0" "arq>=0.26.3" "langfuse>=2.60.0" "structlog>=24.4.0" \
      "httpx>=0.28.0" "tenacity>=9.0.0" "jinja2>=3.1.4"

COPY . .

ENV PYTHONPATH=/app/apps/api/src:/app/apps/orchestrator/src:/app/apps/worker/src:/app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
  CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "freight_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
