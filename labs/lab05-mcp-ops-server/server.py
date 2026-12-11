#!/usr/bin/env python3
"""
Lab 05 - An MCP server that gives ANY AI assistant (Claude Code, Claude Desktop, Cursor, VS Code Copilot,
Gemini CLI, ...) safe, read-only access to your ops knowledge: service catalog, deploy history, runbooks, k8s.

Build it once, use it from every AI tool your team has. That's the point of the Model Context Protocol.

Run (stdio):          python server.py
Inspect interactively: npx @modelcontextprotocol/inspector python server.py
Smoke test:           python test_client.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABS = HERE.parent
sys.path.insert(0, str(LABS / "lab04-k8s-troubleshooting-agent"))
sys.path.insert(0, str(LABS / "lab03-incident-triage"))

try:  # MCP Python SDK v2
    from mcp.server.mcpserver import MCPServer as Server
except ImportError:  # v1.x
    from mcp.server.fastmcp import FastMCP as Server  # type: ignore
from mcp.types import ToolAnnotations

from agent import Refused, guard, run_fixture, run_live  # lab04 guard, reused  # noqa: E402
from triage import rank_runbooks  # lab03 retrieval, reused  # noqa: E402

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
SERVICES = json.loads((HERE / "data" / "services.json").read_text())
DEPLOYS = json.loads((LABS / "lab03-incident-triage" / "fixtures" / "deploys.json").read_text())
RUNBOOKS = LABS / "lab03-incident-triage" / "fixtures" / "runbooks"
LIVE_K8S = False  # flip to True (and use a read-only kubeconfig!) to hit a real cluster

mcp = Server(
    name="ops-toolkit",
    instructions=(
        "Read-only access to Acme's service catalog, deploy history, runbooks and Kubernetes state. "
        "Start incident investigations with get_service, then recent_deploys, then search_runbooks. "
        "You cannot change anything; propose changes for a human to apply."
    ),
)


@mcp.tool(annotations=READ_ONLY)
def get_service(name: str) -> dict:
    """Service catalog entry: owner team, on-call channel, tier, SLOs, dependencies, repo and dashboard."""
    svc = SERVICES.get(name)
    if not svc:
        return {"error": f"unknown service {name!r}", "known": sorted(SERVICES)}
    return {"name": name, **svc}


@mcp.tool(annotations=READ_ONLY)
def recent_deploys(service: str | None = None, hours: int = 72, now: str | None = None) -> list[dict]:
    """Deploys/config changes in the last `hours` (optionally one service). Most incidents are changes: check this early.
    `now` (ISO-8601) lets you anchor the window to an incident start time."""
    t_now = datetime.fromisoformat(now.replace("Z", "+00:00")) if now else datetime.now(timezone.utc)
    cutoff = t_now - timedelta(hours=min(hours, 24 * 30))
    out = []
    for d in DEPLOYS:
        at = datetime.fromisoformat(d["at"].replace("Z", "+00:00"))
        if cutoff <= at <= t_now and (service is None or d["service"] == service):
            out.append(d)
    return sorted(out, key=lambda d: d["at"], reverse=True)


@mcp.tool(annotations=READ_ONLY)
def search_runbooks(query: str, k: int = 2) -> list[dict]:
    """Find the most relevant runbooks for symptoms or error messages. Returns name, score and full text."""
    return [{"runbook": n, "score": s, "text": t} for n, s, t in rank_runbooks(query, RUNBOOKS, k=min(k, 5))]


@mcp.tool(annotations=READ_ONLY)
def kubectl_readonly(args: list[str], namespace: str = "shop") -> str:
    """Run a READ-ONLY kubectl command, e.g. ["get","pods"] or ["logs","<pod>","--previous"].
    Allowed verbs: get, describe, logs, top, events, explain. Secrets and other namespaces' flags are refused."""
    if namespace not in {"shop", "default"}:
        return f"REFUSED: namespace {namespace!r} not in allowlist"
    try:
        guard(args)
    except Refused as e:
        return f"REFUSED: {e}"
    return (run_live if LIVE_K8S else run_fixture)(args, namespace)


@mcp.resource("ops://services")
def services_index() -> str:
    """All services with owner and tier, as JSON."""
    return json.dumps({k: {"owner": v["owner"], "tier": v["tier"]} for k, v in SERVICES.items()}, indent=2)


@mcp.prompt()
def investigate(service: str, symptom: str) -> str:
    """Kick off a structured investigation for a service and symptom."""
    return (f"Investigate '{symptom}' on service '{service}'.\n"
            "1) get_service to learn SLOs and dependencies\n"
            "2) recent_deploys for the service AND its dependencies\n"
            "3) kubectl_readonly: get pods, then describe/logs --previous on unhealthy ones\n"
            "4) search_runbooks with the exact error strings you found\n"
            "Finish with: root cause, evidence (quoted), safest mitigation, what NOT to do.")


if __name__ == "__main__":
    mcp.run()  # stdio transport; use mcp.run("streamable-http") to serve over HTTP behind auth
