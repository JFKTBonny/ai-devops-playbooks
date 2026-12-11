# AI DevOps tool landscape (late 2026 snapshot)

> This space moves monthly. Use the categories to understand the market, and check vendor docs for current features
> and pricing. Listing a tool here is not an endorsement. Evaluate with your own data (Labs 03, 07).

| Category | Examples | Notes |
|---|---|---|
| Coding agents (CLI/IDE) | Claude Code, GitHub Copilot (agent mode), Cursor, Gemini CLI, OpenAI Codex, Windsurf, Amazon Q Developer / Kiro | Read `AGENTS.md`-style context files; most support MCP |
| Agents in CI / async | Copilot coding agent, Claude Code GitHub Actions, GitLab Duo agents, Devin | Open PRs from issues; govern with Lab 08 |
| AI PR review | CodeRabbit, Copilot code review, Graphite, Qodo, self-built (Lab 01) | Measure precision before gating |
| IaC scanning (non-LLM) | Checkov, Trivy, tflint, KICS, kube-linter, hadolint, Conftest/OPA, Kyverno | The deterministic layer under AI review |
| Kubernetes AI | k8sgpt (CNCF sandbox), Kubernetes MCP servers (containers/kubernetes-mcp-server, Azure/mcp-kubernetes), kagent | Use read-only modes |
| AIOps / observability AI | Datadog (Watchdog, Bits AI), Dynatrace (Davis), New Relic AI, Grafana assistant, Elastic AI Assistant, Splunk AI | Built-in anomaly detection + LLM assistants |
| AI SRE / incident | Resolve.ai, Cleric, Traversal, PagerDuty AI, incident.io AI, Rootly AI | Benchmark on your past incidents |
| MCP servers (DevOps) | GitHub, GitLab, Azure DevOps, Terraform/HashiCorp, AWS, Grafana, Sentry, PagerDuty, Kubernetes | Official vendor servers first |
| LLM serving | vLLM, SGLang, Ollama, TGI, NVIDIA NIM, KServe, llm-d | Lab 06 |
| Hosted open-weight inference | Groq, Together AI, Fireworks, cloud model gardens (Bedrock, Vertex) | OpenAI-compatible APIs, very fast and cheap; models retire often, so pin and watch deprecation notices. `LLM_PROVIDER=groq` in this repo |
| AI gateways | LiteLLM, Kong AI Gateway, Envoy AI Gateway, Portkey, cloud gateways | docs/07 |
| LLM observability | OpenTelemetry GenAI conventions, OpenLLMetry, OpenLIT, Langfuse, Arize Phoenix | Send to your existing backend |
| Evals | promptfoo, DeepEval, Inspect AI, Ragas, self-built (Lab 07) | Run in CI |

## Questions to ask any vendor

1. What data leaves our environment, where is it stored, for how long, and is it used for training?
2. What permissions does the product need? Can it run read-only? Can actions require approval?
3. Is every AI action audited and exportable?
4. Can we run it against our last 20 incidents or PRs and see accuracy before buying?
5. How does it handle prompt injection from logs, tickets or repo content?
6. What happens when the LLM provider is down?
