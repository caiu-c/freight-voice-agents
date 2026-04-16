#!/usr/bin/env bash
# One-shot bootstrap: install deps, start stack, seed data, ingest RAG.
set -euo pipefail

cd "$(dirname "$0")/.."

if ! command -v uv >/dev/null 2>&1; then
  echo "▶ Installing uv (Python package manager)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
fi

if [[ ! -f .env ]]; then
  echo "▶ No .env — copying from .env.example"
  cp .env.example .env
  echo "  ⚠  Edit .env to fill ANTHROPIC_API_KEY before running make demo"
fi

echo "▶ Installing Python dependencies"
uv sync --all-extras

echo "▶ Starting docker compose stack"
docker compose up -d

echo "▶ Waiting for services (Postgres + Qdrant)"
until docker exec fva-postgres pg_isready -U freight >/dev/null 2>&1; do sleep 1; done
until curl -fs http://localhost:6333/healthz >/dev/null 2>&1; do sleep 1; done

echo "▶ Seeding operational data"
uv run python scripts/seed_data.py

echo "▶ Indexing seed documents into Qdrant"
uv run python -c "
from pathlib import Path
from rag.ingest.loaders import load_markdown, load_rate_table_csv
from rag.ingest.chunking import chunk
from rag.retrievers.hybrid import HybridRetriever

docs = []
docs += load_markdown(Path('data/seed/politicas_entrega.md'), doc_type='policy')
docs += load_markdown(Path('data/seed/faq_clientes.md'), doc_type='faq')
docs += load_rate_table_csv(Path('data/seed/tabela_frete_rodoviario.csv'), modal='rodoviario')
docs += load_rate_table_csv(Path('data/seed/tabela_frete_aereo.csv'), modal='aereo')
chunked = chunk(docs)
n = HybridRetriever.from_env().index(chunked)
print(f'Indexed {n} chunks')
"

echo "✓ Bootstrap complete."
echo "  Try:  make demo"
echo "  UIs:  http://localhost:8000/docs  (FastAPI)"
echo "        http://localhost:3000        (Langfuse)"
echo "        http://localhost:6333/dashboard (Qdrant)"
