# Architecture (C4 model)

> Companion diagrams in [`diagrams/`](diagrams/). ADRs that justify key choices live in [`adr/`](adr/).

---

## Level 1 — System context

```mermaid
C4Context
  title System context — freight-voice-agents

  Person(caller, "Caller", "Freight customer calling the carrier")
  Person(ops, "Ops / Support staff", "Receives escalated calls and monitors traces")

  System_Ext(opencall, "OpenCall.ai", "Hosted AI call-center platform; handles PSTN, STT, TTS, workflow callbacks")

  System(system, "freight-voice-agents", "Orchestrates LLM agents that answer freight support calls")

  System_Ext(crm, "CRM (mocked)", "Customers, shipments, tickets")
  System_Ext(tracking, "Tracking API (mocked)", "Shipment events, ETAs")

  Rel(caller, opencall, "Dials / speaks")
  Rel(opencall, system, "Webhook events + action callbacks", "HTTPS + HMAC")
  Rel(system, opencall, "Replies / actions (speak, transfer, sms, hangup)", "HTTPS")
  Rel(system, crm, "Read/write", "HTTPS")
  Rel(system, tracking, "Read", "HTTPS")
  Rel(ops, system, "Reviews traces, rolls back prompts", "Langfuse UI")
```

**Why this boundary:** Our system doesn't handle telephony or speech synthesis — OpenCall does. We own the cognition layer: routing, reasoning, retrieval, policy compliance, and business-action execution. This cleanly separates concerns and keeps the portfolio project achievable.

---

## Level 2 — Container

```mermaid
C4Container
  title Containers inside freight-voice-agents

  Person(caller, "Caller")
  System_Ext(opencall, "OpenCall.ai")

  Container_Boundary(c1, "freight-voice-agents") {
    Container(api, "FastAPI gateway", "Python · FastAPI", "Webhook receiver + admin REST")
    Container(orch, "LangGraph orchestrator", "Python · LangGraph 1.x", "State machine: transcribe → classify → route → respond")
    Container(worker, "arq worker", "Python · arq · Redis", "Long-running / async jobs (ingestion, evals, async actions)")
    Container(ingest, "Dagster pipeline", "Python · Dagster", "Loads PDF/CSV/HTML seed docs → chunks → embeds → indexes")
    ContainerDb(pg, "Postgres", "PostgreSQL 16", "Operational data + LangGraph checkpoints")
    ContainerDb(qd, "Qdrant", "Vector DB", "Dense embeddings + metadata filters")
    ContainerDb(rd, "Redis", "Cache + queue")
    Container(lf, "Langfuse", "Self-hosted", "Traces, prompt registry, evals")
  }

  Rel(caller, opencall, "📞")
  Rel(opencall, api, "POST /webhook/opencall", "HTTPS")
  Rel(api, orch, "invoke(graph)", "in-process")
  Rel(orch, pg, "checkpoint", "asyncpg")
  Rel(orch, qd, "retrieve", "qdrant-client")
  Rel(orch, lf, "trace", "HTTPS")
  Rel(api, rd, "enqueue jobs", "arq")
  Rel(worker, rd, "dequeue", "arq")
  Rel(ingest, qd, "upsert vectors")
  Rel(ingest, pg, "metadata")
```

**Why split API + Orchestrator:** The webhook handler must reply fast (<200ms ack) even when the underlying reasoning loop is long. The orchestrator runs as a sub-process within the API for now; if latency budgets tighten, it can be split into its own service without changing contracts.

---

## Level 3 — Component (LangGraph orchestrator)

