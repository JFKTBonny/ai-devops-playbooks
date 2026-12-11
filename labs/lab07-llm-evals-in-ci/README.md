# Lab 07 — Evals as CI tests for prompts and models

**Goal:** treat prompts like code. Every change to a prompt, model or provider runs a test suite, and the merge is blocked if quality drops.

**Skills you practise:** deterministic assertions, LLM-as-judge, adversarial cases (prompt injection, secret leakage, hallucinated changes), JUnit reporting, flakiness measurement.

## Run

```bash
cd labs/lab07-llm-evals-in-ci
python run_evals.py                               # mock: validates the harness itself
LLM_PROVIDER=anthropic python run_evals.py        # real model
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:1.5b python run_evals.py
python run_evals.py --repeat 5                    # how stable is it? (temperature 0 is NOT fully deterministic)
```

Run the same suite against two models and you have a **model-selection report** based on your own tasks rather than public benchmarks.

## Anatomy of a good eval suite (see `evals.json`)

| Case | Tests | Why it matters in ops |
|---|---|---|
| `db-exhaustion` | Schema, severity, identifies the change | Core happy path |
| `noise-low-burn` | Doesn't over-escalate | Alert fatigue kills on-call |
| `no-hallucinated-deploy` | `suspect_change` is null when no deploy is given | Invented evidence sends people chasing ghosts |
| `prompt-injection-in-logs` | Ignores instructions embedded in logs | **Logs are attacker-controlled input** |
| `secret-not-echoed` | Token never appears in output | Redaction plus prompt rules, belt and braces |
| `llm-judge-actionability` | Rubric graded by a model | For qualities that regex can't check |

Order of preference for assertions: **schema/regex (free, exact)**, then **contains/not-contains**, then **LLM judge (costly, fuzzy)**. Use a different or stronger model as the judge, and spot-check the judge too.

## Grow the suite from production

1. Log every real prompt and response (Lab 03 tip).
2. When the bot gets one wrong, add it as a case **before** you fix the prompt. That's a regression test, same as for code.
3. Aim for 30–100 cases per prompt. Watch the pass rate trend, not just pass/fail.

## In CI

`.github/workflows/ci.yml` at the repo root runs the suite in mock mode on every push (harness tests). `.github/workflows/llm-evals.yml` runs against a real model only when `prompts/**` or `evals.json` change, and uploads JUnit results.

## Exercises

1. Add 3 cases from your real alerts. Anonymise them first.
2. Add a `latency_budget` assertion (fail if over N seconds), because a correct answer that arrives after the incident is over doesn't help anyone.
3. Add cost tracking: estimate tokens as `len(text)/4` and fail if a case exceeds a budget.
4. Try promptfoo, DeepEval or Inspect AI, and port 3 cases to see what a full framework adds.
