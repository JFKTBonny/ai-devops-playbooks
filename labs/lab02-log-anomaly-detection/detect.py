#!/usr/bin/env python3
"""
Lab 02 - Log anomaly detection: classic stats first, LLM second.

Pipeline
  1. Template mining  : mask variables (numbers, IPs, UUIDs, hex) -> "log template" (a simplified Drain idea)
  2. Time bucketing   : count each template per minute
  3. Detection        : (a) templates never seen in the baseline window  (b) robust z-score spikes (median/MAD)
  4. Grouping         : merge adjacent anomalous minutes into incidents
  5. LLM explanation  : send ONLY the compact anomaly summary + a few sample lines (not raw GBs of logs)

Usage:
  python generate_logs.py > app.log
  python detect.py app.log                 # anomalies + mock explanation
  LLM_PROVIDER=anthropic python detect.py app.log --explain
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime

_EPOCH = datetime(1970, 1, 1)
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llm import complete, provider_banner  # noqa: E402

LINE = re.compile(r"^(?P<ts>\S+)\s+(?P<lvl>[A-Z]+)\s+(?P<svc>\S+)\s+(?P<msg>.*)$")
MASKS = [
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"), "<UUID>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"), "<IP>"),
    (re.compile(r"\b[0-9a-f]{12,}\b"), "<HEX>"),
    # keep status codes: status=200 vs status=503 are different events, not "variables"
    (re.compile(r"(?<!status=)(?<=[=\s])\d+(?:\.\d+)?(?=\b)"), "<NUM>"),
    (re.compile(r"(?<=/)\d+\b"), "<NUM>"),
]


def template(msg: str) -> str:
    for rx, token in MASKS:
        msg = rx.sub(token, msg)
    return msg


def parse(path: Path):
    buckets: dict[str, Counter] = defaultdict(Counter)  # minute -> template counts
    samples: dict[str, list[str]] = defaultdict(list)
    levels: dict[str, str] = {}
    for raw in path.open():
        m = LINE.match(raw.strip())
        if not m:
            continue
        minute = m["ts"][:16]
        t = f'{m["lvl"]} {template(m["msg"])}'
        buckets[minute][t] += 1
        levels[t] = m["lvl"]
        if len(samples[t]) < 3:
            samples[t].append(raw.strip())
    return dict(sorted(buckets.items())), samples, levels


def robust_z(x: float, series: list[float]) -> float:
    med = statistics.median(series)
    mad = statistics.median([abs(s - med) for s in series]) or 1.0
    return 0.6745 * (x - med) / mad


def detect(buckets, baseline_minutes: int = 60, z_threshold: float = 6.0, min_count: int = 5):
    minutes = list(buckets)
    base, rest = minutes[:baseline_minutes], minutes[baseline_minutes:]
    known = set().union(*(buckets[m] for m in base))
    all_templates = set().union(*buckets.values())
    anomalies = []
    for m in rest:
        for t in all_templates:
            c = buckets[m].get(t, 0)
            if c == 0:
                continue
            if t not in known:  # a brand-new message shape is suspicious even at count 1 (OOMKilled, panic...)
                anomalies.append({"minute": m, "template": t, "count": c, "reason": "new_template"})
                continue
            history = [buckets[b].get(t, 0) for b in base]
            # require both statistical AND practical significance -> kills "2 logins became 6" noise
            if c < 2 * statistics.median(history) + min_count:
                continue
            z = robust_z(c, history)
            if z >= z_threshold:
                anomalies.append({"minute": m, "template": t, "count": c, "reason": f"spike z={z:.1f}"})
    return anomalies


def group_incidents(anomalies, gap: int = 2):
    """Merge anomalous minutes that are <= gap minutes apart."""
    def idx(m):  # 'YYYY-MM-DDTHH:MM' -> absolute minutes, so incidents spanning midnight stay merged
        return int((datetime.fromisoformat(m) - _EPOCH).total_seconds() // 60)
    incidents, cur = [], None
    for a in sorted(anomalies, key=lambda a: a["minute"]):
        if cur and idx(a["minute"]) - idx(cur["end"]) <= gap:
            cur["end"] = a["minute"]
            cur["items"].append(a)
        else:
            cur = {"start": a["minute"], "end": a["minute"], "items": [a]}
            incidents.append(cur)
    for inc in incidents:
        agg = defaultdict(lambda: {"total": 0, "reasons": set()})
        for a in inc["items"]:
            agg[a["template"]]["total"] += a["count"]
            agg[a["template"]]["reasons"].add(a["reason"].split()[0])
        inc["templates"] = sorted(({"template": t, "total": v["total"], "reasons": sorted(v["reasons"])}
                                   for t, v in agg.items()), key=lambda x: -x["total"])
        del inc["items"]
    return incidents


SYSTEM = """You are an SRE on call. You get a compact summary of log anomalies (templated log lines with counts)
and a few raw samples. Write a short incident hypothesis:
1. What most likely happened (one or two sentences), naming the probable causal chain.
2. Evidence: which templates support it.
3. The three next checks an engineer should run (concrete commands or dashboards).
4. Confidence: low/medium/high and what would change your mind.
Do not invent metrics or services that are not in the data."""


def _mock(_s, user):
    return ("[mock] Likely chain: the api container hit its 512Mi memory limit (OOMKilled), pods restarted, and DB "
            "connections to 10.0.3.x:5432 were refused during the churn, causing 503s on /api/checkout.\n"
            "Next checks: `kubectl get events --sort-by=.lastTimestamp | grep -i oom`, "
            "`kubectl top pod -l app=api`, DB max_connections / pgbouncer pool saturation.\nConfidence: medium.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logfile")
    ap.add_argument("--baseline", type=int, default=60, help="minutes of 'normal' history")
    ap.add_argument("--z", type=float, default=6.0)
    ap.add_argument("--explain", action="store_true", help="ask the LLM for a hypothesis")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    buckets, samples, _ = parse(Path(a.logfile))
    incidents = group_incidents(detect(buckets, a.baseline, a.z))
    if a.json:
        print(json.dumps(incidents, indent=2))
    else:
        print(f"Parsed {sum(sum(c.values()) for c in buckets.values())} lines, {len(buckets)} minutes, "
              f"{len(set().union(*buckets.values()))} templates")
        for i, inc in enumerate(incidents, 1):
            print(f"\n=== Incident {i}: {inc['start']} -> {inc['end']}")
            for t in inc["templates"][:8]:
                print(f"  {t['total']:>5}  [{','.join(t['reasons'])}]  {t['template'][:110]}")

    if a.explain and incidents:
        print("\n" + provider_banner(), file=sys.stderr)
        inc = incidents[0]
        payload = json.dumps(inc, indent=1) + "\n\nSamples:\n" + "\n".join(
            s for t in inc["templates"][:5] for s in samples[t["template"]][:2])
        print("\n--- LLM hypothesis ---\n" + complete(SYSTEM, payload, mock=_mock, max_tokens=800))


if __name__ == "__main__":
    main()
