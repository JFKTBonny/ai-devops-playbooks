#!/usr/bin/env python3
"""
Lab 01 - AI reviewer for infrastructure pull requests (Terraform, Kubernetes, Dockerfiles, CI YAML).

Pattern: cheap deterministic pre-filter -> focused LLM review per file -> structured findings -> markdown comment.

Usage:
  git diff origin/main...HEAD | python review.py -            # review a real diff
  python review.py samples/infra_change.diff                  # review the sample (mock mode works offline)
  python review.py samples/infra_change.diff --format json    # machine-readable, for gating
  python review.py samples/infra_change.diff --fail-on high   # non-zero exit if a HIGH finding exists
  python review.py pr.diff --json-out review.json > review.md  # markdown + JSON from a single LLM pass
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from common.llm import LLMError, complete_json, provider_banner  # noqa: E402

REVIEWABLE = re.compile(r"(\.tf|\.tfvars|\.ya?ml|Dockerfile[^/]*|\.hcl|\.json|\.sh|Jenkinsfile)$")
MAX_CHARS_PER_FILE = 12_000  # keep prompts small; big files -> split or skip
SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}

SYSTEM = """You are a senior platform/SRE engineer reviewing an infrastructure pull request.
Focus ONLY on issues that matter in production:
- security (public exposure, wildcard IAM, secrets in code, privileged containers, missing TLS)
- reliability (no resource limits, no probes, single replica, destroy/replace of stateful resources)
- cost (oversized instances, missing autoscaling bounds, unbounded log retention)
- operability (missing tags/labels, no rollback path, latest tags, unpinned versions)
Rules:
- Only report issues visible in the ADDED lines (+). Do not invent context you cannot see.
- Every finding must quote the offending line in "evidence".
- If nothing is wrong, return an empty findings list. Do not pad.
Return JSON: {"findings":[{"file":str,"severity":"critical|high|medium|low|info","category":"security|reliability|cost|operability",
"title":str,"evidence":str,"fix":str}], "summary": str}"""


# ------------------------------------------------------------------ diff parsing
def split_diff(diff: str) -> dict[str, str]:
    files, current, buf = {}, None, []
    for line in diff.splitlines():
        if line.startswith("diff --git"):
            if current:
                files[current] = "\n".join(buf)
            m = re.search(r" b/(.+)$", line)
            current, buf = (m.group(1) if m else None), [line]
        elif current:
            buf.append(line)
    if current:
        files[current] = "\n".join(buf)
    return files


# ------------------------------------------------------------------ deterministic pre-checks
# Rules are cheaper, faster and never hallucinate. Use the LLM for what rules can't express.
STATIC_RULES = [
    (r'cidr_blocks\s*=\s*\[\s*"0\.0\.0\.0/0"', "high", "security", "Ingress open to the internet (0.0.0.0/0)",
     "Restrict to VPN/bastion CIDRs or use SSM Session Manager instead of SSH"),
    (r'"Action"\s*:\s*\[?\s*"\*"|actions\s*=\s*\[\s*"\*"', "critical", "security", "Wildcard IAM action",
     "List the exact actions; generate them with IAM Access Analyzer policy generation"),
    (r"privileged:\s*true", "high", "security", "Privileged container",
     "Remove privileged; add only the specific capabilities needed and runAsNonRoot: true"),
    (r"image:\s*\S+:latest\b", "medium", "operability", "Container image uses :latest tag",
     "Pin an immutable tag or digest (image@sha256:...)"),
    (r"^FROM\s+\S+:latest", "medium", "operability", "Base image uses :latest tag",
     "Pin the base image version or digest; let Renovate/Dependabot bump it"),
    (r"skip_final_snapshot\s*=\s*true", "high", "reliability", "DB deletion without final snapshot",
     "Set skip_final_snapshot = false and a final_snapshot_identifier"),
    (r"deletion_protection\s*=\s*false", "medium", "reliability", "Deletion protection disabled",
     "Enable deletion_protection on stateful resources in prod"),
    (r"publicly_accessible\s*=\s*true", "critical", "security", "Database publicly accessible",
     "Set publicly_accessible = false; reach it via private subnets/VPN"),
]


def static_findings(path: str, patch: str) -> list[dict]:
    out = []
    for line in patch.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for rx, sev, cat, title, fix in STATIC_RULES:
            if re.search(rx, line[1:].strip()):
                out.append({"file": path, "severity": sev, "category": cat, "title": title,
                            "evidence": line[1:].strip(), "fix": fix, "source": "rule"})
    return out


# ------------------------------------------------------------------ mock reviewer (offline)
def _mock(system: str, user: str) -> str:
    findings = []
    if "resources:" not in user and "kind: Deployment" in user:
        findings.append({"file": "k8s/deployment.yaml", "severity": "medium", "category": "reliability",
                         "title": "No CPU/memory requests or limits",
                         "evidence": "containers: - name: api", "fix": "Add resources.requests/limits sized from p95 usage"})
    if "readinessProbe" not in user and "kind: Deployment" in user:
        findings.append({"file": "k8s/deployment.yaml", "severity": "medium", "category": "reliability",
                         "title": "No readiness/liveness probes",
                         "evidence": "containers: - name: api", "fix": "Add readinessProbe on /healthz"})
    if "instance_type" in user and "x1e" in user:
        findings.append({"file": "terraform/main.tf", "severity": "medium", "category": "cost",
                         "title": "Very large instance type for a stateless service",
                         "evidence": 'instance_type = "x1e.8xlarge"', "fix": "Right-size; start with m7g.large and autoscale"})
    return json.dumps({"findings": findings, "summary": f"[mock] {len(findings)} AI findings"})


def review(diff: str) -> dict:
    all_findings, summaries = [], []
    for path, patch in split_diff(diff).items():
        if not REVIEWABLE.search(path):
            continue
        all_findings += static_findings(path, patch)
        if len(patch) > MAX_CHARS_PER_FILE:
            summaries.append(f"{path}: skipped AI review (too large, {len(patch)} chars)")
            continue
        try:
            result = complete_json(SYSTEM, f"File: {path}\n\n{patch}", mock=_mock)
        except (LLMError, ValueError) as e:  # one bad file must not kill the whole review
            summaries.append(f"{path}: AI review failed ({e})")
            continue
        for f in result.get("findings", []):
            clean = normalize_ai_finding(f, path)
            if clean:
                all_findings.append(clean)
        if result.get("summary"):
            summaries.append(f"{path}: {result['summary']}")
    all_findings.sort(key=lambda f: -SEVERITY_ORDER.get(f.get("severity", "info"), 0))
    return {"findings": dedupe(all_findings), "summaries": summaries}


def normalize_ai_finding(f: object, path: str) -> dict | None:
    """Never trust model output shape: coerce known fields, drop findings we cannot render or gate on."""
    if not isinstance(f, dict) or not f.get("title"):
        return None
    sev = str(f.get("severity", "info")).strip().lower()
    return {"file": str(f.get("file") or path), "severity": sev if sev in SEVERITY_ORDER else "info",
            "category": str(f.get("category", "")), "title": str(f["title"]),
            "evidence": str(f.get("evidence", "")), "fix": str(f.get("fix", "")), "source": "ai"}


def dedupe(findings: list[dict]) -> list[dict]:
    seen, out = set(), []
    for f in findings:
        key = (f["file"], f["title"].lower()[:40])
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def to_markdown(result: dict) -> str:
    icons = {"critical": "🛑", "high": "🔴", "medium": "🟠", "low": "🟡", "info": "🔵"}
    lines = ["## 🤖 AI infrastructure review", ""]
    if not result["findings"]:
        lines.append("No issues found. (AI review is advisory; a human approval is still required.)")
    else:
        lines += ["| Sev | File | Issue | Source |", "|---|---|---|---|"]
        for f in result["findings"]:
            lines.append(f"| {icons.get(f['severity'], '')} {f['severity']} | `{f['file']}` | {f['title']} | {f['source']} |")
        lines.append("")
        for f in result["findings"]:
            lines += [f"<details><summary><b>{f['title']}</b> — {f['file']}</summary>", "",
                      f"Evidence: `{f['evidence']}`", "", f"Fix: {f['fix']}", "</details>"]
    lines += ["", "_Rule findings are deterministic. AI findings may be wrong: verify before acting._"]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("diff", help="path to diff file or - for stdin")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--fail-on", choices=list(SEVERITY_ORDER), default=None)
    ap.add_argument("--json-out", help="also write the JSON result here (one LLM pass for both comment and gate)")
    a = ap.parse_args()
    print(provider_banner(), file=sys.stderr)
    diff = sys.stdin.read() if a.diff == "-" else Path(a.diff).read_text()
    result = review(diff)
    print(json.dumps(result, indent=2) if a.format == "json" else to_markdown(result))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(result, indent=2))
    if a.fail_on:
        worst = max((SEVERITY_ORDER[f["severity"]] for f in result["findings"]), default=-1)
        if worst >= SEVERITY_ORDER[a.fail_on]:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
