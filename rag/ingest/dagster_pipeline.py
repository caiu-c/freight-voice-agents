"""Dagster job: seed docs → chunk → embed → upsert into Qdrant.

Run via:
    uv run dagster job execute -f rag/ingest/dagster_pipeline.py -j ingest_freight_docs

Or use the webserver (``make dagster-ui``) to trigger manually.
"""

from __future__ import annotations

import os
from pathlib import Path

from dagster import (
    AssetExecutionContext,
    Definitions,
    MaterializeResult,
    MetadataValue,
    asset,
    define_asset_job,
)

from rag.ingest.chunking import chunk
from rag.ingest.loaders import RawDoc, load_markdown, load_pdf, load_rate_table_csv


SEED_DIR = Path(os.getenv("SEED_DIR", "data/seed")).resolve()


@asset(group_name="rag_ingest")
def loaded_documents(context: AssetExecutionContext) -> list[RawDoc]:
    """Walk `data/seed/` and dispatch to the right loader per extension."""
    docs: list[RawDoc] = []
    for p in sorted(SEED_DIR.rglob("*")):
        if p.is_dir():
            continue
        suffix = p.suffix.lower()
        if suffix == ".md":
            docs.extend(load_markdown(p, doc_type="faq"))
        elif suffix == ".csv":
            modal = "aereo" if "aereo" in p.name.lower() else "rodoviario"
            docs.extend(load_rate_table_csv(p, modal=modal))
        elif suffix == ".pdf":
            docs.extend(load_pdf(p, doc_type="policy"))
        else:
            context.log.info(f"Skipping {p.name} (unsupported type)")
    context.add_output_metadata({"n_docs": len(docs), "seed_dir": str(SEED_DIR)})
    return docs


@asset(group_name="rag_ingest")
def chunked_documents(loaded_documents: list[RawDoc]) -> list[RawDoc]:
    chunks = chunk(loaded_documents)
    return chunks


@asset(group_name="rag_ingest")
def indexed_chunks(context: AssetExecutionContext, chunked_documents: list[RawDoc]) -> MaterializeResult:
    """Upsert chunks into Qdrant."""
    from rag.retrievers.hybrid import HybridRetriever  # noqa: PLC0415

    retriever = HybridRetriever.from_env()
    n = retriever.index(chunked_documents)
    context.log.info(f"Indexed {n} chunks into {retriever.collection}")
    return MaterializeResult(
        metadata={
            "n_indexed": n,
            "collection": retriever.collection,
            "qdrant_url": MetadataValue.url(retriever.qdrant_url),
        }
    )


ingest_freight_docs = define_asset_job(
    name="ingest_freight_docs",
    selection=["loaded_documents", "chunked_documents", "indexed_chunks"],
)

defs = Definitions(
    assets=[loaded_documents, chunked_documents, indexed_chunks],
    jobs=[ingest_freight_docs],
)
