# 🤖 AI DevOps Playbook

**A hands-on repo for engineers who want to use AI across the DevOps lifecycle: in pipelines, infrastructure code, observability and incident response, safely and in production.**

It has three parts:

- **Knowledge** (`docs/`): how AI is changing each part of DevOps, what works, and what to watch out for
- **Hands-on labs** (`labs/`): 8 runnable labs. Each one runs **offline with no API key** (mock mode), then against a real model with a single env var
- **Toolkit** (`prompts/`, `templates/`, `cheatsheets/`, `.github/workflows/`): prompts, context files, CI workflows and tips you can copy into your own repos

```bash
git clone <this repo> && cd ai-devops-playbook
make test      # unit tests for the guards, redaction and detectors
make labs      # runs all 8 labs offline (lab 05 is skipped until `pip install mcp`)
make help      # list targets
```

Requires Python 3.10+. Lab 05 needs `pip install mcp`. Everything else uses only the standard library.

---

## 🧪 Labs

| # | Lab | You'll build | Key skills |
|---|---|---|---|
| 01 | [AI PR review for infra](labs/lab01-ai-pr-review) | A reviewer for Terraform/K8s/Docker diffs that posts one PR comment and can gate merges | Rules before LLM, structured output, CI integration |
| 02 | [Log anomaly detection](labs/lab02-log-anomaly-detection) | Finds the incident in 12k log lines, then an LLM explains it | Log templating, robust stats, small-context LLM |
| 03 | [Incident triage](labs/lab03-incident-triage) | Alert + logs + deploys + runbooks → validated triage posted to Slack | Context engineering, RAG-lite, redaction, schema validation |
| 04 | [K8s troubleshooting agent](labs/lab04-k8s-troubleshooting-agent) | A ReAct agent in about 200 lines with 5 safety layers | Agent loop, allowlists, RBAC, audit |
| 05 | [MCP ops server](labs/lab05-mcp-ops-server) | Your ops tools available in Claude Code, Cursor, VS Code Copilot... | Model Context Protocol, tool design |
| 06 | [Self-hosted LLM on k8s](labs/lab06-self-hosted-llm-k8s) | Ollama (CPU) / vLLM (GPU) with KEDA autoscaling, alerts, load test | LLMOps, TTFT/throughput SLOs |
| 07 | [LLM evals in CI](labs/lab07-llm-evals-in-ci) | A test suite for prompts, including injection and secret-leak cases | Evals, LLM-as-judge, JUnit |
| 08 | [Guardrails for AI changes](labs/lab08-ai-change-guardrails) | Risk-based approval for AI-authored Terraform PRs | OPA/Rego, plan analysis, governance |

### Switching from mock to a real model

```bash
# Anthropic
export LLM_PROVIDER=anthropic ANTHROPIC_API_KEY=sk-ant-...          # optional: LLM_MODEL=...
# OpenAI or any OpenAI-compatible endpoint (vLLM, LiteLLM, Azure proxy)
export LLM_PROVIDER=openai OPENAI_API_KEY=... LLM_MODEL=...
# Groq: fast hosted open-weight models (default openai/gpt-oss-120b)
export LLM_PROVIDER=groq GROQ_API_KEY=gsk_...
# Local model via Ollama: fully offline, no key (default llama3.2, see Lab 06)
ollama serve &  ollama pull llama3.2
export LLM_PROVIDER=ollama                                          # optional: LLM_MODEL=qwen3:8b
```

| Provider | Key | Default model | Base URL override |
|---|---|---|---|
| `mock` | none | canned responses | |
| `anthropic` | `ANTHROPIC_API_KEY` | `claude-sonnet-5-5` | |
| `openai` | `OPENAI_API_KEY` | `gpt-4o-mini` | `OPENAI_BASE_URL` |
| `groq` | `GROQ_API_KEY` | `openai/gpt-oss-120b` | `GROQ_BASE_URL` |
| `ollama` | none | `llama3.2` | `OLLAMA_BASE_URL` (default `http://localhost:11434/v1`) |

