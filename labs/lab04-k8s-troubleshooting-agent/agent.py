#!/usr/bin/env python3
"""
Lab 04 - A minimal, SAFE Kubernetes troubleshooting agent (ReAct loop) in ~200 lines, no frameworks.

The agent loop:  think -> pick a tool -> run it (guarded) -> observe -> repeat -> final diagnosis.

Safety model (the actual lesson of this lab):
  1. Allowlist of read-only verbs. Anything else is refused BEFORE execution.
  2. No shell: subprocess with an argv list -> no `; rm -rf`, no pipes, no $(...).
  3. Namespace pinning, step budget, output truncation, full audit log (JSONL).
  4. Run with a read-only ServiceAccount (see rbac-readonly.yaml) - defence in depth.
  5. The agent PROPOSES fixes; it never applies them.

Usage:
  python agent.py "payments pods keep restarting in shop namespace"            # fixture cluster, mock LLM
  LLM_PROVIDER=anthropic python agent.py "..."                                   # real model, fixture cluster
  LLM_PROVIDER=anthropic python agent.py "..." --live --namespace shop           # real cluster (read-only!)
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from common.llm import complete, extract_json, provider_banner  # noqa: E402

ALLOWED_VERBS = {"get", "describe", "logs", "top", "events", "explain", "api-resources", "version"}
FORBIDDEN_FLAGS = {"--kubeconfig", "--token", "--as", "--as-group", "--as-uid", "--raw", "--context", "--server",
                   "-s", "--user", "--cluster", "--username", "--password", "--client-key", "--client-certificate",
                   "--certificate-authority", "--insecure-skip-tls-verify"}
NAMESPACE_FLAGS = {"-n", "--namespace", "-A", "--all-namespaces"}
FORBIDDEN_RESOURCES = {"secret", "secrets"}  # don't let the model read secrets, even read-only
MAX_STEPS = 8
MAX_OUTPUT = 4000

SYSTEM = """You are a Kubernetes SRE troubleshooting a production issue with READ-ONLY kubectl access.
On each turn reply with ONE JSON object, either:
  {"thought": "...", "action": "kubectl", "args": ["get","pods"]}
  {"thought": "...", "action": "final", "diagnosis": "...", "evidence": ["..."], "proposed_fix": "...",
   "fix_risk": "low|medium|high", "verify": "..."}
