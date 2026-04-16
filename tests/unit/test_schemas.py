from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from integrations.opencall.schemas import (
    CallEndedEvent,
    CallStartedEvent,
    OpenCallEventType,
    SpeakAction,
    TranscriptEvent,
)


def test_call_started_parses():
    ev = CallStartedEvent.model_validate({
        "event": "call.started",
        "call_id": "c1",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "turn": 0,
        "metadata": {"caller_phone": "+5511900000000"},
    })
    assert ev.event == OpenCallEventType.CALL_STARTED
    assert ev.metadata.direction == "inbound"


def test_transcript_event_requires_speaker():
    with pytest.raises(ValidationError):
        TranscriptEvent.model_validate({
            "event": "transcript.final",
            "call_id": "c1",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "turn": 1,
            "text": "oi",
            # missing speaker
        })


def test_speak_action_defaults_voice():
    a = SpeakAction(text="olá")
    assert a.voice == "pt-BR-neural"
    assert a.kind.value == "speak"


def test_call_ended_has_duration():
    ev = CallEndedEvent.model_validate({
        "event": "call.ended",
        "call_id": "c1",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "turn": 5,
        "duration_seconds": 42.0,
    })
    assert ev.duration_seconds == 42.0
