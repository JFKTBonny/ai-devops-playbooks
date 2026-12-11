# 04 — AIOps and AI-powered observability

## Two kinds of "AI" in observability

| | Classic ML / statistics | LLMs |
|---|---|---|
| Good at | Counting, baselines, seasonality, anomaly scores, clustering | Explaining, correlating across signal types, translating NL ↔ queries, summarising |
| Bad at | Explaining why | Arithmetic, scanning large data, consistency |
| Cost | Cheap, continuous | Per-token, on demand |
| Examples | Datadog Watchdog, Dynatrace Davis, Elastic ML, Prometheus `predict_linear` | Assistants inside Grafana, Datadog, New Relic, Splunk; MCP-connected agents |

**The winning pattern:** statistics detect, the LLM explains (Lab 02). Never send raw telemetry to an LLM and ask "is anything wrong?".

## Practical capabilities

### Anomaly detection you can run today without a vendor

```promql
# Seasonal anomaly: current vs same time last week, z-score style
(
  rate(http_requests_total{status=~"5.."}[5m])
  - rate(http_requests_total{status=~"5.."}[5m] offset 1w)
) / (stddev_over_time(rate(http_requests_total{status=~"5.."}[5m])[1d:5m] offset 1w) + 1e-9)

# Disk full in 4h (linear regression, built into Prometheus)
predict_linear(node_filesystem_avail_bytes{mountpoint="/"}[6h], 4 * 3600) < 0
```

### Log pattern mining

Templating (Drain and similar) turns millions of lines into hundreds of patterns. Alert on **new patterns** and **pattern rate changes**. Most log platforms now have this built in (Loki pattern queries, Elastic categorisation, Datadog Log Patterns). Lab 02 shows how it works.

### Alert correlation and noise reduction

Group alerts that share time, topology (service dependency graph) and labels into one incident. Effective deduplication can cut pages sharply, and it's often the highest-ROI AIOps feature. It depends on **consistent labels**: `service`, `team`, `env`, `version` everywhere.

### Natural language to query

"Show p95 latency for checkout by region over the last 6 hours" becomes PromQL, LogQL, KQL or SQL. This is useful for people who don't write PromQL every day. Tips:

- Give the model your **metric catalog** (names, labels, units). Without it, it invents metric names.
- Always show the generated query next to the result, so people learn and can catch errors.
- See [`prompts/promql_from_english.md`](../prompts/promql_from_english.md).

## Observing AI systems (the other direction)

If you run LLM features or agents, you need to observe them too:

| Signal | What to track |
|---|---|
| Latency | Time-to-first-token, total time, tokens/sec |
| Cost | Input/output tokens per request, per feature, per team |
| Quality | Eval pass rate (offline), thumbs up/down, escalation rate (online) |
| Safety | Guardrail triggers, refusals, PII detections, blocked tool calls |
| Agents | Steps per task, tool-call error rate, loops, budget exhaustion |

**OpenTelemetry GenAI semantic conventions** standardise span attributes such as `gen_ai.request.model` and `gen_ai.usage.input_tokens`. Instrument with OpenLLMetry, OpenLIT or vendor SDKs, and send to your existing backend. Avoid a separate silo.

## Readiness checklist

- [ ] Every metric, log and trace has `service`, `env`, `version`, `team` labels
- [ ] Deploy events are recorded as annotations/events (the #1 correlation signal)
- [ ] Service catalog with owners and dependencies (Backstage or similar) is machine-readable
- [ ] Runbooks are in a repo, in markdown, linked from alerts
- [ ] SLOs are defined, so "is this bad?" has an objective answer (burn rate)
- [ ] Postmortems are stored in a searchable form, which is your incident memory for RAG
