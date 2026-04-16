"""PII masking is security-critical — any regression should fail CI hard."""

from __future__ import annotations

import pytest

from orchestrator.nodes.guardrails import pii_mask


@pytest.mark.asyncio
async def test_masks_cpf():
    state = {"transcript": "Meu CPF é 123.456.789-09, pode consultar?"}
    out = await pii_mask(state)
    assert "123.456.789-09" not in out["transcript"]
    assert any(k.startswith("[CPF_") for k in out["pii_mapping"])


@pytest.mark.asyncio
async def test_masks_cnpj():
    state = {"transcript": "Sou da empresa 00.000.000/0001-91"}
    out = await pii_mask(state)
    assert "00.000.000/0001-91" not in out["transcript"]


@pytest.mark.asyncio
async def test_masks_phone():
    state = {"transcript": "Meu telefone é (11) 98888-7777"}
    out = await pii_mask(state)
    assert "98888-7777" not in out["transcript"]


@pytest.mark.asyncio
async def test_masks_email():
    state = {"transcript": "Me escreve no foo.bar@example.com"}
    out = await pii_mask(state)
    assert "foo.bar@example.com" not in out["transcript"]


@pytest.mark.asyncio
async def test_preserves_non_pii():
    state = {"transcript": "Quero saber o frete de São Paulo pra Curitiba"}
    out = await pii_mask(state)
    assert out["transcript"] == state["transcript"]
    assert out["pii_mapping"] == {}
