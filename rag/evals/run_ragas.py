"""RAGAS evaluation harness.

Runs the 50-item (currently 10-item seed) testset through our retriever and an
LLM-generated answer; scores `faithfulness`, `context_precision`,
`context_recall`, `answer_relevancy`.

Exit code: non-zero if any metric drops below its baseline in
`rag/evals/baselines.json`. Used as a CI gate in `.github/workflows/evals.yml`.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

EVALS_DIR = Path(__file__).parent
TESTSET = EVALS_DIR / "testset.jsonl"
BASELINES = EVALS_DIR / "baselines.json"
RESULTS_DIR = EVALS_DIR / "results"


DEFAULT_BASELINES = {
    "faithfulness": 0.75,
    "context_precision": 0.70,
    "context_recall": 0.70,
    "answer_relevancy": 0.75,
}


def _load_testset() -> list[dict]:
    with TESTSET.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _load_baselines() -> dict[str, float]:
    if BASELINES.is_file():
        return {**DEFAULT_BASELINES, **json.loads(BASELINES.read_text(encoding="utf-8"))}
    return DEFAULT_BASELINES


def main() -> int:
    from ragas import evaluate  # noqa: PLC0415
    from ragas.metrics import (  # noqa: PLC0415
        answer_relevancy,
        context_precision,
        context_recall,
        faithfulness,
    )
    from datasets import Dataset  # noqa: PLC0415
    from langchain.chat_models import init_chat_model  # noqa: PLC0415

    from rag.retrievers.hybrid import HybridRetriever  # noqa: PLC0415

    retriever = HybridRetriever.from_env()
    llm = init_chat_model(os.getenv("PRIMARY_MODEL", "claude-sonnet-4-6"), temperature=0)

    rows: list[dict] = []
    for item in _load_testset():
        q = item["question"]
        chunks = retriever.retrieve(query=q, k=5)
        contexts = [c.text for c in chunks]
        # Simple answer gen for evals
        prompt = (
            f"Responda em português, apenas com informações dos trechos fornecidos.\n\n"
            f"Trechos:\n" + "\n---\n".join(contexts) + f"\n\nPergunta: {q}"
        )
        answer = llm.invoke(prompt).content
        rows.append({
            "question": q,
            "contexts": contexts,
            "answer": answer if isinstance(answer, str) else str(answer),
            "ground_truth": item["ground_truth"],
        })

    ds = Dataset.from_list(rows)
    result = evaluate(
        ds,
        metrics=[faithfulness, context_precision, context_recall, answer_relevancy],
    )
    scores = {k: float(v) for k, v in result.to_pandas().mean(numeric_only=True).items()}

    RESULTS_DIR.mkdir(exist_ok=True)
    run_id = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
    (RESULTS_DIR / f"{run_id}.json").write_text(json.dumps(scores, indent=2))

    baselines = _load_baselines()
    print("\n=== RAGAS scores ===")
    regressions = []
    for metric, score in scores.items():
        base = baselines.get(metric, 0)
        flag = "✓" if score >= base else "✗"
        print(f"  {flag} {metric:22s} {score:.3f}   (baseline {base:.3f})")
        if score < base:
            regressions.append(metric)

    if regressions:
        print(f"\nREGRESSION in: {', '.join(regressions)}", file=sys.stderr)
        return 1
    print("\nAll metrics ≥ baseline. ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
