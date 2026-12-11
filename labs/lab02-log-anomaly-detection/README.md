# Lab 02 — Log anomaly detection: stats first, LLM second

**Goal:** find the incident in 12k log lines without reading them, then have an LLM explain it using roughly 1 KB of context instead of 1 GB.

**Skills you practise:** log templating (the idea behind Drain and most AIOps "pattern" features), robust statistics (median/MAD), alert-noise control, keeping LLM context small.

## Run

```bash
cd labs/lab02-log-anomaly-detection
python generate_logs.py > app.log          # 2h of logs, incident at 11:30-11:40
python detect.py app.log                   # finds it, no AI needed
python detect.py app.log --explain         # + LLM hypothesis (mock offline; set LLM_PROVIDER for real)
python detect.py app.log --json | jq .
```

Expected:

```
=== Incident 1: 2026-12-01T11:30 -> 2026-12-01T11:40
    323  [new_template]  ERROR db connection refused host=<IP> port=<NUM> attempt=<NUM>
    169  [new_template]  ERROR http POST /api/checkout status=503 ...
     26  [new_template]  FATAL container api-7f9c OOMKilled memory_limit=512Mi
```

## Why this architecture

| Step | Tool | Why not just an LLM? |
|---|---|---|
| Templating | regex masks | Turns 12k lines into 9 templates, which is about 1000x compression |
| Detection | median/MAD z-score + "new template" | Deterministic, cheap, explainable, runs every minute |
| Explanation | LLM | Good at causal stories across signals, bad at counting |

Sending raw logs to an LLM is slow, expensive, leaks data and hits context limits. **Reduce first, reason second.** The commercial AIOps tools (Datadog Watchdog, Dynatrace Davis, Elastic ML, Splunk ITSI, New Relic) follow the same shape.

## Lessons baked into the code (each one was a real bug while building this lab)

1. **Don't mask semantically important fields.** The first version masked `status=503` into `status=<NUM>`, which hid the incident. Keep status codes, exit codes and error classes.
2. **Statistical vs. practical significance.** "2 logins → 6 logins" has a huge z-score but nobody cares. Require `count >= 2*median + min_count`.
3. **New templates matter even at count 1.** `OOMKilled` appeared a few times per minute, which was below the spike threshold, but it is the root cause.

## Exercises

1. Replace the regex templater with [Drain3](https://github.com/logpai/Drain3) (`pip install drain3`) and compare template counts.
2. Add a **latency** detector: parse `latency_ms` and alert on p95 shift per template.
3. Feed real logs: `kubectl logs deploy/api --since=2h > app.log` or `journalctl -u nginx --since "2 hours ago"` (adapt the `LINE` regex).
4. Add seasonality: use the same hour from the previous 7 days as the baseline instead of the previous 60 minutes.
5. Emit anomalies as Prometheus metrics (`log_anomaly_total{template=...}`) and alert on them in Alertmanager.
