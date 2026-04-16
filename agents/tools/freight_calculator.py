"""Freight pricing calculator.

Model inspired by ANTT's Resolução 5.867/2020 structure (CCD = custo por km +
CC = custo fixo por carga) without using real published coefficients — values
are plausible placeholders. A real implementation would pull coefficients from
a table indexed by commodity category, axles, and region.
"""

from __future__ import annotations

import math
from typing import Literal

from crewai.tools import BaseTool
from pydantic import BaseModel, Field


Modal = Literal["rodoviario", "aereo"]


# Toy per-km rate by modal (BRL / km). Real: from ANTT table + commodity class.
_BASE_PER_KM = {
    "rodoviario": 2.85,
    "aereo": 18.50,
}

# Fixed load cost (BRL) baseline.
_BASE_FIXED = {
    "rodoviario": 180.0,
    "aereo": 420.0,
}

# Rough city-to-city km (major BR city pairs). Real: use OSRM/Google Distance Matrix.
_DISTANCES_KM: dict[tuple[str, str], int] = {
    ("são paulo", "curitiba"): 408,
    ("são paulo", "rio de janeiro"): 430,
    ("são paulo", "belo horizonte"): 586,
    ("são paulo", "porto alegre"): 1119,
    ("são paulo", "brasília"): 1015,
    ("rio de janeiro", "belo horizonte"): 441,
    ("rio de janeiro", "curitiba"): 852,
    ("curitiba", "porto alegre"): 711,
}


def _lookup_distance(origin: str, dest: str) -> int | None:
    key = (origin.strip().lower(), dest.strip().lower())
    return _DISTANCES_KM.get(key) or _DISTANCES_KM.get((key[1], key[0]))


class FreightCalcArgs(BaseModel):
    origin_city: str = Field(..., description="Cidade de origem (ex: 'São Paulo').")
    dest_city: str = Field(..., description="Cidade de destino.")
    weight_kg: float = Field(..., gt=0, description="Peso total em kg.")
    modal: Modal = Field("rodoviario", description="rodoviario | aereo")
    customer_tier: Literal["standard", "premium", "enterprise"] = "standard"


class FreightCalculatorTool(BaseTool):
    name: str = "freight_calculator"
    description: str = (
        "Calcula o valor estimado de frete dadas cidades de origem/destino, peso e modal. "
        "Usa tabela interna baseada em estrutura ANTT (CCD + CC). "
        "Retorna JSON com breakdown: distancia_km, custo_variavel, custo_fixo, acrescimo_peso, "
        "desconto_tier, total_brl."
    )
    args_schema: type[BaseModel] = FreightCalcArgs

    def _run(
        self,
        origin_city: str,
        dest_city: str,
        weight_kg: float,
        modal: Modal = "rodoviario",
        customer_tier: str = "standard",
    ) -> dict:
        distance = _lookup_distance(origin_city, dest_city)
        if distance is None:
            return {
                "error": "unknown_route",
                "message": f"Não tenho tabela para {origin_city} → {dest_city}. Preciso consultar equipe comercial.",
                "origin_city": origin_city,
                "dest_city": dest_city,
            }

        per_km = _BASE_PER_KM[modal]
        fixed = _BASE_FIXED[modal]

        # Weight surcharge kicks in above 500 kg (rodoviário) / 50 kg (aéreo)
        threshold = 500.0 if modal == "rodoviario" else 50.0
        weight_surcharge = max(0.0, (weight_kg - threshold)) * (0.08 if modal == "rodoviario" else 2.20)

        # Volume proxy — just a polynomial on weight for demo
        distance_cost = per_km * distance * math.log1p(weight_kg / threshold) / math.log1p(1)

        subtotal = fixed + distance_cost + weight_surcharge

        tier_discount = {"standard": 0.0, "premium": 0.08, "enterprise": 0.15}[customer_tier]
        discount_value = subtotal * tier_discount
        total = subtotal - discount_value

        return {
            "origin_city": origin_city,
            "dest_city": dest_city,
            "modal": modal,
            "distancia_km": distance,
            "peso_kg": weight_kg,
            "custo_fixo": round(fixed, 2),
            "custo_variavel": round(distance_cost, 2),
            "acrescimo_peso": round(weight_surcharge, 2),
            "subtotal": round(subtotal, 2),
            "desconto_tier_pct": round(tier_discount * 100, 1),
            "desconto_brl": round(discount_value, 2),
            "total_brl": round(total, 2),
            "prazo_estimado_dias": 1 + math.ceil(distance / 600) if modal == "rodoviario" else 1,
            "disclaimer": "Estimativa não vinculante. Sujeita a confirmação comercial.",
        }
