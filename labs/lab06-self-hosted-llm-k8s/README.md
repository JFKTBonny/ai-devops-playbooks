# Lab 06 — Run your own LLM on Kubernetes (LLMOps basics)

**Goal:** serve an open-weight model inside your cluster, point every lab at it, and operate it like any other production service: probes, autoscaling, SLO alerts and load testing.

**Why self-host?** Data residency (logs and configs never leave your network), air-gapped environments, predictable cost at high volume, and no third-party rate limits in the middle of an incident. **Why not?** GPUs are expensive and scarce, and open models are usually behind frontier APIs on hard reasoning. Many teams run a hybrid: a local model for high-volume summarisation and redaction, and a frontier API for agentic investigation.

## Path A — CPU, on your laptop (kind/minikube)

```bash
kind create cluster
kubectl apply -f ollama/ollama.yaml
kubectl -n llm rollout status deploy/ollama
kubectl -n llm exec deploy/ollama -- ollama pull qwen2.5:1.5b
kubectl -n llm port-forward svc/ollama 11434:11434 &

export LLM_PROVIDER=ollama LLM_MODEL=qwen2.5:1.5b   # port-forwarded to the default localhost:11434
python ../lab02-log-anomaly-detection/generate_logs.py > /tmp/app.log
python ../lab02-log-anomaly-detection/detect.py /tmp/app.log --explain    # every lab now uses your model
python loadtest.py --base-url http://localhost:11434/v1 --model qwen2.5:1.5b --concurrency 1,2,4 --requests 8
```

## Path B — GPU (EKS/GKE/AKS with the NVIDIA GPU Operator, plus KEDA and Prometheus)

```bash
kubectl apply -f vllm/vllm.yaml -f alerts.yaml
kubectl -n llm port-forward svc/vllm 8000:8000 &
python loadtest.py --base-url http://localhost:8000/v1 --model ops-llm --concurrency 1,8,32,64 --requests 128
```

No cluster? `python loadtest.py --dry-run` shows the report format.

## Ops knowledge that's different for LLMs

| Classic service | LLM service |
|---|---|
| Scale on CPU/RPS | Scale on **queue depth** (`vllm:num_requests_waiting`). GPU pods look CPU-idle when they're saturated |
| Latency = one number | **TTFT** (feels responsive?) and **tokens/sec** (finishes fast?) are separate SLOs |
| Startup in seconds | Startup in **minutes** (download plus load weights). Use a `startupProbe`, a model cache PVC, long `cooldownPeriod` |
| Memory = heap | **KV cache** is the bottleneck. Watch the KV-cache usage gauge; preemptions mean latency spikes |
| Graceful shutdown ~30s | In-flight generations can take 60s+, so raise `terminationGracePeriodSeconds` |
| Same request = same cost | Cost scales with **tokens**. Prefix caching makes shared system prompts nearly free |

Metric names change between vLLM versions (for example, the GPU KV-cache gauge was renamed in newer releases). Check `curl :8000/metrics` against your pinned version before trusting `alerts.yaml`.

## Exercises

1. Put **LiteLLM** or an AI gateway in front: one endpoint, per-team API keys, budgets, fallback from local to frontier API.
2. Compare `qwen2.5:1.5b` vs `qwen2.5:7b` on the Lab 07 eval suite. Is the bigger model worth 4x the memory for *your* task?
3. Build a Grafana dashboard: TTFT p50/p95, tokens/sec, queue depth, KV cache %, GPU utilisation (DCGM exporter).
4. Chaos test: delete the vLLM pod during a load test. How long until requests succeed again? Fix it (more replicas, PodDisruptionBudget, warm standby).