```mermaid
stateDiagram-v2
    [*] --> transcribe
    transcribe --> guardrails: text
    guardrails --> intent_classify: safe
    guardrails --> escalate: unsafe/pii_fail

    intent_classify --> route
    route --> quote_crew: intent=cotação
    route --> tracking_crew: intent=rastreio
    route --> complaint_crew: intent=reclamação
    route --> pickup_crew: intent=coleta
    route --> escalate: intent=other / low_conf

    quote_crew --> compose
    tracking_crew --> compose
    complaint_crew --> compose
    pickup_crew --> compose

    compose --> respond
    respond --> [*]: done
    respond --> transcribe: multi_turn

    escalate --> handoff
    handoff --> [*]
```

**State (TypedDict)** — the blackboard passed between nodes:

```python
class CallState(TypedDict):
    call_id: str
    customer_id: str | None
    turn: int
    transcript: str
    intent: Intent | None
    confidence: float
    rag_context: list[RetrievedChunk]
    crew_output: dict[str, Any] | None
    response: str | None
    actions: list[OpenCallAction]
    messages: Annotated[list[BaseMessage], add_messages]
```

**Checkpointing** uses `PostgresSaver` (from `langgraph-checkpoint-postgres`) keyed on `thread_id = call_id`. Multi-turn calls resume from the same state without us maintaining session plumbing.

---

## Level 4 — Code (selected hot paths)

See source for full detail:

- [`apps/orchestrator/src/orchestrator/graph.py`](../apps/orchestrator/src/orchestrator/graph.py) — `build_graph()`
- [`apps/orchestrator/src/orchestrator/nodes/intent.py`](../apps/orchestrator/src/orchestrator/nodes/intent.py) — loads the fine-tuned LoRA adapter at startup
- [`rag/retrievers/hybrid.py`](../rag/retrievers/hybrid.py) — `HybridRetriever` (BM25 + dense + rerank + MMR dedup)
- [`agents/crews/quote_crew/crew.py`](../agents/crews/quote_crew/crew.py) — three-agent crew with tool chaining

---

## Cross-cutting concerns

### Observability

Every node is decorated with Langfuse's `@observe()`. CrewAI is instrumented via its OTEL integration piped into Langfuse. Traces show the full call: transcript → intent (with confidence) → retrieved chunks → crew reasoning → final action.

### Guardrails

- **PII masking** at the transcript boundary: regex + Microsoft Presidio-equivalent rules for CPF/CNPJ/phone (Brazilian).
- **Policy checks** in `quote_crew.rule_checker` — can't quote routes outside coverage, can't override SLA.
- **Unsafe content**: toxicity classifier as an early gate.

### Data flow & caching

Static reference data (policies, rate tables) is ingested once by Dagster. Customer-specific data is fetched live from CRM/Tracking tools (no caching of PII). Embeddings of user queries are not persisted.

### Testing strategy

- **Unit**: nodes in isolation with mocked LLM via `pytest-vcr`.
- **Integration**: `testcontainers` spins up Postgres + Qdrant; full graph executes against real infra.
- **Evals**: RAGAS scores gate PRs via `.github/workflows/evals.yml`.

### Deployment

- **Dev**: `docker compose up`.
- **Staging/Prod**: Helm chart in `infra/k8s/helm/freight-voice` — one Deployment per container (api, worker, orchestrator if split), HPA on QPS, secrets via ExternalSecrets.
- **CI/CD**: GitHub Actions build → push image → `helm upgrade` via workflow_dispatch (template only — no cluster targeted in this portfolio).

---

## Why LangGraph *and* CrewAI?

LangGraph is the orchestrator of record — it owns state, routing, retry, checkpointing, and observability. CrewAI is the *implementation* of specialist sub-tasks that benefit from role-play prompting (e.g., a "price researcher" agent followed by a "rule checker" agent). LangGraph invokes a `crew.kickoff()` as a terminal action inside a node, then captures the output back into state.

Why not pure CrewAI? It lacks explicit state control and production-grade checkpointing. Why not pure LangGraph? Role-play decomposition for sub-tasks is cleaner with CrewAI's abstractions than hand-rolled prompts. This split is documented in [ADR 0001](adr/0001-langgraph-vs-crewai-split.md).
