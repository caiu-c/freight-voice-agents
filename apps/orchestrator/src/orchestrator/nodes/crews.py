"""Dispatch node — routes to the right CrewAI crew based on intent."""

from __future__ import annotations

import asyncio
import structlog

from orchestrator.state import CallState, Intent

log = structlog.get_logger()


async def dispatch_crew(state: CallState) -> CallState:
    intent = state.get("intent") or Intent.OTHER
    # Import crews lazily so graph compiles in environments without LLM keys
    # (e.g., docs generation, static analysis).
    if intent == Intent.QUOTE:
        from agents.crews.quote_crew.crew import run_quote_crew as run  # noqa: PLC0415
    elif intent == Intent.TRACKING:
        from agents.crews.tracking_crew.crew import run_tracking_crew as run  # noqa: PLC0415
    elif intent == Intent.COMPLAINT:
        from agents.crews.complaint_crew.crew import run_complaint_crew as run  # noqa: PLC0415
    elif intent == Intent.PICKUP:
        from agents.crews.pickup_crew.crew import run_pickup_crew as run  # noqa: PLC0415
    else:
        return {"crew_output": {"reply": None, "escalate": True, "reason": "unhandled_intent"}}

    # CrewAI kickoff is sync — push it to a worker thread so the graph stays async.
    output = await asyncio.to_thread(run, state)
    return {"crew_output": output}