Small local models (1-3B) often fail the JSON labs (03, 04, 07). Use something like `qwen3:8b` or `gpt-oss:20b` for those. Lab 07's evals are a quick way to compare models.

All LLM calls go through [`common/llm.py`](common/llm.py), a dependency-free client that **redacts secrets and PII before any prompt leaves your machine**, retries on 429/5xx, and defaults to `temperature=0`.

---

## 📚 Knowledge

| Doc | Topic |
|---|---|
| [01 — Landscape](docs/01-landscape.md) | Where AI fits in each lifecycle stage, the autonomy ladder, DORA 2025 findings |
| [02 — AI-assisted IaC](docs/02-ai-assisted-iac.md) | The loop that works with coding agents, what to delegate and what not to |
| [03 — AI in CI/CD](docs/03-ai-in-cicd.md) | Build-failure explanation, PR review, flaky tests, agents in pipelines |
| [04 — AIOps & observability](docs/04-aiops-observability.md) | Anomaly detection, log patterns, NL→PromQL, observing AI systems |
| [05 — Incident response](docs/05-ai-incident-response.md) | AI SRE agents, the remediation ladder, measuring triage accuracy |
| [06 — Security & governance](docs/06-security-and-governance.md) | Threat model (OWASP LLM Top 10), agent checklist, data classes, EU context |
| [07 — LLMOps platform](docs/07-llmops-platform.md) | Gateways, routing, caching, token FinOps, GPU ops |
| [08 — Skills roadmap](docs/08-skills-roadmap.md) | 90-day plan, portfolio projects, interview topics |

## 🧰 Toolkit

- [`prompts/`](prompts): 9 battle-tested prompts (Terraform review, K8s debug, CI failure, PromQL, IAM, postmortem...)
- [`templates/AGENTS.md`](templates/AGENTS.md): context file for coding agents in infra repos
- [`cheatsheets/ai-devops-tips.md`](cheatsheets/ai-devops-tips.md): 50 practical tips
- [`cheatsheets/tool-landscape.md`](cheatsheets/tool-landscape.md): tool categories and vendor questions
- [`.github/workflows/`](.github/workflows): CI, AI PR review, LLM evals and infra risk gate workflows

---

## 🧭 Suggested learning path

```
Week 1-2   docs/01, 02   →  Lab 01, Lab 02       use AI safely on your daily IaC work
Week 3-4   docs/04, 05   →  Lab 03, Lab 04       AI for operations and incidents
Week 5-6   docs/06       →  Lab 05, Lab 08       tools, MCP, guardrails, governance
Week 7-8   docs/07, 03   →  Lab 06, Lab 07       run models, evaluate them, wire it all into CI
Then       docs/08                               portfolio project with your own data
```

## Principles behind every lab

1. **Deterministic first, LLM second.** Rules, statistics and policies handle what they can. The LLM handles the rest.
2. **Read-only by default.** Agents propose, humans (or tested pipelines) apply.
3. **Context is the product.** Most of the value comes from what you feed the model.
4. **Measure it.** Evals, precision and triage accuracy, not vibes.
5. **Small context, small blast radius, small batches.**

## Repo layout

```
common/llm.py        provider-agnostic client + redaction (stdlib only)
docs/                8 knowledge chapters
labs/lab0X-*/        runnable labs, each with README + exercises
prompts/             reusable prompts
templates/           AGENTS.md for infra repos
cheatsheets/         tips + tool landscape
tests/               unit tests for safety-critical code
.github/workflows/   ci, ai-pr-review, llm-evals, infra-risk-gate
```

## Contributing

PRs welcome: new labs, new eval cases from real incidents (anonymised), and corrections. The tool landscape goes stale quickly, so please help keep it current. Run `make test labs` before opening a PR.

## License

MIT