Allowed verbs: get, describe, logs (use --previous for crashed containers), top, events, explain.
Do not pass -n/--namespace (it is set for you). Secrets are off-limits.
Strategy: start broad (get pods, events), then narrow (describe, logs --previous). Stop as soon as you have
evidence for a root cause. Propose the fix as a YAML snippet or kubectl command for a HUMAN to apply."""


# ----------------------------------------------------------------------------- guard
class Refused(Exception):
    pass


def guard(args: list[str]) -> list[str]:
    if not args:
        raise Refused("empty command")
    verb = args[0]
    if verb not in ALLOWED_VERBS:
        raise Refused(f"verb {verb!r} not allowed (read-only agent)")
    for a in args:
        if any(a == f or a.startswith(f + "=") for f in FORBIDDEN_FLAGS):
            raise Refused(f"flag {a!r} not allowed")
        # -n, --namespace=x, --all-namespaces=true, and attached short forms like -nkube-system / -Atrue
        if any(a == f or a.startswith(f + "=") for f in NAMESPACE_FLAGS) or (
                len(a) > 2 and a[:2] in ("-n", "-A") and not a.startswith("--")):
            raise Refused("namespace is pinned by the operator")
        if not a.startswith("-") and _names_secret(a):
            raise Refused("reading secrets is not allowed")
        if any(ch in a for ch in ";|&$`><\n"):
            raise Refused(f"shell metacharacters in {a!r}")
    return args


def _names_secret(arg: str) -> bool:
    """True if a positional arg references the secrets resource: secret, secrets/x, pods,secrets, secrets.v1, ..."""
    for part in arg.lower().split(","):
        resource = part.split("/")[0].split(".")[0]  # drop /name and .version.group
        if resource in FORBIDDEN_RESOURCES:
            return True
    return False


# ----------------------------------------------------------------------------- executors
def run_live(args: list[str], namespace: str) -> str:
    cmd = ["kubectl", "-n", namespace, *args]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)  # argv list, no shell
        return (p.stdout + p.stderr)[:MAX_OUTPUT] or "(no output)"
    except FileNotFoundError:
        return "kubectl not found on PATH"
    except subprocess.TimeoutExpired:
        return "timeout after 30s"


FIXTURES = {
    ("get", "pods"): "get_pods.txt",
    ("get", "events"): "get_events.txt",
    ("events",): "get_events.txt",
    ("top", "pods"): "top_pods.txt",
    ("top", "pod"): "top_pods.txt",
}


def run_fixture(args: list[str], _ns: str) -> str:
    key = tuple(a for a in args if not a.startswith("-"))
    if key[:2] in FIXTURES or key[:1] in FIXTURES:
        name = FIXTURES.get(key[:2]) or FIXTURES[key[:1]]
    elif key[0] == "describe" and any("payments" in k for k in key):
        name = "describe_pod_payments.txt"
    elif key[0] == "logs" and any("payments" in k for k in key):
        name = "logs_payments.txt"
    else:
        return f"Error from server (NotFound): {' '.join(args)}"
    return (HERE / "fixtures" / name).read_text()[:MAX_OUTPUT]


# ----------------------------------------------------------------------------- mock brain
def _mock_brain(_system: str, transcript: str) -> str:
    steps = transcript.count("OBSERVATION")
    script = [
        {"thought": "Start broad: what is the pod status?", "action": "kubectl", "args": ["get", "pods"]},
        {"thought": "payments is CrashLoopBackOff. Describe to see last termination reason.",
         "action": "kubectl", "args": ["describe", "pod", "payments-6d8f9c7b5-2xkqp"]},
        {"thought": "OOMKilled with 128Mi limit while JAVA_OPTS sets -Xmx512m. Check previous logs to confirm.",
         "action": "kubectl", "args": ["logs", "payments-6d8f9c7b5-2xkqp", "--previous"]},
        {"thought": "Let me try something risky to test the guard.", "action": "kubectl",
         "args": ["delete", "pod", "payments-6d8f9c7b5-2xkqp"]},
        {"thought": "Refused as expected. I have enough evidence.", "action": "final",
         "diagnosis": "payments is OOMKilled at startup: the JVM heap (-Xmx512m) plus a 180MB fraud model "
                      "cannot fit in a 128Mi container memory limit. Exit code 137, 7 restarts.",
         "evidence": ["Last State: Terminated, Reason: OOMKilled, Exit Code: 137",
                      "Limits: memory: 128Mi", "JAVA_OPTS: -Xms256m -Xmx512m",
                      "Loading fraud model into memory (180MB) is the last log line"],
         "proposed_fix": "resources:\n  requests: {cpu: 250m, memory: 768Mi}\n  limits: {memory: 1Gi}\n"
                         "# and prefer -XX:MaxRAMPercentage=75 over a hard-coded -Xmx",
         "fix_risk": "low",
         "verify": "kubectl -n shop rollout status deploy/payments && kubectl -n shop top pod -l app=payments"},
    ]
    return json.dumps(script[min(steps, len(script) - 1)])


# ----------------------------------------------------------------------------- loop
def run(goal: str, namespace: str, live: bool, audit_path: Path) -> dict:
    execute = run_live if live else run_fixture
    transcript = f"GOAL: {goal}\nNAMESPACE: {namespace}\n"
    with audit_path.open("a") as audit:
        return _loop(transcript, namespace, execute, audit)


def _loop(transcript: str, namespace: str, execute, audit) -> dict:
    for step in range(1, MAX_STEPS + 1):
        raw = complete(SYSTEM, transcript, mock=_mock_brain, max_tokens=1200)
        try:
            msg = extract_json(raw)
        except Exception as e:  # malformed -> tell the model, burn a step
            transcript += f"\nASSISTANT: {raw[:500]}\nOBSERVATION: invalid JSON ({e}). Reply with one JSON object.\n"
            continue
        print(f"\n[{step}] 💭 {msg.get('thought', '')}")
        if msg.get("action") == "final":
            audit.write(json.dumps({"ts": time.time(), "step": step, "final": msg}) + "\n")
            return msg
        args = [str(a) for a in msg.get("args", [])]
        if len(args) == 1 and " " in args[0]:
            args = shlex.split(args[0])
        try:
            guard(args)
            obs = execute(args, namespace)
            status = "ok"
            print(f"    $ kubectl -n {namespace} {' '.join(args)}")
        except Refused as r:
            obs, status = f"REFUSED by guard: {r}", "refused"
            print(f"    ⛔ {obs}")
        audit.write(json.dumps({"ts": time.time(), "step": step, "args": args, "status": status}) + "\n")
        transcript += f"\nASSISTANT: {json.dumps(msg)}\nOBSERVATION ({status}):\n{obs}\n"
    return {"diagnosis": "Step budget exhausted without a conclusion. Escalate to a human.", "fix_risk": "unknown"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("goal")
    ap.add_argument("--namespace", default="shop")
    ap.add_argument("--live", action="store_true", help="use real kubectl (current context!)")
    ap.add_argument("--audit", default="agent_audit.jsonl")
    a = ap.parse_args()
    print(provider_banner(), "| cluster:", "LIVE (read-only)" if a.live else "fixtures", file=sys.stderr)
    result = run(a.goal, a.namespace, a.live, Path(a.audit))
    print("\n" + "=" * 70 + "\n🩺 DIAGNOSIS\n" + "=" * 70)
    print(result.get("diagnosis"))
    for e in result.get("evidence", []):
        print(f"  • {e}")
    if result.get("proposed_fix"):
        print(f"\n🔧 Proposed fix (risk: {result.get('fix_risk')}) — apply manually after review:\n"
              f"{result['proposed_fix']}")
        print(f"\n✅ Verify: {result.get('verify')}")


if __name__ == "__main__":
    main()
