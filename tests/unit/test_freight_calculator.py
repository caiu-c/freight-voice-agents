"""Freight calculator — deterministic math, no LLM involved.

These tests protect against accidental tier-discount regressions and
coverage-table drift.
"""

from __future__ import annotations

import pytest

from agents.tools.freight_calculator import FreightCalculatorTool


@pytest.fixture
def tool():
    return FreightCalculatorTool()


def test_unknown_route_returns_error(tool):
    out = tool._run(
        origin_city="Tóquio",
        dest_city="Osaka",
        weight_kg=100,
        modal="rodoviario",
    )
    assert out.get("error") == "unknown_route"


def test_quote_sp_to_curitiba(tool):
    out = tool._run(
        origin_city="São Paulo",
        dest_city="Curitiba",
        weight_kg=200,
        modal="rodoviario",
        customer_tier="standard",
    )
    assert out["distancia_km"] == 408
    assert out["total_brl"] > 0


def test_premium_tier_discount(tool):
    standard = tool._run(origin_city="São Paulo", dest_city="Curitiba", weight_kg=200,
                         modal="rodoviario", customer_tier="standard")
    premium = tool._run(origin_city="São Paulo", dest_city="Curitiba", weight_kg=200,
                        modal="rodoviario", customer_tier="premium")
    assert premium["total_brl"] < standard["total_brl"]
    # Premium discount is 8% — approximate check
    assert abs(premium["desconto_tier_pct"] - 8.0) < 0.01


def test_aereo_modal_is_more_expensive_than_rodoviario(tool):
    road = tool._run(origin_city="São Paulo", dest_city="Rio de Janeiro", weight_kg=30, modal="rodoviario")
    air = tool._run(origin_city="São Paulo", dest_city="Rio de Janeiro", weight_kg=30, modal="aereo")
    assert air["total_brl"] > road["total_brl"]
