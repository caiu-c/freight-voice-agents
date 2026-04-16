"""LangGraph state machine — the brain of the orchestrator.

Shape (see docs/diagrams/langgraph-flow.md for the full picture):

  transcribe → pii_mask → intent → [conditional] → crew → compose → guardrail → reply

`build_graph(checkpointer)` returns a compiled StateGraph.
`run_turn(graph, call_id, transcript)` is a convenience for one call turn.
"""

from __future__ import annotations

from typing import Any

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from orchestrator.nodes import (
    classify_intent,
    compose_response,
    dispatch_crew,
    guardrail_check,
    opencall_reply,
    pii_mask,
    transcribe_if_audio,
)
from orchestrator.state import CallState, Intent


INTENT_CONFIDENCE_THRESHOLD = 0.60


def _route_after_intent(state: CallState) -> str:
    if state.get("confidence", 0.0) < INTENT_CONFIDENCE_THRESHOLD:
        return "escalate"
    intent = state.get("intent")
    if intent is None or intent == Intent.OTHER:
        return "escalate"
    return "crew"


def _route_after_guardrail(state: CallState) -> str:
    return "escalate" if state.get("guardrail_failures") else "reply"


async def _escalate_node(state: CallState) -> CallState:
    return {
        "crew_output": {"escalate": True, "reason": "low_confidence_or_unsafe"},
        "response": "Só um momento, estou transferindo você para um atendente humano.",
    }


def build_graph(checkpointer: BaseCheckpointSaver | None = None) -> Any:
    g: StateGraph[CallState] = StateGraph(CallState)

    g.add_node("transcribe", transcribe_if_audio)
    g.add_node("pii_mask", pii_mask)
    g.add_node("intent", classify_intent)
    g.add_node("crew", dispatch_crew)
    g.add_node("compose", compose_response)
    g.add_node("guardrail", guardrail_check)
    g.add_node("reply", opencall_reply)
    g.add_node("escalate", _escalate_node)

    g.add_edge(START, "transcribe")
    g.add_edge("transcribe", "pii_mask")
    g.add_edge("pii_mask", "intent")
    g.add_conditional_edges("intent", _route_after_intent, {"crew": "crew", "escalate": "escalate"})
    g.add_edge("crew", "compose")
    g.add_edge("compose", "guardrail")
    g.add_conditional_edges("guardrail", _route_after_guardrail, {"reply": "reply", "escalate": "escalate"})
    g.add_edge("escalate", "reply")
    g.add_edge("reply", END)

    return g.compile(checkpointer=checkpointer)


async def run_turn(graph: Any, *, call_id: str, transcript: str, turn: int = 1) -> CallState:
    """Convenience wrapper for single-turn execution."""
    config = {"configurable": {"thread_id": call_id}}
    input_state: CallState = {
        "call_id": call_id,
        "turn": turn,
        "transcript": transcript,
        "language": "pt-BR",
        "actions": [],
    }
    return await graph.ainvoke(input_state, config=config)
