# ADR 0001 — LangGraph as orchestrator, CrewAI inside nodes

- **Status:** Accepted
- **Date:** 2026-04-16
- **Deciders:** @caiu-c

## Context

The job description explicitly lists both **LangGraph** and **CrewAI** as desired proficiencies. The natural question: should the project be built with one, the other, or both — and if both, how do they divide responsibility?

Three candidate designs were considered:

1. **Pure LangGraph**: one big state graph with tool-using agent nodes.
2. **Pure CrewAI**: one top-level crew with managerial agent delegating to specialists.
3. **LangGraph orchestrator + CrewAI inside select nodes**: LangGraph owns state/routing/persistence; CrewAI implements role-play sub-tasks where that abstraction is natural.

## Decision

We adopt design **#3**.

## Rationale

- LangGraph gives us **explicit state** (a `TypedDict` blackboard), **checkpointing** (so multi-turn calls resume cleanly), **conditional routing**, and **first-class observability** integrations. Those are hard requirements for production agents.
- CrewAI's value is not orchestration — it's making role-play decomposition (researcher → checker → composer) ergonomic. Inside a node like `quote_crew`, writing three `Agent(role=…, goal=…, backstory=…, tools=[…])` objects is cleaner than hand-rolling three prompts and wiring messages.
- The two are not mutually exclusive: CrewAI exposes `Crew.kickoff()` which is just a function call from inside a LangGraph node.
- Portfolio value: demonstrates judgment — showing we know *when* to use each framework is more compelling than using one everywhere.

## Consequences

- **Positive:** Clear separation of concerns; replacement is localized (swap CrewAI inside a node without touching the graph).
- **Negative:** Two frameworks to maintain; Langfuse instrumentation must be configured for both (done via OTEL bridge for CrewAI).
- **Risk:** CrewAI's rapid API churn could break crew code — mitigated by pinning major version and covering crews with VCR-backed tests.

## Alternatives considered

See above. Pure CrewAI was rejected because its internal state is opaque to operators; pure LangGraph was rejected because role-play sub-tasks become verbose without an abstraction like CrewAI's `Agent`.
