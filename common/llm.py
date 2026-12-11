"""
Tiny, dependency-free LLM client used by every lab.

Providers (set LLM_PROVIDER):
  mock       -> offline, deterministic. Default. Every lab runs without an API key.
  anthropic  -> needs ANTHROPIC_API_KEY. Model via LLM_MODEL (default claude-sonnet-5-5).
  openai     -> any OpenAI-compatible endpoint: OpenAI, Azure OpenAI proxy, vLLM, LiteLLM.
                needs OPENAI_API_KEY (any string for local), OPENAI_BASE_URL (default https://api.openai.com/v1)
  groq       -> Groq cloud (fast open-weight models). needs GROQ_API_KEY. GROQ_BASE_URL optional.
  ollama     -> local Ollama, fully offline, no key. OLLAMA_BASE_URL (default http://localhost:11434/v1).
                Pull the model first: `ollama pull llama3.2` (or set LLM_MODEL to one you have).

Optional: LLM_MODEL overrides the default model, LLM_TIMEOUT (seconds) the request timeout,
LLM_REASONING_EFFORT (low|medium|high) the effort for reasoning models such as gpt-oss (default low).

Why stdlib only? So the labs run in a locked-down CI runner or bastion host with zero pip installs.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Callable, Optional, Union

MockSpec = Union[str, Callable[[str, str], str], None]
Replacement = Union[str, Callable[["re.Match[str]"], str]]

DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-5-5",
    "openai": "gpt-4o-mini",
    "groq": "openai/gpt-oss-120b",  # Groq retires models often: see https://console.groq.com/docs/deprecations
    "ollama": "llama3.2",           # small and fast on CPU; qwen3:8b or gpt-oss:20b give better JSON
}

# Providers that speak the OpenAI /chat/completions API:
#   name -> (base URL env var, default base URL, API key env var or None, key required?)
OPENAI_COMPATIBLE = {
    "openai": ("OPENAI_BASE_URL", "https://api.openai.com/v1", "OPENAI_API_KEY", False),
    "groq": ("GROQ_BASE_URL", "https://api.groq.com/openai/v1", "GROQ_API_KEY", True),
    "ollama": ("OLLAMA_BASE_URL", "http://localhost:11434/v1", None, False),
}
DEFAULT_TIMEOUT = {"ollama": 300}  # a 7-20B model on CPU can take minutes for a long prompt
PROVIDERS = ("mock", "anthropic", *OPENAI_COMPATIBLE)

# --------------------------------------------------------------------------- redaction
# Never send secrets to a third-party model. Redact BEFORE the prompt leaves the box.
_REDACTIONS: list[tuple["re.Pattern[str]", Replacement]] = [
    (re.compile(r"(://[^:/\s@]+:)[^@\s]+@"), r"\1[REDACTED]@"),  # creds inside URLs/DSNs
    (re.compile(r"AKIA[0-9A-Z]{16}"), "[REDACTED_AWS_KEY]"),
    (re.compile(r"(?i)(aws_secret_access_key\s*[=:]\s*)\S+"), r"\1[REDACTED]"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"), "[REDACTED_GITHUB_TOKEN]"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "[REDACTED_SLACK_TOKEN]"),
    (re.compile(r"sk-[A-Za-z0-9_-]{20,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z ]*PRIVATE KEY-----"), "[REDACTED_PRIVATE_KEY]"),
    # key=value, key: value, and JSON/YAML-quoted keys ("password": "x")
    (re.compile(r"(?i)(password|passwd|pwd|secret|token|api[_-]?key)([\"']?\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s,}]+)"),
     lambda m: m[1] + m[2] + (m[3][0] + "[REDACTED]" + m[3][0] if m[3][0] in "\"'" else "[REDACTED]")),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]{16,}"), "Bearer [REDACTED]"),
    (re.compile(r"(?i)\bbasic\s+[A-Za-z0-9+/]{8,}={0,2}"), "Basic [REDACTED]"),
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"), "[REDACTED_EMAIL]"),
]


def redact(text: str) -> str:
    for pattern, repl in _REDACTIONS:
        text = pattern.sub(repl, text)
    return text


# --------------------------------------------------------------------------- client
class LLMError(RuntimeError):
    pass


def _post(url: str, headers: dict, payload: dict, timeout: int = 120, retries: int = 3) -> dict:
    data = json.dumps(payload).encode()
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers={"content-type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:500]
            last = LLMError(f"HTTP {e.code} from {url}: {body}")
            if e.code not in (429, 500, 502, 503, 529):  # not retryable
                raise last
            _backoff(attempt, retries, e.headers.get("retry-after"))
        except urllib.error.URLError as e:
            last = LLMError(f"Network error calling {url}: {e}")
            _backoff(attempt, retries)
    raise last  # type: ignore[misc]


def _backoff(attempt: int, retries: int, retry_after: Optional[str] = None) -> None:
    """Sleep before the next attempt (never after the last one). Honours Retry-After when the server sends it."""
    if attempt >= retries - 1:
        return
    try:
        delay = min(float(retry_after), 60.0) if retry_after else 2 ** attempt
    except ValueError:
        delay = 2 ** attempt
    time.sleep(delay)


def _provider() -> str:
    return os.getenv("LLM_PROVIDER", "mock").strip().lower()


def _model(provider: str) -> str:
    return os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(provider, "")


def _timeout(provider: str) -> int:
    return int(os.getenv("LLM_TIMEOUT") or DEFAULT_TIMEOUT.get(provider, 120))


def openai_compatible_config(provider: str) -> tuple[str, dict]:
    """Return (chat completions URL, auth headers) for an OpenAI-compatible provider."""
    url_env, default_url, key_env, key_required = OPENAI_COMPATIBLE[provider]
    base = (os.getenv(url_env) or default_url).rstrip("/")
    key = os.getenv(key_env) if key_env else None
    if key_required and not key:
        _fail(f"{key_env} not set (needed for LLM_PROVIDER={provider})")
    return f"{base}/chat/completions", {"authorization": f"Bearer {key or 'local'}"}


def strip_reasoning(text: str) -> str:
    """Some open models (qwen3, deepseek-r1...) put their reasoning in <think> tags inside the answer."""
    return re.sub(r"<think>[\s\S]*?</think>\s*", "", text).strip()


def complete(system: str, user: str, *, mock: MockSpec = None, max_tokens: int = 2000,
             temperature: float = 0.0, do_redact: bool = True) -> str:
    """Single-turn completion. Returns text. temperature=0 by default: ops wants reproducible output."""
    provider = _provider()
    model = _model(provider)
    if do_redact:
        user = redact(user)

    if provider == "mock":
        if callable(mock):
            return mock(system, user)
        if isinstance(mock, str):
            return mock
        return "[mock] No mock response configured. Set LLM_PROVIDER=anthropic or openai for real output."

    if provider == "anthropic":
        key = os.getenv("ANTHROPIC_API_KEY") or _fail("ANTHROPIC_API_KEY not set")
        resp = _post(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
            {"model": model, "max_tokens": max_tokens, "temperature": temperature,
             "system": system, "messages": [{"role": "user", "content": user}]},
            timeout=_timeout(provider),
        )
        return "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text")

    if provider in OPENAI_COMPATIBLE:
        url, headers = openai_compatible_config(provider)
        payload = {"model": model, "max_tokens": max_tokens, "temperature": temperature,
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if "gpt-oss" in model:  # reasoning tokens count against max_tokens: keep effort low for ops prompts
            payload["reasoning_effort"] = os.getenv("LLM_REASONING_EFFORT", "low")
        try:
            resp = _post(url, headers, payload, timeout=_timeout(provider))
        except LLMError as e:
            raise LLMError(_hint(provider, model, str(e))) from e
        return strip_reasoning(resp["choices"][0]["message"].get("content") or "")

    raise LLMError(f"Unknown LLM_PROVIDER={provider!r} (use {'|'.join(PROVIDERS)})")


def _hint(provider: str, model: str, err: str) -> str:
    """Turn the most common setup mistakes into an actionable message."""
    if provider == "ollama" and "Network error" in err:
        return f"{err}\n  -> Is Ollama running? Start it with `ollama serve` (or check OLLAMA_BASE_URL)."
    if provider == "ollama" and "HTTP 404" in err:
        return f"{err}\n  -> Model {model!r} is not pulled. Run `ollama pull {model}` or set LLM_MODEL (see `ollama list`)."
    if provider == "groq" and ("HTTP 404" in err or "decommissioned" in err):
        return f"{err}\n  -> Groq may have retired {model!r}. Pick one from https://console.groq.com/docs/models via LLM_MODEL."
    if provider == "groq" and "HTTP 401" in err:
        return f"{err}\n  -> Check GROQ_API_KEY (create one at https://console.groq.com/keys)."
    return err


def complete_json(system: str, user: str, *, mock: MockSpec = None, **kw) -> dict:
    """Ask for JSON, tolerate ```json fences, raise if unparsable. Always validate the result yourself."""
    text = complete(system + "\n\nRespond with ONE valid JSON object and nothing else.", user, mock=mock, **kw)
    return extract_json(text)


def extract_json(text: str) -> dict:
    fenced = re.search(r"```(?:json)?\s*([\s\S]+?)```", text)
    if fenced:
        text = fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise LLMError(f"No JSON object in model output: {text[:200]!r}")
    return json.loads(text[start:end + 1])


def _fail(msg: str):
    raise LLMError(msg)


def provider_banner() -> str:
    p = _provider()
    return f"[llm] provider={p} model={_model(p) or 'n/a'}"
