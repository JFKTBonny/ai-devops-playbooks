# Lab 03 — LLM incident triage with context assembly

**Goal:** when an alert fires, post a structured first-response triage to Slack within seconds: suspected cause, suspect change, safe mitigations and what **not** to do.

**Skills you practise:** context engineering, deploy correlation, runbook retrieval (RAG-lite), redaction, schema validation with a repair loop.

## Run

```bash
cd labs/lab03-incident-triage
python triage.py --alert fixtures/alert.json --logs fixtures/logs.txt \
  --deploys fixtures/deploys.json --runbooks fixtures/runbooks --show-prompt
```

Read the printed prompt and check:

- The DB password in `logs.txt` became `[REDACTED]`, and the customer email is gone.
- Only the deploy from **7 minutes before** the alert is included. The 3-day-old one is filtered out.
- The relevant runbook ranks first (relevance 18.8 vs 2.9).

## The key insight

AI SRE products differ much less in the model they use than in **context assembly**: which alerts, logs, traces, deploys, runbooks and past incidents get pulled in, and how they're compressed. This lab is a small, readable version of that.

```
Alertmanager webhook ──► triage.py ──► LLM ──► validate() ──► Slack / PagerDuty note
        │                  ▲   ▲                  │ invalid?
        │         deploys ─┘   └─ runbooks        └──► one repair retry, then fail loudly
        └── logs (Loki/ES query for service+window)
```

## Make it real

| Fixture | Replace with |
|---|---|
| `alert.json` | Alertmanager webhook payload (`receivers: webhook_configs`) |
| `logs.txt` | `logcli query '{app="checkout"} |= "error"' --since=30m` or an Elasticsearch query |
| `deploys.json` | GitHub Deployments API, Argo CD app history, or your CD tool's audit log |
| `runbooks/` | Your runbook repo; move to embeddings + pgvector past about 100 docs |

## Exercises

1. **Add metrics context:** query Prometheus for `rate(http_requests_total{status=~"5.."}[5m])` around `startsAt` and include it.
2. **Past incidents:** index your postmortems and retrieve the top 2 similar ones. This is often the highest-value context you can add.
3. **Eval it:** write 10 historical incidents as fixtures with the known root cause and score the triage (see Lab 07).
4. **Guardrail:** `validate()` rejects destructive commands. Add a check that every `evidence` item actually appears in the input text, which catches hallucinated evidence.
5. **Serve it:** wrap it in a tiny FastAPI app and point an Alertmanager `webhook_config` at it.

## Tips

- Always generate **"do not"** advice. In real incidents, the well-meaning wrong action (scaling up into a connection limit, restarting a DB) often causes more damage than the original fault.
- Keep humans in command. The bot advises and the incident commander decides. Auto-remediate only narrow, well-tested cases (see `docs/05`).
- Log every prompt and response. They're your eval dataset later.
