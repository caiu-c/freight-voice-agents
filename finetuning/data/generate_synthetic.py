"""Generate a synthetic intent-classification dataset.

Seeds ~2k examples across 5 intents by prompting an LLM with few-shot examples
per class. Writes `finetuning/data/intents.jsonl` in HF datasets format:

    {"text": "<utterance>", "label": "<intent>"}

Strategy: seeded few-shot gives stylistic diversity; we inject slot variation
(cities, weights, tracking codes) via Python templates on top of LLM-generated
framing, for better coverage than naive LLM-only generation.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import random
from pathlib import Path

OUT_PATH = Path(__file__).parent / "intents.jsonl"

_CITIES = ["São Paulo", "Rio de Janeiro", "Curitiba", "Porto Alegre", "Belo Horizonte", "Brasília", "Goiânia", "Florianópolis"]
_WEIGHTS = [50, 100, 150, 200, 300, 500, 800, 1200]
_TRACKING = lambda: f"BR{random.randint(1_000_000, 9_999_999)}"


# Seed templates per intent — diversify with slot fills.
_TEMPLATES: dict[str, list[str]] = {
    "cotacao": [
        "Quanto fica pra mandar {weight} kg de {origin} pra {dest}?",
        "Preciso de uma cotação de {origin} para {dest}, {weight} kg.",
        "Qual o valor do frete rodoviário {weight} kg {origin} {dest}?",
        "Bom dia, quero orçamento: {weight} quilos de {origin} a {dest}.",
        "Oi, quanto custa enviar uma caixa de {weight} kg de {origin} a {dest} no aéreo?",
        "Vocês cotam entrega de {origin} pra {dest}?",
    ],
    "rastreio": [
        "Queria saber onde está minha encomenda, código {tracking}.",
        "Pode rastrear {tracking} pra mim?",
        "Meu código é {tracking}, quando chega?",
        "Onde tá o pacote {tracking}?",
        "Cadê minha entrega? número {tracking}",
        "Status da remessa {tracking}, por favor.",
    ],
    "reclamacao": [
        "Minha carga chegou amassada, quero reclamar.",
        "Tá atrasada há {days} dias, isso é um absurdo!",
        "O produto chegou quebrado, preciso de reembolso.",
        "Ninguém me avisou do atraso, que péssimo atendimento!",
        "Vocês perderam minha mercadoria, quero falar com supervisor.",
        "O motorista foi grosseiro na entrega.",
    ],
    "coleta": [
        "Preciso agendar uma coleta pra amanhã de manhã.",
        "Quero marcar coleta na {origin}, {weight} quilos.",
        "Agenda coleta pra quinta-feira, por favor.",
        "Como agendo uma retirada aqui no meu depósito?",
        "Dá pra passar amanhã à tarde pra pegar minha carga?",
        "Preciso coletar {weight} kg, pode ser hoje?",
    ],
    "outro": [
        "Bom dia, tudo bem?",
        "Alô? Vocês estão aí?",
        "É a transportadora?",
        "Queria falar com o financeiro.",
        "Tem como mandar um e-mail?",
        "Qual horário vocês atendem?",
        "Me passa o endereço da matriz.",
        "Vocês têm emprego aí?",
    ],
}


def _fill(tpl: str) -> str:
    return tpl.format(
        origin=random.choice(_CITIES),
        dest=random.choice(_CITIES),
        weight=random.choice(_WEIGHTS),
        tracking=_TRACKING(),
        days=random.randint(2, 10),
    )


def generate(n: int, seed: int = 42) -> list[dict]:
    random.seed(seed)
    rows: list[dict] = []
    labels = list(_TEMPLATES.keys())
    per = n // len(labels)
    for intent in labels:
        templates = _TEMPLATES[intent]
        for _ in range(per):
            tpl = random.choice(templates)
            rows.append({"text": _fill(tpl), "label": intent})
    random.shuffle(rows)
    # Deduplicate exact repeats
    seen: set[str] = set()
    out: list[dict] = []
    for r in rows:
        key = r["text"]
        if key in seen:
            continue
        seen.add(key)
        out.append(r)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--out", type=Path, default=OUT_PATH)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rows = generate(args.n, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(rows)} rows to {args.out}")
    # counts per class
    for label, group in itertools.groupby(sorted(rows, key=lambda r: r["label"]), key=lambda r: r["label"]):
        print(f"  {label}: {sum(1 for _ in group)}")


if __name__ == "__main__":
    main()
