"""Unit tests for the safety-critical pieces. Run: make test (or pytest -q)."""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LABS = ROOT / "labs"
sys.path.insert(0, str(ROOT))
for lab in ["lab01-ai-pr-review", "lab02-log-anomaly-detection", "lab03-incident-triage",
            "lab04-k8s-troubleshooting-agent", "lab08-ai-change-guardrails"]:
    sys.path.insert(0, str(LABS / lab))
os.environ["LLM_PROVIDER"] = "mock"

from common.llm import extract_json, redact  # noqa: E402


# ---------------------------------------------------------------- redaction
@pytest.mark.parametrize("secret", [
    "AKIAABCDEFGHIJKLMNOP",
    "ghp_" + "a" * 36,
    "xoxb-1234567890-abcdefghij",
    "sk-proj-abcdefghijklmnopqrstuvwxyz",
    "postgres://app:hunter2@db:5432/x",
    "password=hunter2",
    "jane.doe@example.com",
    '{"password": "hunter2"}',
    '"api_key":"hunter2"',
    "Authorization: Basic aHVudGVyMjpodW50ZXIy",
])
def test_redact_removes_secrets(secret):
    out = redact(f"before {secret} after")
    assert "hunter2" not in out and secret not in out


def test_redact_keeps_json_valid():
    out = redact(json.dumps({"password": "hunter2", "n": 1}))
    assert json.loads(out) == {"password": "[REDACTED]", "n": 1}


def test_extract_json_handles_fences():
    assert extract_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}


# ---------------------------------------------------------------- providers (no network: _post is faked)
@pytest.fixture
def fake_post(monkeypatch):
    import common.llm as llm
    calls = []

    def _fake(url, headers, payload, timeout=120, retries=3):
        calls.append({"url": url, "headers": headers, "payload": payload, "timeout": timeout})
        return {"choices": [{"message": {"content": "<think>hmm</think>\nhello"}}]}

    monkeypatch.setattr(llm, "_post", _fake)
    for var in ("LLM_MODEL", "LLM_TIMEOUT", "GROQ_BASE_URL", "OLLAMA_BASE_URL", "LLM_REASONING_EFFORT"):
        monkeypatch.delenv(var, raising=False)
    return calls


def test_groq_provider(monkeypatch, fake_post):
    from common.llm import complete
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test")
    assert complete("sys", "hi") == "hello"  # <think> block stripped
    call = fake_post[0]
    assert call["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert call["headers"]["authorization"] == "Bearer gsk_test"
    assert call["payload"]["model"] == "openai/gpt-oss-120b"
    assert call["payload"]["reasoning_effort"] == "low"


def test_groq_requires_key(monkeypatch, fake_post):
    from common.llm import LLMError, complete
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(LLMError, match="GROQ_API_KEY"):
        complete("sys", "hi")
    assert not fake_post


def test_ollama_provider(monkeypatch, fake_post):
    from common.llm import complete
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "qwen3:8b")
    complete("sys", "hi")
    call = fake_post[0]
    assert call["url"] == "http://localhost:11434/v1/chat/completions"
    assert call["payload"]["model"] == "qwen3:8b" and "reasoning_effort" not in call["payload"]
    assert call["timeout"] == 300


def test_ollama_custom_url(monkeypatch, fake_post):
    from common.llm import complete
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://gpu-box:11434/v1/")
    complete("sys", "hi")
    assert fake_post[0]["url"] == "http://gpu-box:11434/v1/chat/completions"


def test_ollama_not_running_gives_hint(monkeypatch):
    import common.llm as llm

    def _down(*_a, **_k):
        raise llm.LLMError("Network error calling http://localhost:11434/v1/chat/completions: refused")

    monkeypatch.setattr(llm, "_post", _down)
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    with pytest.raises(llm.LLMError, match="ollama serve"):
        llm.complete("sys", "hi")


def test_unknown_provider_lists_options(monkeypatch):
    from common.llm import LLMError, complete
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    with pytest.raises(LLMError, match="groq|ollama"):
        complete("sys", "hi")


# ---------------------------------------------------------------- lab01
def test_pr_review_static_rules_fire():
    from review import review
    r = review((LABS / "lab01-ai-pr-review/samples/infra_change.diff").read_text())
    titles = {f["title"] for f in r["findings"]}
    assert "Database publicly accessible" in titles
    assert "Privileged container" in titles
    assert not any(f["file"] == "README.md" for f in r["findings"])


