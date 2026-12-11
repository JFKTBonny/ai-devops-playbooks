# 08 — Skills roadmap: becoming an AI-native DevOps / platform engineer

## The skills that matter now

| Skill | Why it matters | Where in this repo |
|---|---|---|
| **Context engineering** | The quality of AI output depends on the context you assemble: files, conventions, telemetry, history | Lab 03, `templates/AGENTS.md` |
| **Verification engineering** | Your value shifts to *proving* AI output is right: tests, policies, plans, evals | Labs 01, 07, 08 |
| **Agent and tool design** | Building safe tools (MCP), scoping permissions, designing loops | Labs 04, 05 |
| **Evals** | The unit tests of AI systems. Without them you can't change prompts or models safely | Lab 07 |
| **Policy as code** | Deterministic guardrails that apply equally to humans and AI | Lab 08 |
| **Observability, deeper** | Agents need good telemetry. You also need to observe the agents | Lab 02, docs/04 |
| **LLM serving and FinOps** | Running models and controlling token spend | Lab 06, docs/07 |
| **Security for AI** | Prompt injection, data leakage, excessive agency | docs/06 |
| **Fundamentals (still!)** | Linux, networking, Kubernetes, cloud, Git. You can't verify what you don't understand | — |

The fundamentals line isn't a formality. Engineers who get the most out of AI are the ones who can spot that a generated security group is wrong in two seconds.

## 90-day plan

### Days 1–30: use AI daily, safely

- [ ] Pick one coding agent and use it for **all** IaC/scripting work for a month
- [ ] Write an `AGENTS.md` for your main infra repo (start from `templates/AGENTS.md`)
- [ ] Practise the loop from docs/02: plan, then small change, then machine verification, then review the plan
- [ ] Do Labs 01 and 02. Run Lab 01 against your last 20 real PRs and count true and false positives
- [ ] Learn the threat model in docs/06 by heart

### Days 31–60: build AI into your workflows

- [ ] Labs 03, 04, 05: build an MCP server with your team's read-only tools and connect it to your assistant
- [ ] Add "explain the failed build" to one pipeline (docs/03)
- [ ] Lab 07: write 20 eval cases from your real alerts and incidents
- [ ] Set up NL-to-PromQL with your metric catalog and measure how often the queries are correct

### Days 61–90: platform and governance

- [ ] Lab 06: run a model in a cluster, load test it, write SLOs
- [ ] Put an AI gateway in front of all LLM usage in your team (budgets, logging, redaction)
- [ ] Lab 08: risk-based approval for infra PRs, with AI-authored detection
- [ ] Write a one-page "AI in our delivery process" policy with your team
- [ ] Present results with numbers: review precision, triage accuracy, time saved, money spent

## Portfolio projects (good for interviews and promotions)

1. **"AI on-call assistant"**: Alertmanager webhook, then triage (Lab 03), then Slack, with an eval suite from 20 historical incidents and a measured accuracy.
2. **"Ops MCP server"**: catalog, deploys, runbooks, read-only k8s/Prometheus, used daily by your team.
3. **"Safe agentic IaC pipeline"**: an agent opens infra PRs, gated by Conftest and the risk score, with a metrics dashboard of agent PR outcomes.
4. **"Self-hosted LLM platform"**: vLLM on k8s with KEDA autoscaling, gateway, OTel tracing, cost dashboard.

## Certifications and learning (check current availability)

- Kubernetes: CKA / CKS. Still the best signal for platform roles
- Cloud provider AI and ML-ops certifications (AWS, Google Cloud, Azure)
- DeepLearning.AI short courses on agents, evals and MCP (free, practical)
- Anthropic, OpenAI and Google docs on tool use, prompt engineering and agent design
- *Site Reliability Engineering* and *The SRE Workbook* (Google, free online). AI doesn't replace these
- DORA reports, for evidence-based arguments with leadership

## Interview topics you should be able to discuss

- How would you let an AI agent troubleshoot production safely? (identity, RBAC, allowlist, audit, approval)
- How do you know your AI PR reviewer is useful? (precision/recall on historical PRs, developer trust)
- How do you autoscale LLM inference? (queue depth, TTFT SLO, GPU startup time)
- What is prompt injection, and how does it apply to logs and tickets?
- How would you evaluate an AI SRE vendor? (your incidents, triage accuracy, harm rate, data handling)
- What did the DORA 2025 report say about AI? (amplifier: more throughput, and more instability without strong foundations)
