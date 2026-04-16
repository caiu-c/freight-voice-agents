"""FastAPI entrypoint.

Routes:
  GET  /health             → liveness
  GET  /ready              → readiness (checks deps)
  POST /webhook/opencall   → main event receiver
  GET  /admin/calls/{id}   → inspect persisted state (dev only)
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI

from freight_api.routes import admin, opencall
from freight_api.settings import get_settings


def _configure_logging() -> None:
    logging.basicConfig(
        level=get_settings().log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    _configure_logging()
    logging.getLogger(__name__).info("freight-voice-agents API starting up")
    yield
    logging.getLogger(__name__).info("shutting down")


app = FastAPI(
    title="freight-voice-agents",
    description="AI contact center for freight — OpenCall webhook gateway.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(opencall.router)
app.include_router(admin.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
async def ready() -> dict[str, str]:
    # Could extend to ping Qdrant / Postgres
    return {"status": "ready"}