@pytest.mark.parametrize("raw, expected", [
    ({"title": "x", "severity": "HIGH"}, "high"),
    ({"title": "x", "severity": "urgent"}, "info"),
    ({"title": "x"}, "info"),
])
def test_pr_review_normalizes_ai_severity(raw, expected):
    from review import normalize_ai_finding
    assert normalize_ai_finding(raw, "main.tf")["severity"] == expected


@pytest.mark.parametrize("raw", [{"severity": "high"}, "not a dict", None])
def test_pr_review_drops_malformed_ai_findings(raw):
    from review import normalize_ai_finding
    assert normalize_ai_finding(raw, "main.tf") is None


def test_pr_review_wildcard_iam_array():
    from review import static_findings
    found = static_findings("p.json", '+  "Action": ["*"],')
    assert [f["title"] for f in found] == ["Wildcard IAM action"]


# ---------------------------------------------------------------- lab02
def test_log_detector_finds_injected_incident(tmp_path):
    import generate_logs
    from detect import detect, group_incidents, parse
    log = tmp_path / "app.log"
    with log.open("w") as fh:
        generate_logs.main(fh)
    buckets, _, _ = parse(log)
    incidents = group_incidents(detect(buckets))
    assert len(incidents) == 1
    assert incidents[0]["start"].endswith("11:30")
    assert any("OOMKilled" in t["template"] for t in incidents[0]["templates"])


def test_log_incident_grouping_spans_midnight():
    from detect import group_incidents
    a = [{"minute": m, "template": "t", "count": 1, "reason": "new_template"}
         for m in ("2026-12-01T23:59", "2026-12-02T00:00")]
    assert len(group_incidents(a)) == 1


# ---------------------------------------------------------------- lab03
def test_triage_validation_rejects_destructive():
    from triage import validate
    bad = {"severity": "SEV1", "suspected_cause": "x", "confidence": "high", "evidence": [], "suspect_change": None,
           "mitigation_now": ["kubectl delete ns prod"], "investigate_next": [], "do_not": [], "runbook": None}
    assert any("destructive" in e for e in validate(bad))


@pytest.mark.parametrize("bad", [[], "text", {"mitigation_now": "roll back", "investigate_next": None}])
def test_triage_validation_survives_wrong_shapes(bad):
    from triage import validate
    assert validate(bad)  # returns errors instead of raising


def test_deploy_correlation_window():
    from triage import recent_deploys
    deploys = json.loads((LABS / "lab03-incident-triage/fixtures/deploys.json").read_text())
    got = recent_deploys(deploys, "2026-12-01T11:31:00Z")
    assert [d["version"] for d in got] == ["v2.41.0"]


# ---------------------------------------------------------------- lab04
@pytest.mark.parametrize("args", [
    ["delete", "pod", "x"], ["apply", "-f", "x.yaml"], ["exec", "-it", "p", "--", "sh"],
    ["get", "secrets"], ["get", "secret/db"], ["get", "pods", "-A"], ["get", "pods", "--as=admin"],
    ["logs", "p;rm -rf /"], ["get", "pods", "--kubeconfig=/root/.kube/admin"], [],
    ["get", "pods,secrets"], ["get", "secrets.v1"], ["get", "Secret"], ["get", "pods", "-nkube-system"],
    ["get", "pods", "--all-namespaces=true"], ["get", "pods", "--user=admin"], ["get", "pods", "--cluster=prod"],
])
def test_k8s_guard_refuses(args):
    from agent import Refused, guard
    with pytest.raises(Refused):
        guard(args)


@pytest.mark.parametrize("args", [["get", "pods"], ["describe", "pod", "x"], ["logs", "x", "--previous"],
                                  ["top", "pods"], ["get", "events", "--sort-by=.lastTimestamp"],
                                  ["get", "pods,svc", "-o", "wide"], ["get", "pods", "-l", "app=payments"]])
def test_k8s_guard_allows_readonly(args):
    from agent import guard
    assert guard(args) == args


# ---------------------------------------------------------------- lab08
def test_plan_risk_blocks_risky_ai_change():
    from plan_risk import evaluate
    risky = json.loads((LABS / "lab08-ai-change-guardrails/samples/plan_risky.json").read_text())
    safe = json.loads((LABS / "lab08-ai-change-guardrails/samples/plan_safe.json").read_text())
    assert evaluate(risky, "ai")["decision"] == "BLOCK"
    assert evaluate(risky, "human")["decision"] == "TWO_APPROVALS_PLATFORM"
    assert evaluate(safe, "ai")["decision"] == "AUTO_MERGE_OK"
