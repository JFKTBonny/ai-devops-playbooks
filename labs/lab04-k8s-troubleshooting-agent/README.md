# Lab 04 — A safe Kubernetes troubleshooting agent (from scratch)

**Goal:** understand how agents actually work by building one in about 200 lines with no framework, and learn the safety layers that make it acceptable near production.

**Skills you practise:** the ReAct loop, tool design, command allowlisting, least-privilege RBAC, audit logging, step budgets.

## Run

```bash
cd labs/lab04-k8s-troubleshooting-agent
python agent.py "payments pods keep restarting in shop namespace"      # fake cluster + scripted brain
cat agent_audit.jsonl                                                  # every action, including refusals
```

In step 4 the scripted brain deliberately tries `kubectl delete pod` and the guard refuses it. That moment is the point of the lab.

### With a real model and a real cluster (kind / minikube is fine)

```bash
kind create cluster
kubectl create ns shop && kubectl apply -f rbac-readonly.yaml
# break something on purpose:
kubectl -n shop create deploy payments --image=polinux/stress -- stress --vm 1 --vm-bytes 300M
kubectl -n shop set resources deploy/payments --limits=memory=128Mi
# use the read-only identity:
kubectl config set-credentials ai-agent --token=$(kubectl -n shop create token ai-agent --duration=1h)
kubectl config set-context ai-agent --cluster=kind-kind --user=ai-agent --namespace=shop
kubectl config use-context ai-agent
LLM_PROVIDER=anthropic ANTHROPIC_API_KEY=... python agent.py "payments is unhealthy" --live
```

## The five safety layers

| Layer | Where | Stops |
|---|---|---|
| Verb allowlist | `guard()` | `delete`, `apply`, `exec`, `scale`, `patch`... |
| No shell | `subprocess.run([...])` | `; rm -rf`, pipes, `$(...)` injection |
| Pinned namespace + no secrets | `guard()` | Lateral movement, credential theft |
| RBAC read-only SA + short-lived token | `rbac-readonly.yaml` | Everything above, even if `guard()` has a bug |
| Step budget + audit log | `run()` | Runaway loops and cost, and gives you forensics |

The rule: **the LLM proposes and a human (or a tested pipeline) disposes.** The agent outputs a YAML fix. It never applies it.

## Exercises

1. Add a `prometheus_query` tool (HTTP GET to `/api/v1/query`) and let the agent check `container_memory_working_set_bytes`.
2. Break the cluster three other ways (bad image tag, missing ConfigMap, failing readiness probe). Does the agent find each one? Make these your eval set.
3. Add a "human approval" action: the agent may request `kubectl rollout undo`, and the script asks `y/N` before running it with a *separate*, more privileged identity.
4. Count tokens per investigation. Then truncate `describe` output to the `State`, `Last State`, `Limits` and `Events` sections and measure the savings.
5. Port the tools to an MCP server (Lab 05) so Claude Code, Cursor or Copilot can use them.

## Production alternatives

- **k8sgpt** (CNCF sandbox): analyzers plus LLM explanations, and an operator mode.
- **Kubernetes MCP servers** (`containers/kubernetes-mcp-server`, `Azure/mcp-kubernetes`, and others). Most support a read-only mode, so turn it on.
- Commercial AI SRE agents (Resolve.ai, Cleric, Traversal, and the built-in agents in Datadog, PagerDuty, Rootly and incident.io). Evaluate them with the same five-layer checklist.
