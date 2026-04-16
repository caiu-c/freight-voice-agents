# 🚚 freight-voice-agents (English)

**AI contact center for freight & logistics — integrated with [OpenCall.ai](https://opencall.ai)**

> LangGraph orchestrator · CrewAI specialist crews · Hybrid RAG · Fine-tuned intent classifier (LoRA)

---

## Project context

This repository is an **executable portfolio** that demonstrates, in a single functional monorepo, the skills required for AI Architect / Agent Engineer roles:

- Agent architecture with **LangGraph + CrewAI**
- **RAG** with a vector database (Qdrant) and reranking
- **Fine-tuning** (LoRA) of a small model for intent classification
- **Data engineering** (Dagster) for ingestion
- **Deployment** (Docker Compose, Helm, GitHub Actions)
- **OpenCall integration** — the YC W24 AI-call-center platform

The use case — voice-based customer service for a freight carrier — was chosen because it is:
- **Authentic** to the author's domain (Brazilian road freight);
- **Plausible** as a real product (OpenCall targets services businesses);
- **Technically rich** (routing, CRM integration, freight rate tables, regulatory policy).

---

## End-to-end flow

1. **Caller dials the OpenCall number.** The platform delivers the audio (or transcript) via webhook.
2. **FastAPI receives the webhook** at `POST /webhook/opencall` with HMAC signature validation.
3. **LangGraph orchestrates** the conversation:
   - `intent_classifier` node uses the **LoRA fine-tuned** model to classify: `quote | tracking | complaint | pickup | other`.
   - `guardrails` node masks PII (tax IDs, phone numbers) and filters unsafe content.
   - **Conditional routing** to the right specialist crew.
4. **CrewAI executes** the crew:
   - **Quote crew**: `price_researcher` queries RAG → `rule_checker` validates policy → `composer` drafts reply.
   - **Tracking crew**: API lookup + narrator turning raw events into natural speech.
   - **Complaint crew**: severity classifier + empathetic responder.
   - **Pickup crew**: availability check + calendar booking.
5. **Hybrid RAG** (BM25 + dense BGE-M3 + BGE-v2 reranker) retrieves relevant passages from ANTT-based policy, rate tables, and FAQ.
6. **Shared tools** for all crews: `freight_calculator`, `crm_client`, `tracking_client`, `opencall_actions`.
7. **Response** returns to OpenCall (speech or structured action: transfer, SMS, end-call).
8. **Checkpointing** in Postgres enables multi-turn continuity; full **traces** are captured in Langfuse.

---

## Architectural decisions (summary)

| Decision | Alternative rejected | Why |
|---|---|---|
| LangGraph as orchestrator, CrewAI inside nodes | Pure CrewAI | LangGraph gives explicit state, retry, checkpointing — CrewAI alone is opaque in production |
| Qdrant self-hosted | Pinecone/Weaviate | Zero cost, native filters, runs in Docker Compose |
| BGE-M3 + BGE-reranker-v2 | OpenAI embeddings | Multilingual (PT+EN), open-source, SOTA on MTEB |
| LoRA on Llama-3.2-3B | Prompt-only with large LLM | Latency and cost — intent classifier runs every turn, must be fast and cheap |
| Dagster for ingestion | Airflow/Prefect | Better DX, assets-first, runs locally without heavy infra |
| Langfuse for traces | LangSmith | Self-hostable, no vendor lock-in, sufficient for demo |

Full details in [`docs/adr/`](docs/adr/).

---

## Three-command demo

```bash
cp .env.example .env        # fill in ANTHROPIC_API_KEY
make bootstrap              # stack + seed data
make demo                   # simulates an end-to-end call
```

`make demo` prints:
- Simulated call transcript
- Intent classified by the fine-tuned model
- RAG context chunks used
- Crew response
- Langfuse trace URL for inspection

---

## Audience

- **Recruiters / tech leads** assessing agent-engineering seniority.
- **Engineers** looking for a practical reference of LangGraph+CrewAI+RAG working together.
- **Future me** — baseline for production projects.

## License

MIT. See [LICENSE](LICENSE).
