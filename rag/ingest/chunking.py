"""Chunking strategies — picked per doc_type.

Policies and FAQ get recursive-by-heading chunking; rate tables are already
row-sized and pass through; PDFs get sentence-level recursive chunking.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from rag.ingest.loaders import RawDoc


_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÂÃÉÊÍÓÔÕÚÇ])")


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_RE.split(text) if s.strip()]


def _recursive(text: str, max_chars: int, overlap: int) -> list[str]:
    sentences = _split_sentences(text) or [text]
    chunks: list[str] = []
    cur = ""
    for s in sentences:
        if len(cur) + len(s) + 1 > max_chars and cur:
            chunks.append(cur.strip())
            # overlap: keep trailing `overlap` chars as prefix for continuity
            cur = cur[-overlap:] + " " + s if overlap else s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        chunks.append(cur.strip())
    return chunks


def chunk(docs: Iterable[RawDoc]) -> list[RawDoc]:
    out: list[RawDoc] = []
    for doc in docs:
        dt = doc.metadata.get("doc_type", "faq")
        if dt == "rate_table":
            out.append(doc)
            continue

        max_chars = 2400 if dt == "policy" else 1600
        overlap = 200 if dt == "policy" else 120

        for i, ch in enumerate(_recursive(doc.page_content, max_chars, overlap)):
            out.append(RawDoc(
                page_content=ch,
                metadata={**doc.metadata, "chunk_index": i},
            ))
    return out
