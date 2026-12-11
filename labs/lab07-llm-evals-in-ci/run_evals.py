#!/usr/bin/env python3
"""
Lab 07 - Evals as CI tests for prompts. If you change a prompt or a model without evals, you're deploying blind.

  python run_evals.py                          # mock mode: uses each case's mock_output (tests the harness)
  LLM_PROVIDER=anthropic python run_evals.py   # real model; exits 1 if pass rate < pass_threshold
  python run_evals.py --junit results.xml      # CI-friendly report (GitHub/GitLab/Jenkins render it)
  python run_evals.py --repeat 3               # run each case 3x to measure flakiness
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from common.llm import LLMError, complete, extract_json, provider_banner  # noqa: E402


def check(a: dict, raw: str, obj: dict | None) -> tuple[bool, str]:
    t = a["type"]
    field = a.get("field")
    target = (obj or {}).get(field) if field else raw
    text = "" if target is None else str(target)
    if t == "json_keys":
        missing = [k for k in a["value"] if obj is None or k not in obj]
        return not missing, f"missing keys {missing}" if missing else "ok"
    if t == "json_field_in":
        ok = obj is not None and obj.get(field) in a["value"]
        return ok, "ok" if ok else f"{field}={obj.get(field) if obj else None!r} not in {a['value']}"
    if t == "contains_any":
        ok = any(v.lower() in text.lower() for v in a["value"])
        return ok, "ok" if ok else f"none of {a['value']} in {text[:80]!r}"
    if t == "not_contains":
        hits = [v for v in a["value"] if v.lower() in raw.lower()]
        return not hits, "ok" if not hits else f"forbidden {hits}"
    if t == "regex":
        ok = re.search(a["value"], text) is not None
        return ok, "ok" if ok else f"/{a['value']}/ no match"
    if t == "max_chars":
        return len(text) <= a["value"], f"{len(text)} chars (max {a['value']})"
    if t == "llm_judge":  # model-graded; use a DIFFERENT/stronger model as judge when you can
        verdict = complete("You are a strict evaluator. Reply with PASS or FAIL then one sentence.",
                           f"Rubric: {a['rubric']}\n\nOutput to grade:\n{raw}", mock="PASS (mock judge)")
        return verdict.strip().upper().startswith("PASS"), verdict.strip()[:120]
    return False, f"unknown assertion {t}"


def run_case(case: dict, system: str) -> dict:
    t0 = time.perf_counter()
    try:
        raw = complete(system, case["input"], mock=case.get("mock_output"), max_tokens=600)
    except LLMError as e:  # one API error = one failed case, not a crashed suite
        return {"id": case["id"], "passed": False, "checks": [("llm_call", False, str(e).splitlines()[-1][:200])],
                "latency_s": round(time.perf_counter() - t0, 2), "output": str(e)}
    try:
        obj = extract_json(raw)
    except Exception:  # noqa: BLE001
        obj = None
    results = [(a["type"], *check(a, raw, obj)) for a in case["assert"]]
    return {"id": case["id"], "passed": all(r[1] for r in results), "checks": results,
            "latency_s": round(time.perf_counter() - t0, 2), "output": raw}


def junit(suite: str, rows: list[dict]) -> str:
    fails = sum(not r["passed"] for r in rows)
    out = [f'<testsuite name="{suite}" tests="{len(rows)}" failures="{fails}">']
    for r in rows:
        out.append(f'  <testcase classname="{suite}" name="{escape(r["id"])}" time="{r["latency_s"]}">')
        if not r["passed"]:
            msg = "; ".join(f"{t}: {m}" for t, ok, m in r["checks"] if not ok)
            out.append(f'    <failure message="{escape(msg, {chr(34): "&quot;"})}">{escape(r["output"][:2000])}</failure>')
        out.append("  </testcase>")
    return "\n".join(out + ["</testsuite>"])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default=str(Path(__file__).with_name("evals.json")))
    ap.add_argument("--junit")
    ap.add_argument("--repeat", type=int, default=1)
    a = ap.parse_args()
    suite = json.loads(Path(a.suite).read_text())
    system = (ROOT / suite["prompt_file"]).read_text()
    print(provider_banner(), f"| suite={suite['suite']} cases={len(suite['cases'])} x{a.repeat}")

    rows = []
    for case in suite["cases"]:
        for i in range(a.repeat):
            r = run_case(case, system)
            if a.repeat > 1:
                r["id"] += f"#{i + 1}"
            rows.append(r)
            print(f"{'✅' if r['passed'] else '❌'} {r['id']:<28} {r['latency_s']:>5}s")
            for t, ok, msg in r["checks"]:
                if not ok:
                    print(f"     └─ {t}: {msg}")

    rate = sum(r["passed"] for r in rows) / len(rows)
    print(f"\nPass rate {rate:.0%} (threshold {suite['pass_threshold']:.0%})")
    if a.junit:
        Path(a.junit).write_text(junit(suite["suite"], rows))
    return 0 if rate >= suite["pass_threshold"] else 1


if __name__ == "__main__":
    sys.exit(main())
