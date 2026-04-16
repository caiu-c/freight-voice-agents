# 🚚 freight-voice-agents (Português)

**Contact center com IA para logística/frete — integrado ao [OpenCall.ai](https://opencall.ai)**

> Orquestrador LangGraph · Crews especialistas CrewAI · RAG híbrido · Classificador de intenção fine-tuned (LoRA)

---

## Contexto do projeto

Este repositório é um **portfólio executável** que demonstra, em um único monorepo funcional, as competências exigidas para vagas de AI Architect / Agent Engineer:

- Arquitetura de agentes com **LangGraph + CrewAI**
- **RAG** com banco vetorial (Qdrant) e reranking
- **Fine-tuning** (LoRA) de um modelo pequeno para classificação de intenção
- **Engenharia de dados** (Dagster) para ingestão
- **Deployment** (Docker Compose, Helm, GitHub Actions)
- **Integração com OpenCall** — plataforma YC W24 de AI call centers

O caso de uso — atendimento por voz para uma transportadora — foi escolhido por ser simultaneamente:
- **Autêntico** ao domínio do autor (logística rodoviária brasileira);
- **Plausível** como produto real (OpenCall atende empresas de serviços);
- **Rico tecnicamente** (roteamento, integração com CRM, tabelas de frete, políticas regulatórias).

---

## Como funciona, passo a passo

1. **Ligação chega no OpenCall.** Plataforma converte áudio em texto (ou envia áudio bruto) via webhook.
2. **FastAPI recebe o webhook** em `POST /webhook/opencall` com assinatura HMAC validada.
3. **LangGraph orquestra** a conversa:
   - Nó `intent_classifier` usa o modelo **LoRA fine-tuned** para classificar: `cotação | rastreamento | reclamação | coleta | outro`.
   - Nó `guardrails` mascara PII (CPF, CNPJ, telefone) e filtra conteúdo impróprio.
   - **Roteamento condicional** para a crew especialista adequada.
4. **CrewAI executa** a crew:
   - **Quote crew**: `price_researcher` consulta RAG → `rule_checker` valida política → `composer` formula resposta.
   - **Tracking crew**: lookup em mock de API + narrador que transforma eventos em fala natural.
   - **Complaint crew**: classificador de severidade + responder empático.
   - **Pickup crew**: valida disponibilidade e agenda no calendário.
5. **RAG híbrido** (BM25 + denso BGE-M3 + reranker BGE-v2) recupera trechos relevantes de políticas, tabelas ANTT e FAQ.
6. **Tools** disponíveis a todas as crews: `freight_calculator`, `crm_client`, `tracking_client`, `opencall_actions`.
7. **Resposta** volta ao OpenCall (fala ou ação estruturada: transferir, SMS, encerrar).
8. **Checkpoint** em Postgres para continuar chamadas multi-turno; **trace** completo no Langfuse.

---

## Decisões arquiteturais (resumo)

| Decisão | Alternativa descartada | Motivo |
|---|---|---|
| LangGraph como orquestrador, CrewAI dentro dos nós | CrewAI puro | LangGraph dá controle explícito de estado, retry, checkpointing — CrewAI sozinho é opaco em produção |
| Qdrant self-hosted | Pinecone/Weaviate | Sem custo, filtros nativos, roda em Docker Compose |
| BGE-M3 (embeddings) + BGE-reranker-v2 | OpenAI embeddings | Multilíngue (PT+EN), open-source, SOTA em benchmarks MTEB |
| LoRA em Llama-3.2-3B (intent) | Prompt-only com LLM grande | Latência e custo: intent classifier roda em cada turno, precisa ser rápido e barato |
| Dagster para ingestão | Airflow/Prefect | DX superior, assets-first, roda local sem infra pesada |
| Langfuse para traces | LangSmith | Self-hostable, sem lock-in, suficiente para demo |

Detalhes completos em [`docs/adr/`](docs/adr/).

---

## Demonstração em 3 comandos

```bash
cp .env.example .env        # preencha ANTHROPIC_API_KEY
make bootstrap              # sobe stack + seed
make demo                   # simula uma chamada ponta-a-ponta
```

A saída do `make demo` mostra:
- Transcrição simulada da chamada
- Intenção classificada pelo modelo fine-tuned
- Chunks do RAG usados como contexto
- Resposta da crew
- URL do trace no Langfuse para inspeção

---

## Público-alvo deste repositório

- **Recrutadores/tech leads** avaliando senioridade em engenharia de agentes.
- **Engenheiros** buscando uma referência prática de LangGraph+CrewAI+RAG funcionando junto.
- **Eu mesmo no futuro** — baseline para projetos de produção.

## Licença

MIT. Ver [LICENSE](LICENSE).
