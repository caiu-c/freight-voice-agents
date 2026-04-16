"""Our internal contract for OpenCall events & actions.

Deliberately decoupled from OpenCall's real wire format — see ADR 0004. The
shim in `client.py` translates.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OpenCallEventType(StrEnum):
    CALL_STARTED = "call.started"
    TRANSCRIPT_PARTIAL = "transcript.partial"
    TRANSCRIPT_FINAL = "transcript.final"
    DTMF = "dtmf"
    CALL_TRANSFERRED = "call.transferred"
    CALL_ENDED = "call.ended"


class CallMetadata(BaseModel):
    caller_phone: str | None = None
    caller_name: str | None = None
    callee_phone: str | None = None
    direction: Literal["inbound", "outbound"] = "inbound"


class OpenCallEvent(BaseModel):
    """Base for all webhook events — discriminated by `event`."""

    model_config = ConfigDict(extra="allow")

    event: OpenCallEventType
    call_id: str
    timestamp: datetime
    turn: int = Field(default=0, ge=0)


class CallStartedEvent(OpenCallEvent):
    event: Literal[OpenCallEventType.CALL_STARTED] = OpenCallEventType.CALL_STARTED
    metadata: CallMetadata


class TranscriptEvent(OpenCallEvent):
    event: Literal[OpenCallEventType.TRANSCRIPT_FINAL, OpenCallEventType.TRANSCRIPT_PARTIAL]
    speaker: Literal["caller", "agent"]
    text: str
    language: str = "pt-BR"
    metadata: CallMetadata = Field(default_factory=CallMetadata)


class DTMFEvent(OpenCallEvent):
    event: Literal[OpenCallEventType.DTMF] = OpenCallEventType.DTMF
    digits: str


class CallTransferredEvent(OpenCallEvent):
    event: Literal[OpenCallEventType.CALL_TRANSFERRED] = OpenCallEventType.CALL_TRANSFERRED
    target: str
    reason: str | None = None


class CallEndedEvent(OpenCallEvent):
    event: Literal[OpenCallEventType.CALL_ENDED] = OpenCallEventType.CALL_ENDED
    duration_seconds: float
    summary: str | None = None
    sentiment: str | None = None


# Union accepted by webhook handler
OpenCallWebhookPayload = (
    CallStartedEvent | TranscriptEvent | DTMFEvent | CallTransferredEvent | CallEndedEvent
)


# ─── Actions we post back to OpenCall ─────────────────────────────────────

class OpenCallActionKind(StrEnum):
    SPEAK = "speak"
    TRANSFER = "transfer"
    SMS = "sms"
    HANGUP = "hangup"


class SpeakAction(BaseModel):
    kind: Literal[OpenCallActionKind.SPEAK] = OpenCallActionKind.SPEAK
    text: str
    voice: str = "pt-BR-neural"


class TransferAction(BaseModel):
    kind: Literal[OpenCallActionKind.TRANSFER] = OpenCallActionKind.TRANSFER
    target: str  # e.g., "human_queue", "+5511999999999"
    reason: str | None = None


class SMSAction(BaseModel):
    kind: Literal[OpenCallActionKind.SMS] = OpenCallActionKind.SMS
    to: str | None = None  # optional — defaults to caller
    text: str


class HangupAction(BaseModel):
    kind: Literal[OpenCallActionKind.HANGUP] = OpenCallActionKind.HANGUP


OpenCallAction = SpeakAction | TransferAction | SMSAction | HangupAction
