"""Transcription node.

OpenCall usually delivers text already (their STT is built in). If the payload
carries `audio_url` instead, we'd call Whisper here — left as a stub since the
demo uses text fixtures.
"""

from __future__ import annotations

import structlog

from orchestrator.state import CallState

log = structlog.get_logger()


async def transcribe_if_audio(state: CallState) -> CallState:
    if state.get("transcript"):
        return state
    # Real implementation: fetch audio_url, call Whisper, return text.
    log.warning("no transcript provided and audio transcription not wired", call_id=state.get("call_id"))
    return {"transcript": ""}
