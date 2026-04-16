# Fine-tuning — intent classifier (LoRA on Llama-3.2-3B)

## What

A small, fast classifier that labels each caller utterance into one of:

```
cotacao | rastreio | reclamacao | coleta | outro
```

Runs on every turn of every call, so it must be fast and cheap. Using a large
LLM for this is wasteful — an intent classifier this narrow is a poster child
for LoRA fine-tuning of a 1–3B model.

## Why LoRA (not full fine-tuning)?

- Storage: adapter is ~20 MB vs a 6 GB base model checkpoint.
- Training cost: fits in a single T4 on Colab for our dataset size.
- Reversibility: swap adapters for A/B experiments without re-downloading weights.

## Pipeline

```
data/intents.jsonl   ──►   train_intent_lora.py   ──►   adapters/intent-v1/
          ▲                                                 │
          │                                                 ▼
  generate_synthetic.py                              eval_intent.py
  (LLM-seeded examples)                              (F1, confusion matrix)
                                                           │
                                                           ▼
                                                  results/before_after.md
```

## Quickstart (Colab-friendly)

```bash
# 1. Generate synthetic training data (~2k examples)
uv run python finetuning/data/generate_synthetic.py --n 2000

# 2. Train LoRA (~15 min on T4)
uv run python finetuning/train_intent_lora.py \\
    --base meta-llama/Llama-3.2-3B \\
    --output finetuning/adapters/intent-v1 \\
    --epochs 3 --batch-size 16

# 3. Evaluate
uv run python finetuning/eval_intent.py \\
    --adapter finetuning/adapters/intent-v1
# Writes results/before_after.md with F1 + confusion matrix PNG.
```

## Using the trained adapter at runtime

Set these env vars and restart the API:

```
LORA_ADAPTER_PATH=/app/finetuning/adapters/intent-v1
LORA_BASE_MODEL=meta-llama/Llama-3.2-3B
```

The intent node ([`apps/orchestrator/src/orchestrator/nodes/intent.py`](../apps/orchestrator/src/orchestrator/nodes/intent.py))
auto-detects the adapter path and switches from zero-shot Claude to the fine-
tuned model.

## Baseline to beat

The zero-shot Claude Sonnet 4.6 classifier scores about 86% F1 macro on the
held-out test split (measured 2026-04-10). Target for the fine-tuned model:
**≥ 92% F1 macro** with **≤ 60ms median latency** on GPU inference.

Actual numbers after each training run land in [`results/before_after.md`](results/before_after.md).
