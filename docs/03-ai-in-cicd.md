# 03 — AI in CI/CD pipelines

## Five patterns, ordered by value for effort

### 1. Explain the failed build (easiest, high value)

When a job fails, send the **last ~200 lines of the log plus the diff** to an LLM and post a 3-line explanation and a suggested fix as a PR comment. Engineers stop scrolling through 10,000-line logs.

```yaml
- name: Explain failure
  if: failure()
  env:
    BASE_REF: ${{ github.base_ref }}   # pass via env: never interpolate ${{ }} inside run scripts
  run: |
    tail -n 200 build.log > tail.log
    git diff "origin/${BASE_REF}...HEAD" --stat > stat.txt
    python tools/explain_failure.py tail.log stat.txt > explanation.md   # use prompts/ci_failure_explain.md
```

Tips: strip ANSI colour codes, timestamps and progress bars first (they waste tokens). Redact secrets even though CI masks them, because masked values can still leak in other encodings.

### 2. AI PR review (Lab 01)

Rules first, then LLM for what the rules miss. Start advisory, measure precision on 20–50 PRs, and only then gate on `critical`.

### 3. Flaky test triage

Store test results (JUnit) per run. A deterministic job flags tests that both pass and fail on the same commit. The LLM then classifies the likely cause (timing, ordering, shared state, network, test data) from the test code and failure messages, and drafts a fix PR or a quarantine.

### 4. Coding agents *in* the pipeline

Agents can now run as CI jobs. Examples: Claude Code GitHub Actions (`@claude` mentions on issues and PRs), the GitHub Copilot coding agent (assign an issue to Copilot), and agents in GitLab Duo. Typical uses:

- "Fix the failing lint on this PR"
- "Address the review comments"
- "Implement issue #123", which opens a draft PR

**Security model for agents in CI:**

| Risk | Control |
|---|---|
| Prompt injection via issue/PR text from outsiders | Only trigger on members/collaborators. Never on `pull_request_target` with untrusted code |
| Token abuse | `permissions:` minimal per job. No `contents: write` on `main`. Branch protection |
| Secret exfiltration | No cloud or prod credentials in agent jobs. Egress allowlist if your runner supports it |
| Runaway cost | `timeout-minutes`, max turns, budget alerts on the API key |
| Unreviewed merges | Agents open PRs. Humans (or Lab 08 risk rules) merge |

### 5. Release intelligence

- **Change risk scoring** (Lab 08): decide the approval path from the actual plan or diff.
- **Release notes**: generate them from merged PR titles and labels (cheap, low risk).
- **Canary analysis**: statistical comparison of canary vs baseline metrics (Argo Rollouts AnalysisTemplates, Flagger, Kayenta). This is classic ML/statistics rather than LLMs, and it's very effective.

## Pipeline hygiene that matters more with AI

AI increases change volume. Pipelines have to keep up:

- **Fast feedback:** PR checks under 10 minutes, or agents (and humans) batch up changes.
- **Pin everything:** actions by SHA, images by digest, providers by version. Agents happily write `@main` and `:latest`.
- **Policy as code** (OPA/Conftest, Kyverno, Sentinel) gives deterministic, explainable gates that apply equally to human and AI changes.
- **Supply chain:** SBOM (Syft), signing (Cosign), provenance (SLSA). AI-generated code can pull in dependencies that don't exist yet ("slopsquatting"), so verify new dependencies against your registry allowlist.
- **Small batches and trunk-based development**, the DORA classics, matter more than ever.

## Cost control for LLM calls in CI

- Only run on relevant paths (`on.pull_request.paths`).
- Cache by content hash: the same diff gives the same review, so don't call twice.
- Use small, cheap models for classification and summarisation, and frontier models for reasoning about complex diffs.
- Log tokens per run and set a monthly budget alert on the API key.
