"""Intent classification node.

Two modes:
  * `LORA_ADAPTER_PATH` set → loads the fine-tuned Llama-3.2-3B adapter.
  * Not set → falls back to a zero-shot prompt classifier via Claude
    (useful until the LoRA is trained).

The fine-tuned path is documented in `finetuning/README.md`.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

import structlog
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage

from orchestrator.state import CallState, Intent

log = structlog.get_logger()

_INTENT_LABELS = [i.value for i in Intent]

_ZERO_SHOT_PROMPT = """Você é um classificador de intenções para um call center de frete/logística.

Classifique a fala do cliente em UMA das categorias:
- cotacao: pedido de preço/orçamento para envio
- rastreio: consulta sobre status/localização de remessa
- reclamacao: problema, atraso, dano, insatisfação
- coleta: agendamento de coleta na origem
- outro: qualquer coisa que não se encaixe acima

Responda com um JSON único:
{{"intent": "<label>", "confidence": <0.0-1.0>}}

Fala do cliente: "{transcript}"
"""


@lru_cache(maxsize=1)
def _get_zero_shot_model() -> Any:
    return init_chat_model(
        os.getenv("PRIMARY_MODEL", "claude-sonnet-4-6"),
        temperature=0,
    )


@lru_cache(maxsize=1)
def _get_lora_classifier() -> Any | None:
    adapter_path = os.getenv("LORA_ADAPTER_PATH")
    if not adapter_path or not os.path.isdir(adapter_path):
        return None
    # Import lazily so core runtime doesn't need torch/transformers.
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline  # noqa: PLC0415
    from peft import PeftModel  # noqa: PLC0415

    base = os.getenv("LORA_BASE_MODEL", "meta-llama/Llama-3.2-3B")
    tok = AutoTokenizer.from_pretrained(base)
    model = AutoModelForSequenceClassification.from_pretrained(base, num_labels=len(_INTENT_LABELS))
    model = PeftModel.from_pretrained(model, adapter_path)
    model.eval()
    return pipeline("text-classification", model=model, tokenizer=tok, return_all_scores=True)


async def classify_intent(state: CallState) -> CallState:
    transcript = state.get("transcript", "").strip()
    if not transcript:
        return {"intent": Intent.OTHER, "confidence": 0.0}

    lora = _get_lora_classifier()
    if lora is not None:
        scores = lora(transcript)[0]
        top = max(scores, key=lambda s: s["score"])
        label = _INTENT_LABELS[int(top["label"].split("_")[-1])] if top["label"].startswith("LABEL_") else top["label"]
        return {"intent": Intent(label), "confidence": float(top["score"])}

    # Fallback: zero-shot via Claude
    model = _get_zero_shot_model()
    resp = await model.ainvoke([
        SystemMessage(content="You output only valid JSON."),
        HumanMessage(content=_ZERO_SHOT_PROMPT.format(transcript=transcript)),
    ])
    import json  # noqa: PLC0415
    try:
        parsed = json.loads(resp.content if isinstance(resp.content, str) else resp.content[0].text)
        return {"intent": Intent(parsed["intent"]), "confidence": float(parsed["confidence"])}
    except (json.JSONDecodeError, KeyError, ValueError) as e:
        log.warning("intent parse failed", error=str(e), raw=str(resp.content)[:200])
        return {"intent": Intent.OTHER, "confidence": 0.0}
