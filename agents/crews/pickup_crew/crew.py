"""Pickup crew — schedule a pickup.

Simplified to two agents for brevity: an extractor that parses address/date/time
from the caller, and a scheduler that "books" the slot (stubbed CRM write).
"""

from __future__ import annotations

import json
import os
from typing import Any

from crewai import Agent, Crew, Process, Task
from crewai.llm import LLM

from agents.tools import CRMClientTool


def _llm() -> LLM:
    return LLM(model=os.getenv("PRIMARY_MODEL", "claude-sonnet-4-6"), temperature=0.1)


def _build_crew() -> Crew:
    llm = _llm()

    extractor = Agent(
        role="Extrator de dados de coleta",
        goal="Identificar endereço de coleta, data desejada, janela de horário e volume estimado.",
        backstory="Você é preciso com datas e endereços — pede confirmação quando há ambiguidade.",
        llm=llm,
        allow_delegation=False,
    )

    scheduler = Agent(
        role="Agendador de coleta",
        goal="Registrar a solicitação no CRM e confirmar ao cliente.",
        backstory="Você conhece a capacidade da frota regional e sabe ofertar uma janela realista.",
        tools=[CRMClientTool()],
        llm=llm,
        allow_delegation=False,
    )

    extract = Task(
        description=(
            "Fala: «{transcript}»\n"
            "Extraia: endereço, data (YYYY-MM-DD), janela (manhã/tarde), volume_estimado_kg.\n"
            'JSON: {{"endereco": "...", "data": "...", "janela": "...", "volume_kg": <num>, "needs": []}}\n'
            "Se faltar algo crítico, liste em 'needs'."
        ),
        expected_output="JSON",
        agent=extractor,
    )

    schedule = Task(
        description=(
            "Com os dados extraídos:\n"
            "- Se `needs` não vazio → peça esclarecimento (escalate=false, reply pergunta).\n"
            "- Caso contrário → registre ticket via CRM (create_ticket) e confirme.\n"
            'JSON: {{"reply": "...", "escalate": bool, "reason": null|"...", "follow_up_sms": null|"..."}}'
        ),
        expected_output="JSON",
        agent=scheduler,
        context=[extract],
    )

    return Crew(agents=[extractor, scheduler], tasks=[extract, schedule], process=Process.sequential, verbose=False)


def run_pickup_crew(state: dict[str, Any]) -> dict[str, Any]:
    crew = _build_crew()
    result = crew.kickoff(inputs={"transcript": state.get("transcript", "")})
    raw = result.raw if hasattr(result, "raw") else result
    try:
        return json.loads(str(raw).strip().strip("`").removeprefix("json"))
    except json.JSONDecodeError:
        return {"reply": "Vou transferir para um atendente finalizar seu agendamento.", "escalate": True, "reason": "parse_fail"}
