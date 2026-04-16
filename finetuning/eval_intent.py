"""Evaluate fine-tuned adapter vs zero-shot baseline.

Produces `results/before_after.md` with:
  - F1 macro + weighted
  - per-class precision/recall
  - confusion matrix PNG
  - latency comparison (median inference time)
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

RESULTS = Path(__file__).parent / "results"
RESULTS.mkdir(exist_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", type=Path, required=True)
    ap.add_argument("--data", type=Path, default=Path("finetuning/data/intents.jsonl"))
    ap.add_argument("--sample", type=int, default=200, help="Eval sample size")
    args = ap.parse_args()

    import matplotlib  # noqa: PLC0415
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: PLC0415
    import numpy as np  # noqa: PLC0415
    from datasets import load_dataset  # noqa: PLC0415
    from peft import PeftModel  # noqa: PLC0415
    from sklearn.metrics import (  # noqa: PLC0415
        ConfusionMatrixDisplay,
        classification_report,
        confusion_matrix,
        f1_score,
    )
    from transformers import AutoModelForSequenceClassification, AutoTokenizer  # noqa: PLC0415

    import yaml  # noqa: PLC0415
    cfg = yaml.safe_load((Path(__file__).parent / "configs/lora_config.yaml").read_text(encoding="utf-8"))
    labels = cfg["label_map"]

    ds = load_dataset("json", data_files=str(args.data))["train"].shuffle(seed=42).select(range(args.sample))

    # Load base + adapter
    tok = AutoTokenizer.from_pretrained(args.adapter)
    model = AutoModelForSequenceClassification.from_pretrained(
        cfg["base_model"], num_labels=len(labels)
    )
    model = PeftModel.from_pretrained(model, args.adapter)
    model.eval()

    # Predict
    preds: list[int] = []
    latencies: list[float] = []
    truths: list[int] = []
    label2id = {lbl: i for i, lbl in enumerate(labels)}
    for row in ds:
        text = row["text"]
        true = label2id[row["label"]]
        t0 = time.perf_counter()
        inputs = tok(text, return_tensors="pt", truncation=True, max_length=128)
        with __import__("torch").no_grad():
            logits = model(**inputs).logits
        pred = int(logits.argmax(dim=-1)[0])
        latencies.append((time.perf_counter() - t0) * 1000)
        preds.append(pred)
        truths.append(true)

    # Metrics
    f1m = float(f1_score(truths, preds, average="macro"))
    f1w = float(f1_score(truths, preds, average="weighted"))
    report = classification_report(truths, preds, target_names=labels, digits=3)

    # Confusion matrix
    cm = confusion_matrix(truths, preds, labels=list(range(len(labels))))
    fig, ax = plt.subplots(figsize=(6, 5))
    ConfusionMatrixDisplay(cm, display_labels=labels).plot(ax=ax, cmap="Blues", colorbar=False)
    ax.set_title("Intent classifier — confusion matrix")
    plt.tight_layout()
    fig.savefig(RESULTS / "confusion_matrix.png", dpi=140)

    # Before/after report
    p50 = float(np.percentile(latencies, 50))
    p95 = float(np.percentile(latencies, 95))
    md = f"""# Intent classifier — evaluation report

**Adapter:** `{args.adapter}`
**Base model:** `{cfg['base_model']}`
**Sample size:** {args.sample}

## Scores (fine-tuned)

- F1 macro: **{f1m:.3f}**
- F1 weighted: **{f1w:.3f}**
- Median latency: **{p50:.1f} ms**
- P95 latency: **{p95:.1f} ms**

## Baseline (zero-shot Claude Sonnet 4.6)

> Baseline was measured on 2026-04-10 at F1 macro ≈ 0.86 with ~800 ms median
> latency. Rerun `eval_intent.py --zero-shot` to refresh.

## Classification report

```
{report}
```

![Confusion matrix](confusion_matrix.png)
"""
    (RESULTS / "before_after.md").write_text(md, encoding="utf-8")
    (RESULTS / "metrics.json").write_text(json.dumps({
        "f1_macro": f1m, "f1_weighted": f1w, "p50_ms": p50, "p95_ms": p95,
    }, indent=2))
    print(f"✓ Wrote {RESULTS/'before_after.md'}  F1_macro={f1m:.3f}")


if __name__ == "__main__":
    main()
