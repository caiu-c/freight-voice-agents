"""Tracking crew — lookup + spoken narration."""

from __future__ import annotations

import json
import os
from typing import Any

from crewai import Agent, Crew, Process, Task
from crewai.llm import LLM

from agents.tools import TrackingClientTool


def _llm() -> LLM:
    return LLM(model=os.getenv("PRIMARY_MODEL", "claude-sonnet-4-6"), temperature=0.1)


def _build_crew() -> Crew:
    llm = _llm()

    lookup = Agent(
        role="Operador de rastreamento",
        goal="Extrair o código de rastreio da fala do cliente e buscar o status atual + histórico.",
        backstory="Você sabe reconhecer códigos no formato 'BR' + dígitos mesmo quando o cliente fala com pausas.",
        tools=[TrackingClientTool()],
        llm=llm,
        allow_delegation=False,
    )

    narrator = Agent(
        role="Narrador de eventos logísticos",
        goal="Transformar uma lista técnica de eventos em uma fala natural e curta para TTS.",
        backstory="Você fala para um cliente ansioso — seja claro, empático e não use jargão.",
        llm=llm,
        allow_delegation=False,
    )

    lookup_task = Task(
        description=(
            "Fala do cliente: «{transcript}»\n\n"
            "1. Extraia o código de rastreio (formato aproximado 'BR' + 7 dígitos).\n"
            "2. Chame tracking_client com o código.\n"
            "3. Responda em JSON: "
            '{{"found": bool, "code": "...", "shipment": {{...}} ou null, "events": [...]}}'
        ),
        expected_output="JSON descrito acima.",
        agent=lookup,
    )

    narrate_task = Task(
        description=(
            "Com o resultado do lookup, produza o JSON final para o orquestrador:\n"
            '{{"reply": "<fala curta e natural>", "escalate": bool, "follow_up_sms": "<link de tracking ou null>"}}\n'
            "Se not found → escalate=true, motivo claro.\n"
            "Se encontrado: mencione o último evento, a cidade e uma estimativa de entrega se disponível.\n"
            "≤ 35 segundos de fala."
        ),
        expected_output="JSON sem markdown.",
        agent=narrator,
        context=[lookup_task],
    )

    return Crew(agents=[lookup, narrator], tasks=[lookup_task, narrate_task], process=Process.sequential, verbose=False)


def run_tracking_crew(state: dict[str, Any]) -> dict[str, Any]:
    crew = _build_crew()
    result = crew.kickoff(inputs={"transcript": state.get("transcript", "")})
    raw = result.raw if hasattr(result, "raw") else result
    try:
        text = str(raw).strip().strip("`")
        if text.startswith("json"):
            text = text[4:]
        return json.loads(text)
    except json.JSONDecodeError:
        return {"reply": "Vou transferir você para um atendente verificar seu rastreio.", "escalate": True, "reason": "parse_fail"}
