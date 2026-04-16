"""Complaint crew — severity classifier + empathetic responder."""

from __future__ import annotations

import json
import os
from typing import Any

from crewai import Agent, Crew, Process, Task
from crewai.llm import LLM

from agents.tools import CRMClientTool, RagRetrieverTool


def _llm() -> LLM:
    return LLM(model=os.getenv("PRIMARY_MODEL", "claude-sonnet-4-6"), temperature=0.3)


def _build_crew() -> Crew:
    llm = _llm()

    classifier = Agent(
        role="Classificador de severidade de reclamação",
        goal="Determinar se a reclamação é baixa, média, alta ou crítica (risco à integridade/lei).",
        backstory="Você é treinado em governança de SAC e conhece bem a escala CDC.",
        llm=llm,
        allow_delegation=False,
    )

    responder = Agent(
        role="Atendente SAC sênior",
        goal="Responder com empatia, registrar ticket no CRM e definir se precisa escalar.",
        backstory="Você atendeu 10k+ chamadas. Sabe validar sentimento antes de oferecer solução.",
        tools=[CRMClientTool(), RagRetrieverTool()],
        llm=llm,
        allow_delegation=False,
    )

    classify = Task(
        description=(
            "Fala: «{transcript}»\n"
            "Classifique severidade em: baixa | media | alta | critica. "
            'Responda JSON: {{"severity": "...", "reason": "..."}}'
        ),
        expected_output="JSON",
        agent=classifier,
    )

    respond = Task(
        description=(
            "Dada a severidade, responda o cliente:\n"
            "- critica → escalate imediato, fala curta reconhecendo a gravidade.\n"
            "- alta → escalate + ticket criado.\n"
            "- media/baixa → ticket criado, responde com prazo de retorno.\n\n"
            "Use RAG (doc_type='policy') para confirmar prazos.\n"
            "Crie ticket via CRM se severity != baixa.\n"
            "Responda JSON: "
            '{{"reply": "...", "escalate": bool, "reason": "...", "follow_up_sms": "..." ou null}}'
        ),
        expected_output="JSON",
        agent=responder,
        context=[classify],
    )

    return Crew(agents=[classifier, responder], tasks=[classify, respond], process=Process.sequential, verbose=False)


def run_complaint_crew(state: dict[str, Any]) -> dict[str, Any]:
    crew = _build_crew()
    result = crew.kickoff(inputs={"transcript": state.get("transcript", "")})
    raw = result.raw if hasattr(result, "raw") else result
    try:
        return json.loads(str(raw).strip().strip("`").removeprefix("json"))
    except json.JSONDecodeError:
        return {"reply": "Lamento pelo ocorrido. Vou transferir você para um especialista.", "escalate": True, "reason": "parse_fail"}
