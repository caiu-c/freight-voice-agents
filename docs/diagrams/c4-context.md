# C4 — Context (rendered view)

See the full C4 in [`../architecture.md`](../architecture.md). This file exists so the diagrams folder is self-indexable and directly linkable.

```mermaid
C4Context
  Person(caller, "Caller")
  System_Ext(opencall, "OpenCall.ai")
  System(system, "freight-voice-agents")
  System_Ext(crm, "CRM (mocked)")
  Rel(caller, opencall, "📞")
  Rel(opencall, system, "Webhook + actions", "HTTPS+HMAC")
  Rel(system, crm, "Lookup / write")
```
