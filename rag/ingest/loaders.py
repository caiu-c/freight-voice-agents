"""Document loaders — one function per source type.

Each loader returns a list of ``Document`` objects carrying `page_content` and
structured `metadata`. Metadata keys are consistent across loaders so the
retriever can filter uniformly.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass
class RawDoc:
    page_content: str
    metadata: dict[str, str | int]


def load_markdown(path: Path, *, doc_type: str = "faq", **extra_meta: str) -> list[RawDoc]:
    """Load a markdown file; metadata includes the section headings hierarchy."""
    lines = path.read_text(encoding="utf-8").splitlines()
    docs: list[RawDoc] = []
    buf: list[str] = []
    current_h2 = ""
    current_h3 = ""

    def flush():
        text = "\n".join(buf).strip()
        if text:
            docs.append(RawDoc(
                page_content=text,
                metadata={
                    "source_file": path.name,
                    "doc_type": doc_type,
                    "section_h2": current_h2,
                    "section_h3": current_h3,
                    **extra_meta,
                },
            ))

    for line in lines:
        if line.startswith("## "):
            flush()
            buf = [line]
            current_h2 = line[3:].strip()
            current_h3 = ""
        elif line.startswith("### "):
            flush()
            buf = [line]
            current_h3 = line[4:].strip()
        else:
            buf.append(line)
    flush()
    return docs


def load_rate_table_csv(path: Path, *, modal: str = "rodoviario", **extra_meta: str) -> list[RawDoc]:
    """Load a CSV rate table; one RawDoc per row with header embedded."""
    docs: list[RawDoc] = []
    with path.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        header_desc = ", ".join(reader.fieldnames or [])
        for i, row in enumerate(reader, 1):
            body = "\n".join(f"{k}: {v}" for k, v in row.items() if v)
            text = f"[{path.stem}] {header_desc}\n{body}"
            docs.append(RawDoc(
                page_content=text,
                metadata={
                    "source_file": path.name,
                    "doc_type": "rate_table",
                    "row": i,
                    "modal": modal,
                    **{f"col_{k}": str(v) for k, v in row.items() if k in ("origem_uf", "destino_uf", "faixa_peso_kg")},
                    **extra_meta,
                },
            ))
    return docs


def load_pdf(path: Path, *, doc_type: str = "policy", **extra_meta: str) -> list[RawDoc]:
    """Load a PDF, one RawDoc per page. Uses pypdf (lightweight)."""
    try:
        from pypdf import PdfReader  # noqa: PLC0415
    except ImportError as e:
        raise RuntimeError("pypdf not installed — install with `uv pip install pypdf`") from e

    reader = PdfReader(str(path))
    docs: list[RawDoc] = []
    for page_no, page in enumerate(reader.pages, 1):
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        docs.append(RawDoc(
            page_content=text,
            metadata={
                "source_file": path.name,
                "doc_type": doc_type,
                "page": page_no,
                **extra_meta,
            },
        ))
    return docs
