"""Quote crew — three-agent CrewAI team producing a freight estimate.

The crew mirrors how a real sales team operates:

  1. **price_researcher** — extracts trip parameters, consults RAG for rules,
     calls the freight calculator.
  2. **rule_checker** — verifies the quote against policy (coverage area,
     minimum charges, customer tier discounts).
  3. **composer** — turns the verified quote into a short spoken reply
     (≤45s when read aloud at normal cadence).

Agents share tools so either can look something up, but tasks are ordered
sequentially to keep the reasoning auditable.
"""

from __future__ import annotations

import os
from typing import Any

from crewai import Agent, Crew, Process, Task
from crewai.llm import LLM

from agents.tools import (
    CRMClientTool,
    FreightCalculatorTool,
    RagRetrieverTool,
)


def _llm() -> LLM:
    """Primary chat model for crew agents (Claude Sonnet 4.6 by default)."""
    return LLM(
        model=os.getenv("PRIMARY_MODEL", "claude-sonnet-4-6"),
        temperature=0.2,
    )


def _build_crew() -> Crew:
    llm = _llm()
    tools_all = [FreightCalculatorTool(), RagRetrieverTool(), CRMClientTool()]

    price_researcher = Agent(
        role="Pesquisador de preço de frete",
        goal=(
            "Extrair origem, destino, peso e modal da fala do cliente, consultar políticas "
            "relevantes via RAG, e calcular uma estimativa usando o freight_calculator."
        ),
        backstory=(
            "Você trabalha há 5 anos no setor comercial de uma transportadora rodoviária. "
            "Conhece as nuances de precificação e sabe quando um pedido precisa de cotação "
            "humana (ex: carga perigosa, rota fora de cobertura)."
        ),
        tools=tools_all,
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )

    rule_checker = Agent(
        role="Auditor de política comercial",
        goal=(
            "Validar que a cotação respeita as regras vigentes: valor mínimo, cobertura "
            "geográfica, desconto correto por tier de cliente, SLA prometível."
        ),
        backstory=(
            "Você é meticuloso e protege a empresa de cotações fora de política. Quando "
            "identifica um problema, recalcula ou sinaliza necessidade de aprovação humana."
        ),
        tools=[RagRetrieverTool()],
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )

    composer = Agent(
        role="Redator de resposta para voz",
        goal=(
            "Transformar uma cotação validada em uma fala curta (≤45s), natural, em "
            "português brasileiro, que o OpenCall possa sintetizar em voz."
        ),
        backstory=(
            "Você escreve para voz, não para tela. Usa frases curtas, evita números "
            "longos (prefere arredondar), menciona o prazo e deixa claro que é uma estimativa."
        ),
        tools=[],
        llm=llm,
        verbose=False,
        allow_delegation=False,
    )

    research_task = Task(
        description=(
            "Fala do cliente (já mascarada de PII): «{transcript}»\n"
            "Cliente (se identificado): {customer}\n\n"
            "1. Extraia origem, destino, peso (kg) e modal (rodoviario|aereo) da fala.\n"
            "   Se faltarem dados, liste perguntas de esclarecimento em vez de adivinhar.\n"
            "2. Use o rag_retriever com doc_type='policy' para verificar se a rota e o "
            "   tipo de mercadoria são atendidos.\n"
            "3. Chame o freight_calculator com os parâmetros extraídos.\n"
            "4. Responda em JSON:\n"
            '   {{"ok": true|false, "missing": [...], "quote": <saída do calc>, '
            '    "sources": [...], "notes": "..."}}'
        ),
        expected_output="JSON descrito acima.",
        agent=price_researcher,
    )

    check_task = Task(
        description=(
            "Receba a cotação do agente anterior. Verifique via RAG:\n"
            "- Valor mínimo por modal (ex: rodoviário ≥ R$ 120).\n"
            "- Desconto por tier coerente com a política.\n"
            "- SLA prometido compatível com a distância.\n\n"
            "Se algo estiver fora de política, recalcule ou sinalize 'needs_human'. "
            "Responda em JSON: "
            '{{"approved": true|false, "adjustments": [...], "final_quote": {{…}} ou null, "reasons": [...]}}'
        ),
        expected_output="JSON descrito acima.",
        agent=rule_checker,
        context=[research_task],
    )

    compose_task = Task(
        description=(
            "Pegue o resultado validado e produza um JSON final pronto para o orquestrador:\n"
            '{{"reply": "<fala curta para TTS>", "escalate": <bool>, '
            ' "follow_up_sms": "<texto curto ou null>", "reason": "<se escalate>"}}\n\n'
            "Regras de estilo: \n"
            "- 2–3 frases, tom cordial e direto.\n"
            "- Valores em reais com no máximo 2 casas decimais, arredonde para facilitar a fala.\n"
            "- Mencione o prazo estimado e que é uma estimativa.\n"
            "- Se approved=false, coloque escalate=true e um motivo claro."
        ),
        expected_output="JSON descrito acima — SEM texto fora do JSON.",
        agent=composer,
        context=[check_task],
    )

    return Crew(
        agents=[price_researcher, rule_checker, composer],
        tasks=[research_task, check_task, compose_task],
        process=Process.sequential,
        verbose=False,
    )


def _parse_final(raw: Any) -> dict[str, Any]:
    """Best-effort extraction of the crew's final JSON output."""
    import json  # noqa: PLC0415

    if isinstance(raw, dict):
        return raw
    text = str(raw).strip()
    # Strip markdown code fences if the model wrapped the JSON.
    if text.startswith("```"):
        text = text.strip("`")
        text = text.split("\n", 1)[1] if "\n" in text else text
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {
            "reply": "Desculpe, preciso transferir você para um atendente para confirmar essa cotação.",
            "escalate": True,
            "reason": "crew_output_unparseable",
        }


def run_quote_crew(state: dict[str, Any]) -> dict[str, Any]:
    """Synchronous entrypoint called from the LangGraph dispatch node."""
    crew = _build_crew()
    result = crew.kickoff(inputs={
        "transcript": state.get("transcript", ""),
        "customer": state.get("customer_id") or "anônimo",
    })
    return _parse_final(result.raw if hasattr(result, "raw") else result)
