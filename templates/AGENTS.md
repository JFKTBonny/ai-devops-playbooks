# AGENTS.md — instructions for AI coding agents in this infrastructure repo

<!-- Copy to the root of your infra repo. Many agents read AGENTS.md; also symlink or copy to CLAUDE.md
     and .github/copilot-instructions.md if your tools need those names. Keep it under ~150 lines:
     agents follow short, specific rules better than long essays. -->

## What this repo is
Terraform for Acme's AWS platform (accounts: dev, staging, prod) + Helm charts for shared services.

## Layout
- `modules/`: reusable modules (semver-tagged; never edit a released tag, bump instead)
- `envs/{dev,staging,prod}/`: root modules per environment
- `charts/`: Helm charts; `policy/`: Conftest rules that CI enforces

## Hard rules (never break these)
- NEVER run `terraform apply`, `destroy`, `state rm/mv`, `import` or `helm install/upgrade`. Plan only.
- NEVER modify anything under `envs/prod/` unless the task explicitly says prod. If it does, change dev first.
- NEVER commit secrets, `.tfstate`, `.terraform/` or `*.tfvars` containing credentials.
- NEVER loosen security: no `0.0.0.0/0` ingress, no `"*"` IAM actions, no disabling encryption or deletion protection.
- If a change causes a **replace or destroy** of a stateful resource, STOP and explain before continuing.

## How to verify your work (run all of these before saying you're done)
```bash
make fmt                 # terraform fmt -recursive
make validate ENV=dev    # init -backend=false + validate
make lint                # tflint + checkov
make plan ENV=dev        # writes plan.json
make policy              # conftest test plan.json -p policy/
```
Iterate until all pass. Paste the plan summary (add/change/destroy counts + any replacements) in your final message.

## Conventions
- Providers and modules pinned with `~>` minor versions; never unpinned.
- Every taggable resource has `tags = local.common_tags` (team, env, cost-center, managed-by=terraform).
- Names: `<env>-<service>-<resource>`, lowercase, hyphens.
- New variables need `description` and `type`; use `validation` blocks for enums and CIDRs.
- Kubernetes: every container has requests/limits, readiness + liveness probes, `runAsNonRoot: true`,
  and an image pinned by version (never `:latest`).

## How to work
1. Before editing, write a short plan: files you'll touch and expected plan impact. Ask if unsure.
2. Keep changes small and focused on the task; do not "tidy up" unrelated code.
3. In the PR description: what/why, plan summary, risks, how it was verified, and mark it "AI-generated".
