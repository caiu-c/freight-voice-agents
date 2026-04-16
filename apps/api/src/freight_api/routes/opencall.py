"""OpenCall webhook receiver.

Core responsibilities:

1. Validate HMAC signature.
2. Parse payload into our internal schema.
3. For transcript.final events → invoke orchestrator graph.
4. Translate the resulting actions list → calls to OpenCall client (fire-and-
   forget for the demo; the replay_tool expects actions in the response).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import ValidationError

from freight_api.settings import get_settings
from integrations.opencall.client import verify_signature
from integrations.opencall.schemas import (
    CallEndedEvent,
    CallStartedEvent,
    DTMFEvent,
    OpenCallEvent,
    OpenCallEventType,
    TranscriptEvent,
)
from orchestrator.checkpointer import get_checkpointer
from orchestrator.graph import build_graph, run_turn

log = logging.getLogger(__name__)

router = APIRouter(prefix="/webhook", tags=["opencall"])


def _parse_event(payload: dict[str, Any]) -> OpenCallEvent:
    et = payload.get("event")
    try:
        if et == OpenCallEventType.CALL_STARTED:
            return CallStartedEvent.model_validate(payload)
        if et in (OpenCallEventType.TRANSCRIPT_FINAL, OpenCallEventType.TRANSCRIPT_PARTIAL):
            return TranscriptEvent.model_validate(payload)
        if et == OpenCallEventType.DTMF:
            return DTMFEvent.model_validate(payload)
        if et == OpenCallEventType.CALL_ENDED:
            return CallEndedEvent.model_validate(payload)
        return OpenCallEvent.model_validate(payload)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors()) from e


@router.post("/opencall", status_code=status.HTTP_200_OK)
async def receive(
    request: Request,
    x_opencall_signature: str = Header(default="", alias="X-OpenCall-Signature"),
) -> dict[str, Any]:
    raw = await request.body()
    settings = get_settings()

    if not verify_signature(raw, x_opencall_signature, settings.opencall_webhook_secret):
        log.warning("invalid webhook signature")
        raise HTTPException(status_code=401, detail="invalid signature")

    payload = await request.json()
    event = _parse_event(payload)
    log.info("webhook event=%s call_id=%s turn=%s", event.event, event.call_id, event.turn)

    # For non-transcript events we just ack.
    if not isinstance(event, TranscriptEvent) or event.event != OpenCallEventType.TRANSCRIPT_FINAL:
        return {"ack": True, "event": event.event}

    async with get_checkpointer() as checkpointer:
        graph = build_graph(checkpointer=checkpointer)
        final = await run_turn(graph, call_id=event.call_id, transcript=event.text, turn=event.turn)

    return {
        "ack": True,
        "call_id": event.call_id,
        "turn": event.turn,
        "intent": final.get("intent"),
        "confidence": final.get("confidence"),
        "response": final.get("response"),
        "actions": final.get("actions", []),
    }
