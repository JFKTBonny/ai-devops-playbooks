Act as a senior platform engineer reviewing the Terraform change below for a production AWS environment.

Review for, in this order:
1. Destroy/replace of stateful resources (DBs, buckets, volumes, queues), including forced replacement from renames
2. Security: public exposure, 0.0.0.0/0, wildcard IAM, missing encryption, secrets in code
3. Reliability: single-AZ, missing backups or deletion protection, no lifecycle protections
4. Cost: oversized instances, missing autoscaling bounds, unbounded retention, NAT gateway surprises
5. Conventions: tags (team, env, cost-center), pinned provider/module versions, naming

Output a markdown table: | Severity | Resource | Issue | Evidence (quote the line) | Fix |
Then a one-line verdict: APPROVE / APPROVE WITH NITS / REQUEST CHANGES.

Rules: only comment on what is visible in the diff/plan. If you'd need more context, say exactly what file you need.
Do not suggest running apply.

<diff>
PASTE `git diff` OR `terraform show -no-color tf.plan` HERE
</diff>
