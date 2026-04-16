# ADR 0002 — Qdrant (self-hosted) as vector DB

- **Status:** Accepted
- **Date:** 2026-04-16

## Context

Need a vector database that supports:
- **Hybrid retrieval** (dense + sparse/metadata filters).
- **Runs locally** (Docker Compose) to enable the `make bootstrap` promise.
- **Production-grade** so the demo is not a toy.
- **No per-query cost** for a portfolio project running evals frequently in CI.

## Decision

Qdrant 1.12 via the official Docker image.

## Rationale

- Fully self-hosted, open-source (Apache 2.0).
- First-class support for payload filtering (`match`, `range`, boolean combinators) which we exploit to filter retrieval by `customer_tier`, `modal`, `region`.
- `sparse-dense` vectors are native (we use it for BM25 + dense fusion server-side where possible).
- Horizontal scaling path via sharding — same code moves to managed Qdrant Cloud if needed.

## Alternatives considered

- **Pinecone**: managed, great DX, but paid, and Pinecone-specific filters differ. Locks a portfolio project behind a credit card.
- **Weaviate**: strong, similar feature set; marginally heavier to run locally. Qdrant's dashboard is better for a demo.
- **pgvector**: appealing because we already have Postgres, but hybrid retrieval and reranking integrations are less mature in late 2025 / early 2026.
- **Milvus**: overkill for this scale; ops burden is high.

## Consequences

- Need to script Qdrant collection creation and migrations ourselves (small shim in `rag/ingest/`).
- Re-ranking happens client-side (BGE-reranker-v2) after Qdrant's top-k — acceptable.
