# 07 — LLMOps: running AI as a platform

Platform teams are increasingly asked to offer "AI as a service" internally. The building blocks are familiar DevOps patterns applied to a new workload.

## Reference architecture

```
             ┌──────────────── AI gateway (LiteLLM, Kong AI, Envoy AI Gateway, cloud-native gateways) ─────────────┐
 apps/agents │ auth (per-team keys) · routing · fallback · rate limits · budgets · redaction · caching · logging │
             └───────┬───────────────────────────┬──────────────────────────────┬───────────────────────────────┘
                     │                           │                              │
          frontier APIs (Anthropic,     self-hosted models (vLLM,       embeddings + vector store
          OpenAI, Google, Bedrock,      Ollama, TGI, SGLang on GPU      (pgvector, OpenSearch, Qdrant)
          Azure, Vertex) + hosted       nodes, Lab 06)
          open-weight (Groq...)
                     │                           │                              │
                     └──────── OpenTelemetry traces + metrics → your observability stack ─────────────┘
                                 eval pipeline (Lab 07) gates prompt/model changes in CI
```

## Core practices

**1. One gateway, not N direct integrations.** Every team calling providers directly means no visibility, no budgets and secrets everywhere. The gateway also gives you provider failover.

**2. Model routing by task.**

| Task | Model class |
|---|---|
| Classification, redaction, log summarisation, high volume | Small/cheap: self-hosted, or hosted open-weight (Groq, Together...) |
| PR review, triage, query generation | Mid-tier |
| Multi-step agentic investigation, complex refactors | Frontier |

Validate each routing decision with evals. Don't guess.

**3. Prompts are code.** Version them in git, review them in PRs, test them with evals, and roll them out with feature flags. The `prompts/` folder plus Lab 07 is a minimal version of this.

**4. Caching.**

- *Prefix / prompt caching* (provider-side, or vLLM `--enable-prefix-caching`): large savings when many calls share a long system prompt or context.
- *Exact-match response cache* keyed on a hash of the prompt and model. Safe for deterministic tasks such as reviewing the same diff.
- *Semantic caching*: use with care, because near-duplicate questions in ops often need different answers.

**5. FinOps for tokens.**

- Tag every request with `team`, `feature`, `env` at the gateway, the same as cloud cost allocation.
- Dashboards: cost per feature, cost per successful outcome (not per call), cost of failed agent runs.
- Budgets and alerts per key. Hard caps for experiments.

**6. Reliability.**

- SLOs for AI features: availability, TTFT p95, eval pass rate.
- Fallback chain: primary model, then secondary provider, then degraded mode ("AI summary unavailable") instead of failing the user flow.
- Timeouts and retries with backoff (429/529 are normal under load). Circuit breakers on provider outages.

**7. GPU operations (if self-hosting).** Scale on queue depth, not CPU. Cache model weights on PVCs or node-local disk. Long startup probes. Node pools with taints. DCGM exporter for GPU metrics. Kubernetes Dynamic Resource Allocation (DRA) and GPU sharing (MIG, time-slicing) help with utilisation. See Lab 06.

## Maturity model

| Level | You have |
|---|---|
| 1 | Teams use AI tools individually, with no visibility |
| 2 | Approved tools list, central API keys, basic usage reporting |
| 3 | AI gateway with logging, budgets, redaction. Prompts in git |
| 4 | Evals in CI for every AI feature. Model routing. OTel tracing. Cost per outcome |
| 5 | Self-service platform: teams ship AI features through a paved road with guardrails built in |
