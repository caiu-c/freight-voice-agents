"""Admin endpoints — inspection utilities for dev/demo."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from orchestrator.checkpointer import get_checkpointer

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/calls/{call_id}")
async def get_call_state(call_id: str) -> dict:
    async with get_checkpointer() as cp:
        config = {"configurable": {"thread_id": call_id}}
        tuple_ = await cp.aget_tuple(config)
        if not tuple_:
            raise HTTPException(status_code=404, detail="call not found")
        state = tuple_.checkpoint.get("channel_values", {})
    # Serialize carefully: drop non-JSON-safe bits
    return {k: (v if _jsonable(v) else str(v)) for k, v in state.items()}


def _jsonable(v) -> bool:
    try:
        import json  # noqa: PLC0415
        json.dumps(v, default=str)
        return True
    except (TypeError, ValueError):
        return False
