#!/usr/bin/env python3
"""
Lab 08 - Guardrails for AI-generated infrastructure changes.

AI agents (Copilot coding agent, Claude Code, Cursor, Devin...) now open infra PRs. Code review alone does not
scale to that volume. This scorer reads a `terraform show -json` plan and decides the required approval path:

   score < 20   -> auto-merge allowed (if all checks green)
   20..59       -> 1 human approval
   >= 60        -> 2 approvals incl. platform team; AI-authored changes here are BLOCKED

  terraform plan -out tf.plan && terraform show -json tf.plan > plan.json
  python plan_risk.py plan.json --author-type ai
  python plan_risk.py samples/plan_risky.json --author-type ai ; echo $?   # -> 2 (blocked)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Weighted by blast radius. Tune these for your org.
STATEFUL = ("aws_db_instance", "aws_rds_cluster", "aws_s3_bucket", "aws_dynamodb_table", "aws_efs_file_system",
            "google_sql_database_instance", "azurerm_postgresql_flexible_server", "aws_elasticache_cluster")
IDENTITY = ("aws_iam_", "google_project_iam", "azurerm_role_assignment", "aws_kms_key")
NETWORK = ("aws_security_group", "aws_vpc", "aws_route", "aws_network_acl", "google_compute_firewall")
ACTION_SCORE = {"create": 2, "update": 5, "delete": 30, "replace": 35}


def actions(rc: dict) -> str:
    a = rc["change"]["actions"]
    if a == ["no-op"] or a == ["read"]:
        return "noop"
    if "delete" in a and "create" in a:
        return "replace"
    return a[0]


def score_change(rc: dict) -> tuple[int, list[str]]:
    kind = actions(rc)
    if kind == "noop":
        return 0, []
    t, addr = rc["type"], rc["address"]
    s, why = ACTION_SCORE.get(kind, 5), [f"{kind} {addr}"]
    after = rc["change"].get("after") or {}
    if t.startswith(STATEFUL):
        s *= 3
        why.append("stateful resource")
    if t.startswith(IDENTITY):
        s += 15
        why.append("identity/crypto")
        if '"*"' in json.dumps(after.get("policy", "")) or '\\"*\\"' in json.dumps(after):
            s += 30
            why.append("wildcard in policy")
    if t.startswith(NETWORK):
        s += 5
        if "0.0.0.0/0" in json.dumps(after):
            s += 25
            why.append("open to 0.0.0.0/0")
    if after.get("publicly_accessible") is True:
        s += 40
        why.append("publicly accessible")
    if after.get("deletion_protection") is False and t.startswith(STATEFUL):
        s += 10
        why.append("deletion protection off")
    return s, why


def evaluate(plan: dict, author_type: str) -> dict:
    items = [(rc["address"], *score_change(rc)) for rc in plan.get("resource_changes", [])]
    items = [i for i in items if i[1] > 0]
    total = sum(i[1] for i in items)
    if author_type == "ai":
        total = int(total * 1.25)  # AI-authored changes get a stricter bar until they earn trust
    if total >= 60:
        decision = "BLOCK" if author_type == "ai" else "TWO_APPROVALS_PLATFORM"
    elif total >= 20:
        decision = "ONE_APPROVAL"
    else:
        decision = "AUTO_MERGE_OK"
    return {"score": total, "decision": decision, "author_type": author_type,
            "changes": [{"address": a, "score": s, "why": w} for a, s, w in sorted(items, key=lambda x: -x[1])]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan_json")
    ap.add_argument("--author-type", choices=["human", "ai"], default="human")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = evaluate(json.loads(Path(a.plan_json).read_text()), a.author_type)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        print(f"Risk score {r['score']} -> {r['decision']}  (author: {r['author_type']})")
        for c in r["changes"]:
            print(f"  {c['score']:>4}  {c['address']:<40} {', '.join(c['why'][1:]) or c['why'][0].split()[0]}")
    return {"AUTO_MERGE_OK": 0, "ONE_APPROVAL": 0, "TWO_APPROVALS_PLATFORM": 0, "BLOCK": 2}[r["decision"]]


if __name__ == "__main__":
    sys.exit(main())
