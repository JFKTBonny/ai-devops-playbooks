# Lab 05 — Build an MCP server for your ops toolkit

**Goal:** expose your service catalog, deploy history, runbooks and read-only Kubernetes access through the **Model Context Protocol**, so every AI assistant your team uses (Claude Code, Claude Desktop, Cursor, VS Code Copilot, Gemini CLI...) can use them with no per-tool integration.

**Skills you practise:** MCP tools, resources and prompts, tool descriptions as prompt engineering, read-only annotations, reusing guards across agents.

## Run

```bash
pip install "mcp>=1.10"          # works with SDK v1 (FastMCP) and v2 (MCPServer)
cd labs/lab05-mcp-ops-server
python test_client.py            # starts server over stdio, calls every tool, checks delete is refused
npx @modelcontextprotocol/inspector python server.py   # optional web UI to poke at it
```

## Connect it to your AI tools

**Claude Code**

```bash
claude mcp add ops-toolkit -- python /abs/path/labs/lab05-mcp-ops-server/server.py
claude   # then ask: "checkout is throwing 503s since 11:31 UTC, investigate"
```

**VS Code (Copilot agent mode)**: `.vscode/mcp.json`

```json
{ "servers": { "ops-toolkit": { "type": "stdio", "command": "python",
  "args": ["${workspaceFolder}/labs/lab05-mcp-ops-server/server.py"] } } }
```

**Cursor**: `~/.cursor/mcp.json`, and **Claude Desktop**: `claude_desktop_config.json`

```json
{ "mcpServers": { "ops-toolkit": { "command": "python",
  "args": ["/abs/path/labs/lab05-mcp-ops-server/server.py"] } } }
```

## What's in the server

| Kind | Name | Purpose |
|---|---|---|
| tool | `get_service` | Owner, on-call channel, SLOs, dependencies |
| tool | `recent_deploys` | Change correlation (reuses Lab 03 data) |
| tool | `search_runbooks` | Retrieval (reuses Lab 03 ranking) |
| tool | `kubectl_readonly` | Guarded kubectl (reuses Lab 04 `guard()`) |
| resource | `ops://services` | Catalog index the client can attach as context |
| prompt | `investigate` | A reusable investigation playbook (shows up as a slash command in many clients) |

## Design tips that matter

- **The docstring is the prompt.** The model chooses tools from their descriptions. Say *when* to use a tool ("check this early"), not just what it does.
- **Few, coarse tools beat many thin ones.** 5 well-described tools work better than 50 API wrappers. Large public servers often expose 100+ tools, so enable only the toolsets you need.
- **Annotate read-only tools** (`readOnlyHint=True`) so clients can auto-approve them and prompt the user for anything else.
- **Return compact, structured data.** Truncate logs and drop noise. Every byte costs tokens and attention.
- **Remote servers:** `mcp.run("streamable-http")` behind OAuth, scoped per team. Never ship a shared admin kubeconfig inside an MCP server.
- **Supply-chain risk:** third-party MCP servers run code on your machine with your credentials. Pin versions, review the source, and prefer official vendor servers.

## Exercises

1. Add `query_prometheus(promql)` with a 5-minute max range and a result-size cap.
2. Add `get_oncall(service)` backed by the PagerDuty or Opsgenie API.
3. Add a **write** tool `create_incident_ticket` with `destructiveHint=False, readOnlyHint=False`, and watch your client ask for approval.
4. Serve it over HTTP, put it behind your SSO proxy, and register it once for the whole team.
