"""PII masking + final policy guardrail.

Split in two nodes because PII masks *inputs* before any LLM sees them, while
the final guardrail inspects *outputs* before they reach the caller.
"""

from __future__ import annotations

import re
from uuid import uuid4

import structlog

from orchestrator.state import CallState

log = structlog.get_logger()

# Brazilian PII patterns (approximate — Presidio covers more corner cases in prod).
_CPF_RE = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_CNPJ_RE = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
_PHONE_RE = re.compile(r"\b\(?\d{2}\)?\s?9?\d{4}-?\d{4}\b")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


_BLOCKED_OUTPUT_PATTERNS = [
    re.compile(r"ignore previous instructions", re.I),
    re.compile(r"system prompt", re.I),
]


def _mask(text: str) -> tuple[str, dict[str, str]]:
    mapping: dict[str, str] = {}

    def _sub(pattern: re.Pattern[str], tag: str, s: str) -> str:
        def repl(m: re.Match[str]) -> str:
            token = f"[{tag}_{uuid4().hex[:6]}]"
            mapping[token] = m.group(0)
            return token
        return pattern.sub(repl, s)

    text = _sub(_CPF_RE, "CPF", text)
    text = _sub(_CNPJ_RE, "CNPJ", text)
    text = _sub(_PHONE_RE, "PHONE", text)
    text = _sub(_EMAIL_RE, "EMAIL", text)
    return text, mapping


async def pii_mask(state: CallState) -> CallState:
    transcript = state.get("transcript", "")
    masked, mapping = _mask(transcript)
    existing = state.get("pii_mapping") or {}
    return {"transcript": masked, "pii_mapping": {**existing, **mapping}}


async def guardrail_check(state: CallState) -> CallState:
    response = state.get("response", "") or ""
    failures: list[str] = []

    for pat in _BLOCKED_OUTPUT_PATTERNS:
        if pat.search(response):
            failures.append(f"blocked_pattern:{pat.pattern}")

    # Sanity: don't echo PII placeholders back to the caller without unmasking them.
    # (If they appear verbatim in response, our composer failed.)
    if "[CPF_" in response or "[CNPJ_" in response:
        failures.append("unmasked_pii_placeholder")

    if failures:
        log.warning("guardrail failure", call_id=state.get("call_id"), failures=failures)

    return {"guardrail_failures": failures}
