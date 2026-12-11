# 02 — AI-assisted infrastructure as code

Coding agents (Claude Code, GitHub Copilot agent mode and coding agent, Cursor, Gemini CLI, Codex, and others) are very good at Terraform, Kubernetes YAML, Helm, Ansible, Dockerfiles and CI YAML. These languages are declarative, well documented and heavily represented in training data. They are also the place where a plausible-looking mistake costs the most.

## The loop that works

```
1. Context   →  2. Plan first   →  3. Small change   →  4. Machine verification   →  5. Human review
   AGENTS.md      "explain what       one module /         fmt, validate, tflint,       plan diff, not
   + module docs   you'll change"      one concern           checkov, plan, conftest     code diff
```

### 1. Give the agent your conventions (context file)

Put an `AGENTS.md` (many tools read it) or `CLAUDE.md` / `.github/copilot-instructions.md` at the root of each infra repo. See [`templates/AGENTS.md`](../templates/AGENTS.md) for a ready-made one. The things that matter most:

- **How to verify:** the exact commands (`make fmt validate lint plan ENV=dev`)
- **Hard rules:** "never run `terraform apply`", "never edit `*.tfstate`", "prod is read-only for you"
- **Conventions:** module layout, naming, mandatory tags, provider version pinning
- **Where things are:** environments, shared modules, which account is which

### 2. Ask for a plan before code

> "Before changing anything: list the files you'll touch, the resources that will be created, changed or destroyed, and any risk of replacement. Wait for my OK."

This one habit catches most scope creep and replacement surprises (for example, a rename that forces a destroy and recreate of an RDS instance).

### 3. Keep changes small

One concern per PR. Agents degrade on large, cross-cutting changes, and so do reviewers.

### 4. Let machines verify before you do

Agents are excellent when they can **run the verification themselves and iterate on errors**. Give them the tools:

```bash
terraform fmt -recursive && terraform validate
tflint --recursive
checkov -d . --quiet            # or trivy config .
terraform plan -out tf.plan && terraform show -json tf.plan > plan.json
conftest test plan.json -p policy/     # your hard rules (Lab 08)
```

For Kubernetes: `kubeconform -strict`, `kube-linter lint`, `helm template | kubeconform`, `kubectl apply --dry-run=server` against a dev cluster.

### 5. Review the plan, not just the code

A 3-line HCL change can destroy a database. Always read `terraform plan` output (or the Lab 08 risk summary), especially the lines with `-/+` (replace) and `-` (destroy).

## High-value tasks to delegate

| Task | Why it works well | Watch out for |
|---|---|---|
| Provider/module upgrades with breaking changes | Agent reads the changelog, fixes errors iteratively | Silent behaviour changes the plan doesn't show |
| Importing existing resources (`import` blocks) | Tedious, mechanical | Drift between imported state and generated config |
| Writing tests (`terraform test`, Terratest) | Agents are good at test scaffolding | Tests that assert nothing useful |
| Converting (CloudFormation → Terraform, docker-compose → Helm) | Pattern translation | Defaults that differ between tools |
| Dockerfile hardening (multi-stage, non-root, pinned) | Well-known best practices | Breaking runtime assumptions |
| Writing CI pipelines | Lots of examples | Over-broad permissions, unpinned actions |
| Explaining unfamiliar legacy IaC | Fast onboarding | Confidently wrong explanations, so verify |

## Tasks to keep humans close on

- Networking (CIDRs, routes, peering, firewall rules)
- IAM and KMS policies (ask for least privilege, then check with IAM Access Analyzer)
- Anything stateful: databases, buckets, volumes, queues
- State operations (`terraform state mv/rm`, backend migrations)

## Prompt recipes

See [`prompts/`](../prompts) for copy-paste prompts. Three to start with:

**Upgrade with guardrails**

> Upgrade the `terraform-aws-modules/eks/aws` module from v19 to v20 in `envs/dev`. Read the upgrade guide first. Make the minimal changes, run `make validate plan ENV=dev` and iterate until clean. In your summary, list every resource the plan replaces or destroys and why. Don't touch `envs/prod`.

**Least-privilege IAM**

> Write an IAM policy for the `invoice-exporter` Lambda. It reads from `s3://acme-invoices/raw/*`, writes to `s3://acme-invoices/exported/*`, and uses KMS key `alias/invoices`. No wildcards in actions. Scope resources to exact ARNs. Explain each statement in one line.

**Explain a plan**

> Here is `terraform show -json` output. Explain it to a reviewer in plain language: what changes, what's destroyed or replaced, the risk level of each change, and what to verify after apply.

## Anti-patterns

- Letting an agent run `apply` with production credentials. Use plan-only roles for agents, and apply from the pipeline after approval.
- Accepting a large diff because "the tests pass". Infra tests are usually thin.
- Not pinning versions. Agents pick whatever version they remember, and it may be old.
- Pasting secrets, state files or customer data into a chat. Redact first (`common/llm.py:redact`).
