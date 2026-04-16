# ADR 0003 — BGE-M3 embeddings + BGE-reranker-v2

- **Status:** Accepted
- **Date:** 2026-04-16

## Context

Callers speak **Portuguese (BR)**; policy documents are PT-BR; some reference docs (academic freight studies, ANTT English abstracts) are in English. We need embeddings that encode both languages into a shared space, plus a reranker to boost precision.

## Decision

- **Embeddings**: `BAAI/bge-m3` (1024-dim, multilingual, SOTA on MTEB-BR).
- **Reranker**: `BAAI/bge-reranker-v2-m3` (cross-encoder).

## Rationale

- MTEB-BR benchmarks in 2025–2026 consistently show bge-m3 beating OpenAI `text-embedding-3-*` on Portuguese retrieval while being free to self-host.
- Shared-space multilingual avoids the need for translation pipelines.
- BGE reranker-v2 pairs with the retriever — same team, same training distribution.
- Both models are available on Hugging Face with permissive licenses.

## Alternatives considered

- **OpenAI `text-embedding-3-large`**: cloud-only, paid, and benchmarks weaker than bge-m3 on PT retrieval.
- **Cohere Rerank**: excellent quality but paid per call, which blows up eval CI costs.
- **Voyage-3-lite**: competitive but not as multilingual; would force us to stick to PT only.

## Consequences

- First-boot downloads ~2 GiB of model weights — cached in a Docker volume to avoid re-downloads.
- Reranker inference runs on CPU acceptably up to ~20 candidates; for higher k we'd need a GPU (out of scope for demo).
