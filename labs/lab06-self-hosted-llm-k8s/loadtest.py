#!/usr/bin/env python3
"""
Measure what matters for LLM serving: time-to-first-token (TTFT), total latency, tokens/sec, errors,
at increasing concurrency. Works against any OpenAI-compatible endpoint (vLLM, Ollama, LiteLLM, OpenAI).

  python loadtest.py --base-url http://localhost:8000/v1 --model ops-llm --concurrency 1,4,16 --requests 32
  python loadtest.py --dry-run     # offline: simulated server, to see the report format
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

PROMPT = ("Summarise this alert for an on-call engineer in 3 bullet points: "
          "HighErrorRate checkout 5xx 12%, burn rate 24x, deploy v2.41.0 7 minutes ago raised DB pool 8->32.")


def one_request(base: str, model: str, key: str, max_tokens: int) -> dict:
    body = json.dumps({"model": model, "stream": True, "max_tokens": max_tokens, "temperature": 0,
                       "messages": [{"role": "user", "content": PROMPT}]}).encode()
    req = urllib.request.Request(f"{base}/chat/completions", data=body,
                                 headers={"content-type": "application/json", "authorization": f"Bearer {key}"})
    t0, ttft, chunks = time.perf_counter(), None, 0
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            for line in r:
                if not line.startswith(b"data:") or line.strip() == b"data: [DONE]":
                    continue
                delta = json.loads(line[5:])["choices"][0].get("delta", {}).get("content")
                if delta:
                    ttft = ttft or time.perf_counter() - t0
                    chunks += 1
        total = time.perf_counter() - t0
        return {"ok": True, "ttft": ttft or total, "total": total, "tokens": chunks}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)[:100], "total": time.perf_counter() - t0}


def fake_request(_b, _m, _k, max_tokens, concurrency=1) -> dict:
    queue = 0.05 * concurrency * random.uniform(0.8, 1.2)
    ttft = 0.15 + queue
    toks = random.randint(max_tokens // 2, max_tokens)
    total = ttft + toks / (60 / (1 + concurrency / 8))
    time.sleep(total * SIM_SPEEDUP)  # simulated time runs 50x faster than real time
    return {"ok": random.random() > 0.01 * concurrency / 4, "ttft": ttft, "total": total, "tokens": toks}


SIM_SPEEDUP = 0.02


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p))] if xs else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--model", default="ops-llm")
    ap.add_argument("--api-key", default="local")
    ap.add_argument("--concurrency", default="1,4,16")
    ap.add_argument("--requests", type=int, default=32)
    ap.add_argument("--max-tokens", type=int, default=200)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    print(f"{'conc':>4} {'ok%':>5} {'TTFT p50':>9} {'TTFT p95':>9} {'lat p95':>8} {'tok/s/req':>9} {'agg tok/s':>9}")
    for c in [int(x) for x in a.concurrency.split(",")]:
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=c) as ex:
            if a.dry_run:
                futs = [ex.submit(fake_request, a.base_url, a.model, a.api_key, a.max_tokens, c) for _ in range(a.requests)]
            else:
                futs = [ex.submit(one_request, a.base_url, a.model, a.api_key, a.max_tokens) for _ in range(a.requests)]
            res = [f.result() for f in futs]
        wall = time.perf_counter() - t0
        if a.dry_run:
            wall /= SIM_SPEEDUP
        ok = [r for r in res if r["ok"]]
        if not ok:
            print(f"{c:>4} all failed: {res[0].get('error')}")
            continue
        tps = [r["tokens"] / max(r["total"] - r["ttft"], 1e-6) for r in ok]
        print(f"{c:>4} {100 * len(ok) / len(res):>5.0f} {statistics.median(r['ttft'] for r in ok):>8.2f}s "
              f"{pct([r['ttft'] for r in ok], .95):>8.2f}s {pct([r['total'] for r in ok], .95):>7.2f}s "
              f"{statistics.median(tps):>9.1f} {sum(r['tokens'] for r in ok) / wall:>9.1f}")
    print("\nRead it like this: per-request tok/s falls and TTFT rises as concurrency grows, while aggregate tok/s"
          "\nclimbs until the GPU saturates. Set your autoscaling threshold just before TTFT p95 breaks your SLO.")


if __name__ == "__main__":
    main()
