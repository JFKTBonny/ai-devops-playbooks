Turn this raw material (Slack thread, shell history, notes) into a runbook an on-call engineer can follow at 3am.

Format:
# Runbook: <problem>
**Symptoms / alerts that lead here**
**Impact if ignored**
**Diagnosis**: numbered read-only steps, each with the exact command and what "good" vs "bad" output looks like
**Mitigation**: numbered steps, safest first; mark each as (reversible) or (IRREVERSIBLE: get approval)
**Verification**: how to confirm recovery
**Rollback**: for every mitigation step
**Escalation**: when and to whom (role, not person)

Rules: keep commands exactly as they appear in the history (fix obvious typos and say so). Replace hostnames, IPs and
secrets with <PLACEHOLDERS>. Flag any step that looks dangerous with ⚠️ and explain why.
