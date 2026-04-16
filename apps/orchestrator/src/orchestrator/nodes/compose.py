"""Compose the final caller-facing response.

Takes the crew's structured output, reapplies PII mapping (so the caller hears
their own CPF back, not a placeholder), and produces a short spoken-style reply
appropriate for TTS.
"""

from __future__ import annotations

from orchestrator.state import CallState


def _unmask(text: str, mapping: dict[str, str]) -> str:
    for token, original in mapping.items():
        text = text.replace(token, original)
    return text


async def compose_response(state: CallState) -> CallState:
    crew = state.get("crew_output") or {}
    if crew.get("escalate"):
        reply = crew.get("reply") or "Só um momento, vou transferir você para um atendente humano."
    else:
        reply = crew.get("reply") or "Desculpe, não consegui processar essa solicitação agora."

    unmasked = _unmask(reply, state.get("pii_mapping", {}))
    return {"response": unmasked}
