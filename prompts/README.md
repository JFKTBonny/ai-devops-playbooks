# Prompt library

Copy-paste prompts for everyday AI-assisted DevOps work. Each one is written to:
- **scope** the task tightly, ask for **evidence**, and forbid inventing facts,
- prefer **reversible** actions, and include an explicit **"do not"** list,
- return a predictable **structure** so the output can be reviewed fast or parsed by code.

| Prompt | Use it for |
|---|---|
| `alert_summary.md` | System prompt for alert triage bots (tested by Lab 07) |
| `terraform_review.md` | Reviewing a Terraform diff or plan |
| `k8s_debug.md` | Guiding an assistant through a Kubernetes investigation |
| `ci_failure_explain.md` | Explaining a failed pipeline from its log tail |
| `promql_from_english.md` | Natural language → PromQL with your metric catalog |
| `dockerfile_hardening.md` | Hardening a Dockerfile |
| `iam_least_privilege.md` | Writing a minimal IAM policy |
| `postmortem_draft.md` | First draft of a blameless postmortem |
| `runbook_from_history.md` | Turning Slack threads / shell history into a runbook |

Version prompts in git, review changes in PRs, and add an eval case (Lab 07) every time a prompt fails in real life.
