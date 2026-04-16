# Operational runbook

> Aimed at a future on-call engineer (possibly future-you). Focuses on the common pager events and the levers that fix them.

## Cheat sheet

| Symptom | First check | Likely fix |
|---|---|---|
| FastAPI 5xx spike | `docker logs fva-api` / Langfuse error traces | Restart API; check LLM provider status |
| Latency > 3s per turn | Langfuse trace: which node took longest? | If retriever → check Qdrant health; if LLM → fallback to Groq |
| Wrong intent routing | Langfuse: confidence + classifier output | Lower `intent_threshold`; re-ingest training data; retrain LoRA |
| Empty RAG context | Qdrant collection count vs expected | Re-run `make ingest`; check embedding model download |
| OpenCall webhook 401 | `X-OpenCall-Signature` mismatch | Rotate `OPENCALL_WEBHOOK_SECRET`; verify body not re-serialized |
| PII leaked in response | Guardrails node skipped? | Check guardrails config; emergency: route to human handoff |

## Start / stop / restart

```bash
make up          # docker compose up -d
make down        # docker compose down  (keeps volumes)
make clean-data  # DESTRUCTIVE — drops postgres/qdrant/redis volumes
make logs        # tail logs
```

## Health checks

- FastAPI: `curl localhost:8000/health` → `{"status":"ok"}`
- Qdrant: `curl localhost:6333/healthz` → `ok`
- Postgres: `docker exec fva-postgres pg_isready`
- Langfuse: `curl localhost:3000/api/public/health`

## Rollback

- **Prompt rollback**: prompts are git-tracked in `agents/prompts/templates/*.j2` — revert the commit, redeploy.
- **Model rollback**: `PRIMARY_MODEL` env var — change and restart API container.
- **Graph structure rollback**: `build_graph()` is a pure function; revert the code commit.

## Data migrations

Alembic migrations live in `apps/api/migrations/`. Apply with:

```bash
uv run alembic upgrade head
```

Never edit past migrations in-place after they ship.

## Capacity sizing (reference)

Back-of-envelope, per 1000 concurrent calls:

- API: 4 pods × 2 vCPU / 2 GiB
- Orchestrator (if split): 8 pods × 4 vCPU / 4 GiB
- Qdrant: 1 × 4 vCPU / 8 GiB + 50 GiB SSD (for seed corpus ~100k chunks)
- Postgres: 1 × 2 vCPU / 4 GiB + 20 GiB SSD
- Redis: 1 × 1 vCPU / 1 GiB

LLM API rate limits are the likeliest bottleneck — set Anthropic tier to Scale and monitor 429s in Langfuse.

## Incidents: blameless post-mortem template

Use `docs/incidents/YYYY-MM-DD-slug.md`. Sections: Summary, Timeline, Contributing factors, What worked, Action items (owner + due date).
