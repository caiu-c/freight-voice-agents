"""Smoke regression: a handful of utterances must classify correctly.

Uses whichever classifier is live (zero-shot or LoRA) — this is a guardrail
against catastrophic regressions, not a replacement for full RAGAS-style evals.
"""

from __future__ import annotations

import pytest

from orchestrator.nodes.intent import classify_intent
from orchestrator.state import Intent

pytestmark = [pytest.mark.evals, pytest.mark.slow]


@pytest.mark.parametrize("text,expected", [
    ("Quanto fica pra mandar 100 kg de São Paulo pra Curitiba?", Intent.QUOTE),
    ("Preciso saber onde tá minha encomenda BR1234567", Intent.TRACKING),
    ("Meu produto chegou quebrado, que absurdo!", Intent.COMPLAINT),
    ("Quero agendar uma coleta pra amanhã de manhã", Intent.PICKUP),
])
@pytest.mark.asyncio
async def test_intents(text, expected):
    out = await classify_intent({"transcript": text})
    assert out["intent"] == expected, (text, out)
