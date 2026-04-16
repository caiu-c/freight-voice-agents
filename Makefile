# ============================================================================
# freight-voice-agents — developer workflow entrypoints
# ============================================================================

SHELL := /bin/bash
.DEFAULT_GOAL := help

# Colors for output
BLUE  := \033[0;34m
GREEN := \033[0;32m
RESET := \033[0m

.PHONY: help
help: ## Show this help
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  $(BLUE)%-18s$(RESET) %s\n", $$1, $$2}' $(MAKEFILE_LIST)

# ─── Bootstrap ──────────────────────────────────────────────────────────────

.PHONY: bootstrap
bootstrap: ## Install deps + start stack + seed data
	@echo "$(GREEN)▶ Installing Python deps with uv…$(RESET)"
	uv sync --all-extras
	@echo "$(GREEN)▶ Starting Docker stack…$(RESET)"
	docker compose up -d
	@echo "$(GREEN)▶ Waiting for services…$(RESET)"
	@sleep 8
	@echo "$(GREEN)▶ Seeding data…$(RESET)"
	uv run python scripts/seed_data.py
	@echo "$(GREEN)✓ Ready. Try: make demo$(RESET)"

.PHONY: up
up: ## Start Docker stack
	docker compose up -d

.PHONY: down
down: ## Stop Docker stack
	docker compose down

.PHONY: logs
logs: ## Tail stack logs
	docker compose logs -f --tail=100

# ─── Dev workflow ───────────────────────────────────────────────────────────

.PHONY: demo
demo: ## Run an end-to-end simulated OpenCall session
	uv run python scripts/demo.py

.PHONY: api
api: ## Run FastAPI locally (hot reload)
	uv run uvicorn freight_api.main:app --reload --port 8000

# ─── Quality ────────────────────────────────────────────────────────────────

.PHONY: lint
lint: ## Run ruff + mypy
	uv run ruff check .
	uv run mypy agents rag integrations apps

.PHONY: fmt
fmt: ## Auto-format
	uv run ruff check --fix .
	uv run ruff format .

.PHONY: test
test: ## Run unit + integration tests
	uv run pytest -m "not slow"

.PHONY: test-all
test-all: ## Run full suite including slow/evals
	uv run pytest

# ─── Evals ──────────────────────────────────────────────────────────────────

.PHONY: evals
evals: ## Run RAGAS eval suite
	uv run python rag/evals/run_ragas.py

# ─── Fine-tuning ────────────────────────────────────────────────────────────

.PHONY: ft-data
ft-data: ## Generate synthetic intent-classification dataset
	uv run python finetuning/data/generate_synthetic.py

.PHONY: ft-train
ft-train: ## Train LoRA intent classifier
	uv run python finetuning/train_intent_lora.py

.PHONY: ft-eval
ft-eval: ## Evaluate fine-tuned vs base model
	uv run python finetuning/eval_intent.py

# ─── Data pipeline ──────────────────────────────────────────────────────────

.PHONY: ingest
ingest: ## Run Dagster ingestion job
	uv run dagster job execute -f rag/ingest/dagster_pipeline.py -j ingest_freight_docs

.PHONY: dagster-ui
dagster-ui: ## Open Dagster webserver
	uv run dagster-webserver -f rag/ingest/dagster_pipeline.py

# ─── Clean ──────────────────────────────────────────────────────────────────

.PHONY: clean
clean: ## Remove caches and build artifacts
	find . -type d \( -name __pycache__ -o -name .pytest_cache -o -name .mypy_cache -o -name .ruff_cache -o -name .ipynb_checkpoints \) -exec rm -rf {} + 2>/dev/null || true
	rm -rf dist build *.egg-info .coverage htmlcov

.PHONY: clean-data
clean-data: ## Remove Docker volumes (DESTRUCTIVE)
	docker compose down -v
