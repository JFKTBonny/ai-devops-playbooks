# 05 — AI in incident response and SRE

## What "AI SRE" products actually do

A new category of AI SRE agents appeared in 2025–2026: standalone products (Resolve.ai, Cleric, Traversal and others) plus agents built into incident and observability platforms (PagerDuty, incident.io, Rootly, Datadog, New Relic, Grafana). Strip the marketing and they mostly do the same loop:

```
alert fires → gather context (metrics, logs, traces, deploys, topology, runbooks, past incidents)
           → form hypotheses → run read-only queries to test them → rank → post a summary with evidence
           → (optionally) propose or execute a remediation
```

Labs 03 and 04 build this loop from scratch, so you can evaluate vendors with an informed eye.

## Where AI helps most during an incident

| Phase | AI task | Risk |
|---|---|---|
| Detection | Correlate and dedupe alerts into one incident | Low |
| Triage | Severity suggestion, suspected change, affected services | Low (advisory) |
| Investigation | Run queries, read logs, check deploys, compare with past incidents | Low if read-only |
| Communication | Draft status page updates and stakeholder summaries | Medium (review before sending) |
| Mitigation | Propose rollback, scaling or flag flip | **High**: humans approve |
| Learning | Timeline reconstruction, postmortem first draft, action items | Low |

## The remediation ladder

Automate remediation only when **all** of these are true:

1. The action is **reversible** (rollback, scale out, restart a stateless pod, flip a feature flag)
2. The trigger is **unambiguous** (a specific, well-understood signature, not "error rate high")
3. It has been **executed manually many times** with the same outcome
4. It has a **blast-radius limit** (one service, a max number of times per hour, never during a freeze)
5. It **notifies** humans and is fully audited

Example of a good L4 automation: *"If a pod is OOMKilled 3+ times in 10 minutes and memory usage at the limit has been flat for 7 days, open a PR raising the limit 25% and page nobody."* Note that it opens a PR. It doesn't mutate the cluster.

Bad: *"If error rate > 5%, let the agent decide what to do."*

## Postmortems with AI

The LLM is excellent at the tedious parts: assembling the timeline from Slack, alerts and deploy logs, and writing a readable first draft. It's bad at the valuable part: honest, systemic, blameless analysis of *why* the system allowed this to happen. Use [`prompts/postmortem_draft.md`](../prompts/postmortem_draft.md), then have humans do the contributing-factors analysis.

Store postmortems as structured markdown. Retrieving similar past incidents is one of the most effective kinds of context for triage.

## Measuring whether it works

Don't trust vendor claims. Measure on your own incidents:

- **Triage accuracy:** did the AI's top suspected cause match the postmortem root cause? (Track top-1 and top-3.)
- **Time to first useful hypothesis** vs your historical baseline
- **MTTA and MTTR** before and after, on comparable severity
- **Harm rate:** how often did AI advice, if followed, make things worse? Keep this at zero, which is why a "do not" section belongs in every triage.
- **Engineer trust:** do people actually read the bot's message, or scroll past it?

## On-call culture

- AI doesn't replace on-call skill. It changes it. Engineers need to **verify** hypotheses quickly, and that takes system knowledge.
- Keep running game days and chaos experiments **with the AI in the loop**. You'll learn where it helps and where it misleads under pressure.
- Junior engineers benefit enormously from an assistant that explains what they're looking at. Make it a learning tool, not a crutch: ask it *why*, not just *what to run*.
