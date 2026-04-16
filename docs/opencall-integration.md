# OpenCall integration contract

> **Status:** contract-first. Because OpenCall's public webhook spec is still evolving, this document defines the exact contract *we* consume. A shim in `integrations/opencall/client.py` translates OpenCall's real payload to this shape — change one file to adapt when their SDK changes.

---

## Sequence — inbound call

```mermaid
sequenceDiagram
    autonumber
    participant C as Caller
    participant OC as OpenCall
    participant API as FastAPI (our)
    participant ORC as LangGraph
    participant LLM as LLMs + RAG
    participant CRM as CRM / Tracking

    C->>OC: Dial carrier number
    OC->>OC: Answer + greet (TTS)
    OC->>API: POST /webhook/opencall (call.started)
    API-->>OC: 200 OK (<200ms)

    loop each utterance
      C->>OC: speaks
      OC->>API: POST /webhook/opencall (transcript.partial → final)
      API->>ORC: invoke(call_state)
      ORC->>LLM: intent classify
      ORC->>LLM: crew reasoning
      ORC->>CRM: tool calls (lookup, write)
      ORC-->>API: response + actions
      API->>OC: POST /v1/calls/{id}/speak  (text reply)
      OC->>C: TTS speaks reply
    end

    alt escalation needed
      API->>OC: POST /v1/calls/{id}/transfer (target=human)
      OC->>C: live transfer
    else call end
      OC->>API: POST /webhook/opencall (call.ended + summary)
      API->>ORC: finalize_state()
    end
```

---

## Webhook events we handle

All events posted to `POST /webhook/opencall` with header `X-OpenCall-Signature: sha256=<hex>` (HMAC-SHA256 over raw body with `OPENCALL_WEBHOOK_SECRET`).

| Event | Purpose | Latency budget |
|---|---|---|
| `call.started` | Create conversation thread, warm caches | Ack in ≤200ms |
| `transcript.partial` | Optional: early intent preview (we ignore unless useful) | ≤100ms |
| `transcript.final` | Primary driver — runs the graph for this turn | Reply in ≤2s (OpenCall cutoff) |
| `dtmf` | Keypad input (e.g., tracking code) | ≤500ms |
| `call.transferred` | Update state; stop our reasoning | Ack only |
| `call.ended` | Persist summary, release resources | Async |

Payload schema in [`integrations/opencall/schemas.py`](../integrations/opencall/schemas.py).

Example `transcript.final` payload:

```json
{
  "event": "transcript.final",
  "call_id": "call_01HW3Z5Q8E",
  "turn": 3,
  "timestamp": "2026-04-16T18:42:11Z",
  "speaker": "caller",
  "text": "Queria saber quanto fica pra mandar 200 kg de São Paulo pra Curitiba",
  "language": "pt-BR",
  "metadata": {
    "caller_phone": "+5511988887777",
    "caller_name": null
  }
}
```

---

## Actions we call back into OpenCall

Minimal set we exercise:

| Endpoint | Purpose |
|---|---|
| `POST /v1/calls/{id}/speak` | Synthesize TTS response |
| `POST /v1/calls/{id}/transfer` | Route to human queue |
| `POST /v1/calls/{id}/sms` | Send SMS follow-up (tracking link, quote PDF) |
| `POST /v1/calls/{id}/hangup` | End call |
| `GET  /v1/calls/{id}` | Fetch call metadata |

Implemented in [`integrations/opencall/client.py`](../integrations/opencall/client.py) with Tenacity retries and circuit-breaker.

---

## Security

- **Inbound**: HMAC signature validated on every webhook; reject with 401 otherwise.
- **Idempotency**: `call_id + turn` as idempotency key; replays return the cached response.
- **Outbound**: Bearer token from `OPENCALL_API_KEY`; rotated quarterly in prod (out of scope for portfolio).
- **PII**: transcripts pass through PII masker before any LLM call; raw audio is never stored.

---

## Local replay tool

For development and demos without an OpenCall account:

```bash
uv run python -m integrations.opencall.replay_tool \
  --fixture integrations/opencall/fixtures/quote_call.json
```

This plays the events in order against our running API as if they came from OpenCall, including a fake HMAC signature computed with the dev secret. Also used in integration tests.
