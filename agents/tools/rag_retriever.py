"""Thin CrewAI tool wrapper around the hybrid RAG retriever.

The heavy lifting lives in `rag.retrievers.hybrid.HybridRetriever`. This wrapper
exists so CrewAI agents can declare `tools=[RagRetrieverTool()]` without
knowing retrieval internals.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


DocType = Literal["policy", "rate_table", "faq", "any"]


class RagArgs(BaseModel):
    query: str = Field(..., description="Pergunta ou termo de busca em linguagem natural.")
    doc_type: DocType = Field("any", description="Filtrar por tipo de documento.")
    modal: Literal["rodoviario", "aereo", "any"] = "any"
    k: int = Field(5, ge=1, le=20, description="Quantos chunks finais retornar.")


@lru_cache(maxsize=1)
def _retriever():
    from rag.retrievers.hybrid import HybridRetriever  # noqa: PLC0415
    return HybridRetriever.from_env()


class RagRetrieverTool(BaseTool):
    name: str = "rag_retriever"
    description: str = (
        "Busca trechos relevantes nos documentos internos (políticas, tabelas de frete, FAQ) "
        "via hybrid retrieval (BM25 + denso + rerank). Use para fundamentar respostas com fontes."
    )
    args_schema: type[BaseModel] = RagArgs

    def _run(self, query: str, doc_type: DocType = "any", modal: str = "any", k: int = 5) -> list[dict]:
        filters: dict[str, str] = {}
        if doc_type != "any":
            filters["doc_type"] = doc_type
        if modal != "any":
            filters["modal"] = modal
        results = _retriever().retrieve(query=query, k=k, filters=filters)
        return [r.model_dump() for r in results]
