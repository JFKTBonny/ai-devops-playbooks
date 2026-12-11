#!/usr/bin/env python3
"""
Lab 03 - LLM incident triage: alert + logs + recent deploys + runbooks -> validated, structured triage.

What it shows:
  * context assembly (the hard part of every "AI SRE" product)
  * deploy correlation (most incidents are changes)
  * runbook retrieval (RAG-lite, no vector DB needed to start)
  * secret/PII redaction before anything leaves the box
  * strict JSON schema validation -> safe to post to Slack / create tickets automatically

Usage:
  python triage.py --alert fixtures/alert.json --logs fixtures/logs.txt --deploys fixtures/deploys.json \
                   --runbooks fixtures/runbooks
  add --show-prompt to see exactly what is sent to the model (do this before every rollout!)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llm import LLMError, complete_json, provider_banner, redact  # noqa: E402

# ----------------------------------------------------------------------------- schema
SCHEMA = {
    "severity": {"SEV1", "SEV2", "SEV3"},
    "suspected_cause": str,
    "confidence": {"low", "medium", "high"},
    "evidence": list,
    "suspect_change": (str, type(None)),
    "mitigation_now": list,
    "investigate_next": list,
    "do_not": list,
    "runbook": (str, type(None)),
}


def validate(obj: object) -> list[str]:
    if not isinstance(obj, dict):
        return [f"expected a JSON object, got {type(obj).__name__}"]
    errors = []
    for key, rule in SCHEMA.items():
        if key not in obj:
            errors.append(f"missing {key}")
        elif isinstance(rule, set) and obj[key] not in rule:
            errors.append(f"{key}={obj[key]!r} not in {sorted(rule)}")
        elif isinstance(rule, (type, tuple)) and not isinstance(obj[key], rule):
            errors.append(f"{key} has wrong type {type(obj[key]).__name__}")
    commands = [c for k in ("mitigation_now", "investigate_next") if isinstance(obj.get(k), list) for c in obj[k]]
    for cmd in commands:
        if re.search(r"\b(delete|drop\s+table|rm\s+-rf|terraform\s+destroy)\b", str(cmd), re.I):
            errors.append(f"destructive command suggested: {cmd!r}")
    return errors


# ----------------------------------------------------------------------------- context
def ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def recent_deploys(deploys: list[dict], alert_start: str, window_min: int = 120) -> list[dict]:
    t0 = ts(alert_start)
    out = []
    for d in deploys:
        delta = (t0 - ts(d["at"])).total_seconds() / 60
        if 0 <= delta <= window_min:
            out.append({**d, "minutes_before_alert": round(delta)})
    return sorted(out, key=lambda d: d["minutes_before_alert"])


def tokenize(t: str) -> list[str]:
    return re.findall(r"[a-z0-9_]{3,}", t.lower())


def rank_runbooks(query: str, folder: Path, k: int = 2) -> list[tuple[str, float, str]]:
    """BM25-ish scoring. Swap for embeddings + pgvector when you have >100 runbooks."""
    docs = {p.name: p.read_text() for p in folder.glob("*.md")}
    if not docs:
        return []
    tok = {n: Counter(tokenize(t)) for n, t in docs.items()}
    n_docs = len(docs)
    df = Counter(w for c in tok.values() for w in c)
    q = set(tokenize(query))
    scores = []
    for name, counts in tok.items():
        s = sum((1 + math.log(counts[w])) * math.log(1 + n_docs / df[w]) for w in q if counts[w])
        scores.append((name, round(s, 2), docs[name]))
    return sorted(scores, key=lambda x: -x[1])[:k]


SYSTEM = """You are the incident commander's assistant for a production SRE team.
Given an alert, recent logs, recent deploys and candidate runbooks, produce a triage.
Rules:
- Prefer the simplest explanation consistent with ALL evidence. Changes (deploys/config) are the #1 cause.
- Cite evidence as short quotes from the inputs. Never invent metrics, hosts or commands output.
- mitigation_now: safest reversible actions first (rollback, scale, feature flag). No destructive commands.
- do_not: actions that would make this specific incident worse.
- If evidence is weak, say confidence "low" and focus investigate_next on discriminating hypotheses.
JSON keys: severity (SEV1|SEV2|SEV3), suspected_cause, confidence (low|medium|high), evidence [str],
suspect_change (str|null), mitigation_now [str], investigate_next [str], do_not [str], runbook (str|null)"""


def build_prompt(alert, logs, deploys, runbooks) -> str:
    parts = ["## Alert", json.dumps(alert, indent=1),
             "## Deploys in the 120 min before the alert", json.dumps(deploys, indent=1) or "none",
             "## Logs (most recent, redacted)", logs[-6000:],
             "## Candidate runbooks"]
    for name, score, text in runbooks:
        parts += [f"### {name} (relevance {score})", text[:2000]]
    return redact("\n".join(parts))


def _mock(_s, _u):
    return json.dumps({
        "severity": "SEV2",
        "suspected_cause": "v2.41.0 raised the DB worker pool 8->32; with HPA scaling to 10 replicas the service "
                           "demands up to 320 connections, which exceeds the Postgres connection limit (\"too many clients already\").",
        "confidence": "high",
        "evidence": ["db pool exhausted: 32/32 connections busy", "sorry, too many clients already",
                     "hpa scaled checkout from 6 to 10 replicas", "raise worker pool 8 -> 32 (7 min before alert)"],
        "suspect_change": "checkout v2.41.0",
        "mitigation_now": ["Roll back checkout to v2.40.x: `kubectl -n shop rollout undo deploy/checkout`",
                           "Temporarily pin HPA maxReplicas to 6 until rollback completes"],
        "investigate_next": ["SELECT count(*), state FROM pg_stat_activity GROUP BY state;",
                             "Confirm other apps' connection usage on orders-db"],
        "do_not": ["Do not scale checkout up: every new replica opens 32 more connections",
                   "Do not raise max_connections in a panic: needs a restart and more RAM"],
        "runbook": "db-connection-exhaustion.md",
    })


def to_slack(t: dict, alert: dict) -> str:
    L = alert["labels"]
    lines = [f":rotating_light: *{t['severity']}* `{L['alertname']}` on *{L['service']}* ({L['cluster']})",
             f"*Suspected cause* ({t['confidence']} confidence): {t['suspected_cause']}"]
    if t["suspect_change"]:
        lines.append(f"*Suspect change:* {t['suspect_change']}")
    lines += ["*Mitigate now:*"] + [f"  • {m}" for m in t["mitigation_now"]]
    lines += ["*Don't:*"] + [f"  • {m}" for m in t["do_not"]]
    lines += ["*Next checks:*"] + [f"  • {m}" for m in t["investigate_next"]]
    if t["runbook"]:
        lines.append(f"*Runbook:* {t['runbook']}")
    lines.append("_AI-generated triage. The incident commander decides._")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--alert", required=True)
    ap.add_argument("--logs", required=True)
    ap.add_argument("--deploys", required=True)
    ap.add_argument("--runbooks", required=True)
    ap.add_argument("--show-prompt", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    alert = json.loads(Path(a.alert).read_text())
    logs = Path(a.logs).read_text()
    deploys = recent_deploys(json.loads(Path(a.deploys).read_text()), alert["startsAt"])
    query = " ".join([alert["annotations"]["summary"], logs[-3000:]])
    runbooks = rank_runbooks(query, Path(a.runbooks))
    prompt = build_prompt(alert, logs, deploys, runbooks)

    if a.show_prompt:
        print(prompt + "\n" + "=" * 80)
    print(provider_banner(), file=sys.stderr)

    for attempt in range(2):  # one repair attempt if the model returns invalid output
        try:
            triage = complete_json(SYSTEM, prompt, mock=_mock)
            errors = validate(triage)
        except (LLMError, ValueError) as e:  # no JSON object, or malformed JSON
            triage, errors = None, [f"unparsable output: {e}"]
        if not errors:
            break
        prompt += f"\n\nYour previous answer was invalid: {errors}. Fix it."
    else:
        print(f"Triage failed validation: {errors}", file=sys.stderr)
        sys.exit(2)

    print(json.dumps(triage, indent=2) if a.json else to_slack(triage, alert))


if __name__ == "__main__":
    main()
