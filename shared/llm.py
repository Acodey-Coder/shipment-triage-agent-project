"""Shared LLM client — OpenRouter (OpenAI-compatible) by default.

Set OPENROUTER_API_KEY in .env. Model defaults to openai/gpt-4o.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

# Load repo-root .env if present (no-op when python-dotenv is missing).
try:
    from dotenv import load_dotenv

    _root = Path(__file__).resolve().parents[1]
    load_dotenv(_root / ".env", override=False)
except ImportError:
    pass


def llm_enabled() -> bool:
    """True unless explicitly disabled."""
    flag = os.getenv("USE_LOCAL_LLM", "1").lower()
    return flag not in ("0", "false", "no", "off")


def llm_base_url() -> str:
    """OpenAI-compatible chat completions base (…/v1)."""
    return os.getenv(
        "LLM_BASE_URL",
        os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
    ).rstrip("/")


def llm_model() -> str:
    return os.getenv(
        "LLM_MODEL",
        os.getenv("OPENROUTER_MODEL", os.getenv("OLLAMA_MODEL", "openai/gpt-4o")),
    )


def llm_api_key() -> str:
    return (
        os.getenv("OPENROUTER_API_KEY")
        or os.getenv("LLM_API_KEY")
        or os.getenv("OLLAMA_API_KEY")
        or ""
    )


# Back-compat aliases used by carrier agents / routing / crew.
def ollama_base_url() -> str:
    return llm_base_url()


def ollama_model() -> str:
    return llm_model()


def chat_json(
    system: str,
    user: str,
    *,
    max_tokens: int = 512,
) -> dict[str, Any] | None:
    """Call OpenRouter (or other OpenAI-compatible endpoint); return parsed JSON or None."""
    if not llm_enabled():
        return None
    try:
        from openai import OpenAI
    except ImportError:
        print("[llm] openai package missing — pip install openai")
        return None

    api_key = llm_api_key()
    if not api_key:
        print("[llm] OPENROUTER_API_KEY missing; falling back to rule-based.")
        return None

    client = OpenAI(
        base_url=llm_base_url(),
        api_key=api_key,
        default_headers={
            "HTTP-Referer": os.getenv("OPENROUTER_HTTP_REFERER", "http://localhost"),
            "X-Title": os.getenv("OPENROUTER_APP_NAME", "AgenticAICourse"),
        },
    )
    model = llm_model()
    try:
        resp = client.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            temperature=0.1,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
    except Exception as exc:  # noqa: BLE001
        print(f"[llm] OpenRouter call failed ({exc}); falling back to rule-based.")
        return None

    text = (resp.choices[0].message.content or "").strip()
    return _parse_json_object(text)


def _parse_json_object(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        text = text.rsplit("```", 1)[0].strip()
        if text.lower().startswith("json"):
            text = text[4:].lstrip()
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            return data if isinstance(data, dict) else None
        except json.JSONDecodeError:
            return None


def crewai_llm():
    """CrewAI LLM pointing at OpenRouter (via LiteLLM openai/ provider)."""
    from crewai import LLM

    base = llm_base_url()
    model_name = llm_model()
    # CrewAI/LiteLLM expects openai/<name> when using a custom OpenAI-compatible base.
    litellm_model = model_name if model_name.startswith("openai/") else f"openai/{model_name}"
    return LLM(
        model=litellm_model,
        base_url=base,
        api_key=llm_api_key() or "missing",
        temperature=0.1,
    )
