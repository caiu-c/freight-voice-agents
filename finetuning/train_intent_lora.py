"""LoRA fine-tuning for the intent classifier.

Usage:
    python finetuning/train_intent_lora.py \\
        --base meta-llama/Llama-3.2-3B \\
        --data finetuning/data/intents.jsonl \\
        --output finetuning/adapters/intent-v1

The model is wrapped as a sequence classifier (5 labels). We use TRL's
``SFTTrainer`` equivalent via HF's ``Trainer`` + PEFT — simpler and stable for
classification. For generative fine-tuning (e.g., if we decided intents should
be text completions), swap to TRL ``SFTTrainer``.

Colab notebook at `notebooks/02_fine_tuning_walkthrough.ipynb` mirrors this.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

LABEL_MAP_PATH = Path(__file__).parent / "configs" / "lora_config.yaml"


def _cfg() -> dict:
    return yaml.safe_load(LABEL_MAP_PATH.read_text(encoding="utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", default=None, help="Base model id (default from config)")
    ap.add_argument("--data", type=Path, default=Path("finetuning/data/intents.jsonl"))
    ap.add_argument("--output", type=Path, default=Path("finetuning/adapters/intent-v1"))
    ap.add_argument("--epochs", type=int, default=None)
    ap.add_argument("--batch-size", type=int, default=None)
    args = ap.parse_args()

    # Heavy imports live inside main so `--help` is instant.
    import numpy as np  # noqa: PLC0415
    from datasets import load_dataset  # noqa: PLC0415
    from peft import LoraConfig, TaskType, get_peft_model  # noqa: PLC0415
    from sklearn.metrics import f1_score  # noqa: PLC0415
    from transformers import (  # noqa: PLC0415
        AutoModelForSequenceClassification,
        AutoTokenizer,
        DataCollatorWithPadding,
        Trainer,
        TrainingArguments,
    )

    cfg = _cfg()
    base = args.base or cfg["base_model"]
    labels: list[str] = cfg["label_map"]
    label2id = {lbl: i for i, lbl in enumerate(labels)}
    id2label = {i: lbl for lbl, i in label2id.items()}

    # Load data
    ds = load_dataset("json", data_files=str(args.data))["train"]
    ds = ds.train_test_split(test_size=0.1, seed=42, stratify_by_column="label")
    ds = ds.cast_column("label", __import__("datasets").ClassLabel(names=labels))

    tok = AutoTokenizer.from_pretrained(base)
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token

    def _tokenize(batch):
        return tok(
            batch["text"],
            max_length=cfg["tokenizer"]["max_length"],
            truncation=True,
        )

    ds = ds.map(_tokenize, batched=True)

    model = AutoModelForSequenceClassification.from_pretrained(
        base, num_labels=len(labels), id2label=id2label, label2id=label2id
    )
    model.config.pad_token_id = tok.pad_token_id

    lora_cfg = LoraConfig(
        task_type=TaskType.SEQ_CLS,
        r=cfg["lora"]["r"],
        lora_alpha=cfg["lora"]["alpha"],
        lora_dropout=cfg["lora"]["dropout"],
        bias=cfg["lora"]["bias"],
        target_modules=cfg["lora"]["target_modules"],
    )
    model = get_peft_model(model, lora_cfg)
    model.print_trainable_parameters()

    t = cfg["training"]
    training_args = TrainingArguments(
        output_dir=str(args.output),
        num_train_epochs=args.epochs or t["epochs"],
        learning_rate=t["learning_rate"],
        per_device_train_batch_size=args.batch_size or t["per_device_train_batch_size"],
        per_device_eval_batch_size=t["per_device_eval_batch_size"],
        gradient_accumulation_steps=t["gradient_accumulation_steps"],
        warmup_ratio=t["warmup_ratio"],
        weight_decay=t["weight_decay"],
        lr_scheduler_type=t["lr_scheduler_type"],
        fp16=t["fp16"],
        logging_steps=t["logging_steps"],
        eval_strategy=t["eval_strategy"],
        eval_steps=t["eval_steps"],
        save_strategy=t["save_strategy"],
        save_steps=t["save_steps"],
        save_total_limit=t["save_total_limit"],
        load_best_model_at_end=t["load_best_model_at_end"],
        metric_for_best_model=t["metric_for_best_model"],
        greater_is_better=t["greater_is_better"],
        report_to=t["report_to"],
    )

    def compute_metrics(eval_pred):
        logits, labels_arr = eval_pred
        preds = logits.argmax(axis=-1)
        return {
            "f1_macro": f1_score(labels_arr, preds, average="macro"),
            "f1_weighted": f1_score(labels_arr, preds, average="weighted"),
        }

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=ds["train"],
        eval_dataset=ds["test"],
        tokenizer=tok,
        data_collator=DataCollatorWithPadding(tok),
        compute_metrics=compute_metrics,
    )

    trainer.train()
    final = trainer.evaluate()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "final_metrics.json").write_text(json.dumps(final, indent=2))

    trainer.save_model(str(args.output))
    tok.save_pretrained(str(args.output))
    print(f"\n✓ Saved adapter + tokenizer to {args.output}")
    print(f"  Final eval: {final}")


if __name__ == "__main__":
    main()
