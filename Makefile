PY ?= python3
export LLM_PROVIDER ?= mock

.PHONY: help test labs lab01 lab02 lab03 lab04 lab05 lab06 lab07 lab08 clean

help:            ## Show targets
	@grep -E '^[a-z0-9]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

test:            ## Unit tests for guards, redaction, detectors
	$(PY) -m pytest -q tests

labs: lab01 lab02 lab03 lab04 lab05 lab06 lab07 lab08  ## Run every lab (offline by default)

lab01:           ## AI review of an infra PR diff
	cd labs/lab01-ai-pr-review && $(PY) review.py samples/infra_change.diff

lab02:           ## Log anomaly detection + LLM explanation
	cd labs/lab02-log-anomaly-detection && $(PY) generate_logs.py > app.log && $(PY) detect.py app.log --explain

lab03:           ## Incident triage with context assembly
	cd labs/lab03-incident-triage && $(PY) triage.py --alert fixtures/alert.json --logs fixtures/logs.txt \
		--deploys fixtures/deploys.json --runbooks fixtures/runbooks

lab04:           ## Safe k8s troubleshooting agent
	cd labs/lab04-k8s-troubleshooting-agent && $(PY) agent.py "payments pods keep restarting"

lab05:           ## MCP ops server smoke test (needs: pip install mcp)
	@if $(PY) -c "import mcp" 2>/dev/null; then \
		cd labs/lab05-mcp-ops-server && $(PY) test_client.py; \
	elif [ -n "$(REQUIRE_MCP)" ]; then echo "lab05: mcp not installed" >&2; exit 1; \
	else echo "lab05: skipped (pip install mcp to run it)"; fi

lab06:           ## LLM serving load test (simulated)
	cd labs/lab06-self-hosted-llm-k8s && $(PY) loadtest.py --dry-run --requests 16

lab07:           ## Prompt evals
	cd labs/lab07-llm-evals-in-ci && $(PY) run_evals.py

lab08:           ## Risk-score AI-generated Terraform changes
	cd labs/lab08-ai-change-guardrails && $(PY) plan_risk.py samples/plan_safe.json --author-type ai && \
		($(PY) plan_risk.py samples/plan_risky.json --author-type ai; test $$? -eq 2)

clean:           ## Remove caches and lab outputs
	find . -name __pycache__ -prune -exec rm -rf {} + ; rm -f labs/*/agent_audit.jsonl labs/*/app.log
