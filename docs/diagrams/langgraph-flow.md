# LangGraph flow (detailed)

```mermaid
flowchart TD
    A([webhook_in]) --> B[transcribe_if_audio]
    B --> C[pii_mask]
    C --> D[intent_classifier<br/>LoRA Llama-3.2-3B]
    D -->|conf < 0.6| Z[escalate → human]
    D -->|intent ≠ other| E{route}
    D -->|intent = other| Z

    E -->|cotação| F1[quote_crew]
    E -->|rastreio| F2[tracking_crew]
    E -->|reclamação| F3[complaint_crew]
    E -->|coleta| F4[pickup_crew]

    F1 --> G[response_composer]
    F2 --> G
    F3 --> G
    F4 --> G

    G --> H[policy_guardrail]
    H -->|pass| I[opencall_reply]
    H -->|fail| Z

    I --> J{continue?}
    J -->|new turn| B
    J -->|end| K([call.ended])

    Z --> L[handoff_action] --> K

    style D fill:#a3e4d7,color:#000
    style F1 fill:#f9d71c,color:#000
    style F2 fill:#f9d71c,color:#000
    style F3 fill:#f9d71c,color:#000
    style F4 fill:#f9d71c,color:#000
    style H fill:#f5b7b1,color:#000
```

## Node responsibilities

| Node | Responsibility | Side effects |
|---|---|---|
| `transcribe_if_audio` | If payload has `audio_url` instead of text, transcribe via Whisper | None |
| `pii_mask` | Replace CPF/CNPJ/phone with placeholders; retain mapping in state for final redaction | State only |
| `intent_classifier` | Forward pass on fine-tuned LoRA; returns `(intent, confidence)` | None |
| `route` | Conditional edge based on `intent` and `confidence` | None |
| `quote_crew` | CrewAI crew with 3 agents (researcher, checker, composer) + RAG + calculator | CRM reads |
| `tracking_crew` | Lookup shipment, narrate events | Tracking API reads |
| `complaint_crew` | Classify severity, draft empathetic reply, file ticket | CRM writes |
| `pickup_crew` | Check availability, book pickup slot | CRM writes |
| `response_composer` | Final formatting, unmask PII for caller-facing text | None |
| `policy_guardrail` | Toxicity / policy violation check on drafted reply | None |
| `opencall_reply` | POST to OpenCall `/speak` or action endpoint | OpenCall writes |
| `handoff_action` | Transfer the call to a human queue | OpenCall writes |
```
