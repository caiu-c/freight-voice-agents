"""Postgres checkpointer so multi-turn calls resume from saved state.

Thread ID == OpenCall `call_id`. First use of a thread runs the schema migration
automatically via `PostgresSaver.setup()`.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver


def _conn_string() -> str:
    user = os.getenv("POSTGRES_USER", "freight")
    pwd = os.getenv("POSTGRES_PASSWORD", "freight")
    host = os.getenv("POSTGRES_HOST", "postgres")
    port = os.getenv("POSTGRES_PORT", "5432")
    db = os.getenv("POSTGRES_DB", "freight_voice")
    return f"postgresql://{user}:{pwd}@{host}:{port}/{db}"


@asynccontextmanager
async def get_checkpointer() -> AsyncIterator[AsyncPostgresSaver]:
    async with AsyncPostgresSaver.from_conn_string(_conn_string()) as saver:
        await saver.setup()
        yield saver
