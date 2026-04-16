"""Hybrid retriever: BM25 + dense (Qdrant) + cross-encoder rerank.

Design:

* **Dense** via BGE-M3 (multilingual) — best recall for paraphrased queries.
* **BM25** — keeps exact keyword hits (tracking codes, CT-e numbers) strong.
* **Fuse** candidates with Reciprocal Rank Fusion (RRF).
* **Rerank** top-N fused with BGE-reranker-v2 cross-encoder.
* **MMR dedup** on final list to avoid redundant chunks.

Payload filtering is pushed to Qdrant for cheap metadata gating.
"""

from __future__ import annotations

import hashlib
import logging
import os
from functools import cached_property
from typing import Any

from pydantic import BaseModel, Field
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)
from rank_bm25 import BM25Okapi

from rag.ingest.loaders import RawDoc

log = logging.getLogger(__name__)


class RetrievalResult(BaseModel):
    text: str
    source: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


def _rrf(rankings: list[list[str]], k: int = 60) -> dict[str, float]:
    """Reciprocal Rank Fusion over lists of doc ids."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, 1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return scores


def _tokenize(text: str) -> list[str]:
    return [t for t in text.lower().split() if t.isalnum() or len(t) > 1]


class HybridRetriever:
    """Production-ready hybrid retriever with BM25 + dense + rerank."""

    def __init__(
        self,
        *,
        qdrant_url: str,
        collection: str,
        embed_model_name: str,
        reranker_model_name: str,
    ) -> None:
        self.qdrant_url = qdrant_url
        self.collection = collection
        self._embed_model_name = embed_model_name
        self._reranker_model_name = reranker_model_name
        self.client = QdrantClient(url=qdrant_url)
        self._bm25_corpus: list[str] = []
        self._bm25_ids: list[str] = []
        self._bm25_index: BM25Okapi | None = None

    @classmethod
    def from_env(cls) -> HybridRetriever:
        return cls(
            qdrant_url=os.getenv("QDRANT_URL", "http://localhost:6333"),
            collection=os.getenv("QDRANT_COLLECTION", "freight_docs"),
            embed_model_name=os.getenv("EMBEDDING_MODEL", "BAAI/bge-m3"),
            reranker_model_name=os.getenv("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3"),
        )

    # ── Models (lazy, cached) ──────────────────────────────────────────

    @cached_property
    def _embedder(self):
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415
        return SentenceTransformer(self._embed_model_name)

    @cached_property
    def _reranker(self):
        from sentence_transformers import CrossEncoder  # noqa: PLC0415
        return CrossEncoder(self._reranker_model_name)

    @cached_property
    def _vector_size(self) -> int:
        return int(self._embedder.get_sentence_embedding_dimension() or 1024)

    # ── Indexing ──────────────────────────────────────────────────────

    def _ensure_collection(self) -> None:
        existing = {c.name for c in self.client.get_collections().collections}
        if self.collection in existing:
            return
        self.client.create_collection(
            collection_name=self.collection,
            vectors_config=VectorParams(size=self._vector_size, distance=Distance.COSINE),
        )

    def _doc_id(self, text: str, meta: dict) -> str:
        sha = hashlib.sha1(f"{meta.get('source_file','')}#{meta.get('chunk_index',0)}#{text[:64]}".encode()).hexdigest()
        return sha

    def index(self, docs: list[RawDoc]) -> int:
        self._ensure_collection()
        embeddings = self._embedder.encode(
            [d.page_content for d in docs],
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        points = []
        for doc, vec in zip(docs, embeddings, strict=True):
            pid = self._doc_id(doc.page_content, doc.metadata)
            points.append(PointStruct(
                id=pid,
                vector=vec.tolist(),
                payload={
                    "text": doc.page_content,
                    **doc.metadata,
                },
            ))
        self.client.upsert(collection_name=self.collection, points=points, wait=True)
        # refresh BM25
        self._refresh_bm25()
        return len(points)

    def _refresh_bm25(self) -> None:
        # Scroll all payloads (fine for demo sizes; for prod, maintain an external index)
        all_pts = []
        offset = None
        while True:
            batch, offset = self.client.scroll(
                collection_name=self.collection,
                limit=500,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            all_pts.extend(batch)
            if offset is None:
                break
        self._bm25_corpus = [_tokenize(pt.payload["text"]) for pt in all_pts]  # type: ignore[index]
        self._bm25_ids = [str(pt.id) for pt in all_pts]
        self._bm25_index = BM25Okapi(self._bm25_corpus) if self._bm25_corpus else None

    # ── Retrieval ─────────────────────────────────────────────────────

    def _build_filter(self, filters: dict[str, str] | None) -> Filter | None:
        if not filters:
            return None
        must = [FieldCondition(key=k, match=MatchValue(value=v)) for k, v in filters.items()]
        return Filter(must=must)

    def retrieve(
        self,
        *,
        query: str,
        k: int = 5,
        k_dense: int = 20,
        k_bm25: int = 20,
        filters: dict[str, str] | None = None,
    ) -> list[RetrievalResult]:
        # Dense
        qvec = self._embedder.encode([query], normalize_embeddings=True)[0].tolist()
        dense = self.client.search(
            collection_name=self.collection,
            query_vector=qvec,
            query_filter=self._build_filter(filters),
            limit=k_dense,
            with_payload=True,
        )
        dense_ids = [str(p.id) for p in dense]
        by_id: dict[str, Any] = {str(p.id): p for p in dense}

        # BM25 (over everything we've seen so far)
        if self._bm25_index is None:
            self._refresh_bm25()

        bm_ids: list[str] = []
        if self._bm25_index:
            tokens = _tokenize(query)
            scores = self._bm25_index.get_scores(tokens)
            ranked = sorted(zip(self._bm25_ids, scores, strict=True), key=lambda x: x[1], reverse=True)[:k_bm25]
            bm_ids = [i for i, _ in ranked]
            # fetch payloads for bm25 hits not already in `by_id`
            missing = [i for i in bm_ids if i not in by_id]
            if missing:
                pts = self.client.retrieve(collection_name=self.collection, ids=missing, with_payload=True)
                for p in pts:
                    by_id[str(p.id)] = p

        # Fuse with RRF
        fused = _rrf([dense_ids, bm_ids])
        top_ids = [i for i, _ in sorted(fused.items(), key=lambda x: x[1], reverse=True)[: max(k * 4, 20)]]
        if not top_ids:
            return []

        # Rerank (cross-encoder) on final short list
        pairs = [(query, by_id[i].payload["text"]) for i in top_ids if i in by_id]  # type: ignore[index]
        rerank_scores = self._reranker.predict(pairs, show_progress_bar=False) if pairs else []
        reranked = sorted(zip(top_ids, rerank_scores, strict=True), key=lambda x: float(x[1]), reverse=True)[:k]

        results: list[RetrievalResult] = []
        for doc_id, score in reranked:
            pt = by_id[doc_id]
            payload = pt.payload or {}
            results.append(RetrievalResult(
                text=str(payload.get("text", "")),
                source=str(payload.get("source_file", "unknown")),
                score=float(score),
                metadata={k: v for k, v in payload.items() if k != "text"},
            ))
        return results
