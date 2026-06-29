"""Model dispatch with retry/backoff and Anthropic prompt caching.

Anthropic (Sonnet) via API caches the system prompt across calls, which is the
efficiency win the older script relied on. Open models (Qwen3, Gemma 3) run via
Ollama. Both run at temperature 0. Returns (parsed_json_or_None, raw_text).
"""

import os
import re
import json
import time
import random
import requests
from anthropic import Anthropic

_RETRYABLE = ("rate_limit", "429", "overloaded", "529", "timeout", "timed out",
              "connection", "temporarily")


def _is_retryable(e):
    s = str(e).lower()
    return any(h in s for h in _RETRYABLE)


def _with_retry(fn, max_retries=5, base=5):
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            if attempt < max_retries and _is_retryable(e):
                wait = base * (2 ** attempt) + random.uniform(0, 2)
                print(f"   [retry] {type(e).__name__}: waiting {wait:.0f}s "
                      f"(attempt {attempt + 1}/{max_retries})", flush=True)
                time.sleep(wait)
            else:
                raise


def _extract_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]
    return json.loads(text)


def call_anthropic(cfg, model_cfg, system, user):
    
    client = Anthropic(api_key=os.environ[cfg["anthropic_api_key_env"]])

    def _do():
        resp = client.messages.create(
            model=model_cfg["model"],
            max_tokens=model_cfg.get("max_output_tokens", 8000),
            temperature=0,
            system=[{"type": "text", "text": system,
                     "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")

    return _with_retry(_do)


def call_ollama(cfg, model_cfg, system, user):
    def _do():
        r = requests.post(
            f'{cfg["ollama_host"]}/api/chat',
            json={
                "model": model_cfg["model"],
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "stream": False,
                "format": "json",
                "options": {"temperature": 0,
                            "num_ctx": model_cfg.get("num_ctx", 8192),
                            "num_predict": model_cfg.get("max_output_tokens", 4000)},
            },
            timeout=1800,
        )
        r.raise_for_status()
        return r.json()["message"]["content"]

    return _with_retry(_do)


def call_model(cfg, model_cfg, system, user):
    provider = model_cfg["provider"]
    if provider == "anthropic":
        raw = call_anthropic(cfg, model_cfg, system, user)
    elif provider == "ollama":
        raw = call_ollama(cfg, model_cfg, system, user)
    else:
        raise ValueError(f"unknown provider: {provider}")
    try:
        return _extract_json(raw), raw
    except Exception:  # noqa: BLE001
        return None, raw