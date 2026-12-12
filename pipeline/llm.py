"""Free-tier LLM access via OpenAI-compatible endpoints (Groq first, Gemini as fallback)."""
from __future__ import annotations

import json
import os
import re

import requests

from .common import CONFIG, QualityStop, TransientError, log, retry

_calls = 0


def available() -> bool:
    return any(os.environ.get(p["key_env"]) for p in CONFIG["llm"]["providers"])


@retry(times=3, base_delay=20)
def _post(provider: dict, messages: list[dict], temperature: float, json_mode: bool) -> str:
    body = {"model": provider["model"], "messages": messages, "temperature": temperature}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    r = requests.post(
        provider["base_url"].rstrip("/") + "/chat/completions",
        headers={"Authorization": f"Bearer {os.environ[provider['key_env']]}"},
        json=body,
        timeout=180,
    )
    if r.status_code == 429 or r.status_code >= 500:
        raise TransientError(f"{provider['name']} HTTP {r.status_code}: {r.text[:200]}")
    if r.status_code >= 400:
        raise RuntimeError(f"{provider['name']} HTTP {r.status_code}: {r.text[:300]}")
    return r.json()["choices"][0]["message"]["content"]


def chat(system: str, user: str, *, temperature: float = 0.5, json_mode: bool = True):
    """Call the first provider that works. Returns parsed JSON when json_mode."""
    global _calls
    _calls += 1
    if _calls > CONFIG["llm"]["max_calls_per_run"]:
        raise QualityStop("LLM call budget for this run exceeded (free-tier protection)")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    last_err: Exception | None = None
    for provider in CONFIG["llm"]["providers"]:
        if not os.environ.get(provider["key_env"]):
            continue
        try:
            text = _post(provider, messages, temperature, json_mode)
            log.info("LLM call %d via %s/%s ok (%d chars)", _calls, provider["name"], provider["model"], len(text))
            return parse_json(text) if json_mode else text
        except Exception as exc:  # try next provider
            log.warning("LLM provider %s failed: %s", provider["name"], exc)
            last_err = exc
    raise RuntimeError(f"No LLM provider succeeded: {last_err}")


def parse_json(text: str):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)
        if m:
            return json.loads(m.group(0))
        raise
