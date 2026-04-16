# Data flow

```mermaid
flowchart LR
    subgraph "Offline / Dagster"
      S1[Seed PDFs<br/>policies] --> L1[PDF loader]
      S2[CSV<br/>freight tables] --> L2[CSV loader]
      S3[HTML/MD<br/>FAQ] --> L3[Markdown loader]
      L1 & L2 & L3 --> CH[Chunker<br/>semantic + recursive]
      CH --> EM[Embed<br/>BGE-M3]
      EM --> Q[(Qdrant<br/>freight_docs)]
      L1 & L2 --> PG1[(Postgres<br/>doc metadata)]
    end

    subgraph "Runtime / Orchestrator"
      U[User utterance] --> QE[Query embed<br/>BGE-M3]
      QE --> HR[Hybrid retriever<br/>BM25 + dense + MMR]
      HR --> Q
      Q --> HR
      HR --> RR[Rerank<br/>BGE-v2]
      RR --> CREW[Crew uses chunks<br/>as grounded context]
    end

    style Q fill:#d7bde2,color:#000
    style EM fill:#a3e4d7,color:#000
    style RR fill:#a3e4d7,color:#000
```

## Chunking strategy per doc type

| Doc type | Strategy | Chunk size | Overlap |
|---|---|---|---|
| Policies (PDF) | Semantic (LangChain `SemanticChunker` on BGE-M3 similarity) | 600 tokens avg | — (semantic) |
| Rate tables (CSV) | One chunk per row with header prefix | ~80 tokens | None |
| FAQ (MD) | Recursive by heading (`##`, `###`) | 400 tokens | 40 |

Metadata attached to every vector: `{doc_type, source_file, section, modal, region, language, version}` — used for filtering at retrieval time.
```
