"""Shared filter-builder helpers.

Keeps the call sites tidy when a crew needs both a doc_type and a modal filter.
"""

from __future__ import annotations

from typing import Literal


def for_quote(modal: Literal["rodoviario", "aereo"] | None = None) -> dict[str, str]:
    f: dict[str, str] = {"doc_type": "rate_table"}
    if modal:
        f["modal"] = modal
    return f


def for_policy(language: str = "pt-BR") -> dict[str, str]:
    return {"doc_type": "policy", "language": language}


def for_faq() -> dict[str, str]:
    return {"doc_type": "faq"}
