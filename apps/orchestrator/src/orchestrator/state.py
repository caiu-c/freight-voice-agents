"""Shared blackboard passed between LangGraph nodes.

A TypedDict (not a Pydantic model) because LangGraph's reducers mutate entries
in place and TypedDict keeps serialization simple for the Postgres checkpointer.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class Intent(StrEnum):
    QUOTE = "cotacao"
    TRACKING = "rastreio"
    COMPLAINT = "reclamacao"
    PICKUP = "coleta"
    OTHER = "outro"


class RetrievedChunk(TypedDict):
    text: str
    source: str
    score: float
    metadata: dict[str, Any]


class OpenCallAction(TypedDict):
    kind: str  # speak | transfer | sms | hangup
    payload: dict[str, Any]


class CallState(TypedDict, total=False):
    # Identity
    call_id: str
    customer_id: str | None

    # Turn bookkeeping
    turn: int
    language: str  # "pt-BR" default

    # Input
    transcript: str
    pii_mapping: dict[str, str]

    # Classification
    intent: Intent | None
    confidence: float

    # Retrieval
    rag_context: list[RetrievedChunk]

    # Crew work
    crew_output: dict[str, Any] | None

    # Output
    response: str | None
    actions: list[OpenCallAction]

    # Conversation history (LangGraph reducer appends)
    messages: Annotated[list[BaseMessage], add_messages]

    # Guardrail flags
    guardrail_failures: list[str]
