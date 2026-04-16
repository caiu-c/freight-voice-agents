# ADR 0004 — Contract-first OpenCall integration

- **Status:** Accepted
- **Date:** 2026-04-16

## Context

OpenCall.ai is a young platform (YC W24). Their public webhook/API docs are limited and evolving. We want the portfolio to demonstrate competence integrating with it, but we cannot let their API churn break our code or delay the demo.

## Decision

We define **our own internal webhook and action contract** (Pydantic models in `integrations/opencall/schemas.py`) that represents what our orchestrator needs. A thin **shim** (`client.py`) translates between our internal shapes and whatever OpenCall's current wire format is.

## Rationale

- **Stability**: only one file changes when OpenCall releases a new SDK or renames a field.
- **Testability**: our tests use fixtures in our format — they never break because a vendor changed a JSON key.
- **Demo-ability**: the `replay_tool` can inject fixture events into our API without an OpenCall account.
- **Portability**: the same pattern migrates this system to Vapi, Retell, or Twilio VoiceAI with minimal changes — shim replacement only.

## Consequences

- Small translation cost in hot path — negligible relative to LLM latency.
- Risk of drift between our contract and OpenCall's real behavior — mitigated by a contract test we run nightly against a live sandbox account (template in `tests/integration/test_opencall_live.py`, `@pytest.mark.slow`).

## Reference

Our contract is documented in [`docs/opencall-integration.md`](../opencall-integration.md).
