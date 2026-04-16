"""Integration test: index seed + retrieve → expect relevant chunks.

Requires Qdrant running (docker compose service `qdrant` or the one brought up
by the `qdrant` CI job).
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = [pytest.mark.integration]


@pytest.fixture(scope="module")
def retriever():
    from rag.ingest.chunking import chunk  # noqa: PLC0415
    from rag.ingest.loaders import load_markdown, load_rate_table_csv  # noqa: PLC0415
    from rag.retrievers.hybrid import HybridRetriever  # noqa: PLC0415

    r = HybridRetriever.from_env()
    r.collection = "freight_docs_test"

    docs = []
    docs += load_markdown(Path("data/seed/politicas_entrega.md"), doc_type="policy")
    docs += load_markdown(Path("data/seed/faq_clientes.md"), doc_type="faq")
    docs += load_rate_table_csv(Path("data/seed/tabela_frete_rodoviario.csv"), modal="rodoviario")

    r.index(chunk(docs))
    return r


def test_retriever_finds_policy_on_complaint_window(retriever):
    results = retriever.retrieve(query="até quantos dias posso reclamar de dano?", k=3)
    assert results, "expected at least one result"
    joined = " ".join(r.text.lower() for r in results)
    assert "10 dias" in joined or "dez dias" in joined


def test_retriever_respects_doc_type_filter(retriever):
    results = retriever.retrieve(
        query="quanto custa frete rodoviário",
        k=5,
        filters={"doc_type": "rate_table"},
    )
    assert results
    assert all(r.metadata.get("doc_type") == "rate_table" for r in results)
