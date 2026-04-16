"""Terminal node — packages actions to send back to OpenCall.

Does NOT call OpenCall directly; that's the FastAPI layer's job. We just
produce the `actions` list; the API executes them.
"""

from __future__ import annotations

from orchestrator.state import CallState, OpenCallAction


async def opencall_reply(state: CallState) -> CallState:
    response = state.get("response") or ""
    actions: list[OpenCallAction] = list(state.get("actions") or [])

    if response:
        actions.append({"kind": "speak", "payload": {"text": response, "voice": "pt-BR-neural"}})

    crew_out = state.get("crew_output") or {}
    if crew_out.get("escalate"):
        actions.append({"kind": "transfer", "payload": {"target": "human_queue", "reason": crew_out.get("reason", "escalation")}})

    if crew_out.get("follow_up_sms"):
        actions.append({"kind": "sms", "payload": {"text": crew_out["follow_up_sms"]}})

    return {"actions": actions}
