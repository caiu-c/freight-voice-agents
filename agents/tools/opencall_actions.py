"""OpenCall action tool — lets agents enqueue terminal actions.

Agents don't call OpenCall directly; they return structured intents that the
orchestrator's `reply` node ships out. This keeps side effects centralized.
"""

from __future__ import annotations

from typing import Literal

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


class ActionArgs(BaseModel):
    kind: Literal["speak", "transfer", "sms", "hangup"] = Field(..., description="Tipo de ação.")
    text: str | None = Field(None, description="Texto para 'speak' ou 'sms'.")
    target: str | None = Field(None, description="Alvo para 'transfer' (ex: 'human_queue').")
    reason: str | None = Field(None, description="Motivo (para logs).")


class OpenCallActionsTool(BaseTool):
    name: str = "opencall_actions"
    description: str = (
        "Enfileira uma ação a ser enviada ao OpenCall ao fim do turno: speak (TTS), "
        "transfer (escalar para humano), sms (mensagem de follow-up) ou hangup."
    )
    args_schema: type[BaseModel] = ActionArgs

    def _run(self, kind: str, text: str | None = None, target: str | None = None, reason: str | None = None) -> dict:
        return {
            "enqueued": True,
            "kind": kind,
            "payload": {k: v for k, v in {"text": text, "target": target, "reason": reason}.items() if v},
        }
