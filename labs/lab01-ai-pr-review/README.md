# Lab 01 — AI reviewer for infrastructure PRs

**Goal:** add an AI reviewer to pull requests that touch Terraform, Kubernetes manifests, Dockerfiles and CI YAML. It posts one comment with findings ranked by severity, and can block a merge on `high`/`critical`.

**Skills you practise:** diff parsing, putting cheap rules before the LLM, structured JSON output, prompt scoping, CI integration.

## 1. Run it offline (2 min)

```bash
cd labs/lab01-ai-pr-review
python review.py samples/infra_change.diff
python review.py samples/infra_change.diff --format json | jq '.findings[] | {severity,title,source}'
python review.py samples/infra_change.diff --fail-on high; echo "exit=$?"   # -> 1
```

The output has two kinds of findings:

- **rule**: regex checks (`0.0.0.0/0`, `privileged: true`, `:latest`...). They are deterministic, free and never hallucinate.
- **ai**: things rules can't express well ("no probes", "oversized instance for this workload").

## 2. Run it against a real model

```bash
export LLM_PROVIDER=anthropic ANTHROPIC_API_KEY=...        # or:
export LLM_PROVIDER=groq GROQ_API_KEY=...   # or OpenAI: LLM_PROVIDER=openai OPENAI_API_KEY=... LLM_MODEL=...
# or local Ollama:
export LLM_PROVIDER=ollama LLM_MODEL=qwen2.5-coder:14b
git diff origin/main...HEAD | python review.py -
```

## 3. Wire it into GitHub Actions

Copy `.github/workflows/ai-pr-review.yml` from the repo root. It:

1. runs only on PRs that touch infra paths,
2. posts or updates a single sticky comment (it doesn't spam a new one on every push),
3. fails the check on `critical` findings, but only once you have trusted it for a few weeks (start advisory).

## 4. Exercises

1. **Add a rule:** flag `hostNetwork: true` and `allowPrivilegeEscalation: true`. Add a test in `tests/`.
2. **Reduce noise:** run it on your last 20 merged PRs (`git log --merges`). Count true and false positives, then tighten the system prompt. *This is the real job: tune precision before you enforce.*
3. **Add context:** send the module's `variables.tf` next to the diff so the model stops guessing about defaults.
4. **Chunking:** files over `MAX_CHARS_PER_FILE` are skipped. Split them by hunk (`@@`) instead.
5. **Cost guard:** log the prompt size per PR and stop if a PR goes over N tokens.

## Tips from production

- Keep `temperature=0`. You want the same diff to get the same review.
- Tell the model to quote the offending line as evidence. Findings with no evidence are usually hallucinated.
- "If nothing is wrong, return an empty list" is the single most effective anti-noise instruction.
- Don't let the AI approve PRs. It can comment and it can block, but a human approves.
- Complement it with Checkov, tfsec/Trivy, kube-linter and hadolint. The LLM is the layer above the scanners, not a replacement for them.
