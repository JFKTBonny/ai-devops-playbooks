# 01 — How AI is transforming DevOps

## The one-paragraph version

AI is now in every stage of the delivery lifecycle. The most useful mental model comes from Google's DORA research: **AI is an amplifier.** The 2025 *State of AI-assisted Software Development* report (around 5,000 respondents) found AI adoption among software professionals at about **90%**. It also found that AI magnifies whatever an organisation already is. Teams with fast feedback loops, small batches, good platforms and clear workflows get faster. Teams without them ship *more* change into fragile systems and see more instability. For DevOps engineers, the job is shifting from *writing* automation to **building the guardrails, context and feedback loops that let AI-generated change flow safely.**

## Where AI shows up in the lifecycle

| Stage | What AI does today | Maturity | Lab |
|---|---|---|---|
| Plan | Turns tickets into specs, estimates blast radius, drafts ADRs | Assistive | — |
| Code (IaC, pipelines, scripts) | Coding agents write Terraform, Helm, Actions workflows, Bash; generate tests | **Mainstream** | docs/02 |
| Review | AI PR review for security, cost and reliability smells | Mainstream | Lab 01 |
| Build/Test | Explains failed builds, triages flaky tests, generates missing tests | Growing | docs/03 |
| Release | Risk scoring of changes, AI-authored PR governance | Early | Lab 08 |
| Deploy | Canary analysis (anomaly detection on canary vs baseline) | Established (non-LLM ML) | docs/04 |
| Operate | Natural language → PromQL/LogQL/KQL, ChatOps assistants, MCP servers | Growing fast | Lab 05 |
| Monitor | Anomaly detection, log patterns, alert correlation and dedup (AIOps) | Established | Lab 02 |
| Respond | AI SRE agents investigate alerts, draft triage, timelines and postmortems | **Fastest-moving area** | Labs 03–04 |
| Learn | Postmortem drafting, incident similarity search, runbook generation | Growing | prompts/ |

## The autonomy ladder

Every AI capability in ops sits on a ladder. Move up one rung at a time, and only with evidence (evals plus track record).

```
L0  Manual            human does everything
L1  Assist            AI explains / summarises / drafts          ← safe anywhere
L2  Recommend         AI proposes a specific action + evidence   ← most teams should be here for prod ops
L3  Act with approval AI executes after a human clicks "approve" ← narrow, well-tested actions
L4  Act and notify    AI executes, humans informed               ← only reversible, low-blast-radius actions
L5  Autonomous        AI decides and acts, humans audit          ← not for production infra in 2026
```

Rule of thumb: autonomy should be inversely proportional to **blast radius × irreversibility**. Restarting a stateless pod can sit at L4. Rolling back a deploy should be L3. Anything touching data, IAM or networking should be L2.

## Three big shifts

1. **From copilots to agents.** The 2024 tools completed lines of code. The 2026 tools take a task ("bump the EKS module to v20 and fix the breaking changes"), run commands, read errors, iterate, and open a PR. The engineering problem moves from "write the code" to "specify the task, give the right context, verify the result".
2. **From dashboards to conversations.** Instead of opening five tools during an incident, engineers increasingly start by asking an assistant that has read-only access to metrics, logs, deploys and runbooks (through MCP or vendor integrations). Dashboards don't disappear, but the first five minutes of an investigation get compressed.
3. **AI as a workload.** Platform teams now also *run* AI: model gateways, GPU clusters, vector databases, eval pipelines, token budgets. That's LLMOps, and it's a natural extension of DevOps skills (Lab 06, docs/07).

## What doesn't change

- **Change is still the #1 cause of incidents.** AI increases change volume, so CI/CD quality, small batches, progressive delivery and fast rollback matter *more*.
- **Observability is the foundation.** An AI agent can't investigate what you don't measure. Good telemetry with consistent labels (service, version, team) is the best "AI readiness" investment you can make.
- **Accountability stays human.** A model can't be on call, sign a change, or own a postmortem.

## Honest limitations (as of late 2026)

- Agents are still **plausibly wrong**. The output looks right and passes `terraform validate`, but the semantics are wrong (wrong CIDR, wrong account).
- **Context is the bottleneck, not the model.** Most failures come from the agent not knowing your conventions, topology or history.
- **Logs and tickets are untrusted input.** Prompt injection through log lines, issue text or README files is a real attack path for agents with tools.
- Benchmarks don't predict performance on *your* infra. Only your own evals do (Lab 07).

## Further reading

- DORA, *2025 State of AI-assisted Software Development* and the DORA AI Capabilities Model: https://dora.dev
- OWASP Top 10 for LLM Applications: https://genai.owasp.org
- Model Context Protocol: https://modelcontextprotocol.io
- Google SRE books (still the foundation): https://sre.google/books
